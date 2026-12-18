import json, os, re, subprocess, sys, tempfile, unittest, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SAMPLE = os.path.join(ROOT, "data", "sample", "apple-card.sample.json")
run = lambda *a: subprocess.run([sys.executable, *a], capture_output=True, text=True, check=True, cwd=ROOT)

import datetime as dt
def health(data, live=None, out=None):
    cmd = [sys.executable, "-W", "ignore", "scripts/health_check.py", "--skip-tests", "--data", data, "--out", out] + (["--live", live] if live else [])
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, env={**os.environ, "APPLE_CARD_LOGDIR": out + "-logs"})
    return r.returncode, r.stdout, json.load(open(os.path.join(out, "health.json")))

def fresh_copy(t, mutate=None):
    d = json.load(open(SAMPLE))
    d["as_of"] = (dt.datetime.now(dt.timezone(dt.timedelta(hours=-5))) - dt.timedelta(hours=1)).strftime("%Y-%m-%d %H:%M")
    d["email_checked"] = True
    d["email_payments"] = [{"date": p["date"], "amount": p["amount"]} for p in d["payments"]]
    if mutate: mutate(d)
    path = os.path.join(t, "data.json"); json.dump(d, open(path, "w")); return path

class AppleCard(unittest.TestCase):
    def test_sample_ties_out(self):
        d = json.load(open(SAMPLE))
        tc = sum(c["amount"] for c in d["charges"]); tp = sum(p["amount"] for p in d["payments"])
        ny = sum(p["amount"] for p in d["payments"] if p["in_monarch"] == "Not yet")
        self.assertAlmostEqual(d["owed_now"] - tc + tp - ny, d["expected_opening"], places=2)

    def test_report_and_email(self):
        with tempfile.TemporaryDirectory() as t:
            r = run("scripts/build_report.py", SAMPLE, t)
            for f in ("report.html", "email.html", "subject.txt"): self.assertTrue(os.path.getsize(os.path.join(t, f)) > 20, f)
            self.assertIn("Apple Card Daily Review", open(os.path.join(t, "subject.txt")).read())
            self.assertNotIn("Balance does not tie out", open(os.path.join(t, "email.html")).read())

    def test_balance_warning_when_off(self):
        d = json.load(open(SAMPLE)); d["owed_now"] += 5
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "d.json"); json.dump(d, open(p, "w")); run("scripts/build_report.py", p, t)
            self.assertIn("Balance does not tie out", open(os.path.join(t, "email.html")).read())

    def test_xlsx_layout(self):
        from openpyxl import load_workbook
        with tempfile.TemporaryDirectory() as t:
            out = os.path.join(t, "x.xlsx"); run("scripts/build_xlsx.py", SAMPLE, out, "--no-recalc")
            wb = load_workbook(out)
            self.assertEqual(wb.sheetnames, ["Summary", "Charges", "Payments", "Alerts", "Lists"])
            self.assertEqual(wb["Lists"].sheet_state, "hidden")
            self.assertEqual(wb["Charges"].freeze_panes, "A2")
            self.assertEqual(wb["Charges"]["B2"].value, "Corner Market")
            self.assertTrue(len(wb["Charges"].data_validations.dataValidation) >= 5)

    def test_xlsx_recalculated_when_libreoffice_exists(self):
        if not (shutil.which("soffice") or shutil.which("libreoffice")): self.skipTest("LibreOffice not installed")
        from openpyxl import load_workbook
        with tempfile.TemporaryDirectory() as t:
            out = os.path.join(t, "x.xlsx"); run("scripts/build_xlsx.py", SAMPLE, out)
            v = load_workbook(out, data_only=True)["Summary"]
            self.assertAlmostEqual(v["B6"].value, 454.44, places=2)  # charges total of the sample
            row = next(r for r in range(1, 80) if v.cell(r, 2).value == "Implied owed on Dec 1")
            self.assertAlmostEqual(v.cell(row, 3).value, 1500.00, places=2)  # implied opening balance

    def test_seed_documents(self):
        with tempfile.TemporaryDirectory() as t:
            run("scripts/seed_app.py", SAMPLE, t)
            self.assertEqual(sum(len(b) for b in json.load(open(os.path.join(t, "manifest.json")))), 10 + 3 + 1)

    def test_no_real_data_tracked(self):
        try: files = subprocess.run(["git", "ls-files"], capture_output=True, text=True, check=True, cwd=ROOT).stdout.split("\n")
        except Exception: self.skipTest("not a git checkout")
        bad = [f for f in files if f.startswith(("apple-card/data/apple-card.json", "apple-card/out/")) or f.endswith(".xlsx")]
        self.assertEqual(bad, [])



    def test_health_all_good(self):
        with tempfile.TemporaryDirectory() as t:
            code, out, h = health(fresh_copy(t), out=os.path.join(t, "h"))
            self.assertEqual(code, 0, out); self.assertEqual(h["status"], "ok")
            self.assertFalse(os.path.exists(os.path.join(t, "h", "email.html")))  # no email when healthy

    def test_health_catches_tie_out_stale_and_missing_email(self):
        with tempfile.TemporaryDirectory() as t:
            def bad(d):
                d["owed_now"] += 5
                d["as_of"] = "2026-12-01 09:00"
                d["email_payments"] = d["email_payments"][:-1]
            code, out, h = health(fresh_copy(t, bad), out=os.path.join(t, "h"))
            ids = {f["id"] for f in h["findings"] if f["level"] in ("critical", "warning")}
            self.assertEqual(code, 2, out)
            self.assertTrue({"tie_out", "data_fresh", "email_match"} <= ids, ids)
            self.assertIn("Do this", open(os.path.join(t, "h", "email.html")).read())

    def test_health_live_failures_raise_alerts(self):
        with tempfile.TemporaryDirectory() as t:
            live = os.path.join(t, "live.json")
            json.dump({"sheet_read": {"ok": True}, "monarch_read": {"ok": False, "detail": "401 expired"}, "hotmail_read": {"ok": True},
                       "gmail_sent": {"ok": False, "detail": "no email today"},
                       "tasks": [{"name": "Email task", "enabled": True, "last_status": "FAILED", "hours_since_last_run": 3}]}, open(live, "w"))
            code, out, h = health(fresh_copy(t), live, os.path.join(t, "h"))
            self.assertEqual(code, 2)
            crit = {f["id"] for f in h["findings"] if f["level"] == "critical"}
            self.assertTrue({"monarch_read", "gmail_sent", "task"} <= crit, crit)
            self.assertIn("401 expired", open(os.path.join(t, "h", "email.html")).read())

    def test_scripts_log_and_fail_cleanly(self):
        with tempfile.TemporaryDirectory() as t:
            r = subprocess.run([sys.executable, "scripts/build_report.py", os.path.join(t, "nope.json"), t], capture_output=True, text=True, cwd=ROOT, env={**os.environ, "APPLE_CARD_LOGDIR": t})
            self.assertEqual(r.returncode, 1)
            self.assertIn("build_report failed", r.stderr); self.assertNotIn("Traceback", r.stderr)
            self.assertIn("FileNotFoundError", open(os.path.join(t, "run.log")).read())

    def test_guide_builds_without_real_data(self):
        with tempfile.TemporaryDirectory() as t:
            shutil.copytree(ROOT, os.path.join(t, "apple-card"), ignore=shutil.ignore_patterns("data", "out", "logs", "health", "__pycache__"))
            r = subprocess.run([sys.executable, "scripts/build_guide.py", "--no-pdf"], capture_output=True, text=True, cwd=os.path.join(t, "apple-card"), env={**os.environ, "APPLE_CARD_LOGDIR": t})
            self.assertEqual(r.returncode, 0, r.stderr)
            g = open(os.path.join(t, "apple-card", "docs", "guide.html")).read()
            self.assertIn("How accuracy is protected", g)
            self.assertIsNone(re.search(r"[\w.+-]+@(?!example\.com)[\w-]+\.[a-z]{2,}", g), "an email address is in the guide")

if __name__ == "__main__": unittest.main()