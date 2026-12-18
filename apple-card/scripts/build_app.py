#!/usr/bin/env python3
"""Fill app/index.template.html with the paying accounts found in the data file.

Usage: build_app.py data.json OUT.html
The template carries no account numbers; the real page is built from your private data and is not committed.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import runlog, accounts as ACC
log = runlog.install_excepthook("build_app")
D = json.load(open(sys.argv[1])); OUT = sys.argv[2]
tpl = open(os.path.join(runlog.ROOT, "app", "index.template.html")).read()
S = ACC.slots(D)
lst = [{"bank": s["bank"], "ending": s["ending"], "label": s["label"].replace(" · ", " · ending ") if s["ending"] else s["label"]} for s in S]
css = "\n".join(f".c-{s['ending']}{{background:var(--{s['hue']})!important;color:var(--{s['hue']}-ink)}}" for s in S if s["ending"])
html = (tpl.replace("/*ACCT_CSS*/", css).replace('/*ACCTS*/["n/a"]', json.dumps(ACC.endings(D)))
           .replace("/*ACCT_LIST*/[]", json.dumps(lst)))
import period as PER
P = PER.period_for(D)
_sh = P["cfg"].get("sheet", {}) if isinstance(P, dict) and "cfg" in P else {}
html = html.replace("/*SHEET_NODE*/", _sh.get("nodeId", "")).replace("/*SHEET_DOC*/", _sh.get("docId", ""))
if (P["month"], P["year"]) != ("December", 2026):               # the page source is written for December 2026
    html = (html.replace("December", P["month"]).replace('"Dec "', '"%s "' % P["abbr"]).replace("Dec 1", P["abbr"] + " 1")
                .replace("new Date(2026,11,d)", "new Date(%d,%d,d)" % (P["year"], P["start"].month - 1)).replace("2026", str(P["year"]))
                .replace("d<=31", "d<=%d" % len(P["days"])))
assert "/*ACCT" not in html, "placeholder left in page"
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True); open(OUT, "w").write(html)
log.info("built page %s with %d accounts", OUT, len(S))
