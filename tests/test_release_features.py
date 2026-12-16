import json
import time

import pytest
import yaml

from qaforce.cli import main
from qaforce.history import compare_last_two, load_history

TESTS = """\
type: api
name: Tiny
base_url: "{{host}}/api"
tests:
  - {name: ok, request: {path: /whoami}, expect: {status: 200}}
  - {name: flaky, request: {path: "%(path)s"}, expect: {status: 200}}
"""


@pytest.fixture
def proj(tmp_path, monkeypatch, server):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "qaforce.yaml").write_text("project: demo\nvariables: {host: %s}\n" % server)
    (tmp_path / "tests").mkdir()
    return tmp_path


def run(proj, path, notify=False):
    (proj / "tests" / "t.yaml").write_text(TESTS % {"path": path})
    code = main(["api", "run", "--target", "tiny"] + ([] if notify else ["--no-notify"]))
    time.sleep(1.1)  # run folders and history are keyed by the second
    return code


def test_history_records_runs_and_trend(proj, capsys):
    assert run(proj, "/missing") == 1
    assert run(proj, "/whoami") == 0
    history = load_history(proj / "results", target="tiny")
    assert [h["failed"] for h in history] == [1, 0]
    assert history[0]["failed_tests"] == ["Tiny / flaky"]
    new_fail, fixed = compare_last_two(history)
    assert new_fail == [] and fixed == ["Tiny / flaky"]
    html = next((proj / "results").glob("*/tiny_*/report.html"), None)
    latest = max((proj / "results").glob("*/tiny_*/report.html"), key=lambda p: p.stat().st_mtime)
    text = latest.read_text()
    assert "Trend" in text and "Fixed since the previous run" in text and "<svg" in text
    capsys.readouterr()
    assert main(["history"]) == 0
    out = capsys.readouterr().out
    assert "tiny" in out and "Fixed since the previous run" in out


def test_first_run_has_no_trend(proj):
    run(proj, "/whoami")
    html = next((proj / "results").glob("*/tiny_*/report.html")).read_text()
    assert "Trend" not in html


def test_history_is_rebuilt_when_file_is_missing(proj):
    run(proj, "/missing")
    (proj / "results" / "history.jsonl").unlink()
    assert len(load_history(proj / "results", target="tiny")) == 1


def test_excel_has_history_sheet(proj):
    from openpyxl import load_workbook
    run(proj, "/missing")
    (proj / "tests" / "t.yaml").write_text(TESTS % {"path": "/whoami"})
    main(["api", "run", "--target", "tiny", "--report", "excel", "--no-notify"])
    book = load_workbook(next((proj / "results").glob("*/tiny_*/report.xlsx")))
    assert "History" in book.sheetnames


def test_paths_are_shown_relative(proj, capsys):
    run(proj, "/whoami")
    out = capsys.readouterr().out
    assert "Results folder: results" in out and str(proj) not in out


def test_channels_from_environment_for_ci(proj, capture, monkeypatch, capsys):
    monkeypatch.setenv("QAFORCE_DISCORD_WEBHOOK", capture.base + "/hook")
    assert run(proj, "/missing", notify=True) == 1
    assert "Notification sent to discord" in capsys.readouterr().out
    assert "FAILED" in json.loads(capture.captured[0]["body"])["content"]


def test_incomplete_env_channel_is_explained(proj, monkeypatch, capsys):
    monkeypatch.setenv("QAFORCE_TELEGRAM_TOKEN", "t")
    run(proj, "/whoami", notify=True)
    out = capsys.readouterr().out
    assert "QAFORCE_TELEGRAM_CHAT_ID" in out


def test_init_ci_creates_valid_github_workflow(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(["init", "app", "--skip-browser", "--ci", "github"]) == 0
    workflow = yaml.safe_load((tmp_path / "app" / ".github" / "workflows" / "qaforce.yml").read_text())
    steps = workflow["jobs"]["qaforce"]["steps"]
    assert any("qaforce run" in str(s.get("run", "")) for s in steps)
    assert steps[-1]["if"] == "always()"  # results are kept even when tests fail


def test_exit_codes(proj):
    assert run(proj, "/whoami") == 0
    assert run(proj, "/missing") == 1
    assert main(["api", "run", "nope.yaml"]) == 2


def test_example_files_are_valid():
    from pathlib import Path
    from qaforce.loader import load_test_file
    examples = Path(__file__).parent.parent / "examples"
    files = [f for f in examples.glob("*.yaml") if f.name != "qaforce.yaml"]
    assert len(files) == 3
    for file in files:
        suite = load_test_file(file)
        assert suite["tests"]
    config = yaml.safe_load((examples / "qaforce.yaml").read_text())
    assert list(config["environments"]) == ["dev", "staging", "production"]


def test_unrunnable_web_suite_keeps_api_results(proj, capsys):
    # webkit is not installed in the test environment, so the web suite cannot start
    from qaforce.api_runner import join_url  # noqa: F401  (import check only)
    (proj / "tests" / "t.yaml").write_text(TESTS % {"path": "/whoami"})
    (proj / "tests" / "w.yaml").write_text("type: web\nname: W\nbase_url: http://127.0.0.1:1\ntests:\n  - {name: page, steps: [{open: /}]}\n")
    code = main(["run", "--browser", "webkit", "--target", "mix", "--no-notify"])
    out = capsys.readouterr().out
    assert code == 1
    assert "2 passed, 1 failed" in out and "not installed" in out
    data = json.loads(max((proj / "results").glob("*/mix_*/results.json"), key=lambda p: p.stat().st_mtime).read_text())
    assert [s["type"] for s in data["suites"]] == ["api", "web"]
