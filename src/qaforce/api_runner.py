"""Run API tests with Playwright's request client (no browser is started)."""
import json
import re
import time

from jsonschema import Draft202012Validator

from qaforce.errors import MissingVariable, QAForceError
from qaforce.loader import substitute

PATH_TOKEN = re.compile(r"\.?([^.\[\]]+)|\[(\d+)\]")


def get_by_path(data, path):
    """Read `a.b[0].c` from parsed JSON. Raises KeyError when missing."""
    current = data
    for name, index in PATH_TOKEN.findall(path):
        try:
            if index != "":
                current = current[int(index)]
            elif isinstance(current, list):
                current = current[int(name)]
            else:
                current = current[name]
        except (KeyError, IndexError, TypeError, ValueError):
            raise KeyError(path)
    return current


def status_matches(expected, actual):
    options = expected if isinstance(expected, list) else [expected]
    for option in options:
        if isinstance(option, int) and option == actual:
            return True
        if isinstance(option, str):
            text = option.strip().lower()
            if text.isdigit() and int(text) == actual:
                return True
            if re.fullmatch(r"[1-5]xx", text) and int(text[0]) == actual // 100:
                return True
    return False


def _check(name, passed, detail=""):
    return {"name": name, "passed": bool(passed), "detail": detail}


def evaluate(expect, status, elapsed_ms, headers, text, parsed):
    """Turn the `expect:` block into a list of pass/fail checks."""
    checks = []
    if "status" in expect:
        checks.append(_check(
            f"status is {expect['status']}", status_matches(expect["status"], status), f"got {status}"))
    if "max_time_ms" in expect:
        limit = expect["max_time_ms"]
        checks.append(_check(f"response time under {limit} ms", elapsed_ms <= limit, f"took {elapsed_ms} ms"))
    if "json_schema" in expect:
        if parsed is None:
            checks.append(_check("response matches JSON schema", False, "response body is not JSON"))
        else:
            errors = sorted(Draft202012Validator(expect["json_schema"]).iter_errors(parsed), key=lambda e: list(e.path))
            if errors:
                first = errors[0]
                where = ".".join(str(p) for p in first.path) or "(root)"
                checks.append(_check("response matches JSON schema", False, f"{where}: {first.message}"))
            else:
                checks.append(_check("response matches JSON schema", True))
    for path, wanted in (expect.get("json") or {}).items():
        label = f"json {path} equals {json.dumps(wanted)}"
        if parsed is None:
            checks.append(_check(label, False, "response body is not JSON"))
            continue
        try:
            actual = get_by_path(parsed, path)
            checks.append(_check(label, actual == wanted, f"got {json.dumps(actual)}"))
        except KeyError:
            checks.append(_check(label, False, "path not found in response"))
    for needle in _as_list(expect.get("body_contains")):
        checks.append(_check(f"body contains '{needle}'", needle in text))
    lowered = {k.lower(): v for k, v in headers.items()}
    for key, wanted in (expect.get("headers") or {}).items():
        actual = lowered.get(key.lower())
        checks.append(_check(f"header {key} contains '{wanted}'", actual is not None and str(wanted) in actual,
                             f"got {actual!r}"))
    return checks


SECRET_NAME = re.compile(r"token|secret|password|passwd|key|auth|session|cookie", re.I)


def extract_value(spec, status, headers, parsed):
    """Read one value for `save:`. Forms: 'json:a.b[0]', 'a.b' (same), 'header:x-name', 'status'."""
    spec = str(spec).strip()
    if spec == "status":
        return status
    if spec.startswith("header:"):
        wanted = spec[7:].strip().lower()
        for key, value in headers.items():
            if key.lower() == wanted:
                return value
        raise KeyError(spec)
    path = spec[5:] if spec.startswith("json:") else spec
    if parsed is None:
        raise KeyError(spec)
    return get_by_path(parsed, path)


def apply_saves(save, status, headers, parsed, variables):
    """Store response values in `variables`. Returns (checks, names of secret-looking values stored)."""
    checks, secrets = [], []
    for name, spec in (save or {}).items():
        label = f"save {name} from {spec}"
        try:
            variables[name] = extract_value(spec, status, headers, parsed)
        except KeyError:
            checks.append(_check(label, False, "not found in the response"))
            continue
        checks.append(_check(label, True, "saved" if SECRET_NAME.search(name) else f"saved: {variables[name]}"))
        if SECRET_NAME.search(name):
            secrets.append(name)
    return checks, secrets


def _as_list(value):
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _build_options(request, timeout_ms):
    options = {"method": request.get("method", "GET").upper(), "timeout": timeout_ms}
    if request.get("headers"):
        options["headers"] = {str(k): str(v) for k, v in request["headers"].items()}
    if request.get("query"):
        options["params"] = request["query"]
    if "body" in request and request["body"] is not None:
        body = request["body"]
        options["data"] = body  # dict/list are sent as JSON, str as raw text
    if request.get("form"):
        options["form"] = request["form"]
    return options


def run_api_suite(suite, config, playwright):
    """Run one parsed API test file. Returns the suite result dict."""
    variables = dict(suite.get("variables", {}))  # saved values are added to this copy
    producers = {name: t["name"] for t in suite["tests"] for name in (t.get("save") or {})}
    timeout = config["timeout_ms"]
    base_url = substitute(suite.get("base_url"), variables, "in base_url") if suite.get("base_url") else None
    context = playwright.request.new_context()
    results = []
    try:
        for test in suite["tests"]:
            results.append(_run_one(context, test, variables, timeout, base_url, producers))
    finally:
        context.dispose()
    return {"file": suite["file"], "type": "api", "name": suite["name"], "tests": results}


def _run_one(context, test, variables, timeout, base_url, producers):
    started = time.perf_counter()
    entry = {"name": test["name"], "status": "failed", "duration_ms": 0, "checks": [], "error": None, "evidence": {}}
    try:
        request = substitute(test["request"], variables, f"in test '{test['name']}'")
        expect = substitute(test.get("expect") or {"status": "2xx"}, variables, f"in test '{test['name']}'")
        target = join_url(base_url, request.get("url") or request.get("path", ""))
        entry["request"] = {"method": request.get("method", "GET").upper(), "url": request.get("url") or request.get("path")}
        t0 = time.perf_counter()
        response = context.fetch(target, **_build_options(request, timeout))
        elapsed_ms = round((time.perf_counter() - t0) * 1000)
        text = response.text()
        try:
            parsed = json.loads(text)
        except ValueError:
            parsed = None
        entry["checks"] = evaluate(expect, response.status, elapsed_ms, response.headers, text, parsed)
        save_checks, secret_names = apply_saves(test.get("save"), response.status, response.headers, parsed, variables)
        entry["checks"] += save_checks
        stored_body = text[:2000]
        for name in secret_names:  # keep tokens out of results.json
            stored_body = stored_body.replace(str(variables[name]), "***")
        entry["response"] = {"status": response.status, "time_ms": elapsed_ms, "body": stored_body}
        entry["status"] = "passed" if all(c["passed"] for c in entry["checks"]) else "failed"
    except MissingVariable as exc:
        maker = producers.get(exc.name)
        entry["error"] = (
            f"{{{{{exc.name}}}}} should be saved by test '{maker}', but that test failed or comes later in the file."
            if maker else exc.message + f" {exc.hint}")
    except QAForceError as exc:
        entry["error"] = exc.message + (f" {exc.hint}" if exc.hint else "")
    except Exception as exc:  # network errors, timeouts, bad URLs
        entry["error"] = f"Request could not be completed: {str(exc).splitlines()[0]}"
    entry["duration_ms"] = round((time.perf_counter() - started) * 1000)
    return entry


def join_url(base_url, target):
    """Join base_url and a path by hand, so a base like /api/v1 keeps its path."""
    target = str(target)
    if re.match(r"^https?://", target):
        return target
    if not base_url:
        raise QAForceError(
            f"'{target}' is a relative path but the file has no `base_url`.",
            "Add `base_url: https://your-api.example.com` at the top of the test file.",
        )
    return base_url.rstrip("/") + "/" + target.lstrip("/")
