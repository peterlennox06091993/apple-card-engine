#!/usr/bin/env python3
"""End-to-end rehearsal on fictional data: the same chain the scheduled tasks run, with every external system simulated.

raw reads (sheet, Monarch, emails) -> prepare (reconcile + data file + schema check) -> report + email + xlsx + page seed + editable page -> health check.
Includes one new Monarch charge and one new Apple email so the "something changed" path runs too.
Usage: e2e.py   (exit 0 pass, 1 fail; prints each stage)
"""
import json, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "test")); sys.path.insert(0, HERE)
from test_prepare import raw_from_sample, SAMPLE
PY = sys.executable


def stage(name, cmd, env, expect=(0,)):
    r = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=ROOT)
    ok = r.returncode in expect
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"\n{r.stdout[-800:]}\n{r.stderr[-800:]}"))
    return ok


def main():
    ok = True
    with tempfile.TemporaryDirectory() as t:
        env = dict(os.environ, APPLE_CARD_LOGDIR=os.path.join(t, "logs"), APPLE_CARD_NOW="2026-12-10T09:30:00")
        m = {"date": "2026-12-10", "merchant": "Fresh Bakery", "category": "Groceries", "amount": -10.0, "pending": True}
        raw = raw_from_sample(extra_monarch=[m], emails_extra=[{"date": "2026-12-10", "amount": 33.33}], owed=SAMPLE["owed_now"] + 10.0 - 33.33 + 33.33)
        rp = os.path.join(t, "raw.json"); json.dump(raw, open(rp, "w"))
        data, rec, out = (os.path.join(t, x) for x in ("data.json", "rec.json", "out"))
        ok &= stage("prepare: reconcile + data file + schema", [PY, "scripts/prepare.py", rp, "--data", data, "--reconcile", rec], env, expect=(0, 1))
        R = json.load(open(rec)); kinds = {e["kind"] for e in R["edits"]}
        good = kinds == {"writeCells"} and R["counts"]["charges_added"] == 1 and R["counts"]["payments_added"] == 1
        print(("PASS " if good else "FAIL ") + f"edits are well-formed writeCells ({len(R['edits'])} edits, 1 charge and 1 payment added)"); ok &= good
        ok &= stage("schema validation", [PY, "scripts/validate.py", data], env)
        ok &= stage("report + email", [PY, "scripts/build_report.py", data, out], env)
        ok &= stage("xlsx (with recalculation)", [PY, "scripts/build_xlsx.py", data, os.path.join(out, "r.xlsx")], env)
        ok &= stage("page seed", [PY, "scripts/seed_app.py", data, os.path.join(t, "seed")], env)
        ok &= stage("editable page", [PY, "scripts/build_app.py", data, os.path.join(out, "app.html")], env)
        sizes = {f: os.path.getsize(os.path.join(out, f)) for f in ("report.html", "email.html", "subject.txt", "r.xlsx", "app.html") if os.path.exists(os.path.join(out, f))}
        full = len(sizes) == 5 and all(v > 20 for v in sizes.values()); print(("PASS " if full else "FAIL ") + f"outputs present and non-trivial {sizes}"); ok &= full
        ok &= stage("health check (offline checks on the sample)", [PY, "scripts/health_check.py", "--data", "data/sample/apple-card.sample.json", "--out", os.path.join(t, "h"), "--skip-tests"], env, expect=(0, 1))
    print("E2E " + ("PASSED" if ok else "FAILED")); return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
