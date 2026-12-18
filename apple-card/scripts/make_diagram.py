#!/usr/bin/env python3
"""Write docs/workflow.svg (static colours, readable on GitHub and in any browser).

Usage: make_diagram.py [OUT.svg]   (add --widget to print the theme-aware variant used inside chat)
"""
import sys, os
W = "--widget" in sys.argv
args = [a for a in sys.argv[1:] if not a.startswith("--")]
OUT = args[0] if args else os.path.join(os.path.dirname(__file__), "..", "docs", "workflow.svg")
RAMP = {  # fill, stroke, title, subtitle
    "gray": ("#EFEFEF", "#5E5E5E", "#444444", "#5E5E5E"),
    "teal": ("#E1F5EE", "#0F6E56", "#085041", "#0F6E56"),
    "purple": ("#EEEDFE", "#534AB7", "#3C3489", "#534AB7"),
}
nodes = [  # x, y, w, h, ramp, title, subtitle
    (50, 30, 180, 52, "gray", "Monarch Money", "balance, charges, payments"),
    (250, 30, 180, 52, "gray", "Apple payment emails", "Hotmail, read-only"),
    (450, 30, 180, 52, "gray", "Peter", "marks paid, edits rows"),
    (50, 124, 380, 56, "teal", "07:43 sheet auto-update task", "adds rows, statuses, balance, checks"),
    (50, 224, 580, 56, "purple", "Claude Sheet", "Summary, Charges, Payments, Alerts"),
    (50, 324, 180, 56, "teal", "08:17 daily email task", "re-checks, builds, sends"),
    (250, 324, 180, 56, "purple", "Editable page", "Pull from sheet, edit rows"),
    (450, 324, 180, 56, "purple", "Excel copy", "same tabs and formulas"),
    (50, 424, 180, 56, "gray", "Gmail inbox", "email + dated HTML report"),
    (250, 424, 180, 56, "gray", "Page storage", "saves every edit"),
    (450, 424, 180, 56, "gray", "Mac and GitHub repo", "code, runbooks, sample data"),
    (50, 520, 580, 56, "teal", "09:23 health check task", "tests every part, reads the day's results"),
    (50, 620, 580, 56, "gray", "Alert email to you", "only when something is wrong: what was found, what to do"),
]
arrows = [  # x1,y1,x2,y2
    (140, 82, 140, 122), (340, 82, 340, 122), (540, 82, 540, 222),
    (240, 180, 240, 222),
    (140, 280, 140, 322), (340, 280, 340, 322), (540, 280, 540, 322),
    (140, 380, 140, 422), (340, 380, 340, 422), (540, 380, 540, 422),
    (140, 480, 140, 518), (340, 480, 340, 518), (540, 480, 540, 518),
    (340, 576, 340, 618),
]
H = 740
o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 680 {H}" role="img">',
     '<title>Apple Card review workflow</title>',
     '<desc>Monarch, Apple emails and Peter feed a 07:43 task that updates the Claude Sheet. The sheet feeds the 08:17 email task, the editable page and the Excel copy, which end in Gmail, page storage and the Mac and GitHub repo. A 09:23 health check tests every part and emails an alert only when something is wrong.</desc>']
if not W:
    o.append('<defs><marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M2 1L8 5L2 9" fill="none" stroke="#5E5E5E" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></marker></defs>')
    o.append(f'<rect width="680" height="{H}" fill="#FFFFFF"/>')
for x1, y1, x2, y2 in arrows:
    o.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" ' + ('class="arr" ' if W else 'stroke="#5E5E5E" stroke-width="1.5" ') + 'marker-end="url(#arrow)"/>')
for x, y, w, h, r, t, s in nodes:
    cx = x + w // 2
    if W:
        o.append(f'<g class="c-{r}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" stroke-width="0.5"/>'
                 f'<text class="th" x="{cx}" y="{y+19}" text-anchor="middle" dominant-baseline="central">{t}</text>'
                 f'<text class="ts" x="{cx}" y="{y+38}" text-anchor="middle" dominant-baseline="central">{s}</text></g>')
    else:
        f, st, ti, su = RAMP[r]
        ff = 'font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif"'
        o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{f}" stroke="{st}" stroke-width="1"/>'
                 f'<text {ff} font-size="14" font-weight="500" fill="{ti}" x="{cx}" y="{y+19}" text-anchor="middle" dominant-baseline="central">{t}</text>'
                 f'<text {ff} font-size="12" fill="{su}" x="{cx}" y="{y+38}" text-anchor="middle" dominant-baseline="central">{s}</text>')
leg = [("gray", "People and sources", 50), ("teal", "Scheduled tasks", 250), ("purple", "Views you can edit", 450)]
for r, lab, x in leg:
    if W: o.append(f'<g class="c-{r}"><rect x="{x}" y="700" width="14" height="14" rx="3" stroke-width="0.5"/></g><text class="ts" x="{x+22}" y="707" dominant-baseline="central">{lab}</text>')
    else:
        f, st, ti, su = RAMP[r]
        o.append(f'<rect x="{x}" y="700" width="14" height="14" rx="3" fill="{f}" stroke="{st}"/><text font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif" font-size="12" fill="#5E5E5E" x="{x+22}" y="707" dominant-baseline="central">{lab}</text>')
o.append('</svg>')
svg = "\n".join(o)
if W: print(svg)
else:
    os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True); open(OUT, "w").write(svg + "\n"); print("wrote", OUT)
