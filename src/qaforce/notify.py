"""Send run summaries to Discord, Slack, Telegram or WhatsApp. Uses only the standard library."""
import base64
import json
import urllib.error
import urllib.parse
import urllib.request

from qaforce.errors import QAForceError

TELEGRAM_API = "https://api.telegram.org"
TWILIO_API = "https://api.twilio.com"
META_API = "https://graph.facebook.com/v19.0"

CHANNELS = ("discord", "slack", "telegram", "whatsapp")


class NotifyError(Exception):
    pass


# fields: (name, prompt text, is_secret)
def fields_for(channel, current=None):
    current = current or {}
    if channel == "discord":
        return [("webhook", "Discord webhook URL", True)]
    if channel == "slack":
        return [("webhook", "Slack incoming webhook URL", True)]
    if channel == "telegram":
        return [("token", "Telegram bot token (from @BotFather)", True), ("chat_id", "Chat id", False)]
    if channel == "whatsapp":
        provider = current.get("provider", "twilio")
        if provider == "meta":
            return [("provider", "Provider (twilio or meta)", False),
                    ("phone_number_id", "WhatsApp phone number id", False),
                    ("access_token", "Access token", True), ("to", "Send to (number with country code)", False)]
        return [("provider", "Provider (twilio or meta)", False), ("account_sid", "Twilio account SID", False),
                ("auth_token", "Twilio auth token", True), ("from", "From number (e.g. +14155238886)", False),
                ("to", "Send to (number with country code)", False)]
    raise QAForceError(f"Unknown channel '{channel}'.", "Use discord, slack, telegram or whatsapp.")


def secret_fields(channel):
    names = set()
    for provider in ("twilio", "meta"):
        names |= {n for n, _, secret in fields_for(channel, {"provider": provider}) if secret}
    return names


def check_values(channel, values):
    """Raise for missing or clearly wrong input. Returns a list of warnings."""
    warnings = []
    required = [n for n, _, _ in fields_for(channel, values)]
    for name in required:
        if not str(values.get(name, "")).strip():
            raise QAForceError(f"The {channel} setting '{name}' is empty.", f"Run `qaforce notify {channel}` again.")
    if channel == "whatsapp" and values.get("provider") not in ("twilio", "meta"):
        raise QAForceError("WhatsApp provider must be 'twilio' or 'meta'.", "Type one of those two words.")
    if channel in ("discord", "slack"):
        url = values["webhook"].strip()
        if not url.lower().startswith(("http://", "https://")):
            raise QAForceError("A webhook must be a full URL starting with https://.",
                               "Copy the whole address from the integration settings.")
        expected = {"discord": ("discord.com", "discordapp.com"), "slack": ("hooks.slack.com",)}[channel]
        host = urllib.parse.urlparse(url).netloc.lower()
        if not any(host.endswith(e) for e in expected):
            warnings.append(f"That does not look like a {channel} webhook (expected {expected[0]}). Saved anyway.")
    return warnings


def _post(channel, url, json_body=None, form=None, headers=None):
    headers = dict(headers or {})
    if json_body is not None:
        data = json.dumps(json_body).encode()
        headers["Content-Type"] = "application/json"
    else:
        data = urllib.parse.urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    request = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status
    except urllib.error.HTTPError as exc:
        reason = ""
        try:
            body = json.loads(exc.read().decode("utf-8", "replace"))
            reason = body.get("description") or body.get("message") or (body.get("error") or {}).get("message") or ""
        except (ValueError, AttributeError, TypeError):
            pass
        raise NotifyError(f"{channel} refused the message (HTTP {exc.code}{': ' + str(reason) if reason else ''}). "
                          f"Check the saved settings with `qaforce notify {channel}`.")
    except (urllib.error.URLError, OSError) as exc:
        raise NotifyError(f"Could not reach {channel}: {getattr(exc, 'reason', exc)}. Check the internet connection.")


def send(channel, settings, text):
    """Send one text message. Raises NotifyError with a readable message."""
    if channel == "discord":
        _post(channel, settings["webhook"], json_body={"content": text[:1900]})
    elif channel == "slack":
        _post(channel, settings["webhook"], json_body={"text": text[:3000]})
    elif channel == "telegram":
        base = settings.get("api_base", TELEGRAM_API).rstrip("/")
        _post(channel, f"{base}/bot{settings['token']}/sendMessage",
              json_body={"chat_id": settings["chat_id"], "text": text[:4000]})
    elif channel == "whatsapp":
        if settings.get("provider") == "meta":
            base = settings.get("api_base", META_API).rstrip("/")
            _post(channel, f"{base}/{settings['phone_number_id']}/messages",
                  json_body={"messaging_product": "whatsapp", "to": settings["to"].lstrip("+"),
                             "type": "text", "text": {"body": text[:1500]}},
                  headers={"Authorization": f"Bearer {settings['access_token']}"})
        else:
            base = settings.get("api_base", TWILIO_API).rstrip("/")
            sid = settings["account_sid"]
            auth = base64.b64encode(f"{sid}:{settings['auth_token']}".encode()).decode()
            _post(channel, f"{base}/2010-04-01/Accounts/{sid}/Messages.json",
                  form={"From": f"whatsapp:{settings['from']}", "To": f"whatsapp:{settings['to']}", "Body": text[:1500]},
                  headers={"Authorization": f"Basic {auth}"})
    else:
        raise NotifyError(f"Unknown channel '{channel}'.")


def build_message(data, max_failed=5):
    """A short summary of a finished run."""
    s = data["summary"]
    env = f" [{data['environment']}]" if data.get("environment") else ""
    state = "PASSED" if s["failed"] == 0 else "FAILED"
    lines = [f"QA Force {state}: {data['target']}{env}",
             f"{s['passed']} passed, {s['failed']} failed, {s['total']} total in {s['duration_ms'] / 1000:.1f} s"]
    failed = [(suite["name"], t) for suite in data["suites"] for t in suite["tests"] if t["status"] == "failed"]
    if failed:
        lines.append("Failed:")
        for suite_name, test in failed[:max_failed]:
            reason = next((c["name"] + (f" ({c['detail']})" if c.get("detail") else "")
                           for c in test["checks"] if not c["passed"]), test.get("error") or "")
            lines.append(f"- {suite_name} / {test['name']}: {reason}"[:200])
        if len(failed) > max_failed:
            lines.append(f"...and {len(failed) - max_failed} more")
    lines.append(f"Results: {data['run_dir']}")
    return "\n".join(lines)
