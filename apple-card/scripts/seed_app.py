#!/usr/bin/env python3
"""Turn a data file into the documents the editable page (app/index.html) keeps in its own storage.

Usage: seed_app.py data.json OUTDIR
Writes OUTDIR/charges_c000.json ..., payments_p000.json ..., meta_state.json and OUTDIR/manifest.json
(a list of {op, path, file_path} entries, 50 per call, ready for the artifact db_write_files tool).
Only needed when the page's storage is empty or you start a new month; the page then pulls updates from the sheet itself.
"""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import runlog; log = runlog.install_excepthook('seed_app')
D = json.load(open(sys.argv[1])); import validate; validate.require(D); O = sys.argv[2]; os.makedirs(O, exist_ok=True); man = []
def w(path, doc):
    fn = os.path.join(O, path.replace("/", "_") + ".json"); json.dump(doc, open(fn, "w")); man.append(dict(op="set", path=path, file_path=os.path.abspath(fn)))
for i, c in enumerate(D["charges"]):
    w(f"charges/c{i:03d}", dict(date=c["date"], merchant=c["merchant"], category=c["category"], amount=c["amount"], status=c["status"], paid="Paid" if c["paid"] else "Unpaid",
        datePaid=(lambda v: None if not v else (__import__("datetime").date.fromisoformat(v).strftime("%b ") + str(int(v[8:])) + " · " + __import__("datetime").date.fromisoformat(v).strftime("%a")))(c["date_paid"]),
        bank=c["bank"], account=c["account"], call=c["call"], note=c["note"], created=i))
for i, p in enumerate(D["payments"]):
    w(f"payments/p{i:03d}", dict(date=p["date"], amount=p["amount"], bank=p["bank"], account=p["account"], settles=p["settles"], inMonarch=p["in_monarch"], call=p["call"], note=p["note"], created=i))
w("meta/state", dict(owedNow=D["owed_now"], asOf=D["as_of"]))
batches = [man[i:i + 50] for i in range(0, len(man), 50)]
json.dump(batches, open(os.path.join(O, "manifest.json"), "w"), indent=1); print(len(man), "documents in", len(batches), "batches")
