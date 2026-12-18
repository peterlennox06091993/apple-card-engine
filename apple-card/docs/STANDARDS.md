# Project standards

These apply to everything added to this project. Each one is enforced by a test or a gate, not by memory.

## 1. Diagnostic, error and heartbeat emails

Set by Peter on 2026-12-18: a message that tells you something is wrong must be as clear and good-looking as the daily review, and read well on a phone.

An email of this kind **must**:
- use `scripts/alert_email.py` (the shared kit); the health check, every task failure and the "could not start" template all do
- open with a coloured header: eyebrow (which task), severity badge (Critical, Warning, Info, All clear), one-line headline, one-sentence summary, time
- say **what happened** in plain words, **what was and was not changed**, and **what to do next** as numbered steps, in that order
- show findings as cards, most severe first, each with what was checked, what was found and what to do
- keep raw errors in the separate "Technical details" box at the bottom, never in the headline or body
- be table-based with inline styles, 600px wide, with no external images, fonts or scripts, and ship a plain-text twin
- survive dark mode: every coloured block carries a solid `bgcolor` (no gradients, which dark-mode clients drop), the icon badge is a coloured table cell, and one `prefers-color-scheme: dark` style block plus `color-scheme` meta tags give it a proper dark palette
- escape every value it shows

Enforced by: `test/test_alert_email.py` (structure, ordering, escaping, no external resources, every severity, the health email, the "could not start" template kept in sync, and runbooks that still ask for a plain-text failure email fail the build).

Review it by eye too: render the email (headless Chrome screenshot, light and dark) whenever the kit changes and look at it at phone width.

To add a new kind of diagnostic email: write a spec dictionary and call `alert_email.render(spec)`. Do not hand-write HTML.

## 2. Real data never reaches git
`scripts/privacy_scan.py`, the pre-commit hook and CI (see TESTING.md).

## 3. Nothing the user typed is overwritten
Only `scripts/reconcile.py` produces sheet edits, and its tests assert it never writes Charges F to J or Payments C, D, G, H on existing rows.

## 4. Every sheet edit uses the key `kind`
Asserted in `test/test_reconcile.py` and in the end-to-end rehearsal.

## 5. Python 3.10 compatible
The Mac runs 3.10. `test/test_py310.py` and the CI matrix catch newer-only syntax.

## 6. Commits are plain human-authored messages
No AI attribution in commits or pull requests.
