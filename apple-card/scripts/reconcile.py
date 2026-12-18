#!/usr/bin/env python3
"""Work out what the daily sheet update should change. Pure function: no network, no sheet access.

Usage: reconcile.py input.json [out.json]      (prints the result when no out file)

Input (all dates ISO strings; sheet rows as returned by sheet_io, with their "row" numbers):
  today, period_start, period_end, opening, owed_now,
  charges   [{row,date,merchant,category,amount,status,paid,date_paid,bank,account,call,note}],
  payments  [{row,date,amount,bank,account,settles,in_monarch,call,note}],
  monarch   [{date,merchant,category,amount,pending}]  amount negative = charge, positive = payment
  emails    [{date,amount}]  Apple "payment received" emails;  email_checked: bool
  summary   {"B2","B37","B38","E6"}  current text/number of those cells (optional; skips no-op writes)
Output: {edits, changes, checks, counts, ok, charges_after, payments_after}
  edits are Claude Docs `writeCells` edits (key "kind"); apply them in order with the latest revision each.
Never touches Charges F-J or Payments C, D, G, H on existing rows (the user's cells); K/H notes only on appended rows,
and K only when empty for an amount-changed row.
"""
import datetime as dt, difflib, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sheet_io as S

NO_MATCH = "No single charge matches"
DAY_TOL, CHANGE_TOL = 3, 5


def D(x): return x if isinstance(x, dt.date) else dt.date.fromisoformat(x)
def cents(x): return int(round(float(x) * 100))
def norm(s): return re.sub(r"[^a-z0-9 ]", "", (s or "").lower()).strip()


def similar(a, b):
    a, b = norm(a), norm(b)
    if not a or not b: return 0.0
    if a in b or b in a: return 1.0
    if a.split()[0] == b.split()[0]: return 0.9
    return difflib.SequenceMatcher(None, a, b).ratio()


def pair_up(left, right, score):
    """Greedy one-to-one: best-scoring pairs first. Returns ({li: ri}, unmatched left idx, unmatched right idx)."""
    cand = []
    for i, l in enumerate(left):
        for j, r in enumerate(right):
            s = score(l, r)
            if s is not None: cand.append((s, i, j))
    cand.sort(key=lambda t: (-t[0], t[1], t[2]))
    pairs, ul, ur = {}, set(range(len(left))), set(range(len(right)))
    for s, i, j in cand:
        if i in ul and j in ur: pairs[i] = j; ul.discard(i); ur.discard(j)
    return pairs, sorted(ul), sorted(ur)




def reconcile(inp):
    today = D(inp["today"]); start = D(inp["period_start"]); end = D(inp["period_end"])
    mon = start.strftime("%b"); month_long = start.strftime("%B")
    ch = [dict(c) for c in inp["charges"]]; py = [dict(p) for p in inp["payments"]]
    for c in ch: c["date"] = D(c["date"])
    for p in py: p["date"] = D(p["date"])
    mon_ch = [m for m in inp.get("monarch", []) if m["amount"] < 0 and start <= D(m["date"]) <= end]
    mon_py = [m for m in inp.get("monarch", []) if m["amount"] > 0 and start <= D(m["date"]) <= end]
    emails = [e for e in inp.get("emails", []) if start <= D(e["date"]) <= end]
    have_monarch = inp.get("monarch") is not None
    edits, changes, checks = [], [], []
    counts = {"charges_added": 0, "payments_added": 0, "status_changed": 0, "amount_changed": 0, "synced": 0}
    if today > end:
        return {"edits": [], "changes": [], "checks": [], "counts": counts, "ok": True, "note": "Review period ended",
                "charges_after": ch, "payments_after": py}

    # ---------------- charges ----------------
    def cscore(c, m):
        if cents(c["amount"]) != cents(abs(m["amount"])): return None
        gap = abs((c["date"] - D(m["date"])).days)
        sim = similar(c["merchant"], m["merchant"])
        if sim < 0.5 and norm(m["merchant"]).startswith("apple card"): sim = 0.5     # Monarch labels some charges just "Apple Card ...": same cents and day is enough
        return None if gap > DAY_TOL or sim < 0.5 else sim * 10 - gap
    pairs, _, unm_m = pair_up(ch, mon_ch, cscore) if mon_ch else ({}, [], [])
    matched_m = set(pairs.values())
    # sheet charges with no Monarch twin: candidates for "amount changed when it posted"
    unm_c = [i for i in range(len(ch)) if i not in pairs]
    unm_m = [j for j in range(len(mon_ch)) if j not in matched_m]
    def chscore(c, m):
        gap = abs((c["date"] - D(m["date"])).days)
        sim = similar(c["merchant"], m["merchant"])
        return None if gap > CHANGE_TOL or sim < 0.6 else sim * 10 - gap
    p2, _, _ = pair_up([ch[i] for i in unm_c], [mon_ch[j] for j in unm_m], chscore)
    for a, b in p2.items():
        i, j = unm_c[a], unm_m[b]; pairs[i] = j; matched_m.add(j)
        c, m = ch[i], mon_ch[j]; old, new = c["amount"], abs(m["amount"])
        edits.append(S.edit_write("Charges", f"D{c['row']}", [[S.Money(new)]]))
        if not c.get("note"):
            edits.append(S.edit_write("Charges", f"K{c['row']}", [[f"Amount changed from {S.money_str(old)} to {S.money_str(new)} when it posted"]]))
            c["note"] = "Amount changed"
        c["amount"] = new; counts["amount_changed"] += 1
        changes.append(f"Charges row {c['row']} {c['merchant']}: amount {S.money_str(old)} -> {S.money_str(new)}")
    for i, j in pairs.items():
        c, m = ch[i], mon_ch[j]
        if c["status"] == "Pending" and not m.get("pending"):
            edits.append(S.edit_write("Charges", f"E{c['row']}", [["Posted"]])); c["status"] = "Posted"; counts["status_changed"] += 1
            changes.append(f"Charges row {c['row']} {c['merchant']}: Pending -> Posted")
    new_rows = []; added_ch = []; added_py = []
    for j, m in enumerate(mon_ch):
        if j in matched_m: continue
        new_rows.append(m)
    new_rows.sort(key=lambda m: (m["date"], m["merchant"]))
    nxt = max([c["row"] for c in ch] + [1]) + 1
    if new_rows:
        a_f, k = [], []
        for m in new_rows:
            st = "Pending" if m.get("pending") else "Posted"
            a_f.append([D(m["date"]), m["merchant"], m.get("category") or "", S.Money(abs(m["amount"])), st, "Unpaid"])
            k.append([f"Auto-added {today.isoformat()} from Monarch"])
            ch.append({"row": nxt + len(a_f) - 1, "date": D(m["date"]), "merchant": m["merchant"], "category": m.get("category") or "",
                       "amount": round(abs(m["amount"]), 2), "status": st, "paid": "Unpaid", "date_paid": None, "bank": None,
                       "account": None, "call": None, "note": k[-1][0]})
            changes.append(f"New charge {m['date']} {m['merchant']} {S.money_str(abs(m['amount']))} ({st})")
        edits.append(S.edit_write("Charges", f"A{nxt}", a_f)); edits.append(S.edit_write("Charges", f"K{nxt}", k))
        counts["charges_added"] = len(new_rows)
        added_ch = [{"date": m["date"], "merchant": m["merchant"], "amount": round(abs(m["amount"]), 2)} for m in new_rows]

    # ---------------- payments ----------------
    # canonical payment events from Monarch + emails (one event per real payment)
    def escore(e, m):
        gap = abs((D(e["date"]) - D(m["date"])).days)
        return None if cents(e["amount"]) != cents(m["amount"]) or gap > DAY_TOL else 10 - gap
    ep, _, _ = pair_up(emails, mon_py, escore)
    events = []
    for i, e in enumerate(emails):
        events.append({"date": D(e["date"]), "amount": round(float(e["amount"]), 2), "email": True, "monarch": i in ep})
    for j, m in enumerate(mon_py):
        if j not in ep.values():
            events.append({"date": D(m["date"]), "amount": round(float(m["amount"]), 2), "email": False, "monarch": True})
    events.sort(key=lambda e: (e["date"], e["amount"]))
    def pscore(p, e):
        gap = abs((p["date"] - e["date"]).days)
        return None if cents(p["amount"]) != cents(e["amount"]) or gap > DAY_TOL else 10 - gap
    pp, _, _ = pair_up(py, events, pscore) if events else ({}, [], [])
    for i, j in pp.items():
        p, e = py[i], events[j]
        if p["in_monarch"] == "Not yet" and e["monarch"]:
            edits.append(S.edit_write("Payments", f"F{p['row']}", [["Yes"]])); p["in_monarch"] = "Yes"; counts["synced"] += 1
            changes.append(f"Payments row {p['row']} {S.money_str(p['amount'])}: Not yet -> Yes (now in Monarch)")
    newp = [e for j, e in enumerate(events) if j not in pp.values()]
    nxtp = max([p["row"] for p in py] + [10]) + 1
    if newp:
        a_f, h = [], []
        for e in newp:
            same = [c for c in ch if cents(c["amount"]) == cents(e["amount"])]
            settles = f"{same[0]['merchant']} · {same[0]['date']:%m/%d}" if len(same) == 1 else NO_MATCH
            paid_same = [c for c in same if c["paid"] == "Paid" and c["bank"] and c["account"]]
            bank, acct = (paid_same[0]["bank"], paid_same[0]["account"]) if len(same) == 1 and len(paid_same) == 1 else (None, None)
            src = "Apple email" if e["email"] else "Monarch"
            inm = "Yes" if e["monarch"] else "Not yet"
            a_f.append([e["date"], S.Money(e["amount"]), bank or "", ("'" + acct) if acct else "", settles, inm])
            h.append([f"Auto-added {today.isoformat()} from {src}"])
            py.append({"row": nxtp + len(a_f) - 1, "date": e["date"], "amount": e["amount"], "bank": bank, "account": acct,
                       "settles": settles, "in_monarch": inm, "call": None, "note": h[-1][0]})
            changes.append(f"New payment {e['date']} {S.money_str(e['amount'])} ({src}; in Monarch: {inm}; settles: {settles})")
        edits.append(S.edit_write("Payments", f"A{nxtp}", a_f)); edits.append(S.edit_write("Payments", f"H{nxtp}", h))
        counts["payments_added"] = len(newp)
        added_py = [{"date": e["date"].isoformat(), "merchant": "Payment: Apple Card", "amount": e["amount"]} for e in newp]

    # ---------------- summary ----------------
    cur = inp.get("summary") or {}
    def setcell(addr, val, shown=None):
        if cur.get(addr) == (shown if shown is not None else val): return
        edits.append(S.edit_write("Summary", addr, [[S.Money(val) if isinstance(val, float) else val]]))
        changes.append(f"Summary {addr}: {shown if shown is not None else val}")
    if inp.get("owed_now") is not None:
        o = round(float(inp["owed_now"]), 2)
        if cur.get("E6") is None or cents(cur["E6"]) != cents(o):
            edits.append(S.edit_write("Summary", "E6", [[S.Money(o)]])); changes.append(f"Summary E6 (owed now): {S.money_str(o)}")
    last_c = max((c["date"] for c in ch), default=start); last_p = max((p["date"] for p in py), default=start)
    setcell("B37", f"Charges, {mon} 1–{last_c.day}"); setcell("B38", f"Payments, {mon} 1–{last_p.day}")
    setcell("B2", f"Apple Card · {month_long} 1–{today.day}, {today.year}")

    # ---------------- checks ----------------
    sum_ch = round(sum(c["amount"] for c in ch), 2); sum_py = round(sum(p["amount"] for p in py), 2)
    not_yet = round(sum(p["amount"] for p in py if p["in_monarch"] == "Not yet"), 2)
    if have_monarch:
        mon_sum = round(sum(abs(m["amount"]) for m in mon_ch), 2)
        checks.append({"name": "Charges match Monarch", "ok": cents(sum_ch) == cents(mon_sum),
                       "detail": f"sheet {S.money_str(sum_ch)} vs Monarch {S.money_str(mon_sum)}, difference {S.money_str(abs(sum_ch - mon_sum))}"})
    if inp.get("owed_now") is not None and inp.get("opening") is not None:
        implied = round(float(inp["owed_now"]) - sum_ch + sum_py - not_yet, 2)
        checks.append({"name": "Opening balance ties out", "ok": cents(implied) == cents(inp["opening"]),
                       "detail": f"implied {S.money_str(implied)} vs expected {S.money_str(inp['opening'])}, difference {S.money_str(abs(implied - inp['opening']))}"})
    if inp.get("email_checked", bool(emails)):
        missing = [e for e in emails if not any(cscore_p(p, e) for p in py)]
        checks.append({"name": "Every Apple email has a Payments row", "ok": not missing,
                       "detail": "all present" if not missing else "; ".join(f"{e['date']} {S.money_str(e['amount'])}" for e in missing)})
        noev = [p for p in py if p["in_monarch"] != "Not yet" and not any(cscore_p(p, e) for e in emails)
                and not any(abs(p["date"] - D(m["date"])).days <= DAY_TOL and cents(m["amount"]) == cents(p["amount"]) for m in mon_py)]
        checks.append({"name": "Every payment row has evidence", "ok": not noev,
                       "detail": "all backed" if not noev else "; ".join(f"row {p['row']} {S.money_str(p['amount'])}" for p in noev)})
    return {"edits": edits, "changes": changes, "checks": checks, "counts": counts, "ok": all(c["ok"] for c in checks),
            "charges_after": ch, "payments_after": py, "added": added_ch + added_py}


def cscore_p(p, e):
    return cents(p["amount"]) == cents(e["amount"]) and abs((p["date"] - D(e["date"])).days) <= DAY_TOL


def _ser(o):
    if isinstance(o, dt.date): return o.isoformat()
    raise TypeError(type(o))


if __name__ == "__main__":
    import runlog; log = runlog.install_excepthook("reconcile")
    out = reconcile(json.load(open(sys.argv[1])))
    runlog.event("reconcile", counts=out["counts"], ok=out["ok"], edits=len(out["edits"]))
    text = json.dumps(out, default=_ser, indent=1)
    if len(sys.argv) > 2: open(sys.argv[2], "w").write(text)
    else: print(text)
    sys.exit(0 if out["ok"] else 1)
