# Daily sheet update (runs 07:43 Jamaica time)

Goal: keep the review sheet current without Peter touching it. Work alone, ask nothing. Email only on failure (last section).
The matching rules live in tested code (`scripts/reconcile.py`, driven by `scripts/prepare.py`). This runbook only fetches inputs and applies the result.
Settings: `apple-card/config/review.json` (ids, Monarch account, period). The opening balance is read from the sheet (Summary C44); it is not in git.

## Rules
- Never write to Monarch (read-only tools only).
- Hotmail (Microsoft_365) is read-only: search and read only.
- Only apply the edits `prepare.py` produced. They never touch what Peter typed (Charges F to J, Payments C, D, G, H on existing rows).
- Never write a sheet edit by hand, and never rewrite one: if an edit looks wrong, stop and send the failure email.
- If Monarch cannot be read (retry once), change nothing and report the error.
- If today (America/Jamaica) is after `periodEnd`, do nothing and reply "Review period ended".

## Sheet access (Claude Docs connector)
Read: tool `read`, ref `{"object":"node","id":<nodeId>}`, container `{"kind":"project","id":<docId>}`, engine `workbook`,
payload `{"kind":"readCells","sheet":"Charges","range":"A1:K200"}`. Also `Payments` `A10:H100`, `Summary` `B1:F45`, `Run log` `A1:A500`.
Write: tool `update`, same ref/container/engine, payload `{"kind":"applyEdits","base":<latest revision>,"edits":[<one edit>]}`.
**Every edit has the key `"kind"` (not `"op"`).** One edit per call, each with the revision the previous call returned; on a stale-revision error re-read the revision and retry once.

## Steps
0. `cd apple-card && mkdir -p work && pip install -r requirements.txt`.
1. Read Charges, Payments, Summary (above). Save each unedited tool result into `work/raw.json` as `charges_read`, `payments_read`, `summary_read`.
2. Monarch: GetAccounts, find `monarchAccountId`; `owed_now` = absolute value of its balance.
   GetTransactions for that account from `periodStart` to today (`{"transaction_type":"All","account_ids":[...]}`), all pages.
   Save as `monarch`: `[{"date","merchant","category","amount","pending"}]`, amount negative for charges.
3. Apple emails (Hotmail): `outlook_email_search`, sender `appleEmailSender`, afterDateTime = the day before `periodStart`, limit 25; follow `nextCursor` while `moreResults` is true.
   Keep subject "Your payment has been received"; amount and date from "payment of $X you made on Dec D, 2026" (or "Khadijah made"). Ignore "statement is ready" and Apple Cash receipts.
   Save as `emails` `[{"date","amount"}]` and `email_checked` true; if the search failed twice, `emails` empty and `email_checked` false.
   Also put `now` ("YYYY-MM-DD HH:MM", Jamaica) and `owed_now` in `work/raw.json`.
4. `python3 scripts/prepare.py work/raw.json --data data/apple-card.json --reconcile work/reconcile.json`. It prints each change and each check; exit 1 means a check failed.
5. Apply every entry of `work/reconcile.json` → `edits`, in order, one `update` call each. If `edits` is empty, write nothing.
6. Re-read Charges and Payments, run `prepare.py` again on the fresh reads: `edits` must now be empty (nothing left to change) and the checks must pass.
7. Append to the Run log (always, even with no changes): read `Run log!A1:A500`, count the filled rows N, then
   `python3 scripts/run_log.py $((N+1)) "<now>" "Sheet update" "<OK or Problem>" <charges added> <payments added> "<k of n checks passed>" "<one line of notes>"`
   and apply the printed edit. If the problem email was sent, say so in the notes.

## Final reply
Counts added, statuses changed, new owed_now, each check with its exact difference when it failed, anything unreadable.

## Failure email (the project's email standard, docs/STANDARDS.md)
Never send a plain-text diagnostic or error email. Write `work/alert.json` with: `eyebrow` ("Apple Card review · 07:43 sheet update"), `severity` ("critical", or "warning" for a soft problem), `headline` (one short sentence),
`summary`, `when` (Jamaica time), `happened` (plain words, what went wrong and where), `done` and `not_done` (what was and was not changed, as short lists), `steps` (1 to 3 concrete next steps),
`details` (the exact error text), and `links` (`[["Open the review sheet", <sheet url from config/review.json>]]`).
Then `python3 scripts/alert_email.py work/alert.json --out work/alert` and send ONE Gmail `send_message` to `emailTo`: subject = `work/alert/subject.txt`, htmlBody = `work/alert/email.html`
(pass as `sha256:<hash>:<absolute path>` when long), body = `work/alert/email.txt`. If the script itself fails, send the same facts as plain text and say the template failed.

Send it when Monarch or the sheet cannot be read or written after one retry, or a step-4 or step-6 check fails by more than one cent; subject headline e.g. "the 07:43 sheet update found a problem".
Then still append the Run log row (result "Problem"). Normally no email is sent.
