import json, os, subprocess, sys, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PY = sys.executable


class Period(unittest.TestCase):
    def test_new_period_rewrites_config_only_when_asked(self):
        with tempfile.TemporaryDirectory() as t:
            cfg = os.path.join(t, "review.json"); json.dump(json.load(open(os.path.join(ROOT, "config", "review.json"))), open(cfg, "w"))
            r = subprocess.run([PY, os.path.join(ROOT, "scripts", "new_period.py"), "2027-02", "--config", cfg, "--dry-run"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr); self.assertEqual(json.load(open(cfg))["periodStart"], "2026-12-01")
            r = subprocess.run([PY, os.path.join(ROOT, "scripts", "new_period.py"), "2027-02", "--config", cfg], capture_output=True, text=True)
            c = json.load(open(cfg)); self.assertEqual((c["periodStart"], c["periodEnd"], c["periodLabel"]), ("2027-02-01", "2027-02-28", "February 2027"))

    def test_builders_follow_the_configured_month(self):
        with tempfile.TemporaryDirectory() as t:
            cfg = os.path.join(t, "r.json"); c = json.load(open(os.path.join(ROOT, "config", "review.json")))
            c.update({"periodStart": "2027-01-01", "periodEnd": "2027-01-31", "periodLabel": "January 2027"}); json.dump(c, open(cfg, "w"))
            env = dict(os.environ, APPLE_CARD_CONFIG=cfg, APPLE_CARD_LOGDIR=t)
            sample = json.load(open(os.path.join(ROOT, "data", "sample", "apple-card.sample.json")))
            for x in sample["charges"] + sample["payments"] + sample["email_payments"]: x["date"] = x["date"].replace("2026-12", "2027-01")
            for x in sample["charges"]:
                if x["date_paid"]: x["date_paid"] = x["date_paid"].replace("2026-12", "2027-01")
            sample["as_of"] = "2027-01-10 09:00"; d = os.path.join(t, "d.json"); json.dump(sample, open(d, "w"))
            r = subprocess.run([PY, os.path.join(ROOT, "scripts", "build_app.py"), d, os.path.join(t, "app.html")], env=env, capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr)
            html = open(os.path.join(t, "app.html")).read()
            self.assertIn("January", html); self.assertNotIn("December", html); self.assertNotIn("Dec ", html); self.assertIn("new Date(2027,0,d)", html)
            r = subprocess.run([PY, os.path.join(ROOT, "scripts", "build_xlsx.py"), d, os.path.join(t, "x.xlsx"), "--no-recalc"], env=env, capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr)
            import openpyxl
            wb = openpyxl.load_workbook(os.path.join(t, "x.xlsx")); txt = " ".join(str(c.value) for ws in wb for row in ws.iter_rows() for c in row if c.value is not None)
            self.assertIn("January", txt); self.assertNotIn("December", txt); self.assertNotIn("Dec 1", txt)


if __name__ == "__main__": unittest.main()
