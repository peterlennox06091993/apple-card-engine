# Apple Card review

A month-long review of one credit card: every charge, every payment, who paid it from which account, and whether the numbers agree across Monarch Money, Apple's payment emails and your own notes. Built so that most of it keeps itself up to date.

![Workflow](docs/workflow.svg)

Full explanation, diagrams and the "who may change what" table: [docs/WORKFLOW.md](docs/WORKFLOW.md).

## What is in here
```
apple-card/
  scripts/prepare.py        what the tasks read -> data file + sheet edits (runs reconcile, validates)
  scripts/reconcile.py      the matching rules as tested code: new charges/payments, statuses, balance tie-out
  scripts/sheet_io.py       sheet API results <-> rows; builds `writeCells` edits (key "kind")
  scripts/analysis.py       duplicate, large, stale-pending, unpaid-age and due-date alerts; confirm-first suggestions
  scripts/validate.py       checks the data file against docs/apple-card.schema.json
  scripts/accounts.py       paying accounts and their colours, derived from the data (no numbers in code)
  scripts/period.py         the review month, from config/review.json
  scripts/new_period.py     start a new month (see prompts/NEW_PERIOD.md)
  scripts/build_report.py   data.json -> tabbed HTML report + daily email + subject line
  scripts/build_xlsx.py     data.json -> Excel workbook (Summary, Charges, Payments, Alerts), recalculated
  scripts/build_app.py      builds the editable page from app/index.template.html and your accounts
  scripts/seed_app.py       data.json -> documents for the editable page's storage
  scripts/run_log.py        prints the edit that appends a row to the sheet's Run log tab
  scripts/alert_email.py    the shared design for every diagnostic, error and heartbeat email (docs/STANDARDS.md)
  scripts/health_check.py   tests every component; --heartbeat for the Sunday email
  scripts/privacy_scan.py   fails if real data would be committed
  scripts/gate.sh           every check CI runs (compile, tests, coverage, privacy, end to end)
  scripts/e2e.py            end-to-end rehearsal on fictional data
  scripts/make_sample.py    writes fictional sample data
  scripts/runlog.py         shared logging (logs/run.log, logs/events.jsonl) and clean error handling
  scripts/build_guide.py    builds docs/guide.html and docs/guide.pdf (shareable explanation)
  scripts/make_diagram.py   writes docs/workflow.svg
  mcp_server/server.py      read-only MCP server (status, unpaid, payments, health) for Claude Desktop
  app/index.template.html   the editable page source (built per account list by build_app.py)
  prompts/                  DAILY_UPDATE, DAILY_EMAIL, HEALTH_CHECK, NEW_PERIOD runbooks
  config/review.json        ids, schedule, period, alert thresholds, recipient (no balances)
  docs/                     guide.html and guide.pdf (start here), WORKFLOW.md, DATA.md, TESTING.md, apple-card.schema.json, workflow.svg
  test/                     python -m unittest discover -s test
  data/sample/              fictional sample (committed)
  data/ and out/            your real data and outputs (gitignored, never committed)
```

## Try it with the sample
```bash
cd apple-card
pip install -r requirements-dev.txt        # openpyxl, jsonschema, coverage, mcp; LibreOffice (soffice) is needed to store formula results
python3 scripts/build_report.py data/sample/apple-card.sample.json out
python3 scripts/build_xlsx.py   data/sample/apple-card.sample.json out/sample.xlsx
scripts/gate.sh                            # the full gate: tests, coverage, privacy, end to end
python3 scripts/health_check.py            # check every part on your data
```

## Use your real data
1. Put your data at `data/apple-card.json` (shape in [docs/DATA.md](docs/DATA.md)). It is gitignored.
2. `python3 scripts/build_xlsx.py data/apple-card.json out/Apple-Card-Review-December-2026.xlsx`
3. `python3 scripts/build_report.py data/apple-card.json out` then open `out/report.html`.

## The automation (three scheduled tasks in Claude)
| Time (Jamaica) | Task | Runbook | What it does |
|---|---|---|---|
| 07:43 | Apple Card sheet auto-update | `prompts/DAILY_UPDATE.md` | Reads Monarch and Apple emails, adds new rows to the Claude Sheet, updates statuses and the balance, runs accuracy checks. Never overwrites what you typed. |
| 08:17 | Apple Card daily review email | `prompts/DAILY_EMAIL.md` | Re-reads the sheet, Monarch and emails, runs `scripts/build_report.py`, sends the email with the HTML report attached. |
| 09:23 | Apple Card health check | `prompts/HEALTH_CHECK.md` | Tests every part and emails you only when something is wrong, with what was found and what to do. |

This repo is public and contains code only. The three tasks clone it at run time, write their private settings (recipient, sheet and account ids) into `config/review.json` from their own prompt (the committed file holds placeholders and is never committed with real values), check out the `stable` tag (moved by CI only after every gate passes) and follow the runbook, so a behaviour change is a commit here that must go green first. Each run adds a row to the sheet's Run log tab; a Sunday heartbeat email proves the checker itself is alive. Task ids are in `config/review.json`.

## Changing things
- New alert rule or email layout: `scripts/build_report.py` (the `A.append(...)` lines and the `em = ...` template). Add a test in `test/`.
- Different month: follow `prompts/NEW_PERIOD.md` (a config change plus a new sheet; the opening balance lives in the sheet).
- Sheet layout changed: update `scripts/sheet_io.py` (column lists), `scripts/build_xlsx.py` and the page's `pull()` function in `app/index.template.html`, then the tests.

## Privacy
This repository is public. It holds code, fictional sample data and placeholder config only: no recipient address, sheet or account ids, balances or transactions. The scheduled tasks keep those in their own private prompts.

Real transactions stay out of git: `.gitignore` excludes `apple-card/data/*` (except `data/sample/`), `apple-card/out/`, spreadsheets and dated reports, and a test plus the CI job fail if any of them is tracked. The email goes only to the address in `config/review.json`; the editable page and report are private artifacts.


Testing and what blocks a bad change: [docs/TESTING.md](docs/TESTING.md). Project standards (including the email design standard): [docs/STANDARDS.md](docs/STANDARDS.md). Turn the pre-commit hook on once per clone: `git config core.hooksPath .githooks` (from the repo root).
