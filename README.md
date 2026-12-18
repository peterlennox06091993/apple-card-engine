# apple-card-engine

Code for a personal Apple Card monthly review: reconcile charges and payments from Monarch Money, Apple payment emails and a hand-kept sheet, then build a report, a daily email and health checks.

Everything lives in [`apple-card/`](apple-card/README.md). This repository is public and contains code, fictional sample data and placeholder config only. Real data, recipient addresses and ids are never committed (`apple-card/scripts/privacy_scan.py`, a pre-commit hook and CI enforce it).

Turn on the hook once per clone: `git config core.hooksPath .githooks`
