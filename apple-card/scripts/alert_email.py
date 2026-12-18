#!/usr/bin/env python3
"""The project's diagnostics and error email: one design for every failure, health or heartbeat message.

THE STANDARD (docs/STANDARDS.md): a diagnostic email is never plain text. It has a coloured header with a severity badge and a
one-line headline, says what happened in plain words, what was and was not changed, what to do next as numbered steps, and keeps
raw errors in a separate monospace box at the bottom. It is table-based with inline styles only (works in Gmail, Outlook, phones),
600px wide, no external images or fonts, and always ships a plain-text twin.

Usage:   alert_email.py spec.json --out DIR       writes DIR/subject.txt, DIR/email.html, DIR/email.txt
Library: render(spec) -> {"subject", "html", "text"};  template() -> the minimal fill-in-the-blanks version for "could not start".
Spec keys (all optional except headline): eyebrow, severity (critical|warning|ok|info), headline, summary, when, stats [[label,value,hint,level]],
  happened, done [..], not_done [..], findings [{level,component,checked,found,fix}], steps [..], passed [..component names that were fine], details, links [[label,url]], footer
Exit 0 when written; 2 when the spec is unusable.
"""
import html as _h, json, os, sys

NAVY = "#1f3a5f"; NAVY2 = "#2c5282"
# level -> accent, soft tint, glyph, label, css key, header label colour
LV = {
    "critical": {"c": "#c62828", "bg": "#fdecea", "g": "&#10005;", "lab": "Critical", "k": "crit", "hl": "#ff9e9e"},
    "warning": {"c": "#d35400", "bg": "#fff3e0", "g": "!", "lab": "Warning", "k": "warn", "hl": "#ffcc99"},
    "info": {"c": "#1565c0", "bg": "#e3f2fd", "g": "i", "lab": "Info", "k": "info", "hl": "#9ed0ff"},
    "ok": {"c": "#2e7d32", "bg": "#e8f5e9", "g": "&#10003;", "lab": "All clear", "k": "ok", "hl": "#9fe3a9"},
}
FF = "font-family:-apple-system,'Segoe UI',Helvetica,Arial,sans-serif;"
MONO = "font-family:Menlo,Consolas,monospace;"
E = lambda s: _h.escape(str(s if s is not None else ""), quote=True)

# Dark mode. Light colours are inline (they work everywhere); these overrides are the ONLY <style> the email carries. Apple Mail and iOS
# honour the media query, Outlook.com honours the [data-ogsb]/[data-ogsc] forms, and Gmail applies its own inversion to the light inline colours.
DARK = {  # class -> (background, text colour)
    "pg": ("#0e1116", None), "cd": ("#171c24", None), "tx": (None, "#e8edf3"), "mu": (None, "#9aa8b8"), "hd": (None, "#a9c4ee"),
    "soft": ("#1f2630", None), "hdr": ("#14243b", None), "mono": ("#0a0f16", "#d6e2f3"), "chip": ("#15301d", "#6fdc9a"),
    "t-crit": ("#3a1f22", None), "t-warn": ("#3a2a14", None), "t-info": ("#14283d", None), "t-ok": ("#15301d", None),
    "a-crit": (None, "#ff7b7b"), "a-warn": (None, "#ffa14a"), "a-info": (None, "#64b5f6"), "a-ok": (None, "#6fdc9a"),
}


def dark_css():
    bg = "".join(f".{k}{{background:{b}!important}}" for k, (b, _) in DARK.items() if b)
    fg = "".join(f".{k}{{color:{c}!important}}" for k, (_, c) in DARK.items() if c)
    ogb = "".join(f"[data-ogsb] .{k}{{background:{b}!important}}" for k, (b, _) in DARK.items() if b)
    ogc = "".join(f"[data-ogsc] .{k}{{color:{c}!important}}" for k, (_, c) in DARK.items() if c)
    return f"@media (prefers-color-scheme: dark){{{bg}{fg}.dv{{border-color:#2b3441!important}}}}{ogb}{ogc}"


def badge(level, size=40):
    c, g = LV[level]["c"], LV[level]["g"]
    return (f'<table role="presentation" cellpadding="0" cellspacing="0"><tr><td align="center" valign="middle" width="{size}" height="{size}" bgcolor="{c}" '
            f'style="width:{size}px;height:{size}px;border-radius:{size // 2}px;background:{c};color:#ffffff;{FF}font-size:{size // 2 + 2}px;font-weight:bold;line-height:{size}px">{g}</td></tr></table>')


def pill(level, text=None):
    d = LV[level]
    return (f'<span class="t-{d["k"]} a-{d["k"]}" style="display:inline-block;background:{d["bg"]};color:{d["c"]};{FF}font-size:11px;font-weight:bold;'
            f'letter-spacing:.8px;text-transform:uppercase;padding:3px 10px;border-radius:10px">{E(text or d["lab"])}</span>')


def section(title, inner, eyebrow=None):
    eb = f'<div class="mu" style="{FF}font-size:11px;letter-spacing:1.4px;color:#7a8aa0;text-transform:uppercase">{E(eyebrow)}</div>' if eyebrow else ""
    return (f'<tr><td style="padding:26px 32px 0 32px">{eb}<div class="hd" style="{FF}font-size:18px;font-weight:bold;color:{NAVY};padding:2px 0 12px 0">{E(title)}</div>{inner}</td></tr>')


def stat_cells(stats):
    cells = []
    for lab, val, hint, lvl in stats:
        d = LV[lvl]
        cells.append(f'<td width="{100 // len(stats)}%" valign="top" style="padding:0 5px"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" class="soft" bgcolor="#f4f6fa" '
                     f'style="background:#f4f6fa;border-radius:10px;border-top:4px solid {d["c"]}"><tr><td align="center" style="padding:14px 8px 12px 8px">'
                     f'<div class="a-{d["k"]}" style="{FF}font-size:30px;font-weight:bold;line-height:1.1;color:{d["c"]}">{E(val)}</div>'
                     f'<div class="tx" style="{FF}font-size:13px;font-weight:bold;color:#1c2733;padding-top:4px">{E(lab)}</div>'
                     f'<div class="mu" style="{FF}font-size:11px;color:#6b7a90">{E(hint)}</div></td></tr></table></td>')
    return f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>{"".join(cells)}</tr></table>'


def finding_row(label, text, bold=False):
    w = "font-weight:bold;" if bold else ""
    return (f'<tr><td width="74" valign="top" class="mu" style="padding:4px 10px 4px 0;{FF}font-size:11px;font-weight:bold;letter-spacing:.8px;color:#6b7a90;text-transform:uppercase">{label}</td>'
            f'<td valign="top" class="tx" style="padding:3px 0;{FF}font-size:13px;line-height:1.5;color:#1c2733;{w}">{E(text)}</td></tr>')


def card(level, title, text, fix=None, component=None):
    d = LV[level]
    rows = (finding_row("Checked", component) if component else "") + finding_row("Found", text) + (finding_row("Do this", fix, True) if fix else "")
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" class="t-{d["k"]}" bgcolor="{d["bg"]}" style="margin:0 0 12px 0;background:{d["bg"]};border-left:5px solid {d["c"]};border-radius:8px"><tr>'
            f'<td style="padding:14px 16px 12px 16px"><table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td valign="middle" width="40">{badge(level, 30)}</td>'
            f'<td valign="middle"><div class="tx" style="{FF}font-size:16px;font-weight:bold;color:#1c2733">{E(title)}</div></td><td align="right" valign="middle">{pill(level)}</td></tr></table>'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-top:8px">{rows}</table></td></tr></table>')


def steps_list(steps):
    rows = "".join(f'<tr><td width="36" valign="top" style="padding:7px 0"><table role="presentation" cellpadding="0" cellspacing="0"><tr><td align="center" width="26" height="26" bgcolor="{NAVY}" style="width:26px;height:26px;border-radius:13px;background:{NAVY};color:#ffffff;{FF}font-size:13px;font-weight:bold;line-height:26px">{i}</td></tr></table></td>'
                   f'<td valign="top" class="tx" style="padding:7px 0;{FF}font-size:14px;color:#1c2733;line-height:1.5">{E(s)}</td></tr>' for i, s in enumerate(steps, 1))
    return f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{rows}</table>'


def done_columns(done, not_done):
    def col(title, items, color, glyph, key):
        li = "".join(f'<div class="tx" style="{FF}font-size:13px;color:#33475b;padding:4px 0;line-height:1.45"><span class="a-{key}" style="color:{color};font-weight:bold">{glyph}</span>&nbsp; {E(i)}</div>' for i in items) or f'<div class="mu" style="{FF}font-size:13px;color:#8895a7">Nothing</div>'
        return (f'<td width="50%" valign="top" style="padding:0 5px"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" class="soft" bgcolor="#f4f6fa" style="background:#f4f6fa;border-radius:10px"><tr><td valign="top" style="padding:12px 14px">'
                f'<div class="a-{key}" style="{FF}font-size:11px;font-weight:bold;letter-spacing:1px;color:{color};text-transform:uppercase;padding-bottom:4px">{title}</div>{li}</td></tr></table></td>')
    return f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>{col("Done", done, "#2e7d32", "&#10003;", "ok")}{col("Not done", not_done, "#c62828", "&#10005;", "crit")}</tr></table>'


def render(spec):
    if not spec.get("headline"): raise ValueError("spec needs a headline")
    sev = spec.get("severity", "critical")
    if sev not in LV: raise ValueError(f"unknown severity {sev}")
    d = LV[sev]; c = d["c"]
    body = []
    if spec.get("stats"):
        body.append(f'<tr><td style="padding:22px 27px 0 27px">{stat_cells([tuple(s) + (("info",) if len(s) == 3 else ()) for s in spec["stats"]])}</td></tr>')
    if spec.get("happened"): body.append(section("What happened", f'<div class="tx" style="{FF}font-size:14px;color:#1c2733;line-height:1.6">{E(spec["happened"])}</div>'))
    if spec.get("findings"):
        order = ["critical", "warning", "info", "ok"]
        fs = sorted(spec["findings"], key=lambda f: order.index(f.get("level", "info")))
        body.append(section("Findings", "".join(card(f.get("level", "info"), f.get("component", ""), f.get("found", ""), f.get("fix"), f.get("checked")) for f in fs)))
    if spec.get("done") is not None or spec.get("not_done") is not None:
        body.append(section("What was and was not changed", done_columns(spec.get("done", []), spec.get("not_done", []))))
    if spec.get("passed"):
        chips = "".join(f'<span class="chip" style="display:inline-block;margin:0 6px 7px 0;background:#e8f5e9;color:#2e7d32;{FF}font-size:12px;padding:5px 11px;border-radius:12px">&#10003;&nbsp;{E(x)}</span>' for x in spec["passed"])
        body.append(section("Checked and healthy", chips))
    if spec.get("steps"): body.append(section("What to do next", steps_list(spec["steps"])))
    if spec.get("links"):
        btn = "".join(f'<a href="{E(u)}" style="display:inline-block;margin:0 8px 8px 0;background:{NAVY};color:#ffffff;{FF}font-size:13px;font-weight:bold;text-decoration:none;padding:10px 18px;border-radius:8px">{E(t)}</a>' for t, u in spec["links"])
        body.append(f'<tr><td style="padding:14px 32px 0 32px">{btn}</td></tr>')
    if spec.get("details"):
        body.append(section("Technical details", f'<div class="mono" style="background:#0f1b2d;color:#d6e2f3;border-radius:8px;padding:12px 14px;{MONO}font-size:12px;line-height:1.5;white-space:pre-wrap;word-break:break-word">{E(spec["details"])}</div>', "for troubleshooting"))
    foot = spec.get("footer") or "Sent by the Apple Card review automation to you only. Nothing in Monarch or your accounts was changed by this message."
    summary = f'<div style="{FF}font-size:14px;color:#dbe6f5;padding-top:12px;line-height:1.5">{E(spec["summary"])}</div>' if spec.get("summary") else ""
    when = f'<td align="right" valign="top" style="{FF}font-size:12px;color:#b9c9e0">{E(spec["when"])}</td>' if spec.get("when") else "<td></td>"
    pre = E(spec.get("summary") or spec["headline"])
    page = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta name="color-scheme" content="light dark"><meta name="supported-color-schemes" content="light dark"><title>{E(spec.get("subject") or spec["headline"])}</title>'
            f'<style>:root{{color-scheme:light dark;supported-color-schemes:light dark}}{dark_css()}</style></head>'
            f'<body class="pg" bgcolor="#eef1f6" style="margin:0;padding:0;background:#eef1f6"><div style="display:none;max-height:0;overflow:hidden;opacity:0;font-size:1px;line-height:1px;color:#eef1f6">{pre}</div>'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" class="pg" bgcolor="#eef1f6" style="background:#eef1f6"><tr><td align="center" style="padding:24px 10px">'
            f'<table role="presentation" width="600" cellpadding="0" cellspacing="0" class="cd" bgcolor="#ffffff" style="width:100%;max-width:600px;background:#ffffff;border-radius:14px;overflow:hidden">'
            f'<tr><td bgcolor="{c}" style="background:{c};height:8px;font-size:0;line-height:0">&nbsp;</td></tr>'
            f'<tr><td class="hdr" bgcolor="{NAVY}" style="background:{NAVY};padding:26px 32px 26px 32px">'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td style="{FF}font-size:11px;letter-spacing:1.6px;color:#9fb4d3;text-transform:uppercase">{E(spec.get("eyebrow", "Apple Card review"))}</td>{when}</tr></table>'
            f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin-top:18px"><tr><td valign="middle" style="padding-right:16px">{badge(sev, 52)}</td>'
            f'<td valign="middle"><div style="{FF}font-size:11px;font-weight:bold;letter-spacing:1.2px;color:{d["hl"]};text-transform:uppercase">{d["lab"]}</div>'
            f'<div style="{FF}font-size:25px;font-weight:bold;color:#ffffff;line-height:1.2;padding-top:2px">{E(spec["headline"])}</div></td></tr></table>{summary}</td></tr>'
            + "".join(body) +
            f'<tr><td style="padding:30px 32px 24px 32px"><div class="dv mu" style="border-top:1px solid #e3e8ef;padding-top:16px;{FF}font-size:12px;color:#7a8aa0;line-height:1.55">{E(foot)}</div></td></tr>'
            f'</table></td></tr></table></body></html>')
    subject = spec.get("subject") or f"Apple Card review: {spec['headline']}"
    return {"subject": subject, "html": page, "text": to_text(spec, subject)}


def to_text(spec, subject):
    L = [subject, "=" * min(len(subject), 70), ""]
    if spec.get("summary"): L += [spec["summary"], ""]
    if spec.get("happened"): L += ["WHAT HAPPENED", spec["happened"], ""]
    if spec.get("done") is not None or spec.get("not_done") is not None:
        L += ["WHAT WAS AND WAS NOT CHANGED"] + [f"  done: {x}" for x in spec.get("done", [])] + [f"  not done: {x}" for x in spec.get("not_done", [])] + [""]
    for f in spec.get("findings", []): L += [f"[{f.get('level', 'info').upper()}] {f.get('component', '')}: {f.get('found', '')}"] + ([f"   Do this: {f['fix']}"] if f.get("fix") else [])
    if spec.get("findings"): L.append("")
    if spec.get("steps"): L += ["WHAT TO DO NEXT"] + [f"  {i}. {s}" for i, s in enumerate(spec["steps"], 1)] + [""]
    if spec.get("details"): L += ["TECHNICAL DETAILS", spec["details"], ""]
    return "\n".join(L).strip() + "\n"


def template():
    """Compact fill-in-the-blanks version for a task that cannot even load the repo: {{TASK}}, {{HEADLINE}}, {{WHEN}}, {{WHAT}}, {{ERROR}}.
    Same header, sections and look as render(); only the optional blocks are left out so it fits inside a task prompt."""
    spec = {"eyebrow": "Apple Card review · {{TASK}}", "severity": "critical", "headline": "{{HEADLINE}}", "when": "{{WHEN}}",
            "summary": "Nothing was read or changed this run.", "happened": "{{WHAT}}",
            "steps": ["Open the scheduled task in Claude and choose Run now.", "If it fails again, check that the apple-card-engine repository on GitHub is still public and reachable."],
            "details": "{{ERROR}}"}
    return render(spec)["html"]


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"): raise SystemExit(__doc__)
    if a[0] == "--template": print(template()); sys.exit(0)
    try:
        out = render(json.load(open(a[0])))
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"alert_email: unusable spec: {e}", file=sys.stderr); sys.exit(2)
    d = a[a.index("--out") + 1] if "--out" in a else "."
    os.makedirs(d, exist_ok=True)
    for name, key in (("subject.txt", "subject"), ("email.html", "html"), ("email.txt", "text")): open(os.path.join(d, name), "w").write(out[key])
    print(out["subject"])
