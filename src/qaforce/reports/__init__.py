"""Report writers. Each one reads the dict stored in results.json."""
import json
from pathlib import Path

from qaforce.errors import QAForceError

FORMATS = ("html", "pdf", "excel")
ALIASES = {"xlsx": "excel", "xls": "excel"}


def parse_formats(value):
    """Turn 'html,pdf' or 'all' or a list into a clean list of format names."""
    if value is None:
        return ["html"]
    items = value if isinstance(value, (list, tuple)) else str(value).split(",")
    formats = []
    for item in items:
        name = ALIASES.get(str(item).strip().lower(), str(item).strip().lower())
        if not name:
            continue
        if name == "all":
            return list(FORMATS)
        if name not in FORMATS:
            raise QAForceError(
                f"Unknown report format '{item}'.", "Choose from: html, pdf, excel, all (e.g. `--report html,pdf`).")
        if name not in formats:
            formats.append(name)
    return formats or ["html"]


def write_reports(run_dir, data, formats):
    """Write the requested reports into run_dir. Returns {format: path}."""
    from qaforce.reports.excel import write_excel
    from qaforce.reports.html import render_html
    from qaforce.reports.pdf import write_pdf

    from qaforce.history import load_history

    run_dir = Path(run_dir)
    history = load_history(run_dir.parent.parent, target=data["target"], upto=data["started_at"])
    written = {}
    for name in formats:
        if name == "html":
            path = run_dir / "report.html"
            path.write_text(render_html(data, history=history), encoding="utf-8")
        elif name == "excel":
            path = run_dir / "report.xlsx"
            write_excel(data, path, history)
        else:
            path = run_dir / "report.pdf"
            write_pdf(data, path, run_dir, history)
        written[name] = path
    return written


def load_results(run_dir):
    path = Path(run_dir) / "results.json"
    if not path.is_file():
        raise QAForceError(
            f"No results.json in {run_dir}.", "Pass a run folder like results/2026-12-16/target_20261216_143000.")
    return json.loads(path.read_text(encoding="utf-8"))
