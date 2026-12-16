import base64
import json
import sys
import types

import pytest
import yaml

from qaforce.cli import main

FAILING = """\
type: api
name: Tiny
base_url: "{{host}}/api"
tests:
  - {name: ok, request: {path: /whoami}, expect: {status: 200}}
  - {name: bad, request: {path: /missing}, expect: {status: 200}}
"""


@pytest.fixture
def proj(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "qaforce.yaml").write_text("project: demo\n")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "t.yaml").write_text(FAILING)
    return tmp_path


def body(capture, index=-1):
    return capture.captured[index]


def test_discord_saves_then_tests(proj, capture, capsys):
    hook = capture.base + "/discord-hook"
    assert main(["notify", "discord", "--set", f"webhook={hook}"]) == 0
    assert "Test message sent to discord" in capsys.readouterr().out
    assert json.loads(body(capture)["body"])["content"].startswith("QA Force test message")
    saved = yaml.safe_load((proj / "qaforce.local.yaml").read_text())
    assert saved["channels"]["discord"]["webhook"] == hook
    assert "qaforce.local.yaml" in (proj / ".gitignore").read_text()


def test_status_masks_secrets(proj, capture, capsys):
    main(["notify", "slack", "--set", f"webhook={capture.base}/services/ABCDEFGHIJKLMNOP", "--no-test"])
    capsys.readouterr()
    main(["notify"])
    out = capsys.readouterr().out
    assert "[x] slack" in out and "ABCDEFGHIJKLMNOP" not in out and "[ ] discord" in out


def test_slack_payload(proj, capture):
    main(["notify", "slack", "--set", f"webhook={capture.base}/hook"])
    assert "text" in json.loads(body(capture)["body"])


def test_telegram_payload(proj, capture):
    main(["notify", "telegram", "--set", "token=123:ABC", "--set", "chat_id=42", "--set", f"api_base={capture.base}"])
    req = body(capture)
    assert req["path"] == "/bot123:ABC/sendMessage"
    assert json.loads(req["body"])["chat_id"] == "42"


def test_whatsapp_twilio_payload(proj, capture):
    main(["notify", "whatsapp", "--set", "provider=twilio", "--set", "account_sid=AC1", "--set", "auth_token=tok",
          "--set", "from=+1415", "--set", "to=+62811", "--set", f"api_base={capture.base}"])
    req = body(capture)
    assert req["path"] == "/2010-04-01/Accounts/AC1/Messages.json"
    assert req["headers"]["Authorization"] == "Basic " + base64.b64encode(b"AC1:tok").decode()
    assert "To=whatsapp%3A%2B62811" in req["body"]


def test_whatsapp_meta_payload(proj, capture):
    main(["notify", "whatsapp", "--set", "provider=meta", "--set", "phone_number_id=555", "--set", "access_token=EAAB",
          "--set", "to=+62811", "--set", f"api_base={capture.base}"])
    req = body(capture)
    assert req["path"] == "/555/messages" and req["headers"]["Authorization"] == "Bearer EAAB"
    assert json.loads(req["body"])["to"] == "62811"


def test_rejected_message_is_explained(proj, capture, capsys):
    code = main(["notify", "telegram", "--set", "token=t", "--set", "chat_id=1", "--set", f"api_base={capture.base}/reject"])
    out = capsys.readouterr().out
    assert code == 1 and "chat not found" in out and "qaforce notify telegram" in out
    assert "bot" not in out  # the token URL must not be printed


def test_run_sends_summary_and_keeps_exit_code(proj, capture, server, capsys):
    main(["notify", "discord", "--set", f"webhook={capture.base}/hook", "--no-test"])
    capsys.readouterr()
    assert main(["api", "run", "--var", f"host={server}"]) == 1
    assert "Notification sent to discord" in capsys.readouterr().out
    text = json.loads(body(capture)["body"])["content"]
    assert "FAILED" in text and "1 passed, 1 failed" in text and "bad" in text


def test_notify_on_failed_skips_green_runs(proj, capture, server, capsys):
    main(["notify", "discord", "--set", f"webhook={capture.base}/hook", "--no-test"])
    (proj / "qaforce.yaml").write_text("project: demo\nnotify_on: failed\n")
    (proj / "tests" / "t.yaml").write_text(FAILING.replace("/missing", "/whoami"))
    capsys.readouterr()
    assert main(["api", "run", "--var", f"host={server}"]) == 0
    assert "skipped" in capsys.readouterr().out and capture.captured == []


def test_unreachable_channel_does_not_break_run(proj, server, capsys):
    main(["notify", "discord", "--set", "webhook=http://127.0.0.1:9/hook", "--no-test"])
    capsys.readouterr()
    assert main(["api", "run", "--var", f"host={server}"]) == 1
    assert "failed: Could not reach discord" in capsys.readouterr().out


def test_no_notify_flag(proj, capture, server):
    main(["notify", "discord", "--set", f"webhook={capture.base}/hook", "--no-test"])
    main(["api", "run", "--var", f"host={server}", "--no-notify"])
    assert capture.captured == []


def test_bad_webhook_input(proj, capsys):
    assert main(["notify", "discord", "--set", "webhook=not-a-url"]) == 2
    assert "https://" in capsys.readouterr().err
    assert not (proj / "qaforce.local.yaml").exists()


def test_remove(proj, capture, capsys):
    main(["notify", "slack", "--set", f"webhook={capture.base}/h", "--no-test"])
    assert main(["notify", "slack", "--remove"]) == 0
    assert yaml.safe_load((proj / "qaforce.local.yaml").read_text())["channels"] == {}


def test_keychain_keeps_secret_out_of_file(proj, capture, monkeypatch):
    store = {}
    fake = types.SimpleNamespace(
        set_password=lambda svc, user, pw: store.__setitem__((svc, user), pw),
        get_password=lambda svc, user: store.get((svc, user)),
        delete_password=lambda svc, user: store.pop((svc, user), None))
    monkeypatch.setitem(sys.modules, "keyring", fake)
    hook = f"{capture.base}/secret-hook"
    assert main(["notify", "discord", "--keychain", "--set", f"webhook={hook}"]) == 0
    text = (proj / "qaforce.local.yaml").read_text()
    assert "secret-hook" not in text and "keychain:" in text
    assert store[("qaforce", "discord.webhook")] == hook
    assert len(capture.captured) == 1  # the test message arrived through the keychain value
