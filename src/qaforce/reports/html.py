import html
from datetime import datetime

CSS = """
body{font:15px/1.5 system-ui,sans-serif;margin:0;background:#f5f6f8;color:#1c2024}
main{max-width:980px;margin:0 auto;padding:24px 16px 64px}
h1{font-size:22px;margin:0 0 4px}
.meta{color:#5f6b76;margin-bottom:20px}
.cards{display:flex;gap:12px;margin-bottom:24px}
.card{background:#fff;border:1px solid #dde1e6;border-radius:8px;padding:12px 18px;min-width:110px}
.card b{display:block;font-size:26px}
.passed b,.pass{color:#18794e}.failed b,.fail{color:#c62828}
h2{font-size:17px;margin:28px 0 8px}
details{background:#fff;border:1px solid #dde1e6;border-radius:8px;margin-bottom:8px}
summary{cursor:pointer;padding:10px 14px;display:flex;gap:10px;align-items:center}
summary .t{flex:1}.dur{color:#5f6b76;font-size:13px}
.badge{font-size:12px;font-weight:600;padding:2px 8px;border-radius:10px;color:#fff}
.badge.passed{background:#18794e}.badge.failed{background:#c62828}
.body{padding:4px 14px 14px;border-top:1px solid #eceff2}
table{border-collapse:collapse;width:100%;margin-top:8px}
td{padding:4px 8px;border-bottom:1px solid #eceff2;vertical-align:top;font-size:14px}
td.d{color:#5f6b76}
.err{background:#fdecec;border-radius:6px;padding:8px 10px;margin-top:8px}
.ev img{max-width:100%;border:1px solid #dde1e6;border-radius:6px;margin-top:8px}
.ev video{max-width:100%;margin-top:8px;border-radius:6px}
.trend{background:#fff;border:1px solid #dde1e6;border-radius:8px;padding:12px 14px;margin-bottom:8px}
.trend svg{display:block;max-width:100%}
.trend table td,.trend table th{padding:3px 8px;border-bottom:1px solid #eceff2;font-size:13px;text-align:left}
.delta{margin:6px 0 0;font-size:14px}
code{background:#eef0f3;padding:1px 5px;border-radius:4px}
"""


def e(value):
    return html.escape(str(value), quote=True)


def _fmt_time(iso):
    try:
        return datetime.fromisoformat(iso).strftime("%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return str(iso)


def _evidence(evidence, for_pdf):
    parts = []
    if evidence.get("screenshot"):
        parts.append(f'<img src="{e(evidence["screenshot"])}" alt="Screenshot of the failure">')
    for path in evidence.get("extra_screenshots", []):
        parts.append(f'<img src="{e(path)}" alt="Screenshot">')
    if evidence.get("video"):
        if for_pdf:
            parts.append(f'<p>Video: <code>{e(evidence["video"])}</code></p>')
        else:
            parts.append(f'<video controls preload="none" src="{e(evidence["video"])}"></video>')
    if evidence.get("trace"):
        parts.append(f'<p>Trace: <code>{e(evidence["trace"])}</code> '
                     f'(open with <code>python -m playwright show-trace</code>)</p>')
    return f'<div class="ev">{"".join(parts)}</div>' if parts else ""


def _test_block(test, for_pdf):
    rows = "".join(
        f'<tr><td class="{"pass" if c["passed"] else "fail"}">{"PASS" if c["passed"] else "FAIL"}</td>'
        f'<td>{e(c["name"])}</td><td class="d">{e(c.get("detail", ""))}</td></tr>'
        for c in test["checks"]
    )
    table = f"<table>{rows}</table>" if rows else ""
    error = f'<div class="err">{e(test["error"])}</div>' if test.get("error") else ""
    request = ""
    if test.get("request"):
        r = test["request"]
        request = f'<p class="dur">Request: <code>{e(r["method"])} {e(r["url"])}</code></p>'
    opened = " open" if test["status"] == "failed" and not for_pdf else (" open" if for_pdf else "")
    return (
        f'<details{opened}><summary><span class="badge {test["status"]}">{test["status"].upper()}</span>'
        f'<span class="t">{e(test["name"])}</span><span class="dur">{test["duration_ms"]} ms</span></summary>'
        f'<div class="body">{request}{table}{error}{_evidence(test.get("evidence", {}), for_pdf)}</div></details>'
    )


def _trend(history):
    """Bar chart of pass/fail per run plus a table. Shown when there are two or more runs."""
    from qaforce.history import compare_last_two

    if len(history) < 2:
        return ""
    width, height, gap = 28, 80, 6
    top = max(run["total"] for run in history) or 1
    bars = []
    for index, run in enumerate(history):
        x = index * (width + gap)
        passed_h = round(height * run["passed"] / top)
        failed_h = round(height * run["failed"] / top)
        label = f'{e(run["started_at"])}: {run["passed"]} passed, {run["failed"]} failed'
        bars.append(f'<g><title>{label}</title>'
                    f'<rect x="{x}" y="{height - passed_h}" width="{width}" height="{passed_h}" fill="#18794e"/>'
                    f'<rect x="{x}" y="{height - passed_h - failed_h}" width="{width}" height="{failed_h}" fill="#c62828"/></g>')
    svg = (f'<svg width="{len(history) * (width + gap)}" height="{height}" role="img" '
           f'aria-label="Passed and failed tests in the last {len(history)} runs">{"".join(bars)}</svg>')
    rows = "".join(
        f'<tr><td>{e(r["started_at"].replace("T", " "))}</td><td>{e(r.get("environment") or "-")}</td>'
        f'<td class="pass">{r["passed"]}</td><td class="{"fail" if r["failed"] else "d"}">{r["failed"]}</td>'
        f'<td>{r["duration_ms"]} ms</td></tr>' for r in reversed(history))
    new_fail, fixed = compare_last_two(history)
    delta = ""
    if new_fail:
        delta += f'<p class="delta fail">Newly failing since the previous run: {e("; ".join(new_fail))}</p>'
    if fixed:
        delta += f'<p class="delta pass">Fixed since the previous run: {e("; ".join(fixed))}</p>'
    return (f'<h2>Trend <span class="dur">last {len(history)} runs of this target</span></h2>'
            f'<div class="trend">{svg}{delta}<table><tr><th>Started</th><th>Env</th><th>Passed</th><th>Failed</th>'
            f'<th>Duration</th></tr>{rows}</table></div>')


def render_html(data, for_pdf=False, history=None):
    s = data["summary"]
    env_note = f'&middot; environment <b>{e(data["environment"])}</b> ' if data.get("environment") else ""
    suites = []
    for suite in data["suites"]:
        extra = f" ({e(suite['browser'])})" if suite.get("browser") else ""
        suites.append(
            f'<h2>{e(suite["name"])} <span class="dur">{e(suite["type"])}{extra} &middot; {e(suite["file"])}</span></h2>'
            + "".join(_test_block(t, for_pdf) for t in suite["tests"])
        )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>QA Force report - {e(data["target"])}</title><style>{CSS}</style></head>
<body><main>
<h1>Test report: {e(data["target"])}</h1>
<div class="meta">Started {e(_fmt_time(data["started_at"]))} {env_note}&middot; took {s["duration_ms"]} ms &middot; QA Force {e(data.get("version", ""))}</div>
<div class="cards">
<div class="card"><b>{s["total"]}</b>total</div>
<div class="card passed"><b>{s["passed"]}</b>passed</div>
<div class="card failed"><b>{s["failed"]}</b>failed</div>
</div>
{_trend(history or [])}
{"".join(suites)}
</main></body></html>
"""
