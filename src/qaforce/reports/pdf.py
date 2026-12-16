"""PDF report: render the HTML report in Chromium and print it."""
from pathlib import Path

from qaforce.errors import QAForceError
from qaforce.reports.html import render_html


def write_pdf(data, path, run_dir, history=None):
    from playwright.sync_api import sync_playwright

    # The page must live inside the run folder so relative screenshot paths resolve.
    page_file = Path(run_dir) / "_report_for_pdf.html"
    page_file.write_text(render_html(data, for_pdf=True, history=history), encoding="utf-8")
    try:
        with sync_playwright() as pw:
            try:
                browser = pw.chromium.launch()
            except Exception:
                raise QAForceError(
                    "A PDF report needs the chromium browser, and it is not installed.",
                    "Run `python -m playwright install chromium`, or choose `--report html,excel`.",
                )
            try:
                page = browser.new_page()
                page.goto(page_file.resolve().as_uri())
                page.pdf(path=str(path), format="A4", print_background=True,
                         margin={"top": "14mm", "bottom": "14mm", "left": "10mm", "right": "10mm"})
            finally:
                browser.close()
    finally:
        page_file.unlink(missing_ok=True)
