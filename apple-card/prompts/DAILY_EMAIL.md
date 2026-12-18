# Daily Apple Card email (runs 08:17 Jamaica time, after the sheet update)

Work alone, ask nothing. Email goes only to `emailTo` in `apple-card/config/review.json`.
Never write to Monarch. The only sheet write is the Run log row in step 8 (the 07:43 task does the rest). Hotmail is read-only.
If today (America/Jamaica) is after `periodEnd`, do nothing and reply "Review period ended".
Never commit or push. The data file you create below is private and gitignored; do not print it.

## Steps
1. The task prompt has already cloned the public repo to `/tmp/ace` and written the private `config/review.json`; work in `/tmp/ace/apple-card`. If that is not in place, send nothing and say so.
2. `cd apple-card && mkdir -p work && pip install -r requirements.txt`. Read Charges `A1:K200`, Payments `A10:H100`, Summary `B1:F45` (Claude Docs `read`, access as in prompts/DAILY_UPDATE.md); save each unedited result into `work/raw.json` as `charges_read`, `payments_read`, `summary_read`.
   If the sheet cannot be read, email Peter "Apple Card review could not read your review sheet today" and stop.
3. Monarch (read-only): `owed_now` and `monarch` exactly as DAILY_UPDATE step 2 (save both, plus `now` and `editable_url` from the config, in `work/raw.json`).
4. Apple emails (Hotmail): same search as DAILY_UPDATE step 3; `emails` and `email_checked` into `work/raw.json`.
5. `python3 scripts/prepare.py work/raw.json --data data/apple-card.json`. It builds the data file (the opening balance comes from the sheet, anything in Monarch but not on the sheet goes to `new_activity`) and validates it.
   Do NOT apply any sheet edit it proposes: the 07:43 task does that. Exit 1 only means a check failed; the email then shows the alert.
6. Build: `python3 scripts/build_report.py data/apple-card.json out`.
   Copy `out/report.html` to `out/Apple-Card-Review-YYYY-MM-DD.html` and take its sha256.
7. Send one email with Gmail `send_message`: to `emailTo`; subject = contents of `out/subject.txt`; htmlBody = `out/email.html` with newlines flattened to spaces
   (pass it as `sha256:<hash>:<absolute path>` if long); body = one plain-text line (alert counts, amount owed, payments confirmed by Apple emails);
   attachment = the dated report file (`sha256:<hash>:<absolute path>`, mimeType text/html). Do not change the email layout.
8. Append to the Run log: read `Run log!A1:A500`, count filled rows N, `python3 scripts/run_log.py $((N+1)) "<now>" "Daily email" "<Sent or Problem>" 0 0 "<k of n checks>" "<subject>"` and apply the printed edit with `update` (`{"kind":"applyEdits","base":<revision>,"edits":[<edit>]}`). This is the only write this task makes.
9. Reply with one line: subject sent and any warning that stood out.

## Failure email (the project's email standard, docs/STANDARDS.md)
Never send a plain-text diagnostic or error email. Write `work/alert.json` with: `eyebrow` ("Apple Card review · 08:17 daily email"), `severity` ("critical", or "warning" for a soft problem), `headline` (one short sentence),
`summary`, `when` (Jamaica time), `happened` (plain words, what went wrong and where), `done` and `not_done` (what was and was not changed, as short lists), `steps` (1 to 3 concrete next steps),
`details` (the exact error text), and `links` (`[["Open the review sheet", <sheet url from config/review.json>]]`).
Then `python3 scripts/alert_email.py work/alert.json --out work/alert` and send ONE Gmail `send_message` to `emailTo`: subject = `work/alert/subject.txt`, htmlBody = `work/alert/email.html`
(pass as `sha256:<hash>:<absolute path>` when long), body = `work/alert/email.txt`. If the script itself fails, send the same facts as plain text and say the template failed.

Send it if any step fails after one retry (repo unreadable, sheet unreadable, Monarch unreadable, build error, Gmail send error), headline e.g. "the 08:17 email did not complete", with `steps` ending "Open the scheduled task and run it by hand."
Then stop. An Apple-email search that fails is NOT a stop: continue with `email_checked` false (the report shows a warning).
