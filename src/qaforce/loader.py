"""Read test files (JSON or YAML) and fill in {{variables}}."""
import json
import os
import re
from pathlib import Path

import yaml

from qaforce.errors import MissingVariable, QAForceError

TEST_SUFFIXES = {".json", ".yaml", ".yml"}
VAR_PATTERN = re.compile(r"\{\{\s*([\w.\-]+)\s*\}\}")


def parse_file(path):
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise QAForceError(f"Cannot open {path}: {exc.strerror}.", "Check the path and try again.")
    try:
        if path.suffix.lower() == ".json":
            return json.loads(text)
        return yaml.safe_load(text)
    except (json.JSONDecodeError, yaml.YAMLError) as exc:
        raise QAForceError(
            f"{path.name} is not valid {path.suffix.lstrip('.').upper()}: {exc}",
            "Fix the syntax near the line mentioned above.",
        )


def _validate(data, path):
    name = Path(path).name
    if not isinstance(data, dict):
        raise QAForceError(f"{name}: the file must start with keys like `name:` and `tests:`.")
    kind = data.get("type", "api")
    if kind not in ("api", "web"):
        raise QAForceError(
            f"{name}: unknown type '{kind}'.", "Use `type: api` or `type: web` (mobile arrives in version 2)."
        )
    tests = data.get("tests")
    if not isinstance(tests, list) or not tests:
        raise QAForceError(f"{name}: `tests:` must be a list with at least one test.")
    for index, test in enumerate(tests, start=1):
        if not isinstance(test, dict):
            raise QAForceError(f"{name}: test #{index} must be a mapping with a `name`.")
        test.setdefault("name", f"Test {index}")
        if kind == "api":
            save = test.get("save")
            if save is not None and not (isinstance(save, dict) and all(isinstance(v, (str, int)) for v in save.values())):
                raise QAForceError(
                    f"{name}: `save:` in test '{test['name']}' must be name: where-to-read pairs.",
                    "Example:  save: {token: 'json:data.token', session: 'header:x-session'}",
                )
            request = test.get("request")
            if not isinstance(request, dict) or not (request.get("url") or request.get("path") is not None):
                raise QAForceError(
                    f"{name}: test '{test['name']}' needs `request:` with a `path` or `url`.",
                    "Example:  request: {method: GET, path: /users}",
                )
        else:
            steps = test.get("steps")
            if not isinstance(steps, list) or not steps:
                raise QAForceError(
                    f"{name}: web test '{test['name']}' needs a list of `steps:`.",
                    "Example:  steps: [{open: /}, {click: 'text=Login'}]",
                )
    data["type"] = kind
    return data


def load_test_file(path, extra_vars=None):
    data = _validate(parse_file(path), path)
    variables = dict(data.get("variables") or {})
    variables.update(extra_vars or {})
    data["variables"] = variables
    data.setdefault("name", Path(path).stem)
    data["file"] = str(path)
    return data


def _lookup(key, variables, where):
    if key.startswith("env."):
        name = key[4:]
        if name not in os.environ:
            raise QAForceError(
                f"The operating system variable {name} is used {where} but is not set.",
                f"Set it before running, e.g. `export {name}=value` (Windows: `set {name}=value`).",
            )
        return os.environ[name]
    if key not in variables:
        raise MissingVariable(key, where)
    return variables[key]


def substitute(value, variables, where=""):
    """Replace {{name}} inside strings, lists and dicts.

    {{env.NAME}} reads an operating system variable (handy for CI secrets).
    A string that is only one placeholder keeps the value's type, so
    `id: "{{user_id}}"` stays a number when user_id is a number.
    """
    if isinstance(value, str):
        whole = VAR_PATTERN.fullmatch(value.strip())
        if whole:
            return _lookup(whole.group(1), variables, where)
        return VAR_PATTERN.sub(lambda m: str(_lookup(m.group(1), variables, where)), value)
    if isinstance(value, list):
        return [substitute(v, variables, where) for v in value]
    if isinstance(value, dict):
        return {k: substitute(v, variables, where) for k, v in value.items()}
    return value


def find_test_files(path):
    path = Path(path)
    if path.is_file():
        return [path]
    if path.is_dir():
        files = sorted(p for p in path.rglob("*") if p.suffix.lower() in TEST_SUFFIXES and p.is_file())
        if not files:
            raise QAForceError(f"No .json or .yaml test files in {path}.", "Add a test file, or run `qaforce init`.")
        return files
    raise QAForceError(f"{path} does not exist.", "Pass a test file or a folder, e.g. `qaforce api run tests`.")
