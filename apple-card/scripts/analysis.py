#!/usr/bin/env python3
"""Things worth a second look, found from the data file alone (no network). Used by build_report.py.

analyze(D, today, cfg) -> {"alerts": [(level, item, text, amount, action)], "suggestions": [...]}
Levels are only "Warning" and "Info": nothing here is ever Critical. Rows you marked call == "OK" are never flagged.
Suggestions are confirm-first: they say what could be true and never change a cell.
"""
import datetime as dt, itertools, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

NO_MATCH = "No single charge matches"
DEFAULTS = {"largeChargeThreshold": 250.0, "stalePendingDays": 5, "unpaidAgeDays": 14, "duplicateWindowDays": 3, "paymentDueDay": None, "dueWarnDays": 5}


def _d(x): return dt.date.fromisoformat(x)
def _m(x): return f"${x:,.2f}"
def _pl(n, w): return f"{n} {w}" + ("" if n == 1 else "s")
def _c(x): return int(round(x * 100))


def duplicates(D, window):
    out, seen = [], set()
    ch = D["charges"]
    for i, a in enumerate(ch):
        for j in range(i + 1, len(ch)):
            b = ch[j]
            if a["merchant"].strip().lower() != b["merchant"].strip().lower() or _c(a["amount"]) != _c(b["amount"]): continue
            if abs((_d(a["date"]) - _d(b["date"])).days) > window: continue
            if a.get("call") == "OK" and b.get("call") == "OK": continue   # you said both are real
            if (i in seen) or (j in seen): continue
            seen.update((i, j)); out.append((a, b))
    return out


def subset_matches(amount, charges, max_size=3, limit=40):
    cand = sorted(charges, key=lambda c: c["date"])[-limit:]
    found = []
    for k in range(2, max_size + 1):
        for combo in itertools.combinations(cand, k):
            if _c(sum(c["amount"] for c in combo)) == _c(amount): found.append(combo)
            if len(found) > 3: return found
    return found


def analyze(D, today, cfg=None):
    cfg = {**DEFAULTS, **(cfg or {})}
    today = _d(today) if isinstance(today, str) else today
    CH, PY = D["charges"], D["payments"]
    A, sug = [], []

    dups = duplicates(D, cfg["duplicateWindowDays"])
    if dups:
        A.append(("Warning", "Possible duplicate charges", f"{_pl(len(dups), 'pair')} of charges look identical (same merchant and amount within {cfg['duplicateWindowDays']} days): " +
                  "; ".join(f"{a['merchant']} {_m(a['amount'])} on {a['date'][5:]} and {b['date'][5:]}" for a, b in dups[:3]) + ("…" if len(dups) > 3 else ""),
                  sum(b["amount"] for a, b in dups), "If they are both real, set My call to OK on them and this stops flagging."))

    big = [c for c in CH if c["amount"] >= cfg["largeChargeThreshold"] and c.get("call") != "OK"]
    if big:
        A.append(("Info", "Large charges", f"{_pl(len(big), 'charge')} of {_m(cfg['largeChargeThreshold'])} or more: " + "; ".join(f"{c['merchant']} {_m(c['amount'])}" for c in big[:3]),
                  sum(c["amount"] for c in big), "Mark My call as OK once you recognise them."))

    stale = [c for c in CH if c["status"] == "Pending" and (today - _d(c["date"])).days > cfg["stalePendingDays"]]
    if stale:
        A.append(("Warning", "Pending for too long", f"{_pl(len(stale), 'charge')} still Pending after more than {cfg['stalePendingDays']} days: " + "; ".join(f"{c['merchant']} {_m(c['amount'])}" for c in stale[:3]),
                  sum(c["amount"] for c in stale), "Check the merchant. A pending charge that never posts usually means it was dropped or changed."))

    old = [c for c in CH if not c["paid"] and (today - _d(c["date"])).days > cfg["unpaidAgeDays"]]
    if old:
        A.append(("Warning", "Charges unpaid for a while", f"{_pl(len(old), 'charge')} older than {cfg['unpaidAgeDays']} days {'is' if len(old) == 1 else 'are'} still marked Unpaid.",
                  sum(c["amount"] for c in old), "Mark them Paid if a payment covered them, or pay them."))

    if cfg.get("paymentDueDay"):
        due = dt.date(today.year, today.month, min(int(cfg["paymentDueDay"]), 28))
        if due < today:
            due = dt.date(today.year + (today.month == 12), (today.month % 12) + 1, min(int(cfg["paymentDueDay"]), 28))
        n = (due - today).days
        if 0 <= n <= cfg["dueWarnDays"] and D["owed_now"] > 0:
            A.append(("Warning", "Payment due soon", f"Payment due {due:%b} {due.day} ({_pl(n, 'day')}). Monarch shows {_m(D['owed_now'])} owed.", D["owed_now"], "Make the payment before the due date."))

    # confirm-first suggestions
    unpaid = [c for c in CH if not c["paid"]]
    for p in PY:
        if p["settles"] == NO_MATCH:
            combos = subset_matches(p["amount"], [c for c in unpaid if c["date"] <= p["date"]] or [c for c in CH if c["date"] <= p["date"]])
            if 1 <= len(combos) <= 3:
                for combo in combos:
                    sug.append({"payment": f"{p['date'][5:]} {_m(p['amount'])}", "text": "could cover " + " + ".join(f"{c['merchant']} {_m(c['amount'])} ({c['date'][5:]})" for c in combo), "kind": "combo"})
        elif " · " in p["settles"]:
            name, md = p["settles"].rsplit(" · ", 1)
            hit = [c for c in unpaid if c["merchant"] == name and c["date"][5:].replace("-", "/") == md and _c(c["amount"]) == _c(p["amount"])]
            if hit: sug.append({"payment": f"{p['date'][5:]} {_m(p['amount'])}", "text": f"looks like it paid {name} ({md}), which is still marked Unpaid", "kind": "mark-paid"})
    if sug:
        A.append(("Info", "Suggestions to confirm", f"{_pl(len(sug), 'payment match')} to confirm. Nothing was changed; these are guesses from the amounts.", None,
                  "; ".join(f"{s['payment']} {s['text']}" for s in sug[:3]) + ("…" if len(sug) > 3 else "")))
    return {"alerts": A, "suggestions": sug}
