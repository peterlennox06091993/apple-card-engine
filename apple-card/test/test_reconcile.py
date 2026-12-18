import copy, datetime as dt, json, os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import reconcile as R, sheet_io as S

SAMPLE = json.load(open(os.path.join(ROOT, "data", "sample", "apple-card.sample.json")))


def base_input():
    """A consistent world built from the fictional sample: the sheet, Monarch and the emails all agree."""
    ch, py, monarch = [], [], []
    for i, c in enumerate(SAMPLE["charges"], 2):
        ch.append({"row": i, "date": c["date"], "merchant": c["merchant"], "category": c["category"], "amount": c["amount"],
                   "status": c["status"], "paid": "Paid" if c["paid"] else "Unpaid", "date_paid": None, "bank": c["bank"],
                   "account": c["account"], "call": c["call"], "note": c["note"]})
        monarch.append({"date": c["date"], "merchant": c["merchant"], "category": c["category"], "amount": -c["amount"], "pending": c["status"] == "Pending"})
    emails = []
    for i, p in enumerate(SAMPLE["payments"], 11):
        py.append({"row": i, "date": p["date"], "amount": p["amount"], "bank": p["bank"], "account": p["account"], "settles": p["settles"],
                   "in_monarch": p["in_monarch"], "call": p["call"], "note": p["note"]})
        emails.append({"date": p["date"], "amount": p["amount"]})
        if p["in_monarch"] == "Yes": monarch.append({"date": p["date"], "merchant": "Payment", "category": "Transfer", "amount": p["amount"], "pending": False})
    sc = sum(c["amount"] for c in SAMPLE["charges"]); sp = sum(p["amount"] for p in SAMPLE["payments"])
    ny = sum(p["amount"] for p in SAMPLE["payments"] if p["in_monarch"] == "Not yet")
    last = max(c["date"] for c in SAMPLE["charges"])
    return {"today": "2026-12-10", "period_start": "2026-12-01", "period_end": "2026-12-31", "opening": SAMPLE["expected_opening"],
            "owed_now": SAMPLE["owed_now"], "charges": ch, "payments": py, "monarch": monarch, "emails": emails, "email_checked": True,
            "summary": {"E6": SAMPLE["owed_now"], "B37": f"Charges, Dec 1–{int(last[-2:])}",
                        "B38": "Payments, Dec 1–" + str(max(int(p['date'][-2:]) for p in SAMPLE['payments'])), "B2": "Apple Card · December 1–10, 2026"}}


class Reconcile(unittest.TestCase):
    def test_generic_apple_label_matches_existing_row_instead_of_duplicating(self):
        i = base_input(); c = i["charges"][0]
        for m in i["monarch"]:
            if m["amount"] < 0 and abs(m["amount"]) == c["amount"] and m["date"] == c["date"]: m["merchant"] = "Apple Card, Cash, and Savings"
        out = R.reconcile(i)
        self.assertEqual(out["counts"]["charges_added"], 0, out["changes"]); self.assertEqual(out["edits"], [], out["changes"])

    def test_quiet_when_nothing_changed(self):
        out = R.reconcile(base_input())
        self.assertEqual(out["edits"], [], out["changes"])
        self.assertTrue(out["ok"], out["checks"])

    def test_new_charge_appended_unpaid_with_note(self):
        i = base_input(); i["monarch"].append({"date": "2026-12-09", "merchant": "Fresh Bakery", "category": "Groceries", "amount": -12.5, "pending": True})
        i["owed_now"] = round(i["owed_now"] + 12.5, 2); i["opening"] = SAMPLE["expected_opening"]
        out = R.reconcile(i)
        w = [e for e in out["edits"] if e["sheet"] == "Charges"]
        self.assertEqual(w[0]["topLeft"], f"A{len(i['charges']) + 2}")
        self.assertEqual(w[0]["rows"][0][1:], ["Fresh Bakery", "Groceries", "$12.50", "Pending", "Unpaid"])
        self.assertEqual(w[1]["topLeft"], f"K{len(i['charges']) + 2}"); self.assertIn("Auto-added 2026-12-10 from Monarch", w[1]["rows"][0][0])
        self.assertTrue(all(e["kind"] == "writeCells" and "op" not in e for e in out["edits"]))
        self.assertTrue(out["ok"], out["checks"])

    def test_pending_becomes_posted_and_amount_change(self):
        i = base_input(); pend = next(c for c in i["charges"] if c["status"] == "Pending")
        for m in i["monarch"]:
            if m["merchant"] == pend["merchant"] and abs(m["amount"]) == pend["amount"]: m["pending"] = False; m["amount"] = -(pend["amount"] + 1.0)
        i["owed_now"] = round(i["owed_now"] + 1.0, 2)
        out = R.reconcile(i)
        cells = {e["topLeft"]: e["rows"][0][0] for e in out["edits"] if e["sheet"] == "Charges"}
        self.assertEqual(cells[f"D{pend['row']}"], "$%.2f" % (pend["amount"] + 1.0))
        self.assertIn("Amount changed", cells[f"K{pend['row']}"])
        self.assertEqual(out["counts"]["amount_changed"], 1); self.assertEqual(out["counts"]["charges_added"], 0)

    def test_pending_posted_same_amount(self):
        i = base_input(); pend = next(c for c in i["charges"] if c["status"] == "Pending")
        for m in i["monarch"]:
            if m["merchant"] == pend["merchant"] and abs(m["amount"]) == pend["amount"]: m["pending"] = False
        out = R.reconcile(i)
        self.assertEqual([e["rows"][0][0] for e in out["edits"]], ["Posted"]); self.assertEqual(out["counts"]["status_changed"], 1)

    def test_existing_note_not_overwritten(self):
        i = base_input(); pend = next(c for c in i["charges"] if c["status"] == "Pending"); pend["note"] = "my own note"
        for m in i["monarch"]:
            if m["merchant"] == pend["merchant"] and abs(m["amount"]) == pend["amount"]: m["pending"] = False; m["amount"] = -(pend["amount"] + 2)
        out = R.reconcile(i)
        self.assertFalse(any(e["topLeft"].startswith("K") for e in out["edits"]))

    def test_user_columns_never_written_on_existing_rows(self):
        i = base_input(); i["monarch"] = [m for m in i["monarch"] if m["amount"] < 0]  # Monarch lost all payments
        i["emails"] = []; i["email_checked"] = False
        out = R.reconcile(i)
        for e in out["edits"]:
            if e["sheet"] == "Charges": self.assertNotIn(e["topLeft"][0], "FGHIJ")
            if e["sheet"] == "Payments": self.assertNotIn(e["topLeft"][0], "CDG")

    def test_same_amount_twice_matches_one_to_one(self):
        i = base_input(); c0 = i["charges"][0]
        dup = dict(c0, row=max(c["row"] for c in i["charges"]) + 1); i["charges"].append(dup)
        i["monarch"].append(dict(next(m for m in i["monarch"] if m["merchant"] == c0["merchant"])))
        i["owed_now"] = round(i["owed_now"] + c0["amount"], 2)
        out = R.reconcile(i); self.assertEqual(out["counts"]["charges_added"], 0, out["changes"])
        i["monarch"].append(dict(i["monarch"][0]))                      # a genuine third copy appears in Monarch
        out = R.reconcile(i); self.assertEqual(out["counts"]["charges_added"], 1)

    def test_new_payment_from_email_not_yet_in_monarch(self):
        i = base_input(); i["emails"].append({"date": "2026-12-10", "amount": 33.33})
        i["opening"] = SAMPLE["expected_opening"]
        out = R.reconcile(i)
        w = [e for e in out["edits"] if e["sheet"] == "Payments"]
        self.assertEqual(w[0]["rows"][0][1], "$33.33"); self.assertEqual(w[0]["rows"][0][5], "Not yet")
        self.assertEqual(w[0]["rows"][0][4], R.NO_MATCH)
        self.assertIn("from Apple email", w[1]["rows"][0][0]); self.assertEqual(out["counts"]["payments_added"], 1)

    def test_new_payment_single_match_copies_bank_account(self):
        i = base_input(); c = next(c for c in i["charges"] if c["paid"] == "Paid" and sum(1 for x in i["charges"] if x["amount"] == c["amount"]) == 1)
        i["emails"].append({"date": "2026-12-10", "amount": c["amount"]})
        out = R.reconcile(i); row = [e for e in out["edits"] if e["sheet"] == "Payments"][0]["rows"][0]
        self.assertEqual(row[2], c["bank"]); self.assertEqual(row[3], "'" + c["account"]); self.assertIn(c["merchant"], row[4])

    def test_not_yet_flips_when_monarch_posts_it(self):
        i = base_input(); ny = next(p for p in i["payments"] if p["in_monarch"] == "Not yet")
        i["monarch"].append({"date": ny["date"], "merchant": "Payment", "category": "Transfer", "amount": ny["amount"], "pending": False})
        out = R.reconcile(i); self.assertIn(("F%d" % ny["row"]), [e["topLeft"] for e in out["edits"]]); self.assertEqual(out["counts"]["synced"], 1)

    def test_check_fails_when_numbers_do_not_tie(self):
        i = base_input(); i["owed_now"] += 5
        out = R.reconcile(i); self.assertFalse(out["ok"])
        self.assertIn("Opening balance ties out", [c["name"] for c in out["checks"] if not c["ok"]])

    def test_email_without_row_is_reported_never_silently_dropped(self):
        i = base_input(); i["emails"].append({"date": "2026-12-09", "amount": 9.99})
        out = R.reconcile(i); self.assertEqual(out["counts"]["payments_added"], 1)   # added, so the check passes after the fix
        self.assertTrue(next(c for c in out["checks"] if c["name"].startswith("Every Apple email"))["ok"])

    def test_summary_labels_and_owed(self):
        i = base_input(); i["today"] = "2026-12-12"; i["owed_now"] += 0; i["summary"] = {}
        out = R.reconcile(i); addr = {e["topLeft"]: e["rows"][0][0] for e in out["edits"] if e["sheet"] == "Summary"}
        self.assertEqual(addr["B2"], "Apple Card · December 1–12, 2026"); self.assertIn("E6", addr)

    def test_period_ended_does_nothing(self):
        i = base_input(); i["today"] = "2027-01-02"
        self.assertEqual(R.reconcile(i)["edits"], [])

    def test_idempotent_after_applying(self):
        i = base_input(); i["monarch"].append({"date": "2026-12-09", "merchant": "Fresh Bakery", "category": "Groceries", "amount": -12.5, "pending": False})
        i["emails"].append({"date": "2026-12-10", "amount": 33.33}); i["owed_now"] = round(i["owed_now"] + 12.5, 2)
        a = R.reconcile(i)
        j = base_input(); j["monarch"] = i["monarch"]; j["emails"] = i["emails"]; j["owed_now"] = i["owed_now"]
        j["charges"] = a["charges_after"]; j["payments"] = a["payments_after"]
        for c in j["charges"] + j["payments"]: c["date"] = c["date"].isoformat()
        j["summary"] = {}
        b = R.reconcile(j)
        self.assertEqual([e for e in b["edits"] if e["sheet"] != "Summary"], [], b["changes"])


class SheetIO(unittest.TestCase):
    def test_cells(self):
        self.assertEqual(S.cell({"date": "2026-12-01"}), dt.date(2026, 12, 1)); self.assertEqual(S.cell({"number": 1.5, "shown": "$1.50"}), 1.5)
        self.assertEqual(S.cell("'1234"), "1234"); self.assertEqual(S.cell({"formula": "=E6", "value": {"number": 2.0}}), 2.0); self.assertIsNone(S.cell(None))

    def test_read_shape_and_roundtrip(self):
        raw = {"value": {"rows": {"1": ["Date"], "2": [{"date": "2026-12-01"}, "Apple", "Electronics", {"number": 114.91}, "Posted", "Paid", "Dec 15 · Tue", "SoFi", "'1111", "OK", None]}}}
        rows = S.charges_from_rows(S.parse_read(raw)); self.assertEqual(len(rows), 1)
        d = S.to_data_file(rows, [], 1.0, "2026-12-18 10:00", 2.0)["charges"][0]
        self.assertTrue(d["paid"]); self.assertEqual(d["date_paid"], "2026-12-15"); self.assertEqual(d["account"], "1111")

    def test_edit_uses_kind_not_op(self):
        e = S.edit_write("Charges", "A2", [[dt.date(2026, 12, 1), S.Money(3)]]); self.assertEqual(e["kind"], "writeCells"); self.assertNotIn("op", e)
        self.assertEqual(e["rows"][0], [{"date": "2026-12-01"}, "$3.00"])


if __name__ == "__main__":
    unittest.main()
