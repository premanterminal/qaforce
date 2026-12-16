import json
from pathlib import Path

import pytest
import yaml

from qaforce.cli import main

API_TESTS = """\
type: api
name: Local API
base_url: "{{host}}/api"
tests:
  - name: get todo
    request: {method: GET, path: /todos/1}
    expect:
      status: 200
      max_time_ms: 5000
      json: {id: 1, completed: false}
      json_schema: {type: object, required: [id, title]}
  - name: create post
    request: {method: POST, path: /posts, body: {title: hi}}
    expect: {status: 201, json: {title: hi}}
  - name: must fail
    request: {method: GET, path: /missing}
    expect: {status: 200}
"""

WEB_TESTS = """\
type: web
name: Local web
base_url: "{{host}}"
tests:
  - name: greet works
    steps:
      - open: /
      - expect_title: Demo Shop
      - fill: {selector: "#name", value: Ana}
      - click: "#go"
      - expect_text: Hello Ana
      - screenshot: after-greet
  - name: broken selector
    steps:
      - open: /
      - click: "#does-not-exist"
"""


@pytest.fixture
def project(tmp_path, monkeypatch, server):
    monkeypatch.chdir(tmp_path)
    assert main(["init", ".", "--skip-browser"]) == 0
    (tmp_path / "qaforce.yaml").write_text(f"project: {tmp_path.name}\n")  # no environments
    for f in (tmp_path / "tests").glob("*"):
        f.unlink()
    (tmp_path / "tests" / "api.yaml").write_text(API_TESTS)
    (tmp_path / "tests" / "web.yaml").write_text(WEB_TESTS)
    return tmp_path


def test_init_refuses_second_time(project):
    assert main(["init", ".", "--skip-browser"]) == 2


def test_api_run_reports_pass_and_fail(project, server, capsys):
    code = main(["api", "run", "--target", "api", "--var", f"host={server}", "--report", "html,excel"])
    out = capsys.readouterr().out
    assert code == 1  # one test is meant to fail
    assert "2 passed, 1 failed" in out
    run_dirs = list((project / "results").glob("*/api_*"))
    assert len(run_dirs) == 1
    run = run_dirs[0]
    assert len(run.parent.name.split("-")) == 3  # YYYY-MM-DD
    assert (run / "report.html").is_file() and (run / "report.xlsx").is_file()
    data = json.loads((run / "results.json").read_text())
    assert data["summary"] == {"total": 3, "passed": 2, "failed": 1, "duration_ms": data["summary"]["duration_ms"]}


def test_missing_variable_is_explained(project, capsys):
    main(["api", "run"])
    err = capsys.readouterr().err
    assert "{{host}}" in err and "--var host=value" in err


def test_web_run_keeps_failure_evidence(project, server, capsys):
    code = main(["web", "run", "--target", "web", "--var", f"host={server}", "--timeout", "2000", "--report", "html"])
    assert code == 1
    run = next((project / "results").glob("*/web_*"))
    data = json.loads((run / "results.json").read_text())
    passed, failed = data["suites"][0]["tests"]
    assert passed["status"] == "passed" and not passed["evidence"].get("video")
    assert failed["status"] == "failed"
    assert (run / failed["evidence"]["screenshot"]).stat().st_size > 0
    assert (run / failed["evidence"]["video"]).stat().st_size > 0
    assert (run / failed["evidence"]["trace"]).is_file()
    assert "evidence/" in (run / "report.html").read_text()


def test_pdf_and_report_command(project, server):
    main(["api", "run", "--target", "api", "--var", f"host={server}", "--report", "html"])
    assert main(["report", "--format", "pdf,excel"]) == 0
    run = next((project / "results").glob("*/api_*"))
    assert (run / "report.pdf").read_bytes().startswith(b"%PDF")
    assert (run / "report.xlsx").is_file()
    assert not (run / "_report_for_pdf.html").exists()


def test_bad_report_format(project, capsys):
    assert main(["api", "run", "--report", "word"]) == 2
    assert "html, pdf, excel" in capsys.readouterr().err


def test_local_config_variables(project, server):
    (project / "qaforce.local.yaml").write_text(f"variables:\n  host: {server}\n")
    assert main(["api", "run", "--target", "api", "--report", "html"]) == 1
    run = next((project / "results").glob("*/api_*"))
    data = json.loads((run / "results.json").read_text())
    assert data["summary"]["passed"] == 2


def test_init_creates_three_environments(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    main(["init", ".", "--skip-browser"])
    from qaforce.config import load_config
    config = load_config()
    assert list(config["environments"]) == ["dev", "staging", "production"] and config["environment"] == "dev"
