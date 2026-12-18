#!/usr/bin/env python3
"""Apple Card review: build the tabbed HTML report and the daily email.

Usage: build_report.py data.json OUTDIR  -> OUTDIR/report.html, email.html, subject.txt

Optional keys in data.json:
  expected_opening  the balance you expect on the first day of the period; a warning is raised when the
                    implied opening balance (owed - charges + payments - not-yet-in-Monarch) differs
  editable_url      link to the editable page, shown in the email footer card
"""
import json, sys, os, html, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import runlog; log = runlog.install_excepthook('build_report')
from collections import defaultdict
E = html.escape
D = json.load(open(sys.argv[1])); OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True)
import validate; validate.require(D)
CH, PY = D["charges"], D["payments"]
money = lambda x: ("-" if x < 0 else "") + f"${abs(x):,.2f}"
dd = lambda s: dt.date.fromisoformat(s)
fd = lambda s: dd(s).strftime("%b %-d")
fdl = lambda s: dd(s).strftime("%a, %b %-d, %Y")
NAVY = "#1f3a5f"; SOFI = "#2e7d32"
import accounts as ACC, period as PER_
PABBR = PER_.period_for(D)['abbr']
def acct(p):
    b, a = p["bank"], p["account"]
    if b == "Apple Cash": return ("Apple Cash", ACC.HEX["yellow"])
    return (f"{b} · {a}", ACC.color_for(D, b, a))
# ---- numbers
tc = sum(c["amount"] for c in CH); tp = sum(p["amount"] for p in PY)
unpaid = [c for c in CH if not c["paid"]]; pend = [c for c in CH if c["status"] == "Pending"]
notyet = [p for p in PY if p["in_monarch"] == "Not yet"]; co = [p for p in PY if p["bank"] == "Capital One"]
flag_c = [c for c in CH if c["call"] in ("Dispute", "Question")]; flag_p = [p for p in PY if p["call"] in ("Question", "Problem")]
s = lambda L: sum(x["amount"] for x in L)
owed = D["owed_now"]; opening = owed - tc + tp - s(notyet)
cats = defaultdict(lambda: [0, 0])
for c in CH: cats[c["category"]][0] += c["amount"]; cats[c["category"]][1] += 1
cats = sorted(cats.items(), key=lambda kv: -kv[1][0])
accts = defaultdict(lambda: [0, 0, None])
for p in PY:
    n, col = acct(p); accts[n][0] += p["amount"]; accts[n][1] += 1; accts[n][2] = col
accts = sorted(accts.items(), key=lambda kv: -kv[1][0])
days = defaultdict(float)
for c in CH: days[c["date"]] += c["amount"]
d0, d1 = min(c["date"] for c in CH), max(max(c["date"] for c in CH), D["as_of"][:10])
period = f"{fd(d0)} – {fd(d1)}, {dd(d1).year}"
new = D.get("new_activity", [])
EC = bool(D.get("email_checked", False)); EP = D.get("email_payments", []) if EC else []
gap = lambda a, b: abs((dd(a) - dd(b)).days)
pm = [None] * len(PY); used = set()   # per payment: True = matches an Apple email, False = no email, None = not checked
if EC:
    for i in sorted(range(len(PY)), key=lambda k: PY[k]["date"]):
        best = None
        for j, e in enumerate(EP):
            if j in used or round(e["amount"] * 100) != round(PY[i]["amount"] * 100): continue
            g = gap(PY[i]["date"], e["date"])
            if g <= 3 and (best is None or g < best[0]): best = (g, j)
        pm[i] = best is not None
        if best: used.add(best[1])
unm_email = [e for j, e in enumerate(EP) if j not in used]; unm_sheet = [PY[i] for i in range(len(PY)) if pm[i] is False]
n_email_ok = sum(1 for x in pm if x); nver = len(PY) - len(notyet)
pl = lambda n, w: f"{n} {w}" + ("" if n == 1 else "s")
A = []  # (level, item, text, amount, action)
if unpaid: A.append(("Critical", "Charges with no payment marked", f"{len(unpaid)} of {len(CH)} charges are marked Unpaid.", s(unpaid), "Mark each one Paid on the Charges tab as you confirm it."))
if new: A.append(("Critical", "New Apple Card activity since your last review", f"{pl(len(new), 'transaction')} in Monarch {'is' if len(new)==1 else 'are'} not on your review sheet yet.", s(new), "Add them to the sheet, then mark them Paid or Unpaid."))
if unm_email: A.append(("Critical", "Apple payment emails missing from your sheet", f"{pl(len(unm_email), 'payment')} confirmed by Apple email {'is' if len(unm_email)==1 else 'are'} not on your Payments tab.", s(unm_email), "Add them to the Payments tab."))
if pend: A.append(("Warning", "Pending charges", f"{pl(len(pend), 'charge')} {'is' if len(pend)==1 else 'are'} pending and can change when {'it posts' if len(pend)==1 else 'they post'}.", s(pend), "Review them once they post."))
if flag_c or flag_p: A.append(("Warning", "Rows you flagged", f"{len(flag_c)+len(flag_p)} rows are marked Question, Dispute or Problem.", s(flag_c)+s(flag_p), "Follow up on each flagged row."))
if unm_sheet: A.append(("Warning", "Recorded payments with no Apple email", f"{pl(len(unm_sheet), 'payment')} on your sheet {'has' if len(unm_sheet)==1 else 'have'} no matching Apple Card payment email.", s(unm_sheet), "Check the date and amount, or the payment history in Wallet."))
if not EC: A.append(("Warning", "Apple payment emails not checked", "Your Hotmail could not be read today, so payments were not cross-checked against Apple's emails.", None, "It will retry tomorrow."))
if notyet: A.append(("Info", "Payments waiting to sync to Monarch", f"{pl(len(notyet), 'recorded payment')} {'has' if len(notyet)==1 else 'have'} not reached Monarch yet. Its balance drops by this amount once {'it syncs' if len(notyet)==1 else 'they sync'}.", s(notyet), "No action needed. Checked again every morning."))
EXP = D.get("expected_opening")
if EXP is not None and abs(opening - EXP) > 0.01: A.append(("Warning", "Balance does not tie out", f"Implied opening balance is {money(opening)} but should be {money(EXP)}. A charge or payment may be missing or mistyped, or Monarch's balance may be mid-sync.", abs(opening - EXP), "Compare the sheet with Monarch and your Apple emails."))
import analysis, json as _json
try: _cfg = _json.load(open(os.path.join(runlog.ROOT, "config", "review.json"))).get("alerts", {})
except (OSError, ValueError): _cfg = {}
_an = analysis.analyze(D, D["as_of"][:10], _cfg); A.extend(_an["alerts"])
A.sort(key=lambda a: ("Critical", "Warning", "Info").index(a[0]))
LV = {"Critical": ("#c62828", "#fdecea"), "Warning": ("#e65100", "#fff3e0"), "Info": ("#1565c0", "#e3f2fd")}
IC = {"Critical": "&#10005;", "Warning": "!", "Info": "i"}
cnt = {k: sum(1 for a in A if a[0] == k) for k in LV}
V = [("Monarch", not new, f"{pl(len(CH), 'charge')} and {nver} of {pl(len(PY), 'payment')} found in Monarch" if not new else f"{pl(len(new), 'transaction')} in Monarch not on your sheet")]
if EC: V.append(("Apple payment emails", not (unm_email or unm_sheet), f"{n_email_ok} of {pl(len(PY), 'payment')} confirmed by email" + (f", {len(unm_email)} email{'s' if len(unm_email)!=1 else ''} not on your sheet" if unm_email else "")))
else: V.append(("Apple payment emails", False, "Hotmail could not be read today"))
vsec = '<section><h2>Verification</h2><table><tr><th>Check</th><th>Result</th><th>Detail</th></tr>' + "".join(f'<tr><td>{E(n)}</td><td class="c"><span class="pill {"ok" if ok else "no"}">{"&#10003; Verified" if ok else "! Check"}</span></td><td>{E(d)}</td></tr>' for n, ok, d in V) + '</table></section>'
asof = D["as_of"]; today = dd(asof[:10])
subject = f"Apple Card Daily Review · {today.strftime('%a, %b %-d, %Y')} · {cnt['Critical']} Critical, {cnt['Warning']} Warning"
open(os.path.join(OUT, "subject.txt"), "w").write(subject)
KPI = [("Charges", money(tc), f"{len(CH)} transactions", NAVY), ("Payments made", money(tp), f"{len(PY)} payments", SOFI),
       ("Net added", money(tc - tp), "net change", "#455a64"), ("Owed now", money(owed), "Monarch balance", "#b71c1c"),
       ("Unpaid charges", money(s(unpaid)), f"{len(unpaid)} charges", "#e65100")]
# ================= HTML REPORT =================
def bar(pct, col): return f'<div class="bar"><i style="width:{pct*100:.1f}%;background:{col}"></i></div>'
W, H, pad = 760, 170, 28; n = (dd(d1) - dd(d0)).days + 1; mx = max(days.values()); bw = (W - 2 * pad) / n
svg = [f'<svg viewBox="0 0 {W} {H}" class="spark" role="img" aria-label="Charges per day">']
for i in range(n):
    d = (dd(d0) + dt.timedelta(i)).isoformat(); v = days.get(d, 0); h = (H - 50) * v / mx; x = pad + i * bw
    svg.append(f'<g><title>{fd(d)}: {money(v)}</title><rect x="{x+4:.1f}" y="{H-28-h:.1f}" width="{bw-8:.1f}" height="{max(h,1):.1f}" rx="4" fill="url(#g)"/>'
               f'<text x="{x+bw/2:.1f}" y="{H-10}" text-anchor="middle">{dd(d).day}</text>'
               + (f'<text x="{x+bw/2:.1f}" y="{H-33-h:.1f}" text-anchor="middle" class="v">{v:,.0f}</text>' if v else "") + '</g>')
svg.insert(1, '<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3b6ea5"/><stop offset="1" stop-color="#1f3a5f"/></linearGradient></defs>')
svg.append("</svg>"); svg = "".join(svg)
stack = "".join(f'<i style="width:{v[0]/tp*100:.2f}%;background:{v[2]}" title="{E(k)} {money(v[0])}"></i>' for k, v in accts)
crow = "".join(f'<tr><td>{E(k)}</td><td class="r">{money(v[0])}</td><td class="c">{v[1]}</td><td class="r">{v[0]/tc:.1%}</td><td class="w">{bar(v[0]/tc,"#3b6ea5")}</td></tr>' for k, v in cats)
arow = "".join(f'<tr><td><span class="dot" style="background:{v[2]}"></span>{E(k)}</td><td class="r">{money(v[0])}</td><td class="c">{v[1]}</td><td class="r">{v[0]/tp:.1%}</td><td class="w">{bar(v[0]/tp,v[2])}</td></tr>' for k, v in accts)
alerts = "".join(f'<div class="al" style="border-color:{LV[l][0]};background:{LV[l][1]}"><span class="lv" style="background:{LV[l][0]}">{IC[l]} &nbsp;{l}</span><div class="at"><b>{E(i)}</b><p>{E(t)}</p><small>{E(a)}</small></div><div class="am" style="color:{LV[l][0]}">{money(m) if m is not None else "&ndash;"}</div></div>' for l, i, t, m, a in A)
def paidcell(c): return '<span class="pill ok">Paid</span>' if c["paid"] else '<span class="pill no">Unpaid</span>'
chrow = "".join(f'<tr data-s="{"pending" if c["status"]=="Pending" else ("paid" if c["paid"] else "unpaid")}" data-t="{E((c["merchant"]+" "+c["category"]).lower())}"><td>{fd(c["date"])}</td><td>{E(c["merchant"])}</td><td>{E(c["category"])}</td><td class="r">{money(c["amount"])}</td>'
    f'<td class="c">{"<span class=pill pend>Pending</span>" if c["status"]=="Pending" else "Posted"}</td><td class="c">{paidcell(c)}</td><td class="c">{fd(c["date_paid"]) if c["date_paid"] else "–"}</td><td class="c">{E((c["bank"] or "")+(" · "+c["account"] if c["account"] else "")) or "–"}</td></tr>' for c in CH)
NOTYET = '<span class="pill no">Not yet</span>'
pyrow = "".join(f'<tr style="--a:{acct(p)[1]}"><td>{fd(p["date"])}</td><td class="r">{money(p["amount"])}</td><td><span class="dot" style="background:{acct(p)[1]}"></span>{E(acct(p)[0])}</td><td>{E(p["settles"])}</td><td class="c">{NOTYET if p["in_monarch"]=="Not yet" else "Yes"}</td><td class="c">{"–" if pm[PY.index(p)] is None else ("✔" if pm[PY.index(p)] else "✖")}</td></tr>' for p in PY)
GO = ["charges", "payments", "spending", "spending", "charges:unpaid"]
kpis = "".join(f'<button class="k" data-go="{g}" style="--c:{c}"><span>{a}</span><b>{b}</b><small>{d}</small></button>' for (a, b, d, c), g in zip(KPI, GO))
rec = [("Owed now (Monarch balance)", owed), ("Less: charges, " + period.split(",")[0], -tc), ("Plus: payments", tp), ("Less: payments Monarch has not posted", -s(notyet))]
recrow = "".join(f'<tr><td>{a}</td><td class="r">{money(v)}</td></tr>' for a, v in rec) + f'<tr class="tot"><td>Implied balance on {PABBR} 1</td><td class="r">{money(opening)}</td></tr>'
newsec = ""
if new:
    newsec = '<section><h2>New since your last review</h2><table><tr><th>Date</th><th>Merchant</th><th>Amount</th></tr>' + "".join(f'<tr><td>{fd(x["date"])}</td><td>{E(x["merchant"])}</td><td class="r">{money(x["amount"])}</td></tr>' for x in new) + '</table></section>'
CSS = """
*{box-sizing:border-box}body{margin:0;font:15px/1.5 -apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;background:#eef2f7;color:#1c2733}
.hero{background:linear-gradient(135deg,#14284a 0%,#1f3a5f 55%,#2f6690 100%);color:#fff;padding:44px 24px 90px}.wrap{max-width:1040px;margin:0 auto}
.hero h1{margin:0;font-size:30px;letter-spacing:.2px}.hero p{margin:6px 0 0;opacity:.8}.tag{display:inline-block;background:rgba(255,255,255,.14);border-radius:20px;padding:3px 12px;font-size:12px;letter-spacing:1.5px;text-transform:uppercase;margin-bottom:12px}
.kpis{display:grid;grid-template-columns:repeat(5,1fr);gap:14px;margin:-62px auto 22px}.k{background:#fff;border-radius:14px;padding:16px 18px;box-shadow:0 6px 20px rgba(20,40,74,.12);border-top:4px solid var(--c)}
.k span{font-size:12px;text-transform:uppercase;letter-spacing:1px;color:#5b6b7b}.k b{display:block;font-size:24px;margin:2px 0;color:var(--c)}.k small{color:#8693a0}
section{background:#fff;border-radius:14px;padding:22px 24px;margin:0 auto 18px;box-shadow:0 2px 10px rgba(20,40,74,.07)}h2{margin:0 0 14px;font-size:18px;color:#1f3a5f}
.al{display:flex;gap:14px;align-items:center;border-left:5px solid;border-radius:10px;padding:12px 16px;margin-bottom:10px}.lv{color:#fff;font-size:11px;letter-spacing:1px;text-transform:uppercase;border-radius:6px;padding:3px 9px;min-width:96px;text-align:center}
.at{flex:1}.at p{margin:2px 0}.at small{color:#5b6b7b}.am{font-weight:700;font-size:18px;white-space:nowrap}
table{width:100%;border-collapse:collapse;font-size:14px}th{background:#1f3a5f;color:#fff;text-align:center;padding:9px 10px;font-weight:600;position:sticky;top:0}td{padding:8px 10px;border-bottom:1px solid #e8edf3}
tr:nth-child(even) td{background:#f8fafc}.r{text-align:right}.c{text-align:center}.w{width:28%}td:first-child{text-align:left}.tot td{font-weight:700;border-top:2px solid #1f3a5f}
.bar{height:10px;border-radius:5px;background:#e8edf3;overflow:hidden}.bar i{display:block;height:100%;border-radius:5px}.stack{display:flex;height:22px;border-radius:11px;overflow:hidden;margin-bottom:14px;gap:2px}.stack i{display:block;height:100%}
.dot{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:8px;vertical-align:-1px}.pill{border-radius:12px;padding:2px 10px;font-size:12px;font-weight:600}.ok{background:#e2f3e5;color:#1b5e20}.no{background:#ffe9d6;color:#bf360c}.pend{background:#eceff1}
.two{display:grid;grid-template-columns:1fr 1fr;gap:18px}.two td:first-child{white-space:nowrap}.spark{width:100%;height:auto}.spark text{font-size:11px;fill:#5b6b7b}.spark .v{fill:#1f3a5f;font-weight:600}
.tools{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px}.tools input{flex:1;min-width:180px;padding:8px 12px;border:1px solid #cfd8e3;border-radius:8px}.chip{border:1px solid #cfd8e3;background:#fff;border-radius:18px;padding:6px 14px;cursor:pointer}.chip.on{background:#1f3a5f;color:#fff;border-color:#1f3a5f}
.scroll{max-height:520px;overflow:auto;border-radius:8px}tbody tr:hover td{background:#eaf1f9}.py tr td:first-child{border-left:5px solid var(--a)}.foot{text-align:center;color:#7a8896;font-size:12px;padding:10px 0 34px}
button.k{font:inherit;text-align:left;border:0;border-top:4px solid var(--c);cursor:pointer;transition:transform .15s,box-shadow .15s}button.k:hover{transform:translateY(-3px);box-shadow:0 10px 26px rgba(20,40,74,.18)}
.nav{position:sticky;top:0;z-index:5;display:flex;gap:6px;background:rgba(238,242,247,.92);backdrop-filter:blur(8px);padding:10px 0;margin-bottom:14px;overflow-x:auto}
.nav button{font:inherit;border:0;background:#fff;color:#1f3a5f;padding:10px 20px;border-radius:24px;cursor:pointer;font-weight:600;box-shadow:0 1px 4px rgba(20,40,74,.1);white-space:nowrap}
.nav button.on{background:#1f3a5f;color:#fff}.nav i{font-style:normal;font-size:11px;background:#e8edf3;color:#1f3a5f;border-radius:10px;padding:1px 8px;margin-left:8px}.nav .on i{background:rgba(255,255,255,.2);color:#fff}.nav i.hot{background:#c62828;color:#fff}
.tab{display:none}.tab.on{display:block;animation:fade .2s}@keyframes fade{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
@media(max-width:820px){.kpis{grid-template-columns:repeat(2,1fr)}.two{grid-template-columns:1fr}.al{flex-wrap:wrap}}@media print{.nav{display:none}.tab{display:block!important}.tools{display:none}.hero{padding-bottom:40px}.kpis{margin-top:-20px}.scroll{max-height:none}}
"""
JS = """const tabs=[...document.querySelectorAll('.tab')],btns=[...document.querySelectorAll('.nav button')],q=document.getElementById('q'),chips=[...document.querySelectorAll('.chip')],nav=document.querySelector('.nav');let f='all';
function run(){const t=q.value.toLowerCase();document.querySelectorAll('#ch tbody tr').forEach(r=>{r.style.display=((f=='all'||r.dataset.s==f)&&r.dataset.t.includes(t))?'':'none'})}
function setF(n){f=n;chips.forEach(c=>c.classList.toggle('on',c.dataset.f==n));run()}
function show(id){if(!tabs.some(t=>t.id=='t-'+id))id='overview';tabs.forEach(t=>t.classList.toggle('on',t.id=='t-'+id));btns.forEach(b=>b.classList.toggle('on',b.dataset.tab==id));try{history.replaceState(null,'','#'+id)}catch(e){}const y=nav.offsetTop;if(scrollY>y)scrollTo(0,y)}
btns.forEach(b=>b.onclick=()=>show(b.dataset.tab));chips.forEach(c=>c.onclick=()=>setF(c.dataset.f));q.oninput=run;
document.querySelectorAll('[data-go]').forEach(k=>k.onclick=()=>{const[t,fl]=k.dataset.go.split(':');if(fl)setF(fl);show(t);nav.scrollIntoView({behavior:'smooth'})});
show((location.hash||'').slice(1)||'overview');"""
hot = cnt['Critical'] + cnt['Warning']
rep = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Apple Card Review · {period}</title><style>{CSS}</style></head><body>
<div class="hero"><div class="wrap"><span class="tag">Personal finance · Apple Card</span><h1>Apple Card Review</h1><p>{period} · refreshed {E(asof)} (Jamaica time)</p></div></div>
<div class="wrap"><div class="kpis">{kpis}</div>
<nav class="nav"><button data-tab="overview" class="on">Overview<i class="hot">{hot}</i></button><button data-tab="charges">Charges<i>{len(CH)}</i></button><button data-tab="payments">Payments<i>{len(PY)}</i></button><button data-tab="spending">Spending &amp; balance</button></nav>
<div class="tab on" id="t-overview"><section><h2>Alerts · {cnt['Critical']} critical, {cnt['Warning']} warning, {cnt['Info']} info</h2>{alerts}</section>{newsec}{vsec}
<section><h2>Charges per day</h2>{svg}</section></div>
<div class="tab" id="t-charges"><section><h2>Charges</h2><div class="tools"><input id="q" placeholder="Search merchant or category"><button class="chip on" data-f="all">All</button><button class="chip" data-f="unpaid">Unpaid</button><button class="chip" data-f="paid">Paid</button><button class="chip" data-f="pending">Pending</button></div>
<div class="scroll"><table id="ch"><thead><tr><th>Date</th><th>Merchant</th><th>Category</th><th>Amount</th><th>Status</th><th>Paid?</th><th>Date paid</th><th>Paid from</th></tr></thead><tbody>{chrow}</tbody></table></div></section></div>
<div class="tab" id="t-payments"><section><h2>Where the payments came from</h2><div class="stack">{stack}</div><table><tr><th>Paid from</th><th>Amount</th><th>#</th><th>Share</th><th></th></tr>{arow}</table></section>
<section><h2>All payments</h2><div class="scroll"><table class="py"><thead><tr><th>Date</th><th>Amount</th><th>Paid from</th><th>Likely settles</th><th>In Monarch?</th><th>Apple email</th></tr></thead><tbody>{pyrow}</tbody></table></div></section></div>
<div class="tab" id="t-spending"><div class="two"><section><h2>Where the charges went</h2><table><tr><th>Category</th><th>Charges</th><th>#</th><th>Share</th><th></th></tr>{crow}</table></section>
<section><h2>Check the math</h2><table>{recrow}</table></section></div></div>
<div class="foot">Likely settles pairs payments with charges by exact amount only. Sources: Monarch Money, your Apple Card payment emails and your review sheet.</div></div><script>{JS}</script></body></html>"""
open(os.path.join(OUT, "report.html"), "w", encoding="utf-8").write(rep)
# ================= EMAIL =================
FF = ""
def mini(pct, col, hgt=8):
    return f'<table width="100%" cellpadding="0" cellspacing="0" role="presentation"><tr><td bgcolor="#e8edf3" style="background:#e8edf3;height:{hgt}px;line-height:{hgt}px;font-size:0;border-radius:4px"><table cellpadding="0" cellspacing="0" role="presentation" width="{max(min(pct*100,100),1.5):.1f}%"><tr><td bgcolor="{col}" style="background:{col};height:{hgt}px;line-height:{hgt}px;font-size:0;border-radius:4px">&nbsp;</td></tr></table></td></tr></table>'
def sec(title, sub=""):
    return f'<tr><td style="{FF}padding:26px 28px 10px"><div style="font-size:11px;letter-spacing:1.6px;text-transform:uppercase;color:#8693a0">{sub}</div><div style="font-size:17px;font-weight:bold;color:{NAVY};padding-top:2px">{title}</div></td></tr>'
def card(inner): return f'<tr><td style="padding:0 28px">{inner}</td></tr>'
def badge(l, size=28, col=None):
    col = col or LV[l][0]; rad = 7 if l == "Warning" else size // 2
    return f'<table cellpadding="0" cellspacing="0" role="presentation"><tr><td width="{size}" height="{size}" align="center" valign="middle" bgcolor="{col}" style="background:{col};border-radius:{rad}px;color:#ffffff;font-size:{int(size*0.55)}px;font-weight:bold;line-height:{size}px;font-family:Georgia,\'Times New Roman\',serif">{IC[l]}</td></tr></table>'
SUBT = {"Critical": "needs action", "Warning": "worth a look", "Info": "no action needed"}
def tile(l):
    n = cnt[l]; col = LV[l][0] if n else "#90a4ae"
    return (f'<td width="33%" valign="top" style="padding:0 4px"><table width="100%" cellpadding="0" cellspacing="0" role="presentation" bgcolor="#ffffff" style="background:#ffffff;border-radius:10px;border-bottom:3px solid {col}"><tr><td style="padding:12px 14px 11px">'
            f'<table width="100%" cellpadding="0" cellspacing="0" role="presentation"><tr><td width="40" valign="middle">{badge(l, 30, col)}</td><td valign="middle"><div style="font-size:26px;font-weight:bold;color:{col};line-height:28px">{n}</div></td></tr>'
            f'<tr><td colspan="2" style="padding-top:9px"><div style="font-size:13px;font-weight:bold;color:#1c2733">{l}</div><div style="font-size:11px;color:#6b7a8a">{SUBT[l]}</div></td></tr></table></td></tr></table></td>')
tiles = "".join(tile(l) for l in ("Critical", "Warning", "Info"))
def vitem(ok, text):
    sym, c = ("&#10003;", "#7ee2a8") if ok else ("!", "#ffd180")
    return f'<span style="color:{c};font-weight:bold">{sym}</span>&nbsp;<span style="color:#dbe6f3">{E(text)}</span>'
vitems = [vitem(not new, "Monarch matches your sheet" if not new else f"{pl(len(new), 'transaction')} in Monarch not on your sheet")]
vitems.append(vitem(not (unm_email or unm_sheet), f"{n_email_ok} of {len(PY)} payments confirmed by Apple emails") if EC else vitem(False, "Apple payment emails could not be checked"))
vstrip = "&nbsp;&nbsp;&nbsp;&nbsp;".join(vitems)
tm = dt.datetime.strptime(asof[:16], "%Y-%m-%d %H:%M").strftime("%-I:%M %p")
KP = [("Owed now", money(owed), "Monarch balance", "#b71c1c"), ("Charges", money(tc), f"{len(CH)} transactions", NAVY), ("Payments", money(tp), f"{len(PY)} payments", SOFI),
      ("Net added", money(tc - tp), "charges less payments", "#455a64"), ("Unpaid charges", money(s(unpaid)), f"{len(unpaid)} charges", "#e65100"),
      ("Email-verified", f"{n_email_ok} of {len(PY)}" if EC else "–", "payments match Apple emails" if EC else "email check unavailable", SOFI if EC and not unm_sheet else "#e65100")]
def kcell(k):
    a, v, d, c = k
    return f'<td width="33%" valign="top" style="padding:4px"><table width="100%" cellpadding="0" cellspacing="0" role="presentation" style="border:1px solid #dbe3ec;border-top:4px solid {c}"><tr><td bgcolor="#ffffff" style="{FF}background:#ffffff;padding:12px 8px;text-align:center"><div style="font-size:10px;color:#5b6b7b;text-transform:uppercase;letter-spacing:.8px">{a}</div><div style="font-size:20px;font-weight:bold;color:{c};padding:4px 0 2px">{v}</div><div style="font-size:11px;color:#8693a0">{d}</div></td></tr></table></td>'
kgrid = f'<table width="100%" cellpadding="0" cellspacing="0" role="presentation"><tr>{"".join(kcell(k) for k in KP[:3])}</tr><tr>{"".join(kcell(k) for k in KP[3:])}</tr></table>'
def arow(a):
    l, i, t, m, ac = a; col, bgc = LV[l]
    return (f'<tr><td width="5" bgcolor="{col}" style="background:{col};font-size:0">&nbsp;</td><td bgcolor="{bgc}" style="{FF}background:{bgc};padding:12px 14px">'
            f'<table width="100%" cellpadding="0" cellspacing="0" role="presentation"><tr><td width="42" valign="top">{badge(l, 28)}</td><td valign="top"><div style="font-size:10px;font-weight:bold;letter-spacing:1px;color:{col}">{l.upper()}</div><div style="font-size:14px;font-weight:bold;color:#1c2733;padding:2px 0">{E(i)}</div>'
            f'<div style="font-size:12px;color:#4a5b6c">{E(t)}</div><div style="font-size:12px;color:#1c2733;padding-top:4px"><b>Next:</b> {E(ac)}</div></td>'
            f'<td valign="top" align="right" width="100" style="font-size:17px;font-weight:bold;color:{col};white-space:nowrap">{money(m) if m is not None else "&ndash;"}</td></tr></table></td></tr><tr><td colspan="2" height="8" style="font-size:0;line-height:8px">&nbsp;</td></tr>')
attn = f'<table width="100%" cellpadding="0" cellspacing="0" role="presentation">{"".join(arow(a) for a in A)}</table>' if A else f'<table width="100%" cellpadding="0" cellspacing="0" role="presentation"><tr><td bgcolor="#e8f5e9" style="background:#e8f5e9;padding:14px 16px;font-size:13px;color:#1b5e20"><b>&#10003; All clear.</b> Nothing needs your attention today.</td></tr></table>'
npaid = len(CH) - len(unpaid)
prog = (f'<table width="100%" cellpadding="0" cellspacing="0" role="presentation"><tr><td style="{FF}font-size:12px;color:#33475b;padding-bottom:4px">Charges marked paid <b>{npaid} of {len(CH)}</b></td><td align="right" style="{FF}font-size:12px;color:#33475b">{npaid/len(CH):.0%}</td></tr><tr><td colspan="2" style="padding-bottom:12px">{mini(npaid/len(CH), SOFI, 10)}</td></tr>'
        f'<tr><td style="{FF}font-size:12px;color:#33475b;padding-bottom:4px">Payments synced to Monarch <b>{nver} of {len(PY)}</b></td><td align="right" style="{FF}font-size:12px;color:#33475b">{nver/len(PY):.0%}</td></tr><tr><td colspan="2">{mini(nver/len(PY), ACC.HEX["blue"], 10)}</td></tr></table>')
def lrow(left, right, pct, col, sub=""):
    return (f'<tr><td style="{FF}font-size:13px;color:#1c2733;padding:7px 0 2px">{left}</td><td align="right" style="{FF}font-size:13px;color:#1c2733;font-weight:bold;padding:7px 0 2px">{right}</td><td align="right" width="52" style="{FF}font-size:11px;color:#8693a0;padding:7px 0 2px">{sub}</td></tr>'
            f'<tr><td colspan="3" style="padding-bottom:5px">{mini(pct, col, 6)}</td></tr>')
top = cats[:5]; rest = cats[5:]
crows = "".join(lrow(E(k), money(v[0]), v[0]/tc, "#3b6ea5", f"{v[0]/tc:.0%}") for k, v in top)
if rest: crows += lrow(f"Other ({len(rest)} categories)", money(sum(v[0] for _, v in rest)), sum(v[0] for _, v in rest)/tc, "#90a4b8", f"{sum(v[0] for _, v in rest)/tc:.0%}")
arows = "".join(lrow(f'<span style="color:{v[2]};font-size:15px">&#9632;</span> {E(k)}', money(v[0]), v[0]/tp, v[2], f"{v[0]/tp:.0%}") for k, v in accts)
def lst(rows): return f'<table width="100%" cellpadding="0" cellspacing="0" role="presentation">{rows}</table>'
top_unp = sorted(unpaid, key=lambda c: -c["amount"])[:6]; more = unpaid[:]; more = [c for c in unpaid if c not in top_unp]
def st(c): return '<span style="color:#607d8b;font-weight:bold;font-size:11px">PENDING</span>' if c["status"] == "Pending" else ""
rc = "".join(f'<tr><td style="{FF}font-size:13px;color:#5b6b7b;padding:8px 0;border-bottom:1px solid #e3e9f0" width="60">{fd(c["date"])}</td><td style="{FF}font-size:13px;color:#1c2733;padding:8px 0;border-bottom:1px solid #e3e9f0">{E(c["merchant"])}</td><td align="center" width="70" style="{FF}padding:8px 0;border-bottom:1px solid #e3e9f0">{st(c)}</td><td align="right" style="{FF}font-size:13px;font-weight:bold;color:#1c2733;padding:8px 0;border-bottom:1px solid #e3e9f0">{money(c["amount"])}</td></tr>' for c in top_unp)
if more: rc += f'<tr><td colspan="4" style="{FF}font-size:12px;color:#5b6b7b;padding:10px 0 0">and {len(more)} more unpaid charges ({money(s(more))}) in the attached report</td></tr>'
unpm = (sec("Largest unpaid charges", "Still to review") + card(lst(rc))) if unpaid else ""
newm = ""
if new:
    nr = "".join(f'<tr><td style="{FF}font-size:13px;color:#5b6b7b;padding:7px 0;border-bottom:1px solid #f1d9a8" width="60">{fd(x["date"])}</td><td style="{FF}font-size:13px;color:#1c2733;padding:7px 0;border-bottom:1px solid #f1d9a8">{E(x["merchant"])}</td><td align="right" style="{FF}font-size:13px;font-weight:bold;padding:7px 0;border-bottom:1px solid #f1d9a8">{money(x["amount"])}</td></tr>' for x in new[:10])
    newm = sec("New since your last review", "Not in your sheet yet") + card(f'<table width="100%" cellpadding="0" cellspacing="0" role="presentation"><tr><td bgcolor="#fff8e1" style="background:#fff8e1;padding:8px 14px;border-left:5px solid #f9a825"><table width="100%" cellpadding="0" cellspacing="0" role="presentation">{nr}</table></td></tr></table>')
LINK = D.get("editable_url")
EDIT = f', or edit your data any time on <a href="{LINK}" style="color:#1f3a5f">your editable page</a>' if LINK else ""
pre = f"{cnt['Critical']} critical, {cnt['Warning']} warning, {cnt['Info']} info. Owed {money(owed)}; {len(unpaid)} charges unpaid ({money(s(unpaid))})."
em = f"""<!doctype html><html><head><meta charset="utf-8"><meta name="color-scheme" content="light only"><meta name="supported-color-schemes" content="light only"><style>td,div{{font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif}}</style></head>
<body style="margin:0;padding:0;background:#eef2f7" bgcolor="#eef2f7"><div style="display:none;max-height:0;overflow:hidden;font-size:1px;color:#eef2f7">{pre}</div>
<table width="100%" cellpadding="0" cellspacing="0" role="presentation" bgcolor="#eef2f7"><tr><td align="center" style="padding:22px 8px">
<table width="640" cellpadding="0" cellspacing="0" role="presentation" style="max-width:640px;width:100%;background:#ffffff;border:1px solid #dbe3ec" bgcolor="#ffffff">
<tr><td bgcolor="{NAVY}" style="background:{NAVY};background-image:linear-gradient(135deg,#14284a 0%,#1f3a5f 55%,#2f6690 100%);padding:26px 24px 20px">
<table width="100%" cellpadding="0" cellspacing="0" role="presentation"><tr>
<td width="60" valign="top" style="padding-left:4px"><table cellpadding="0" cellspacing="0" role="presentation"><tr><td width="46" height="46" align="center" valign="middle" bgcolor="#3a5a86" style="background:#3a5a86;border-radius:12px;font-size:22px;line-height:46px">&#128179;</td></tr></table></td>
<td valign="top"><div style="color:#9fb6d3;font-size:11px;letter-spacing:2px;text-transform:uppercase">Personal Finance &middot; Daily Review</div><div style="color:#ffffff;font-size:28px;font-weight:bold;line-height:32px;padding-top:4px">Apple Card Review</div><div style="color:#c9d6e6;font-size:13px;padding-top:3px">{period}</div></td>
<td align="right" valign="top" style="padding-right:4px"><div style="color:#ffffff;font-size:13px;font-weight:bold;white-space:nowrap">{today.strftime('%a, %b %-d, %Y')}</div><div style="color:#9fb6d3;font-size:11px;padding-top:3px;white-space:nowrap">Updated {tm}</div></td>
</tr></table>
<div style="font-size:0;line-height:20px;height:20px">&nbsp;</div>
<table width="100%" cellpadding="0" cellspacing="0" role="presentation"><tr>{tiles}</tr></table></td></tr>
<tr><td bgcolor="#183050" style="background:#183050;padding:10px 28px;font-size:12px">{vstrip}</td></tr>
<tr><td bgcolor="#f6f8fb" style="background:#f6f8fb;padding:18px 24px">{kgrid}</td></tr>
{sec("Needs your attention", "Alerts")}{card(attn)}{newm}
{sec("Review progress", "Where you stand")}{card(prog)}
{unpm}
{sec("Where the charges went", "Top categories")}{card(lst(crows))}
{sec("Where the payments came from", "By account")}{card(lst(arows))}
<tr><td style="padding:26px 28px"><table width="100%" cellpadding="0" cellspacing="0" role="presentation"><tr><td bgcolor="#eaf1f9" style="{FF}background:#eaf1f9;border:1px solid #c9d9ec;padding:16px 18px"><div style="font-size:14px;font-weight:bold;color:{NAVY}">Full report attached</div><div style="font-size:12px;color:#33475b;padding-top:4px">Open <b>Apple-Card-Review-{today.isoformat()}.html</b> in any browser{EDIT}. Tabs: Overview &middot; Charges (search and filter) &middot; Payments &middot; Spending &amp; balance.</div></td></tr></table></td></tr>
<tr><td bgcolor="#f6f8fb" style="{FF}background:#f6f8fb;padding:14px 28px;font-size:11px;color:#7a8896;text-align:center">Sources: Monarch Money, your Apple Card payment emails and your review sheet.</td></tr>
</table></td></tr></table></body></html>"""
open(os.path.join(OUT, "email.html"), "w", encoding="utf-8").write(em)
print(subject); print("alerts", cnt, "opening", round(opening, 2), "email", n_email_ok, "/", len(PY), "unm_email", len(unm_email), "unm_sheet", len(unm_sheet))

log.info("built report, email and subject in %s (%d charges, %d payments)", OUT, len(CH), len(PY)); runlog.event("build_report", out=OUT, charges=len(CH), payments=len(PY))
