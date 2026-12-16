"""Results folder layout: results/<date>/<target>_<timestamp>."""
import re
from datetime import datetime
from pathlib import Path


def safe_name(text):
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", str(text)).strip("-._")
    return cleaned or "target"


def create_run_dir(results_root, target, now=None):
    """Create results/, the date folder and the run folder if they are missing."""
    now = now or datetime.now()
    date_dir = Path(results_root) / now.strftime("%Y-%m-%d")
    date_dir.mkdir(parents=True, exist_ok=True)
    base = f"{safe_name(target)}_{now.strftime('%Y%m%d_%H%M%S')}"
    run_dir, counter = date_dir / base, 1
    while run_dir.exists():
        counter += 1
        run_dir = date_dir / f"{base}-{counter}"
    run_dir.mkdir()
    (run_dir / "evidence").mkdir()
    return run_dir


def latest_run_dir(results_root):
    root = Path(results_root)
    if not root.is_dir():
        return None
    runs = [p for d in root.iterdir() if d.is_dir() for p in d.iterdir() if (p / "results.json").is_file()]
    return max(runs, key=lambda p: (p / "results.json").stat().st_mtime) if runs else None
