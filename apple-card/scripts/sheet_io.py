"""Translate between the Claude Docs sheet API and plain Python rows.

parse_read(result, first_col)  -> {row_number: [python values...]}   (accepts the whole tool result or its "value")
charges_from_rows / payments_from_rows -> lists of dicts (with their sheet row number under "row")
edit_write(sheet, cell, rows)  -> one `writeCells` edit (note the key is "kind", not "op")
apply_payload(base, edits)     -> the payload for the `update` tool
"""
import datetime as dt, re

CH_COLS = ["date", "merchant", "category", "amount", "status", "paid", "date_paid", "bank", "account", "call", "note"]
PY_COLS = ["date", "amount", "bank", "account", "settles", "in_monarch", "call", "note"]


def cell(v):
    """One raw cell -> python value (date, float, str or None)."""
    if v is None or v == "": return None
    if isinstance(v, dict):
        if "date" in v: return dt.date.fromisoformat(v["date"])
        if "formula" in v: return cell(v.get("value"))
        if "number" in v: return float(v["number"])
        if "text" in v: return cell(v["text"])
        if "value" in v: return cell(v["value"])
        return None
    if isinstance(v, (int, float)): return float(v)
    s = str(v)
    if s.startswith("'"): s = s[1:]          # account endings are stored as text with a leading apostrophe
    return s if s != "" else None


def parse_read(result, width=None):
    val = result.get("value", result)
    rows = val["rows"]
    out = {}
    for k, r in rows.items():
        r = [cell(x) for x in r]
        if width: r = (r + [None] * width)[:width]
        out[int(k)] = r
    return out


def _paid(v): return v == "Paid"


def charges_from_rows(rows):
    """rows: {row: [A..K]} starting at data row 2. Blank rows are skipped."""
    out = []
    for n in sorted(rows):
        if n < 2: continue
        r = (rows[n] + [None] * 11)[:11]
        if r[0] is None and r[1] is None and r[3] is None: continue
        d = dict(zip(CH_COLS, r)); d["row"] = n
        out.append(d)
    return out


def payments_from_rows(rows, first=11):
    out = []
    for n in sorted(rows):
        if n < first: continue
        r = (rows[n] + [None] * 8)[:8]
        if r[0] is None and r[1] is None: continue
        d = dict(zip(PY_COLS, r)); d["row"] = n
        out.append(d)
    return out


def to_data_file(charges, payments, owed_now, as_of, opening, email_payments=None, email_checked=False, new_activity=None):
    """Build the apple-card.json structure the report builders read, from sheet rows."""
    def iso(d): return d.isoformat() if isinstance(d, dt.date) else d
    def dp(s):                                  # "Dec 15 · Tue" -> 2026-12-15
        if not s: return None
        m = re.match(r"([A-Za-z]{3}) (\d{1,2})", s)
        if not m: return None
        mon = dt.datetime.strptime(m.group(1), "%b").month
        ref = dt.date.fromisoformat(as_of[:10])            # a payment day later in the year than today belongs to the year before
        return dt.date(ref.year - (1 if mon > ref.month else 0), mon, int(m.group(2))).isoformat()
    ch = [{"date": iso(c["date"]), "merchant": c["merchant"], "category": c["category"] or "", "amount": c["amount"],
           "status": c["status"], "paid": _paid(c["paid"]), "date_paid": dp(c["date_paid"]), "bank": c["bank"],
           "account": c["account"], "call": c["call"], "note": c["note"]} for c in charges]
    py = [{"date": iso(p["date"]), "amount": p["amount"], "bank": p["bank"] or "", "account": p["account"] or "",
           "settles": p["settles"] or "", "in_monarch": p["in_monarch"], "call": p["call"], "note": p["note"]} for p in payments]
    return {"as_of": as_of, "owed_now": owed_now, "expected_opening": opening, "email_checked": email_checked,
            "email_payments": email_payments or [], "new_activity": new_activity or [], "charges": ch, "payments": py}


def money_str(x): return f"${x:,.2f}"


def edit_write(sheet, top_left, rows):
    """rows: list of lists of python values. date -> {"date":..}; float -> "$x.xx" only if told via Money()."""
    def enc(v):
        if isinstance(v, Money): return money_str(v.v)
        if isinstance(v, dt.date): return {"date": v.isoformat()}
        return v
    return {"kind": "writeCells", "sheet": sheet, "topLeft": top_left, "rows": [[enc(v) for v in r] for r in rows]}


class Money:
    def __init__(self, v): self.v = round(float(v), 2)


def apply_payload(base, edits):
    return {"kind": "applyEdits", "base": base, "edits": edits}


def run_log_edit(next_row, now, task, result, charges_added, payments_added, checks, notes=""):
    """One row for the Run log tab (A to G). `now` is Jamaica time "YYYY-MM-DD HH:MM". The tab is append-only."""
    return edit_write("Run log", f"A{next_row}", [[now, task, result, charges_added, payments_added, checks, notes]])
