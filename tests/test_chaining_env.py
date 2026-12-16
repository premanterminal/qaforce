import json

import pytest

from qaforce.cli import main

CHAIN = """\
type: api
name: Login flow
base_url: "{{host}}/api"
tests:
  - name: login
    request: {method: POST, path: /login, body: {user: ana}}
    expect: {status: 200}
    save:
      token: json:data.token
      user_id: data.user.id
  - name: profile uses the token
    request:
      path: /me
      headers: {Authorization: "Bearer {{token}}"}
    expect: {status: 200, json: {id: "{{user_id}}"}}
"""

BROKEN_CHAIN = """\
type: api
name: Broken flow
base_url: "{{host}}/api"
tests:
  - name: login with a wrong path
    request: {method: POST, path: /nope}
    expect: {status: 200}
    save: {token: data.token}
  - name: profile
    request: {path: /me, headers: {Authorization: "Bearer {{token}}"}}
"""

WHO = """\
type: api
name: Who am I
base_url: "{{host}}/api"
tests:
  - name: environment name
    request: {path: /whoami}
    expect: {status: 200, json: {env: "{{expected}}"}}
"""

CONFIG = """\
project: demo
environment: dev
environments:
  dev:
    variables: {host: "%(dev)s", expected: default}
  staging:
    variables: {host: "%(staging)s", expected: staging}
"""


@pytest.fixture
def proj(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "tests").mkdir()
    return tmp_path


def run_dir(proj):
    return max((proj / "results").glob("*/*"), key=lambda p: p.stat().st_mtime)


def test_chaining_passes_token_and_native_id(proj, server):
    (proj / "tests" / "flow.yaml").write_text(CHAIN)
    assert main(["api", "run", "--var", f"host={server}", "--no-notify"]) == 0
    data = json.loads((run_dir(proj) / "results.json").read_text())
    login, profile = data["suites"][0]["tests"]
    assert profile["status"] == "passed"
    names = [c["name"] for c in login["checks"]]
    assert "save token from json:data.token" in names
    raw = (run_dir(proj) / "results.json").read_text()
    assert "s3cret-token" not in raw  # token value must not leak into results


def test_broken_chain_explains_itself(proj, server):
    (proj / "tests" / "flow.yaml").write_text(BROKEN_CHAIN)
    assert main(["api", "run", "--var", f"host={server}", "--no-notify"]) == 1
    data = json.loads((run_dir(proj) / "results.json").read_text())
    err = data["suites"][0]["tests"][1]["error"]
    assert "should be saved by test 'login with a wrong path'" in err


def test_same_test_in_two_environments(proj, server, staging_server, capsys):
    (proj / "qaforce.yaml").write_text(CONFIG % {"dev": server, "staging": staging_server})
    (proj / "tests" / "who.yaml").write_text(WHO)
    assert main(["api", "run", "--no-notify"]) == 0  # default env: dev
    assert main(["api", "run", "--env", "staging", "--no-notify"]) == 0
    data = json.loads((run_dir(proj) / "results.json").read_text())
    assert data["environment"] == "staging"
    html = (run_dir(proj) / "report.html").read_text().replace("<b>", "").replace("</b>", "")
    assert "environment staging" in html


def test_wrong_environment_name_lists_choices(proj, server, capsys):
    (proj / "qaforce.yaml").write_text(CONFIG % {"dev": server, "staging": server})
    (proj / "tests" / "who.yaml").write_text(WHO)
    assert main(["api", "run", "--env", "prod"]) == 2
    assert "dev, staging" in capsys.readouterr().err


def test_local_file_overrides_environment_secret(proj, server):
    (proj / "qaforce.yaml").write_text(CONFIG % {"dev": server, "staging": server})
    (proj / "qaforce.local.yaml").write_text("environments:\n  dev:\n    variables: {expected: default}\n")
    (proj / "tests" / "who.yaml").write_text(WHO)
    assert main(["api", "run", "--no-notify"]) == 0


def test_os_environment_variable(proj, server, monkeypatch):
    monkeypatch.setenv("QA_HOST", server)
    (proj / "tests" / "who.yaml").write_text(WHO.replace('"{{host}}/api"', '"{{env.QA_HOST}}/api"').replace("{{expected}}", "default"))
    assert main(["api", "run", "--no-notify"]) == 0
    monkeypatch.delenv("QA_HOST")
    assert main(["api", "run", "--no-notify"]) == 2
