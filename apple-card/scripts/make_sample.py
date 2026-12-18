#!/usr/bin/env python3
"""Write fictional sample data (no real transactions) to data/sample/apple-card.sample.json.

Usage: make_sample.py [OUT.json]
The sample has the same shape as the real data file, and its numbers tie out on purpose:
owed now = expected opening + charges - payments + payments not yet in the bank feed.
"""
import json, sys, os
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "data", "sample", "apple-card.sample.json")
C = lambda d, m, c, a, st="Posted", paid=False, dp=None, b=None, ac=None, call=None, n=None: dict(
    date=f"2026-12-{d:02d}", merchant=m, category=c, amount=a, status=st, paid=paid, date_paid=f"2026-12-{dp:02d}" if dp else None, bank=b, account=ac, call=call, note=n)
charges = [
    C(1, "Corner Market", "Groceries", 64.20, paid=True, dp=6, b="SoFi", ac="1111", call="OK"),
    C(2, "Sample Streaming", "Subscriptions", 12.99, paid=True, dp=6, b="SoFi", ac="1111", call="OK"),
    C(3, "Blue Door Cafe", "Coffee Shops", 8.75, paid=True, dp=9, b="Capital One", ac="2222"),
    C(4, "North Gas", "Gas", 48.10),
    C(5, "Harbor Pizza", "Restaurants & Bars", 31.45),
    C(6, "Pine Pharmacy", "Medical", 22.30, paid=True, dp=9, b="Capital One", ac="2222", call="OK"),
    C(7, "Corner Market", "Groceries", 58.80),
    C(8, "Gadget Hub", "Electronics", 129.00, call="Question", n="Check the return window"),
    C(9, "Harbor Pizza", "Restaurants & Bars", 27.60),
    C(10, "North Gas", "Gas", 51.25, st="Pending"),
]
payments = [
    dict(date="2026-12-06", amount=77.19, bank="SoFi", account="1111", settles="No exact-amount charge", in_monarch="Yes", call=None, note=None),
    dict(date="2026-12-09", amount=31.05, bank="Capital One", account="2222", settles="No exact-amount charge", in_monarch="Yes", call="Confirmed", note=None),
    dict(date="2026-12-10", amount=22.30, bank="Capital One", account="2222", settles="Pine Pharmacy · 12/06", in_monarch="Not yet", call=None, note=None),
]
tc = round(sum(c["amount"] for c in charges), 2); tp = round(sum(p["amount"] for p in payments), 2)
ny = round(sum(p["amount"] for p in payments if p["in_monarch"] == "Not yet"), 2)
opening = 1500.00
data = dict(as_of="2026-12-10 09:00", owed_now=round(opening + tc - tp + ny, 2), expected_opening=opening, new_activity=[], email_checked=True,
            email_payments=[dict(date=p["date"], amount=p["amount"]) for p in payments], charges=charges, payments=payments)
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
json.dump(data, open(OUT, "w"), indent=1); print("wrote", OUT)
