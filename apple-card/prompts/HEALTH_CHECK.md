# Daily health check (runs 09:23 Jamaica time, after the sheet update and the email)

Goal: prove every component worked today, and email Peter only when something is wrong, saying what was found and what to do.
Work alone, ask nothing. Read-only everywhere: never write to Monarch, and the only sheet write is the Run log row in step 8, Hotmail is read-only, never commit or push.
Email goes only to `emailTo` in `apple-card/config/review.json`.

## Steps
1. The task prompt has already cloned the public repo to `/tmp/ace` and written the private `config/review.json`; work in `/tmp/ace/apple-card`. `pip install -r requirements.txt` if openpyxl is missing.
   If the repo cannot be read, send the failure email in step 6 with the finding "Repo: could not attach or read the repo", and stop.
2. Build today's data file exactly as steps 2 to 5 of `prompts/DAILY_EMAIL.md` (sheet read, Monarch, Apple emails, `prepare.py`). Do not build the report and do not send that email.
   Remember which of the three reads worked. A read that fails after one retry is a finding, not a reason to stop: keep going with the others.
3. Collect live facts into `data/live.json` (private, gitignored):
   ```json
   {
     "sheet_read":   {"ok": true,  "detail": "Charges 48 rows, Payments 33 rows"},
     "monarch_read": {"ok": true,  "detail": "balance and 60 transactions read"},
     "hotmail_read": {"ok": true,  "detail": "33 Apple payment emails"},
     "gmail_sent":   {"ok": true,  "detail": "sent 08:21"},
     "tasks": [
       {"name": "Apple Card sheet auto-update", "enabled": true, "last_status": "SUCCEEDED", "hours_since_last_run": 1.9, "max_hours": 26},
       {"name": "Apple Card daily review email", "enabled": true, "last_status": "SUCCEEDED", "hours_since_last_run": 1.2, "max_hours": 26}
     ],
     "artifacts": [{"name": "Editable page", "ok": true}, {"name": "HTML report", "ok": true}]
   }
   ```
   - `sheet_read`, `monarch_read`, `hotmail_read`: the outcome of step 2's reads (`ok` false with the error text in `detail`).
   - `gmail_sent`: Gmail `search_threads` with `in:sent subject:"Apple Card Daily Review" newer_than:1d`; ok when at least one thread is from today (Jamaica time).
   - `tasks`: `list_triggers` (ids in `config/review.json`, `scheduledTasks`). `hours_since_last_run` = now minus `last_run.fired_at`; `last_status` = `last_run.status`; copy `enabled`.
   - `artifacts`: if an artifact tool is available, `get_artifact` for the editable page and HTML report slugs in the config; otherwise leave the list empty.
4. Run `python3 scripts/health_check.py --live data/live.json --out health`, adding `--heartbeat` when today (America/Jamaica) is a Sunday. It runs the unit tests, the data checks and builds, and judges the live facts.
   It prints the subject and every critical or warning finding and exits 0 (all good), 1 (warnings) or 2 (critical).
5. If the exit code is 0 and it is not Sunday: send nothing. Reply "All checks passed" with the count of checks.
   On Sundays, send the heartbeat email (step 6, using `health/subject.txt` and `health/email.html`) even when everything passed: a week with no email at all would otherwise mean either "all fine" or "the checker died", and Peter could not tell which.
6. If the exit code is 1 or 2, it is a Sunday heartbeat, or any step above failed in a way the script could not judge: send one Gmail `send_message` to `emailTo`:
   subject = `health/subject.txt` (or "Apple Card review could not run its health check" if the script did not run);
   htmlBody = `health/email.html` with newlines flattened to spaces (pass as `sha256:<hash>:<absolute path>` when long);
   body = `health/email.txt` if present, else one plain line with the counts. Do not change the layout.
   If the script did not run (or the repo could not be read), build the email with the failure-email recipe below instead.
   If the exit code is 2 (critical), also send a phone notification when a `PushNotification` tool is available (load it with ToolSearch): one short line with the subject. Email stays the detailed record; if the tool is not there, skip silently.
7. Append to the Run log (Claude Docs `update`, edit key `"kind"`): `python3 scripts/run_log.py $((N+1)) "<now>" "Health check" "<OK/Warning/Critical>" 0 0 "<passed> of <total> checks" "<subject>"`, N = filled rows of `Run log!A1:A500`.
8. Reply with one line: the subject, and the findings that stood out.

## Same-day failure alerts in the other two tasks
`DAILY_UPDATE.md` and `DAILY_EMAIL.md` send Peter a short failure email themselves when a step fails (see their "On failure" sections), so a problem is reported within minutes, not at 09:23.

## Failure email (the project's email standard, docs/STANDARDS.md)
Never send a plain-text diagnostic or error email. Write `work/alert.json` with: `eyebrow` ("Apple Card review · 09:23 health check"), `severity` ("critical", or "warning" for a soft problem), `headline` (one short sentence),
`summary`, `when` (Jamaica time), `happened` (plain words, what went wrong and where), `done` and `not_done` (what was and was not changed, as short lists), `steps` (1 to 3 concrete next steps),
`details` (the exact error text), and `links` (`[["Open the review sheet", <sheet url from config/review.json>]]`).
Then `python3 scripts/alert_email.py work/alert.json --out work/alert` and send ONE Gmail `send_message` to `emailTo`: subject = `work/alert/subject.txt`, htmlBody = `work/alert/email.html`
(pass as `sha256:<hash>:<absolute path>` when long), body = `work/alert/email.txt`. If the script itself fails, send the same facts as plain text and say the template failed.

The health script's own email (`health/email.html`) is already built with the same kit; use the recipe above only when the script could not run.
