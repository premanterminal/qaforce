"""Run web tests with a Playwright browser. Keeps screenshots, video and trace as evidence."""
import re
import shutil
import time
from pathlib import Path

from qaforce.api_runner import join_url
from qaforce.errors import QAForceError
from qaforce.loader import substitute
from qaforce.results import safe_name

STEP_NAMES = (
    "open", "click", "fill", "press", "select", "check", "uncheck", "wait",
    "expect_text", "expect_visible", "expect_hidden", "expect_url", "expect_title", "screenshot",
)


def describe_step(step):
    key = next((k for k in step if k in STEP_NAMES), None)
    if key is None:
        return "unknown step"
    value = step[key]
    if isinstance(value, dict):
        value = ", ".join(f"{k}={v}" for k, v in value.items() if k != "selector") or ""
        selector = step[key].get("selector")
        value = f"{selector} ({value})" if selector and value else (selector or value)
    return f"{key}: {value}"


def _selector_and_value(step, key):
    spec = step[key]
    if isinstance(spec, dict):
        return spec.get("selector"), spec.get("value")
    return spec, None


def run_step(page, step, base_url, timeout, shot_dir, label):
    """Run a single step. Raises on failure."""
    key = next((k for k in step if k in STEP_NAMES), None)
    if key is None:
        raise QAForceError(
            f"Unknown step {step!r}.", "Valid steps: " + ", ".join(STEP_NAMES))
    if key == "open":
        page.goto(join_url(base_url, step["open"]), timeout=timeout)
    elif key == "click":
        page.click(step["click"], timeout=timeout)
    elif key == "fill":
        selector, value = _selector_and_value(step, "fill")
        if selector is None or value is None:
            raise QAForceError("`fill` needs a selector and a value.", "Example: fill: {selector: '#email', value: 'a@b.c'}")
        page.fill(selector, str(value), timeout=timeout)
    elif key == "press":
        selector, value = _selector_and_value(step, "press")
        if selector is None or value is None:
            raise QAForceError("`press` needs a selector and a key.", "Example: press: {selector: '#search', value: Enter}")
        page.press(selector, str(value), timeout=timeout)
    elif key == "select":
        selector, value = _selector_and_value(step, "select")
        if selector is None or value is None:
            raise QAForceError("`select` needs a selector and a value.", "Example: select: {selector: '#country', value: ID}")
        page.select_option(selector, str(value), timeout=timeout)
    elif key == "check":
        page.check(step["check"], timeout=timeout)
    elif key == "uncheck":
        page.uncheck(step["uncheck"], timeout=timeout)
    elif key == "wait":
        page.wait_for_timeout(int(step["wait"]))
    elif key == "expect_text":
        page.get_by_text(str(step["expect_text"])).first.wait_for(state="visible", timeout=timeout)
    elif key == "expect_visible":
        page.wait_for_selector(step["expect_visible"], state="visible", timeout=timeout)
    elif key == "expect_hidden":
        page.wait_for_selector(step["expect_hidden"], state="hidden", timeout=timeout)
    elif key == "expect_url":
        pattern = str(step["expect_url"])
        deadline = time.time() + timeout / 1000
        while pattern not in page.url:
            if time.time() > deadline:
                raise AssertionError(f"URL does not contain '{pattern}', it is {page.url}")
            page.wait_for_timeout(100)
    elif key == "expect_title":
        wanted = str(step["expect_title"])
        deadline = time.time() + timeout / 1000
        while wanted not in page.title():
            if time.time() > deadline:
                raise AssertionError(f"Page title does not contain '{wanted}', it is '{page.title()}'")
            page.wait_for_timeout(100)
    elif key == "screenshot":
        name = safe_name(step["screenshot"]) if isinstance(step["screenshot"], str) else "shot"
        page.screenshot(path=str(shot_dir / f"{label}_{name}.png"))


def _launch(playwright, config):
    name = config.get("browser", "chromium")
    if name not in ("chromium", "firefox", "webkit"):
        raise QAForceError(f"Unknown browser '{name}'.", "Use chromium, firefox or webkit in qaforce.yaml or with --browser.")
    try:
        return getattr(playwright, name).launch(headless=config.get("headless", True))
    except Exception as exc:
        first = str(exc).splitlines()[0]
        if "Executable doesn't exist" in str(exc) or "playwright install" in str(exc):
            raise QAForceError(
                f"The {name} browser is not installed yet.", f"Run `python -m playwright install {name}` (or `qaforce init`).")
        raise QAForceError(f"Could not start {name}: {first}")


def _short(message):
    return re.sub(r"\s+", " ", str(message).split("\n")[0]).strip()[:300]


def run_web_suite(suite, config, playwright, run_dir):
    evidence_mode = config.get("evidence", "failed")
    evidence_dir = Path(run_dir) / "evidence"
    timeout = config["timeout_ms"]
    variables = suite.get("variables", {})
    base_url = substitute(suite["base_url"], variables, "in base_url") if suite.get("base_url") else None
    browser = _launch(playwright, config)
    results = []
    suite_slug = safe_name(Path(suite["file"]).stem)
    try:
        for number, test in enumerate(suite["tests"], start=1):
            label = f"{suite_slug}_{number:02d}_{safe_name(test['name'])[:40]}"
            results.append(_run_test(browser, test, variables, base_url, timeout, evidence_mode, evidence_dir, label, run_dir))
    finally:
        browser.close()
    return {"file": suite["file"], "type": "web", "name": suite["name"], "browser": config.get("browser", "chromium"),
            "tests": results}


def _run_test(browser, test, variables, base_url, timeout, evidence_mode, evidence_dir, label, run_dir):
    started = time.perf_counter()
    entry = {"name": test["name"], "status": "passed", "duration_ms": 0, "checks": [], "error": None, "evidence": {}}
    record = evidence_mode != "never"
    video_tmp = evidence_dir / f"_tmp_{label}"
    context = browser.new_context(
        record_video_dir=str(video_tmp) if record else None, viewport={"width": 1280, "height": 720})
    if record:
        context.tracing.start(screenshots=True, snapshots=True)
    page = context.new_page()
    page.set_default_timeout(timeout)
    failed_shot = None
    for step in test["steps"]:
        text = describe_step(step)
        began = time.perf_counter()
        try:
            run_step(page, substitute(step, variables, f"in test '{test['name']}'"), base_url, timeout, evidence_dir, label)
            entry["checks"].append({"name": text, "passed": True, "detail": f"{round((time.perf_counter() - began) * 1000)} ms"})
        except QAForceError as exc:
            entry["checks"].append({"name": text, "passed": False, "detail": exc.message})
            entry["error"] = exc.message + (f" {exc.hint}" if exc.hint else "")
            entry["status"] = "failed"
        except Exception as exc:
            entry["checks"].append({"name": text, "passed": False, "detail": _short(exc)})
            entry["error"] = f"Step failed: {text}"
            entry["status"] = "failed"
        if entry["status"] == "failed":
            try:
                failed_shot = evidence_dir / f"{label}_FAILED.png"
                page.screenshot(path=str(failed_shot), full_page=True)
            except Exception:
                failed_shot = None
            break

    keep = evidence_mode == "always" or (evidence_mode == "failed" and entry["status"] == "failed")
    video = page.video if record else None
    trace_path = evidence_dir / f"{label}_trace.zip"
    if record:
        try:
            context.tracing.stop(path=str(trace_path) if keep else None)
        except Exception:
            pass
    context.close()
    if record and video is not None:
        video_path = evidence_dir / f"{label}.webm"
        try:
            if keep:
                video.save_as(str(video_path))
                entry["evidence"]["video"] = _rel(video_path, run_dir)
        except Exception:
            pass
        shutil.rmtree(video_tmp, ignore_errors=True)
    if keep and record and trace_path.exists():
        entry["evidence"]["trace"] = _rel(trace_path, run_dir)
    if failed_shot and failed_shot.exists() and evidence_mode != "never":
        entry["evidence"]["screenshot"] = _rel(failed_shot, run_dir)
    elif failed_shot and failed_shot.exists():
        failed_shot.unlink()
    shots = sorted(p for p in evidence_dir.glob(f"{label}_*.png") if not p.name.endswith("_FAILED.png"))
    if shots:
        entry["evidence"]["extra_screenshots"] = [_rel(p, run_dir) for p in shots]
    entry["duration_ms"] = round((time.perf_counter() - started) * 1000)
    return entry


def _rel(path, run_dir):
    return Path(path).relative_to(run_dir).as_posix()
