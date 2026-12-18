import copy, json, os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.join(ROOT, "scripts"))
import accounts as ACC, validate as V, period as PER
SAMPLE = json.load(open(os.path.join(ROOT, "data", "sample", "apple-card.sample.json")))


class Accounts(unittest.TestCase):
    def test_slots_follow_first_payment_and_hues_by_bank(self):
        S = ACC.slots(SAMPLE); self.assertTrue(S); self.assertEqual(len({(s["bank"], s["ending"]) for s in S}), len(S))
        sofi = [s for s in S if s["bank"] == "SoFi"]; self.assertTrue(all(s["hue"] == "green" for s in sofi[:1]))
        co = [s["hue"] for s in S if s["bank"] == "Capital One"]; self.assertEqual(co[:2], ["blue", "purple"][:len(co)])

    def test_dropdown_lists_come_from_data(self):
        e = ACC.endings(SAMPLE); self.assertEqual(e[-1], "n/a"); self.assertIn("1111", e); self.assertIn("SoFi", ACC.banks(SAMPLE))

    def test_too_many_accounts_is_a_clear_error(self):
        D = copy.deepcopy(SAMPLE)
        for i in range(6): D["payments"].append(dict(D["payments"][0], bank="Other Bank", account=str(5000 + i), date="2026-12-%02d" % (10 + i)))
        with self.assertRaises(ValueError): ACC.slots(D)

    def test_color_for_unknown_is_gray(self):
        self.assertEqual(ACC.color_for(SAMPLE, "Nowhere", "9999"), ACC.HEX["gray"])


class Validate(unittest.TestCase):
    def test_sample_is_valid(self): self.assertEqual(V.check(SAMPLE), [])

    def test_bad_status_and_amount_reported_with_path(self):
        D = copy.deepcopy(SAMPLE); D["charges"][0]["status"] = "Posting"; D["payments"][0]["amount"] = -5
        p = V.check(D); self.assertTrue(any(x.startswith("charges/0/status") for x in p)); self.assertTrue(any(x.startswith("payments/0/amount") for x in p))
        with self.assertRaises(ValueError): V.require(D)

    def test_missing_required_field(self):
        D = copy.deepcopy(SAMPLE); del D["owed_now"]; self.assertTrue(V.check(D))


class Period(unittest.TestCase):
    def test_fallback_uses_first_charge_month(self):
        old = os.environ.get("APPLE_CARD_CONFIG"); os.environ["APPLE_CARD_CONFIG"] = "/nonexistent.json"
        try: P = PER.period_for(SAMPLE)
        finally:
            if old is None: del os.environ["APPLE_CARD_CONFIG"]
            else: os.environ["APPLE_CARD_CONFIG"] = old
        self.assertEqual((P["month"], P["year"], len(P["days"])), ("December", 2026, 31))

if __name__ == "__main__": unittest.main()
