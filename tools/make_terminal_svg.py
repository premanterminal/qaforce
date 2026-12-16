"""Turn captured terminal text into an animated SVG (lines appear one by one, then loop).

Usage: python tools/make_terminal_svg.py output.txt docs/images/terminal.svg
Lines starting with "$ " are treated as the typed command.
"""
import sys
from html import escape

FONT, CHAR_W, LINE_H, PAD = 14, 8.4, 21, 18
COLORS = {"PASS": "#4ade80", "FAIL": "#f87171", "cmd": "#93c5fd", "dim": "#94a3b8"}


def color_for(line):
    stripped = line.strip()
    if line.startswith("$ "):
        return COLORS["cmd"]
    if stripped.startswith("PASS"):
        return COLORS["PASS"]
    if stripped.startswith(("FAIL", "!")) or " failed" in stripped and not stripped.startswith("0 passed"):
        return COLORS["FAIL"] if stripped.startswith(("FAIL", "!")) else "#e2e8f0"
    if stripped.startswith(("-", "Report", "Results")):
        return COLORS["dim"]
    return "#e2e8f0"


def build(lines, step=0.55, hold=5.0):
    width = int(max(len(l) for l in lines) * CHAR_W + PAD * 2)
    height = PAD * 2 + LINE_H * len(lines) + 8
    total = step * len(lines) + hold
    css, text = [], []
    for i, line in enumerate(lines):
        start = (0.4 + i * step) / total * 100
        css.append(f"@keyframes l{i}{{0%{{opacity:0}}{start:.2f}%{{opacity:1}}96%{{opacity:1}}100%{{opacity:0}}}}"
                   f".l{i}{{animation:l{i} {total:.1f}s infinite;opacity:0}}")
        y = PAD + LINE_H * (i + 1) - 6
        text.append(f'<text class="l{i}" x="{PAD}" y="{y}" fill="{color_for(line)}" xml:space="preserve">'
                    f'{escape(line)}</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
            f'role="img" aria-label="Terminal recording of a qaforce run">'
            f'<style>text{{font:{FONT}px ui-monospace,Menlo,Consolas,monospace}}{"".join(css)}</style>'
            f'<rect width="100%" height="100%" rx="8" fill="#0f172a"/>'
            f'<circle cx="16" cy="12" r="4" fill="#f87171"/><circle cx="30" cy="12" r="4" fill="#fbbf24"/>'
            f'<circle cx="44" cy="12" r="4" fill="#4ade80"/>{"".join(text)}</svg>')


if __name__ == "__main__":
    source, target = sys.argv[1], sys.argv[2]
    content = [l.rstrip("\n") for l in open(source, encoding="utf-8")]
    while content and not content[-1].strip():
        content.pop()
    open(target, "w", encoding="utf-8").write(build(content))
    print(f"wrote {target} ({len(content)} lines)")
