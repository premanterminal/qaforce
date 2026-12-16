"""Glue: find test files, run them, store results.json and reports."""
import json
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

from qaforce import __version__
from qaforce.api_runner import run_api_suite
from qaforce.errors import QAForceError
from qaforce.history import append_run
from qaforce.loader import find_test_files, load_test_file
from qaforce.reports import write_reports
from qaforce.results import create_run_dir, safe_name
from qaforce.web_runner import run_web_suite


def _display_path(file, root):
    """Show test files relative to the project folder, so reports do not leak local paths."""
    try:
        return Path(file).resolve().relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return str(file)


def collect_suites(path, kinds, extra_vars, root=None):
    """Load every test file under path whose type is in kinds."""
    suites, skipped = [], []
    for file in find_test_files(path):
        suite = load_test_file(file, extra_vars)
        if root is not None:
            suite["file"] = _display_path(file, root)
        if suite["type"] in kinds:
            suites.append(suite)
        else:
            skipped.append(file)
    if not suites:
        wanted = " or ".join(sorted(kinds))
        raise QAForceError(
            f"No {wanted} tests found in {path}.",
            "Check `type:` at the top of your files (api or web), or run `qaforce list`.",
        )
    return suites, skipped


def _unrunnable(suite, exc):
    """A suite that could not start: every test counts as failed, with the reason."""
    reason = exc.message + (f" {exc.hint}" if exc.hint else "")
    tests = [{"name": t["name"], "status": "failed", "duration_ms": 0, "checks": [], "error": reason, "evidence": {}}
             for t in suite["tests"]]
    return {"file": suite["file"], "type": suite["type"], "name": suite["name"], "tests": tests}


def summarize(suites, duration_ms):
    tests = [t for s in suites for t in s["tests"]]
    passed = sum(1 for t in tests if t["status"] == "passed")
    return {"total": len(tests), "passed": passed, "failed": len(tests) - passed, "duration_ms": duration_ms}


def run_tests(config, path, kinds, target=None, extra_vars=None, formats=None, on_suite=None, environment=None):
    suites, skipped = collect_suites(path, kinds, extra_vars or {}, config["root"])
    target = target or (Path(path).stem if Path(path).is_file() else config["project"])
    results_root = Path(config["root"]) / config["results_dir"]
    run_dir = create_run_dir(results_root, target)
    started = datetime.now()
    results = []
    with sync_playwright() as pw:
        for suite in suites:
            if on_suite:
                on_suite(suite)
            if suite["type"] == "api":
                results.append(run_api_suite(suite, config, pw))
                continue
            try:
                results.append(run_web_suite(suite, config, pw, run_dir))
            except QAForceError as exc:
                # e.g. the browser is not installed. Keep the other suites' results.
                results.append(_unrunnable(suite, exc))
    finished = datetime.now()
    data = {
        "version": __version__,
        "target": target,
        "environment": environment,
        "run_dir": str(run_dir),
        "started_at": started.isoformat(timespec="seconds"),
        "finished_at": finished.isoformat(timespec="seconds"),
        "summary": summarize(results, round((finished - started).total_seconds() * 1000)),
        "suites": results,
    }
    (run_dir / "results.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    append_run(results_root, data)
    written = {}
    try:
        written = write_reports(run_dir, data, formats or config["report"])
    except QAForceError as exc:
        data["report_error"] = exc
    return run_dir, data, written, skipped
