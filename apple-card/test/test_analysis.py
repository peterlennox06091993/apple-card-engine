import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.join(ROOT, "scripts"))
import analysis as A

def ch(d, m, a, **k): return {"date": d, "merchant": m, "category": "x", "amount": a, "status": "Posted", "paid": False, "date_paid": None, "bank": None, "account": None, "call": None, "note": None, **k}
def py(d, a, s="No single charge matches"): return {"date": d, "amount": a, "bank": "B", "account": "1", "settles": s, "in_monarch": "Yes", "call": None, "note": None}
def D(c, p=()): return {"owed_now": 100.0, "charges": list(c), "payments": list(p)}
def items(r): return {a[1]: a for a in r["alerts"]}


class Analysis(unittest.TestCase):
    def test_duplicate_flagged_unless_ok(self):
        c = [ch("2026-12-01", "Shop", 10.0), ch("2026-12-02", "Shop", 10.0)]
        self.assertIn("Possible duplicate charges", items(A.analyze(D(c), "2026-12-05")))
        c = [ch("2026-12-01", "Shop", 10.0, call="OK"), ch("2026-12-02", "Shop", 10.0, call="OK")]
        self.assertNotIn("Possible duplicate charges", items(A.analyze(D(c), "2026-12-05")))

    def test_far_apart_not_duplicate(self):
        c = [ch("2026-12-01", "Shop", 10.0), ch("2026-12-20", "Shop", 10.0)]
        self.assertNotIn("Possible duplicate charges", items(A.analyze(D(c), "2026-12-21")))

    def test_large_stale_old(self):
        c = [ch("2026-12-01", "Big", 300.0, status="Pending")]
        r = items(A.analyze(D(c), "2026-12-20"))
        for k in ("Large charges", "Pending for too long", "Charges unpaid for a while"): self.assertIn(k, r)

    def test_nothing_critical_ever(self):
        c = [ch("2026-12-01", "Big", 300.0, status="Pending"), ch("2026-12-02", "Big", 300.0)]
        self.assertTrue(all(a[0] in ("Warning", "Info") for a in A.analyze(D(c), "2026-12-30")["alerts"]))

    def test_subset_suggestion(self):
        c = [ch("2026-12-01", "A", 10.0), ch("2026-12-02", "B", 15.5), ch("2026-12-03", "C", 99.0)]
        r = A.analyze(D(c, [py("2026-12-05", 25.5)]), "2026-12-06")
        self.assertEqual(len(r["suggestions"]), 1); self.assertIn("A $10.00", r["suggestions"][0]["text"]); self.assertIn("B $15.50", r["suggestions"][0]["text"])

    def test_mark_paid_suggestion_and_no_change(self):
        c = [ch("2026-12-01", "Shop", 10.0)]
        r = A.analyze(D(c, [py("2026-12-05", 10.0, "Shop · 12/01")]), "2026-12-06")
        self.assertEqual(r["suggestions"][0]["kind"], "mark-paid"); self.assertEqual(c[0]["paid"], False)

    def test_due_date(self):
        r = items(A.analyze(D([]), "2026-12-26", {"paymentDueDay": 28}))
        self.assertIn("Payment due soon", r)
        self.assertNotIn("Payment due soon", items(A.analyze(D([]), "2026-12-10", {"paymentDueDay": 28})))

if __name__ == "__main__": unittest.main()
