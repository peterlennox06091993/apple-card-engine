"""Which accounts pay the card, and what colour each gets.

Nothing here names a real account. The list comes from the data file: every (bank, ending) pair found on payments,
in order of first appearance (earliest payment first), then pairs found only on charges. Colours go by bank:
SoFi green, Capital One blue then purple, Apple Cash yellow, anything else gray.
Optional private extras (endings you want in the dropdowns before they are first used) live in config/accounts.json,
which is gitignored; see config/accounts.sample.json.
"""
import json, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
HEX = {"green": "#2e7d32", "blue": "#1565c0", "purple": "#6a1b9a", "yellow": "#f9a825", "gray": "#607d8b"}
SEQ = {"SoFi": ["green", "gray"], "Capital One": ["blue", "purple", "gray"], "Apple Cash": ["yellow"]}
MAX_SLOTS = 5  # the Payments summary block has room for five lines


def extras():
    p = os.path.join(ROOT, "config", "accounts.json")
    try:
        return json.load(open(p))
    except (OSError, ValueError):
        return {}


def slots(D):
    seen = []
    for p in sorted(D["payments"], key=lambda p: p["date"]):
        k = (p["bank"], None if p["bank"] == "Apple Cash" else p["account"])
        if k not in seen: seen.append(k)
    for c in D["charges"]:
        if c.get("bank") and c.get("account"):
            k = (c["bank"], None if c["bank"] == "Apple Cash" else c["account"])
            if k not in seen: seen.append(k)
    seen = [k for k in seen if k[1] != "n/a"]
    if len(seen) > MAX_SLOTS:
        raise ValueError(f"{len(seen)} paying accounts found; the summary has room for {MAX_SLOTS}")
    used, out = {}, []
    for bank, end in seen:
        i = used.get(bank, 0); used[bank] = i + 1
        seq = SEQ.get(bank, ["gray"])
        hue = seq[min(i, len(seq) - 1)]
        out.append({"bank": bank, "ending": end, "hue": hue, "color": HEX[hue], "label": bank if end is None else f"{bank} · {end}"})
    return out


def endings(D):
    e = [s["ending"] for s in slots(D) if s["ending"]]
    for x in extras().get("endings", []):
        if x not in e: e.append(x)
    return e + ["n/a"]


def banks(D):
    b = ["SoFi", "Capital One", "Apple Cash"]
    for s in slots(D):
        if s["bank"] not in b: b.append(s["bank"])
    return b


def color_for(D, bank, ending):
    for s in slots(D):
        if s["bank"] == bank and (s["ending"] == ending or bank == "Apple Cash"): return s["color"]
    return HEX["gray"]
