# Data file shape

`data/apple-card.json` (private, gitignored). `data/sample/apple-card.sample.json` is a fictional example of the same shape.

```json
{
  "as_of": "2026-12-10 09:00",
  "owed_now": 1810.25,
  "expected_opening": 1500.00,
  "editable_url": "https://claude.ai/artifact/...",
  "new_activity": [{"date": "2026-12-18", "merchant": "Name", "amount": 12.5}],
  "email_checked": true,
  "email_payments": [{"date": "2026-12-16", "amount": 40.00}],
  "charges": [{
    "date": "2026-12-01", "merchant": "Name", "category": "Groceries", "amount": 64.2,
    "status": "Posted", "paid": true, "date_paid": "2026-12-06",
    "bank": "SoFi", "account": "1111", "call": "OK", "note": null
  }],
  "payments": [{
    "date": "2026-12-06", "amount": 77.19, "bank": "SoFi", "account": "1111",
    "settles": "Merchant · 12/01", "in_monarch": "Yes", "call": null, "note": null
  }]
}
```

- Amounts are positive numbers. `status` is `Posted` or `Pending`. `in_monarch` is `Yes` or `Not yet`.
- `bank`: SoFi, Capital One or Apple Cash. `account`: the last four digits as text, or `n/a`.
- `call` on charges: OK, Question, Dispute. On payments: Confirmed, Question, Problem.
- `date_paid` is an ISO date; the Excel and sheet views show it as `Dec 6 · Sun`.
- Implied opening balance = `owed_now - charges + payments - payments marked "Not yet"`. It should equal `expected_opening`.
