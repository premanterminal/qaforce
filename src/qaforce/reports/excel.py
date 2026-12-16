from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

GREEN = PatternFill("solid", fgColor="C6EFCE")
RED = PatternFill("solid", fgColor="FFC7CE")
HEAD = PatternFill("solid", fgColor="1F2937")


def _header(sheet, titles):
    sheet.append(titles)
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = HEAD
    sheet.freeze_panes = "A2"


def _fit(sheet, widths):
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width


def _color(cell, status):
    cell.fill = GREEN if status in ("passed", "PASS") else RED


def write_excel(data, path, history=None):
    book = Workbook()
    summary = book.active
    summary.title = "Summary"
    s = data["summary"]
    for row in [
        ("Target", data["target"]), ("Environment", data.get("environment") or "-"), ("Started", data["started_at"]), ("Finished", data["finished_at"]),
        ("Duration (ms)", s["duration_ms"]), ("Total tests", s["total"]),
        ("Passed", s["passed"]), ("Failed", s["failed"]),
    ]:
        summary.append(row)
    for cell in summary["A"]:
        cell.font = Font(bold=True)
    _fit(summary, [18, 40])

    results = book.create_sheet("Tests")
    _header(results, ["Suite", "Type", "Test", "Status", "Duration (ms)", "Error", "Evidence"])
    checks = book.create_sheet("Checks")
    _header(checks, ["Suite", "Test", "Check", "Result", "Detail"])

    for suite in data["suites"]:
        for test in suite["tests"]:
            evidence = ", ".join(
                [v for k, v in test.get("evidence", {}).items() if isinstance(v, str)]
                + test.get("evidence", {}).get("extra_screenshots", []))
            results.append([suite["name"], suite["type"], test["name"], test["status"],
                            test["duration_ms"], test.get("error") or "", evidence])
            _color(results.cell(row=results.max_row, column=4), test["status"])
            for check in test["checks"]:
                label = "PASS" if check["passed"] else "FAIL"
                checks.append([suite["name"], test["name"], check["name"], label, check.get("detail", "")])
                _color(checks.cell(row=checks.max_row, column=4), label)
    _fit(results, [28, 8, 36, 10, 14, 50, 50])
    _fit(checks, [28, 36, 44, 10, 50])
    for sheet in (results, checks):
        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=True)
    if history:
        sheet = book.create_sheet("History")
        _header(sheet, ["Started", "Environment", "Total", "Passed", "Failed", "Duration (ms)", "Run folder"])
        for run in history:
            sheet.append([run["started_at"], run.get("environment") or "-", run["total"], run["passed"],
                          run["failed"], run["duration_ms"], run["run"]])
            _color(sheet.cell(row=sheet.max_row, column=5), "passed" if run["failed"] == 0 else "failed")
        _fit(sheet, [22, 14, 8, 8, 8, 14, 50])
    book.save(str(path))
