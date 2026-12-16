"""Where notification credentials live.

Default: qaforce.local.yaml next to qaforce.yaml, always listed in .gitignore.
Optional: the system keychain (needs `pip install keyring`). The local file then
only holds a marker, never the secret itself.
"""
import os
from pathlib import Path

import yaml

from qaforce.config import LOCAL_CONFIG_NAME
from qaforce.errors import QAForceError

KEYCHAIN_MARKER = "keychain:"
SERVICE = "qaforce"


def _local_path(root):
    return Path(root) / LOCAL_CONFIG_NAME


def _read(root):
    path = _local_path(root)
    if not path.is_file():
        return {}
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError:
        raise QAForceError(f"{path.name} is not valid YAML, so QA Force will not overwrite it.",
                           "Fix or delete the file, then try again.")


def ensure_gitignored(root):
    """Make sure the secrets file can never be committed by accident."""
    gitignore = Path(root) / ".gitignore"
    lines = gitignore.read_text(encoding="utf-8").splitlines() if gitignore.exists() else []
    if LOCAL_CONFIG_NAME not in [line.strip() for line in lines]:
        with gitignore.open("a", encoding="utf-8") as handle:
            if lines and gitignore.read_text(encoding="utf-8")[-1:] != "\n":
                handle.write("\n")
            handle.write(LOCAL_CONFIG_NAME + "\n")


def _keyring():
    try:
        import keyring
        return keyring
    except ImportError:
        raise QAForceError("The system keychain needs the `keyring` package, which is not installed.",
                           "Run `pip install keyring`, or leave out `--keychain` to use qaforce.local.yaml.")


def save_channel(root, channel, values, secret_fields, use_keychain=False):
    """Store a channel's settings. `secret_fields` are the ones that go to the keychain."""
    data = _read(root)
    stored = {}
    for name, value in values.items():
        if use_keychain and name in secret_fields:
            _keyring().set_password(SERVICE, f"{channel}.{name}", value)
            stored[name] = KEYCHAIN_MARKER
        else:
            stored[name] = value
    data.setdefault("channels", {})[channel] = stored
    path = _local_path(root)
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass  # Windows ignores POSIX modes
    ensure_gitignored(root)
    return path


def remove_channel(root, channel):
    data = _read(root)
    settings = (data.get("channels") or {}).pop(channel, None)
    if settings is None:
        return False
    for name, value in settings.items():
        if value == KEYCHAIN_MARKER:
            try:
                _keyring().delete_password(SERVICE, f"{channel}.{name}")
            except Exception:
                pass
    _local_path(root).write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return True


def _env_channel(channel):
    """Settings from QAFORCE_<CHANNEL>_<FIELD> variables, e.g. QAFORCE_DISCORD_WEBHOOK. For CI."""
    from qaforce.notify import fields_for

    prefix = f"QAFORCE_{channel.upper()}_"
    if not any(key.startswith(prefix) for key in os.environ):
        return None
    given = {key[len(prefix):].lower(): value for key, value in os.environ.items() if key.startswith(prefix)}
    if channel == "whatsapp":
        given.setdefault("provider", "twilio")
    wanted = [name for name, _, _ in fields_for(channel, given)]
    missing = [name for name in wanted if not given.get(name)]
    if missing:
        names = ", ".join(prefix + n.upper() for n in missing)
        raise QAForceError(f"The {channel} settings from environment variables are incomplete.", f"Also set: {names}.")
    return given


def load_channel(config, channel):
    """Return the channel's settings with keychain values filled in, or None.

    A saved channel wins; otherwise QAFORCE_<CHANNEL>_<FIELD> variables are used.
    """
    settings = (config.get("channels") or {}).get(channel)
    if not settings:
        return _env_channel(channel)
    resolved = {}
    for name, value in settings.items():
        if value == KEYCHAIN_MARKER:
            secret = _keyring().get_password(SERVICE, f"{channel}.{name}")
            if secret is None:
                raise QAForceError(f"The {channel} {name} is missing from the system keychain.",
                                   f"Enter it again with `qaforce notify {channel} --keychain`.")
            value = secret
        resolved[name] = value
    return resolved


def configured_channels(config):
    from qaforce.notify import CHANNELS

    saved = [name for name, values in (config.get("channels") or {}).items() if values]
    from_env = [name for name in CHANNELS if name not in saved
                and any(key.startswith(f"QAFORCE_{name.upper()}_") for key in os.environ)]
    return saved + from_env
