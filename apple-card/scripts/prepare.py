#!/usr/bin/env python3
"""Turn what the scheduled task read into the data file, and (for the update task) the sheet edits.

Usage: prepare.py raw.json --data data/apple-card.json [--reconcile work/reconcile.json]
raw.json holds the unedited results the task got back:
  now "YYYY-MM-DD HH:MM" (Jamaica), charges_read, payments_read, summary_read (readCells of Summary B1:F45),
  owed_now, monarch [{date,merchant,category,amount,pending}], emails [{date,amount}], email_checked,
  editable_url (optional)
The opening balance is read from the sheet (Summary C44); nothing real is stored in git.
Prints the reconcile result's changes and checks. Exit 0 when every check passed, 1 otherwise (the data file is still written).
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sheet_io as S, reconcile as R, runlog, validate, period as PER
log = runlog.install_excepthook("prepare")


def main(raw_path, data_path, rec_path=None):
    raw = json.load(open(raw_path))
    ch = S.charges_from_rows(S.parse_read(raw["charges_read"], 11))
    py = S.payments_from_rows(S.parse_read(raw["payments_read"], 8))
    summ = S.parse_read(raw["summary_read"], 5)
    def at(row, i): return (summ.get(row) or [None] * 5)[i]
    opening = at(44, 1)
    if not isinstance(opening, float): raise ValueError("Summary C44 (Opening balance) is empty or not a number")
    P = PER.load()
    day = raw["now"][:10]
    inp = {"today": day, "period_start": P["start"].isoformat(), "period_end": P["end"].isoformat(), "opening": opening,
           "owed_now": raw["owed_now"], "charges": [{**c, "date": c["date"].isoformat()} for c in ch],
           "payments": [{**p, "date": p["date"].isoformat()} for p in py], "monarch": raw.get("monarch"),
           "emails": raw.get("emails", []), "email_checked": raw.get("email_checked", False),
           "summary": {"B2": at(2, 0), "B37": at(37, 0), "B38": at(38, 0), "E6": at(6, 3)}}
    out = R.reconcile(inp)
    new_activity = [{"date": a["date"], "merchant": a["merchant"], "amount": a["amount"]} for a in out.get("added", [])]
    data = S.to_data_file([{**c, "date": c["date"]} for c in ch], py, raw["owed_now"], raw["now"], opening, raw.get("emails", []),
                          raw.get("email_checked", False), new_activity)
    if raw.get("editable_url"): data["editable_url"] = raw["editable_url"]
    validate.require(data, "data file")
    os.makedirs(os.path.dirname(os.path.abspath(data_path)), exist_ok=True)
    json.dump(data, open(data_path, "w"), indent=1)
    if rec_path: json.dump(out, open(rec_path, "w"), default=R._ser, indent=1)
    runlog.event("prepare", counts=out["counts"], ok=out["ok"], new_activity=len(new_activity))
    for c in out["changes"]: print("change:", c)
    for c in out["checks"]: print(("ok:   " if c["ok"] else "FAIL: ") + c["name"] + " - " + c["detail"])
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    rec = a[a.index("--reconcile") + 1] if "--reconcile" in a else None
    out = main(a[0], a[a.index("--data") + 1], rec)
    sys.exit(0 if out["ok"] else 1)
