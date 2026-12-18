"""The email standard (docs/STANDARDS.md) as tests. Every diagnostic, error or heartbeat email must pass these."""
import html.parser, json, os, re, subprocess, sys, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.join(ROOT, "scripts"))
import alert_email as A

SPEC = {"eyebrow": "Apple Card review · test", "severity": "critical", "headline": "Something <b>broke</b> & needs a look", "summary": "Short summary.", "when": "Fri Dec 18 · 10:00 Jamaica",
        "happened": "The step failed.", "done": ["Sent this alert"], "not_done": ["Sheet not updated"],
        "findings": [{"level": "warning", "component": "Monarch", "checked": "balance can be read", "found": "slow", "fix": "Retry"}, {"level": "critical", "component": "Sheet", "checked": "readable", "found": "401", "fix": "Reconnect"}],
        "steps": ["Open the task.", "Run it."], "details": "Traceback <x>\nline 2", "passed": ["Data", "Repo"],
        "stats": [["Critical", 1, "needs action", "critical"], ["Warning", 1, "worth a look", "warning"], ["Passed", 2, "checks", "ok"]], "links": [["Open sheet", "https://example.com/s"]]}


def check_standard(testcase, out):
    h = out["html"]
    testcase.assertIn("<!DOCTYPE html>", h); testcase.assertIn('max-width:600px', h)
    testcase.assertIsNone(re.search(r"<(link|script|img)\b", h), "email must be inline-styled with no external resources")
    testcase.assertLessEqual(len(re.findall(r"<style\b", h)), 1, "only the single dark-mode <style> block is allowed")
    testcase.assertIn("prefers-color-scheme: dark", h); testcase.assertIn('name="color-scheme"', h)
    testcase.assertIn('bgcolor="', h, "solid bgcolor attributes keep colours when a client strips CSS backgrounds")
    testcase.assertNotIn("linear-gradient", h, "gradients are dropped by dark-mode clients")
    testcase.assertIsNone(re.search(r"https?://[^\"' ]+\.(png|jpg|gif|woff2?|css)", h))
    testcase.assertIsNone(re.search(r"\{\{|\}\}|None|undefined", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<style.*?</style>", "", h))), "unfilled placeholder or Python None in the email")
    for needle in ("What happened",) if "happened" in out["spec"] else (): testcase.assertIn(needle, h)
    testcase.assertTrue(out["text"].strip(), "plain-text twin missing")
    testcase.assertIn("<td", h); testcase.assertIn("role=\"presentation\"", h)
    p = html.parser.HTMLParser(); p.feed(h)      # parses without raising


class AlertEmail(unittest.TestCase):
    def _r(self, **kw):
        s = {**SPEC, **kw}; o = A.render(s); o["spec"] = s; return o

    def test_full_email_meets_the_standard(self):
        o = self._r(); check_standard(self, o)
        for needle in ("What happened", "What was and was not changed", "Findings", "What to do next", "Technical details", "Checked and healthy", "Critical", "needs action"): self.assertIn(needle, o["html"])
        self.assertLess(o["html"].index("What happened"), o["html"].index("What to do next")); self.assertLess(o["html"].index("What to do next"), o["html"].index("Technical details"))

    def test_user_text_is_escaped(self):
        o = self._r(); self.assertNotIn("<b>broke</b>", o["html"]); self.assertIn("&lt;b&gt;broke&lt;/b&gt;", o["html"]); self.assertNotIn("Traceback <x>", o["html"])

    def test_findings_sorted_most_severe_first(self):
        h = self._r()["html"]; self.assertLess(h.index(">Sheet<"), h.index(">Monarch<"))

    def test_every_severity_renders_with_its_colour_and_badge(self):
        for sev, col in (("critical", "#c62828"), ("warning", "#d35400"), ("info", "#1565c0"), ("ok", "#2e7d32")):
            o = self._r(severity=sev, findings=[], stats=None); self.assertIn(col, o["html"]); check_standard(self, o)

    def test_minimal_spec_and_bad_spec(self):
        check_standard(self, {**A.render({"headline": "Only a headline"}), "spec": {}})
        with self.assertRaises(ValueError): A.render({"summary": "no headline"})
        with self.assertRaises(ValueError): A.render({"headline": "x", "severity": "purple"})

    def test_start_failure_template_is_complete_and_styled(self):
        t = A.template(); self.assertEqual(sorted(set(re.findall(r"\{\{[A-Z]+\}\}", t))), ["{{ERROR}}", "{{HEADLINE}}", "{{TASK}}", "{{WHAT}}", "{{WHEN}}"])
        check_standard(self, {"html": re.sub(r"\{\{[A-Z]+\}\}", "x", t), "text": "x", "spec": {"happened": 1}})
        self.assertEqual(t, open(os.path.join(ROOT, "prompts", "START_FAILURE_TEMPLATE.html")).read().rstrip("\n"), "prompts/START_FAILURE_TEMPLATE.html is stale: run scripts/alert_email.py --template")

    def test_cli_writes_three_files(self):
        with tempfile.TemporaryDirectory() as t:
            sp = os.path.join(t, "s.json"); json.dump(SPEC, open(sp, "w"))
            r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "alert_email.py"), sp, "--out", os.path.join(t, "o")], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr); self.assertEqual(sorted(os.listdir(os.path.join(t, "o"))), ["email.html", "email.txt", "subject.txt"])
            bad = os.path.join(t, "bad.json"); open(bad, "w").write("{}"); self.assertEqual(subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "alert_email.py"), bad], capture_output=True).returncode, 2)

    def test_health_email_uses_the_standard(self):
        with tempfile.TemporaryDirectory() as t:
            env = dict(os.environ, APPLE_CARD_PLACEHOLDER_OK="1", APPLE_CARD_NOW="2026-12-10T09:30:00", APPLE_CARD_LOGDIR=t)
            subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "health_check.py"), "--data", os.path.join(ROOT, "data", "sample", "apple-card.sample.json"), "--out", t, "--skip-tests", "--heartbeat"], env=env, capture_output=True)
            h = open(os.path.join(t, "email.html")).read(); check_standard(self, {"html": h, "text": "x", "spec": {}})
            self.assertIn("Checked and healthy", h); self.assertIn("All checks passed", h)

    def test_no_runbook_asks_for_a_plain_text_failure_email(self):
        for f in ("DAILY_UPDATE.md", "DAILY_EMAIL.md", "HEALTH_CHECK.md"):
            txt = open(os.path.join(ROOT, "prompts", f)).read()
            self.assertIn("alert_email.py", txt, f + " must build its failure email with scripts/alert_email.py")
            self.assertNotRegex(txt, r"one plain Gmail message", f + " still asks for a plain failure email")

if __name__ == "__main__": unittest.main()
