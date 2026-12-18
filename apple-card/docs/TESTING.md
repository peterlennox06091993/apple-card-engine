# Testing and gates

The daily tasks run unattended, so the safety net is mechanical. Nothing reaches them unless every gate below passes, and the tasks only ever run the commit tagged `stable`.

## The pyramid (cheap and many at the bottom, few and broad at the top)

| Layer | What it proves | Where |
|---|---|---|
| Unit | The matching rules (`reconcile.py`), sheet parsing (`sheet_io.py`), alerts (`analysis.py`), account colours, schema | `test/test_reconcile.py`, `test_analysis.py`, `test_accounts_validate.py` |
| Component | Each script runs as the tasks run it: `prepare`, report, xlsx, page, health check, new period | `test/test_prepare.py`, `test_apple_card.py`, `test_period.py` |
| Contract | Data file matches `docs/apple-card.schema.json`; sheet edits use the key `kind`; the MCP server answers over real stdio | `scripts/validate.py`, `test_reconcile.py`, `test_mcp_server.py` |
| Compatibility | No syntax the Mac's Python 3.10 would reject; CI runs 3.10 and 3.12 | `test/test_py310.py`, CI matrix |
| Privacy | No real data, amounts, merchants or account endings in tracked files | `scripts/privacy_scan.py` |
| End to end | Simulated sheet, Monarch and Apple emails flow through every stage into the report, email, workbook and page | `scripts/e2e.py` |
| Live | The real sheet, Monarch, Hotmail, Gmail and the three tasks are reachable and fresh | `scripts/health_check.py --live`, run daily at 09:23 |

## The gates

1. **Pre-commit** (`.githooks/pre-commit`, turn on with `git config core.hooksPath .githooks`): compile, unit tests, privacy scan of staged files. A failing commit is refused.
2. **CI** (`.github/workflows/ci.yml`) on every push and pull request, and nightly: the full `scripts/gate.sh` on Python 3.10 and 3.12 (adds the coverage floor of 85% on the core modules, the tracked-file privacy scan, and the end-to-end rehearsal), plus the Node project's tests.
3. **Promotion**: only when every CI job is green on `main` does the `promote-stable` job move the `stable` tag. The scheduled tasks check out `stable`, so a bad push is simply never picked up.
4. **Runtime**: each task re-checks its own result (the numbers must tie out to the opening balance in the sheet), writes a row to the sheet's Run log tab, and emails you on failure. The Sunday heartbeat email means silence is never ambiguous.

## Run it yourself

```
pip install -r requirements-dev.txt
scripts/gate.sh            # everything CI runs
scripts/gate.sh --fast     # what the pre-commit hook runs
python3 scripts/e2e.py     # the rehearsal alone
python3 scripts/privacy_scan.py --history   # also reports what older commits contain
```

## What a failing gate means

- **Unit or component test fails**: a rule changed. Read the test name; it states the rule it protects.
- **Privacy scan fails**: a file contains something from your private data file. Remove it before committing; never commit around it.
- **Compatibility test fails**: a script uses an f-string form the Mac's Python 3.10 rejects; the message names the line.
- **Coverage below 85%**: new core logic has no test.
- **Tag not moving**: CI is red somewhere. The tasks keep running the last good version, which is the point.

## Known limits

- Branch protection (making CI a required check before merging to `main`) needs a paid plan for private repositories, so the hook and the `stable` tag stand in for it.
- The live path (Monarch, Hotmail, the sheet connector) cannot run in CI. It is covered by the daily 09:23 health check and by the checks each task runs on its own result.
- Git history already contains your account endings and an opening balance from early commits. It is a private repository; rewriting history is possible but is your call.
