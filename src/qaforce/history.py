"""Run history: one JSON line per run in results/history.jsonl, used for trends."""
import json
from pathlib import Path

HISTORY_FILE = "history.jsonl"
MAX_FAILED_NAMES = 30


def summary_line(data, results_root):
    run_dir = Path(data["run_dir"])
    try:
        shown = run_dir.relative_to(results_root).as_posix()
    except ValueError:
        shown = run_dir.name
    failed = [f"{suite['name']} / {t['name']}" for suite in data["suites"] for t in suite["tests"]
              if t["status"] == "failed"]
    return {
        "target": data["target"],
        "environment": data.get("environment"),
        "started_at": data["started_at"],
        "run": shown,
        "total": data["summary"]["total"],
        "passed": data["summary"]["passed"],
        "failed": data["summary"]["failed"],
        "duration_ms": data["summary"]["duration_ms"],
        "failed_tests": failed[:MAX_FAILED_NAMES],
    }


def append_run(results_root, data):
    root = Path(results_root)
    root.mkdir(parents=True, exist_ok=True)
    line = summary_line(data, root)
    with (root / HISTORY_FILE).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(line, ensure_ascii=False) + "\n")
    return line


def _rebuild(root):
    """Recreate the history from results.json files (used when history.jsonl is missing)."""
    entries = []
    for path in sorted(Path(root).glob("*/*/results.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            entries.append(summary_line({**data, "run_dir": str(path.parent)}, Path(root)))
        except (ValueError, KeyError, OSError):
            continue
    return sorted(entries, key=lambda e: e["started_at"])


def load_history(results_root, target=None, upto=None, limit=10):
    """Last `limit` runs of a target, oldest first. `upto` is an ISO timestamp (inclusive)."""
    root = Path(results_root)
    path = root / HISTORY_FILE
    entries = []
    if path.is_file():
        for raw in path.read_text(encoding="utf-8").splitlines():
            try:
                entries.append(json.loads(raw))
            except ValueError:
                continue
    elif root.is_dir():
        entries = _rebuild(root)
    if target is not None:
        entries = [e for e in entries if e["target"] == target]
    if upto is not None:
        entries = [e for e in entries if e["started_at"] <= upto]
    entries.sort(key=lambda e: e["started_at"])
    return entries[-limit:]


def compare_last_two(history):
    """What changed since the previous run: newly failing and fixed test names."""
    if len(history) < 2:
        return [], []
    before, now = set(history[-2]["failed_tests"]), set(history[-1]["failed_tests"])
    return sorted(now - before), sorted(before - now)
