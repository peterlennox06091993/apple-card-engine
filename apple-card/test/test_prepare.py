import json, os, subprocess, sys, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SAMPLE = json.load(open(os.path.join(ROOT, "data", "sample", "apple-card.sample.json")))
def num(x): return {"number": x, "shown": "$%.2f" % x}
def d(x): return {"date": x}


def raw_from_sample(opening=1500.0, extra_monarch=(), emails_extra=(), owed=None):
    ch = {str(i): [d(c["date"]), c["merchant"], c["category"], num(c["amount"]), c["status"], "Paid" if c["paid"] else "Unpaid", None, c["bank"], "'" + c["account"] if c["account"] else None, c["call"], c["note"]]
          for i, c in enumerate(SAMPLE["charges"], 2)}
    py = {str(i): [d(p["date"]), num(p["amount"]), p["bank"], "'" + p["account"], p["settles"], p["in_monarch"], p["call"], p["note"]] for i, p in enumerate(SAMPLE["payments"], 11)}
    summ = {"2": ["Apple Card · December 1–10, 2026"], "6": [None, None, None, num(SAMPLE["owed_now"])], "44": ["Opening balance", num(opening)],
            "37": ["Charges, Dec 1–%d" % max(int(c["date"][-2:]) for c in SAMPLE["charges"])], "38": ["Payments, Dec 1–%d" % max(int(p["date"][-2:]) for p in SAMPLE["payments"])]}
    mon = [{"date": c["date"], "merchant": c["merchant"], "category": c["category"], "amount": -c["amount"], "pending": c["status"] == "Pending"} for c in SAMPLE["charges"]]
    mon += [{"date": p["date"], "merchant": "Payment", "category": "Transfer", "amount": p["amount"], "pending": False} for p in SAMPLE["payments"] if p["in_monarch"] == "Yes"]
    return {"now": "2026-12-10 09:00", "charges_read": {"value": {"rows": ch}}, "payments_read": {"value": {"rows": py}}, "summary_read": {"value": {"rows": summ}},
            "owed_now": owed if owed is not None else SAMPLE["owed_now"], "monarch": mon + list(extra_monarch),
            "emails": [{"date": p["date"], "amount": p["amount"]} for p in SAMPLE["payments"]] + list(emails_extra), "email_checked": True}


def run(raw, t):
    p = os.path.join(t, "raw.json"); json.dump(raw, open(p, "w"))
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "prepare.py"), p, "--data", os.path.join(t, "d.json"), "--reconcile", os.path.join(t, "rec.json")],
                       capture_output=True, text=True, env=dict(os.environ, APPLE_CARD_LOGDIR=t))
    return r, (json.load(open(os.path.join(t, "rec.json"))) if os.path.exists(os.path.join(t, "rec.json")) else None)


class Prepare(unittest.TestCase):
    def test_quiet_run_passes_and_writes_a_valid_data_file(self):
        with tempfile.TemporaryDirectory() as t:
            r, rec = run(raw_from_sample(), t); self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertEqual(rec["edits"], [])
            D = json.load(open(os.path.join(t, "d.json"))); self.assertEqual(len(D["charges"]), 10); self.assertEqual(D["expected_opening"], 1500.0)

    def test_new_monarch_charge_becomes_edit_and_new_activity(self):
        with tempfile.TemporaryDirectory() as t:
            m = {"date": "2026-12-10", "merchant": "Fresh Bakery", "category": "Groceries", "amount": -10.0, "pending": True}
            r, rec = run(raw_from_sample(extra_monarch=[m], owed=SAMPLE["owed_now"] + 10), t)
            self.assertEqual(r.returncode, 0, r.stdout); self.assertTrue(any(e["sheet"] == "Charges" for e in rec["edits"]))
            D = json.load(open(os.path.join(t, "d.json"))); self.assertEqual(D["new_activity"][0]["merchant"], "Fresh Bakery")

    def test_failed_check_exits_1_but_still_writes_data(self):
        with tempfile.TemporaryDirectory() as t:
            r, rec = run(raw_from_sample(owed=SAMPLE["owed_now"] + 3), t)
            self.assertEqual(r.returncode, 1); self.assertIn("FAIL", r.stdout); self.assertTrue(os.path.exists(os.path.join(t, "d.json")))

    def test_missing_opening_balance_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as t:
            raw = raw_from_sample(); raw["summary_read"]["value"]["rows"]["44"] = ["Opening balance", None]
            r, _ = run(raw, t); self.assertNotEqual(r.returncode, 0); self.assertIn("Opening balance", r.stderr + r.stdout)

if __name__ == "__main__": unittest.main()
