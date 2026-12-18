#!/usr/bin/env python3
"""Apple Card review: health check.

Usage:
  health_check.py [--data data/apple-card.json] [--live data/live.json] [--out health] [--skip-tests] [--always] [--heartbeat]

Offline checks (no network): files, config, unit tests, data shape, tie-out, Apple-email match, report and workbook builds,
and that no real data is tracked by git. Live checks come from --live, a JSON file the scheduled health task fills in from
the connectors (see prompts/HEALTH_CHECK.md).

Writes OUT/health.json, OUT/subject.txt and, when something needs attention (or --always), OUT/email.html.
Exit code: 0 all good, 1 warnings, 2 critical.
"""
import json, os, re, subprocess, sys, tempfile, html, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import runlog
log = runlog.install_excepthook("health_check")
E = html.escape
ROOT = runlog.ROOT
_TZ = dt.timezone(dt.timedelta(hours=-5))  # America/Jamaica has no DST
TODAY = dt.datetime.fromisoformat(os.environ["APPLE_CARD_NOW"]).replace(tzinfo=_TZ) if os.environ.get("APPLE_CARD_NOW") else dt.datetime.now(_TZ)   # the override is for rehearsals only

REQUIRED = ["README.md", "requirements.txt", "app/index.template.html", "config/review.json", "docs/WORKFLOW.md", "docs/DATA.md",
            "docs/workflow.svg", "docs/guide.html", "docs/guide.pdf", "prompts/DAILY_UPDATE.md", "prompts/DAILY_EMAIL.md", "prompts/HEALTH_CHECK.md",
            "scripts/build_report.py", "scripts/build_xlsx.py", "scripts/seed_app.py", "scripts/runlog.py", "scripts/alert_email.py", "docs/STANDARDS.md", "prompts/START_FAILURE_TEMPLATE.html", "scripts/prepare.py", "scripts/run_log.py", "scripts/accounts.py", "scripts/period.py", "scripts/new_period.py", "scripts/build_app.py", "scripts/validate.py", "scripts/reconcile.py", "scripts/sheet_io.py", "scripts/analysis.py", "docs/apple-card.schema.json", "test/test_apple_card.py"]
FIX = {  # what to do when a check fails
    "files": "Pull the repo again (git pull) or restore the missing file from GitHub.",
    "config": "Open config/review.json and fix the JSON or the missing key.",
    "tests": "Run python3 -m unittest discover -s test -v in apple-card/ and read the first failure.",
    "data_file": "Run the daily email task once by hand; it writes data/apple-card.json.",
    "schema": "The data file has a field the builders cannot read. The message names the field; fix it in the sheet (usually a typo in a dropdown column) and re-run.",
    "data_fresh": "The daily email task did not refresh the data. Check the scheduled task runs and re-run it.",
    "tie_out": "The sheet and Monarch disagree. Compare Charges and Payments rows with Monarch and the Apple emails; a missing or changed row is the usual cause.",
    "rows": "Open the listed rows in the sheet and fix the value or dropdown.",
    "email_match": "A payment has no Apple email. Check the Hotmail search, or whether the payment was real.",
    "email_checked": "The Hotmail search failed on the last run. Check the Microsoft 365 connection.",
    "build_report": "Run scripts/build_report.py by hand on the data file and read logs/run.log.",
    "build_xlsx": "Run scripts/build_xlsx.py by hand with --no-recalc and read logs/run.log.",
    "privacy": "Remove the file from git (git rm --cached) and add its path to .gitignore. Rotate nothing, but do not push until it is gone.",
    "sheet_read": "Open the sheet and check that it still exists and is shared with the connector. Re-run the 07:43 task.",
    "monarch_read": "Reconnect Monarch (Settings, Connectors). Then check that the Apple Card account still syncs in Monarch.",
    "hotmail_read": "Reconnect Microsoft 365 (Settings, Connectors).",
    "gmail_sent": "The 08:17 email was not found in Sent. Check Gmail connection and run the email task by hand.",
    "task": "Open the scheduled task, look at the last run, and run it by hand.",
    "artifact": "Open the artifact link; if it is gone, republish it from the repo (app/index.html) or the report build.",
    "accuracy": "Read the listed differences; the 07:43 task fixes most on its next run, otherwise correct the sheet by hand.",
}
findings = []


def add(cid, level, component, checked, found, fix_key=None):
    findings.append({"id": cid, "level": level, "component": component, "checked": checked, "found": found,
                     "fix": FIX.get(fix_key or cid, "")})
    getattr(log, "info" if level in ("ok", "info") else "warning")("%s [%s] %s: %s", component, level, checked, found)


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, **kw)


def load(path):
    with open(path if os.path.isabs(path) else os.path.join(ROOT, path)) as f:
        return json.load(f)


def parse_args(a):
    o = {"data": "data/apple-card.json", "live": None, "out": "health", "skip_tests": "--skip-tests" in a, "always": "--always" in a or "--heartbeat" in a, "heartbeat": "--heartbeat" in a}
    for k in ("data", "live", "out"):
        if f"--{k}" in a:
            o[k] = a[a.index(f"--{k}") + 1]
    return o


def check_files():
    miss = [p for p in REQUIRED if not os.path.exists(os.path.join(ROOT, p))]
    add("files", "critical" if miss else "ok", "Repo", f"{len(REQUIRED)} required files", ("missing: " + ", ".join(miss)) if miss else "all present")


def check_config():
    try:
        c = load("config/review.json")
        need = ["emailTo", "timezone", "periodEnd", "monarchAccountId", "appleEmailSender", "sheet", "scheduledTasks"]
        miss = [k for k in need if k not in c]
        to = str(c.get("emailTo", ""))
        bad = [] if re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", to) else ["emailTo is not an email address"]
        if to.endswith("@example.com") and not os.environ.get("APPLE_CARD_PLACEHOLDER_OK"): bad.append("config is still the placeholder: write the private config into config/review.json first")
        problems = miss + bad
        add("config", "critical" if problems else "ok", "Config", "config/review.json keys and recipient", "; ".join(map(str, problems)) or "valid")
        return c
    except Exception as e:
        add("config", "critical", "Config", "config/review.json parses", f"{type(e).__name__}: {e}")
        return {}


def check_tests():
    r = run([sys.executable, "-W", "ignore", "-m", "unittest", "discover", "-s", "test"], timeout=300)
    tail = (r.stderr.strip().splitlines() or ["no output"])[-1]
    add("tests", "ok" if r.returncode == 0 else "critical", "Code", "unit tests", tail)


def money(x):
    return round(float(x), 2)


def check_data(path, period_end):
    full = path if os.path.isabs(path) else os.path.join(ROOT, path)
    if not os.path.exists(full):
        add("data_file", "warning", "Data", "data/apple-card.json exists", "not found (normal on a fresh machine; the email task creates it)")
        return None
    try:
        D = load(path)
        CH, PY = D["charges"], D["payments"]
    except Exception as e:
        add("data_file", "critical", "Data", "data file parses", f"{type(e).__name__}: {e}")
        return None
    add("data_file", "ok", "Data", "data file parses", f"{len(CH)} charges, {len(PY)} payments")
    import validate
    try:
        sp = validate.check(D)
    except Exception as e:
        sp = [f"schema check could not run: {type(e).__name__}: {e}"]
    add("schema", "critical" if sp else "ok", "Data", "data file matches docs/apple-card.schema.json", "; ".join(sp[:5]) if sp else "valid")
    # freshness
    try:
        asof = dt.datetime.strptime(D["as_of"][:16], "%Y-%m-%d %H:%M").replace(tzinfo=TODAY.tzinfo)
        age = (TODAY - asof).total_seconds() / 3600
        active = TODAY.date().isoformat() <= period_end
        lvl = "ok" if (age <= 36 or not active) else ("warning" if age <= 60 else "critical")
        add("data_fresh", lvl, "Data", "data refreshed in the last 36 hours", f"as of {D['as_of']} ({age:.0f} h ago)" + ("" if active else "; review period ended"))
    except Exception as e:
        add("data_fresh", "warning", "Data", "as_of timestamp", f"unreadable: {e}")
    # tie-out
    if "expected_opening" in D:
        notyet = sum(p["amount"] for p in PY if p["in_monarch"] == "Not yet")
        implied = money(D["owed_now"] - sum(c["amount"] for c in CH) + sum(p["amount"] for p in PY) - notyet)
        diff = money(implied - D["expected_opening"])
        add("tie_out", "ok" if abs(diff) <= 0.01 else "critical", "Accuracy", "implied opening balance equals the expected one", f"implied ${implied:,.2f}, expected ${D['expected_opening']:,.2f}, difference ${diff:,.2f}")
    na = D.get("new_activity") or []
    if na:
        old = [a for a in na if str(a.get("date", ""))[:10] < TODAY.date().isoformat()]
        add("accuracy", "warning" if old else "info", "Accuracy", "every Monarch charge and payment is in the sheet",
            f"{len(na)} not in the sheet: " + ", ".join(f"{a.get('merchant')} ${float(a.get('amount', 0)):,.2f} ({a.get('date')})" for a in na[:6]) + ("" if old else " (all from today; the 07:43 task adds them tomorrow)"))
    # row sanity
    bad = []
    for i, c in enumerate(CH, 2):
        if c.get("status") not in ("Posted", "Pending"): bad.append(f"Charges row {i}: status {c.get('status')!r}")
        if c.get("paid") and not c.get("date_paid"): bad.append(f"Charges row {i}: Paid without a date")
        if c.get("paid") and not (c.get("bank") and c.get("account")): bad.append(f"Charges row {i}: Paid without bank or account")
        if not isinstance(c.get("amount"), (int, float)) or c["amount"] <= 0: bad.append(f"Charges row {i}: amount {c.get('amount')!r}")
    for i, p in enumerate(PY, 11):
        if p.get("in_monarch") not in ("Yes", "Not yet"): bad.append(f"Payments row {i}: In Monarch? {p.get('in_monarch')!r}")
        if not isinstance(p.get("amount"), (int, float)) or p["amount"] <= 0: bad.append(f"Payments row {i}: amount {p.get('amount')!r}")
        if not p.get("bank"): bad.append(f"Payments row {i}: no bank")
    add("rows", "warning" if bad else "ok", "Sheet rows", "statuses, amounts, paid rows have date, bank and account", "; ".join(bad[:8]) + (f" (+{len(bad)-8} more)" if len(bad) > 8 else "") if bad else "all rows valid")
    # Apple emails
    if not D.get("email_checked"):
        add("email_checked", "warning", "Apple emails", "Hotmail search worked on the last run", "search failed or did not run")
    else:
        pool = [money(e["amount"]) for e in D.get("email_payments", [])]
        missing = []
        for p in PY:
            if money(p["amount"]) in pool: pool.remove(money(p["amount"]))
            else: missing.append(f"${p['amount']:,.2f} on {p['date']}")
        extra = [f"${a:,.2f}" for a in pool]
        lvl = "ok" if not missing and not extra else "warning"
        add("email_match", lvl, "Apple emails", "every payment row has an Apple email and the reverse",
            "all matched" if lvl == "ok" else f"rows without email: {', '.join(missing) or 'none'}; emails without row: {', '.join(extra) or 'none'}")
    return D


def check_builds(data_path, D):
    src = data_path if D is not None else "data/sample/apple-card.sample.json"
    label = "your data" if D is not None else "the sample"
    with tempfile.TemporaryDirectory() as t:
        r = run([sys.executable, "scripts/build_report.py", src, t], timeout=120)
        ok = r.returncode == 0 and all(os.path.getsize(os.path.join(t, f)) > 20 for f in ("report.html", "email.html", "subject.txt")) if r.returncode == 0 else False
        add("build_report", "ok" if ok else "critical", "Report", f"report and email build from {label}", "built" if ok else (r.stderr.strip().splitlines() or ["failed"])[-1])
        r = run([sys.executable, "scripts/build_xlsx.py", src, os.path.join(t, "x.xlsx"), "--no-recalc"], timeout=120)
        ok = r.returncode == 0 and os.path.exists(os.path.join(t, "x.xlsx"))
        add("build_xlsx", "ok" if ok else "critical", "Workbook", f"Excel workbook builds from {label}", "built" if ok else (r.stderr.strip().splitlines() or ["failed"])[-1])


def check_privacy():
    r = run(["git", "ls-files"])
    if r.returncode != 0:
        add("privacy", "info", "Privacy", "git tracks no real data", "not a git checkout, skipped"); return
    bad = [l for l in r.stdout.splitlines() if l.startswith(("apple-card/out/", "apple-card/data/apple-card", "apple-card/logs/", "apple-card/health/", "apple-card/data/live")) or l.endswith(".xlsx") or l.startswith("data/snapshot")]
    add("privacy", "critical" if bad else "ok", "Privacy", "git tracks no real data or outputs", ("tracked: " + ", ".join(bad)) if bad else "nothing private is tracked")


def check_live(path):
    if not path:
        add("live", "info", "Live checks", "connector checks", "not run (no --live file)"); return
    try:
        L = load(path)
    except Exception as e:
        add("live", "critical", "Live checks", "live file parses", f"{type(e).__name__}: {e}"); return
    for key, comp, what in (("sheet_read", "Review sheet", "sheet can be read"), ("monarch_read", "Monarch", "Apple Card balance and transactions can be read"),
                            ("hotmail_read", "Hotmail", "Apple payment emails can be searched"), ("gmail_sent", "Gmail", "today's review email is in Sent")):
        v = L.get(key)
        if v is None: add(key, "warning", comp, what, "not checked")
        else: add(key, "ok" if v.get("ok") else "critical", comp, what, v.get("detail", "ok" if v.get("ok") else "failed"))
    for t in L.get("tasks", []):
        age = t.get("hours_since_last_run")
        stale = age is None or age > t.get("max_hours", 26)
        okk = t.get("enabled", True) and t.get("last_status") == "SUCCEEDED" and not stale
        add("task", "ok" if okk else "critical", "Scheduled task", f"{t['name']} ran in the last {t.get('max_hours', 26)} h and succeeded",
            f"status {t.get('last_status')}, last run {age if age is None else round(age, 1)} h ago, enabled {t.get('enabled', True)}")
    for a in L.get("artifacts", []):
        add("artifact", "ok" if a.get("ok") else "warning", "Artifact", f"{a['name']} opens", a.get("detail", "ok" if a.get("ok") else "not found"))
    acc = L.get("accuracy")
    if acc:
        probs = []
        if acc.get("charges_in_monarch_not_in_sheet"): probs.append("Monarch charges missing from the sheet: " + ", ".join(acc["charges_in_monarch_not_in_sheet"]))
        if acc.get("emails_without_payment_row"): probs.append("Apple emails without a payment row: " + ", ".join(acc["emails_without_payment_row"]))
        if acc.get("balance_diff") not in (None, 0) and abs(acc["balance_diff"]) > 0.01: probs.append(f"balance off by ${acc['balance_diff']:,.2f}")
        add("accuracy", "warning" if probs else "ok", "Accuracy", "sheet agrees with Monarch and Apple emails", "; ".join(probs) or "no differences")


COL = {"critical": ("#b71c1c", "#ffebee", "Critical"), "warning": ("#e65100", "#fff3e0", "Warning"), "info": ("#1565c0", "#e3f2fd", "Info"), "ok": ("#2e7d32", "#e8f5e9", "OK")}


def render(summary):
    """The health email, built with the shared alert kit (scripts/alert_email.py), the project's email standard."""
    import alert_email as AE
    n = {k: sum(1 for f in findings if f["level"] == k) for k in COL}
    top = "critical" if n["critical"] else "warning" if n["warning"] else "ok"
    head = {"critical": "Something is wrong", "warning": "Needs a look", "ok": "All checks passed"}[top]
    bad = [f for f in findings if f["level"] != "ok"]
    spec = {"eyebrow": "Apple Card review · health check", "severity": top, "headline": head, "when": TODAY.strftime("%a %b %d · %H:%M") + " Jamaica",
            "summary": {"critical": "A part of the review is broken. The findings below say what was checked, what was found and what to do.",
                        "warning": "Everything still runs, but something needs a look before it becomes a problem.",
                        "ok": "Every component was checked and is healthy."}[top],
            "stats": [["Critical", n["critical"], "needs action", "critical"], ["Warning", n["warning"], "worth a look", "warning"], ["Passed", n["ok"], "checks", "ok"]],
            "findings": [{"level": f["level"], "component": f["component"], "checked": f["checked"], "found": str(f["found"]), "fix": f["fix"] if f["level"] in ("critical", "warning") else None} for f in bad],
            "passed": sorted({f["component"] for f in findings if f["level"] == "ok"}),
            "footer": "Nothing was changed by this check. Logs: apple-card/logs/run.log on your machine; scheduled runs keep their log in the task run history."}
    out = AE.render(spec)
    return top, out["html"]


def main():
    o = parse_args(sys.argv[1:])
    check_files()
    cfg = check_config()
    if not o["skip_tests"]: check_tests()
    D = check_data(o["data"], cfg.get("periodEnd", "9999-12-31"))
    check_builds(o["data"], D)
    check_privacy()
    check_live(o["live"])
    top, email = render(None)
    out = o["out"] if os.path.isabs(o["out"]) else os.path.join(ROOT, o["out"]); os.makedirs(out, exist_ok=True)
    nc = sum(f["level"] == "critical" for f in findings); nw = sum(f["level"] == "warning" for f in findings)
    subject = {"critical": f"Apple Card review: {nc} critical problem{'s' if nc != 1 else ''} found", "warning": f"Apple Card review: {nw} warning{'s' if nw != 1 else ''} to look at", "ok": "Apple Card review: weekly heartbeat, all checks passed" if o["heartbeat"] else "Apple Card review: all checks passed"}[top]
    json.dump({"when": TODAY.isoformat(), "status": top, "findings": findings}, open(os.path.join(out, "health.json"), "w"), indent=2)
    open(os.path.join(out, "subject.txt"), "w").write(subject)
    if top != "ok" or o["always"]: open(os.path.join(out, "email.html"), "w").write(email)
    runlog.event("health_check", status=top, critical=nc, warning=nw)
    print(f"{subject} (details: {os.path.join(out, 'health.json')})")
    for f in findings:
        if f["level"] in ("critical", "warning"): print(f"  [{f['level']}] {f['component']}: {f['found']}")
    sys.exit({"ok": 0, "warning": 1, "critical": 2}[top])


if __name__ == "__main__":
    main()
