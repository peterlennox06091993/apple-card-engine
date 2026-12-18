#!/usr/bin/env python3
"""Build docs/guide.html (self-contained, shareable) and, if Chrome is installed, docs/guide.pdf.

Usage: build_guide.py [--no-pdf]
The guide holds no real data: it uses the fictional sample and generic wording.
"""
import base64, os, re, subprocess, sys, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import runlog
log = runlog.install_excepthook("build_guide")
ROOT = runlog.ROOT; DOCS = os.path.join(ROOT, "docs")
b64 = lambda p: base64.b64encode(open(os.path.join(DOCS, p), "rb").read()).decode()
svg = re.sub(r'<rect width="680"[^>]*/>', "", open(os.path.join(DOCS, "workflow.svg")).read(), count=1)
svg = svg.replace('width="100%"', 'width="100%" style="max-width:640px;display:block;margin:0 auto"', 1)

CSS = """
@page{size:Letter;margin:16mm 14mm}
*{box-sizing:border-box}
body{font:15px/1.6 -apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:#1f2933;margin:0;background:#f4f6f9}
.wrap{max-width:860px;margin:0 auto;padding:0 22px 60px}
header.hero{background:linear-gradient(135deg,#14284b,#2a4d7a);color:#fff;padding:44px 0 36px}
header.hero .wrap{padding-bottom:0}
.eyebrow{font-size:12px;letter-spacing:2px;opacity:.8}
h1{font-size:34px;margin:6px 0 8px}
.lede{font-size:17px;max-width:640px;opacity:.95}
nav.toc{background:#fff;border:1px solid #dde3ea;border-radius:10px;padding:16px 22px;margin:22px 0}
nav.toc b{display:block;margin-bottom:6px}
nav.toc ol{columns:2;margin:0;padding-left:20px}
nav.toc a{color:#14284b;text-decoration:none}
section{background:#fff;border:1px solid #dde3ea;border-radius:10px;padding:24px 28px;margin:18px 0;break-inside:auto}
h2{font-size:22px;margin:0 0 4px;color:#14284b}
h2 .n{display:inline-block;background:#14284b;color:#fff;border-radius:50%;width:30px;height:30px;line-height:30px;text-align:center;font-size:15px;margin-right:10px}
h3{font-size:16px;margin:20px 0 6px;color:#14284b}
p{margin:8px 0}
table{border-collapse:collapse;width:100%;margin:12px 0;font-size:14px}
th{background:#eef2f7;text-align:left;padding:8px 10px;border:1px solid #dde3ea}
td{padding:8px 10px;border:1px solid #dde3ea;vertical-align:top}
tr{break-inside:avoid}
code{background:#eef2f7;padding:1px 6px;border-radius:4px;font:13px ui-monospace,Menlo,Consolas,monospace}
pre{background:#14284b;color:#e8eef7;padding:14px 16px;border-radius:8px;overflow:auto;font:13px/1.5 ui-monospace,Menlo,Consolas,monospace;break-inside:avoid}
.callout{border-left:4px solid #2a4d7a;background:#eef4fb;padding:10px 14px;margin:14px 0;border-radius:0 8px 8px 0;break-inside:avoid}
.callout.warn{border-color:#e65100;background:#fff3e0}
.callout.ok{border-color:#2e7d32;background:#e8f5e9}
.pill{display:inline-block;padding:1px 9px;border-radius:10px;font-size:12px;font-weight:700}
.p-now{background:#ffebee;color:#b71c1c}.p-next{background:#fff3e0;color:#e65100}.p-later{background:#e3f2fd;color:#1565c0}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.card{border:1px solid #dde3ea;border-radius:8px;padding:12px 14px;background:#fafbfc;break-inside:avoid}
.card b{color:#14284b}
img{max-width:100%;border:1px solid #dde3ea;border-radius:8px;display:block;margin:12px auto}
figure{margin:10px 0;break-inside:avoid}figcaption{font-size:13px;color:#52606d;text-align:center}
.time{font:700 13px ui-monospace,Menlo,monospace;color:#14284b;white-space:nowrap}
footer{font-size:12px;color:#52606d;text-align:center;margin-top:26px}
@media print{#pieces,#accuracy,#health,#recs{break-before:page}body{background:#fff;font-size:12.5px}section{border:none;padding:10px 0;margin:10px 0}header.hero{padding:26px 0 20px}.grid{gap:8px}nav.toc{display:none}h2{break-after:avoid}}
@media(max-width:640px){.grid{grid-template-columns:1fr}nav.toc ol{columns:1}}
"""

def sec(n, title, body, id_):
    return f'<section id="{id_}"><h2><span class="n">{n}</span>{title}</h2>{body}</section>'

S = []
S.append(sec(1, "What this is and why it exists", """
<p>The Apple Card review answers one question every day: <b>"Does what Apple says I owe match what I actually charged and paid, and who paid what from which account?"</b></p>
<p>Three sources know part of the answer: <b>Monarch Money</b> (the charges and the balance), <b>Apple's payment emails</b> (proof that a payment was received) and <b>you</b> (which bank account paid, and whether a charge is fine). No single source is complete, so the system lines them up, flags every gap, and tells you where the numbers disagree.</p>
<div class="callout"><b>An analogy.</b> Think of a small shop's ledger book. Monarch is the till roll, the Apple emails are the bank's receipts, and the sheet is the ledger where everything is written once. Two night clerks (scheduled tasks) tidy the ledger and send a morning summary, and an auditor (the health check) walks through afterwards and phones you only if a figure does not add up.</div>
<h3>What you get</h3>
<ul><li>A <b>Claude Sheet</b> you edit by hand: Summary, Charges, Payments and Alerts tabs.</li>
<li>An <b>editable web page</b> that saves every change you make.</li>
<li>An <b>Excel copy</b> set up the same way, for offline use.</li>
<li>A <b>daily email</b> with colour-coded alerts and the full HTML report attached.</li>
<li>A <b>daily health check</b> that emails you only when something is wrong, with what was found and what to do about it.</li></ul>""", "what"))

S.append(sec(2, "The whole picture", f"""
<p>Read it top to bottom. Information flows down; the three grey boxes at the top are the sources of truth, the green boxes are scheduled tasks that run without you, and the purple boxes are views you can open and edit.</p>
<figure>{svg}<figcaption>The workflow, from sources to alerts</figcaption></figure>""", "picture"))

S.append(sec(3, "The pieces, one by one", """
<table><tr><th>Piece</th><th>What it does</th><th>Where it lives</th><th>Who may change it</th></tr>
<tr><td><b>Monarch Money</b></td><td>Holds every Apple Card charge and the current balance.</td><td>Monarch (read-only for this system)</td><td>Nothing here ever writes to Monarch</td></tr>
<tr><td><b>Apple payment emails</b></td><td>"Your payment has been received" messages prove a payment arrived.</td><td>Your Hotmail inbox (read-only)</td><td>Never touched</td></tr>
<tr><td><b>Claude Sheet</b></td><td>The ledger. One row per charge, one per payment, plus a summary and alerts.</td><td>Claude (private)</td><td>You, and the 07:43 task for new rows only</td></tr>
<tr><td><b>07:43 sheet update</b></td><td>Adds new charges and payments, flips Pending to Posted, updates the balance, runs accuracy checks.</td><td>Scheduled task, runbook <code>prompts/DAILY_UPDATE.md</code></td><td>Edit the runbook in the repo</td></tr>
<tr><td><b>08:17 daily email</b></td><td>Re-reads everything, builds the report and email, sends both to you.</td><td>Scheduled task, <code>prompts/DAILY_EMAIL.md</code> plus <code>scripts/build_report.py</code></td><td>Edit the script or runbook in the repo</td></tr>
<tr><td><b>09:23 health check</b></td><td>Tests every piece, emails you only on a problem.</td><td>Scheduled task, <code>prompts/HEALTH_CHECK.md</code> plus <code>scripts/health_check.py</code></td><td>Edit in the repo</td></tr>
<tr><td><b>Editable page</b></td><td>A web page with the same rows. Every edit saves instantly. "Pull from sheet" adds new rows.</td><td>Claude artifact (private), source <code>app/index.html</code></td><td>You</td></tr>
<tr><td><b>Excel copy</b></td><td>Offline workbook with formulas, dropdowns and colours.</td><td><code>scripts/build_xlsx.py</code> builds it</td><td>You (your copy)</td></tr>
<tr><td><b>GitHub repo</b></td><td>All the code, runbooks, tests and docs. Contains no real financial data.</td><td>GitHub, public repository <code>apple-card-engine</code> (code only), and your Mac</td><td>You</td></tr></table>
<div class="callout warn"><b>Two ways to edit.</b> The sheet and the editable page each keep their own copy of your notes. The page can read the sheet, but cannot write to it. Pick one as your main place to type, and treat the other as a viewer. Section 11 explains why this matters.</div>""", "pieces"))

S.append(sec(4, "A day in the life", """
<table><tr><th>Time (Jamaica)</th><th>What happens</th><th>What you see</th></tr>
<tr><td class="time">07:43</td><td><b>Sheet update.</b> Reads Monarch and the Apple emails. New charge? Adds a row marked Unpaid with a note "Auto-added". New payment? Adds a row. Pending charge now posted? Changes the status. Updates the balance. Never overwrites anything you typed.</td><td>New rows in the sheet. Nothing in your inbox unless it failed.</td></tr>
<tr><td class="time">08:17</td><td><b>Daily email.</b> Re-reads the sheet, Monarch and the emails, builds the report, checks the maths, sends one email with the HTML report attached.</td><td>The review email in Gmail.</td></tr>
<tr><td class="time">09:23</td><td><b>Health check.</b> Confirms both tasks ran and succeeded, the email was sent, Monarch, Hotmail and the sheet are all reachable, the maths ties out, the code still passes its tests, and no private data is in git.</td><td>Silence if all is well. An alert email if not.</td></tr>
<tr><td class="time">Any time</td><td><b>You.</b> Mark charges Paid, pick the bank and account from the dropdowns, add a call (OK, Question, Dispute) and notes. The next morning's run respects every cell you filled.</td><td>Your changes are safe.</td></tr></table>
<h3>The daily email</h3>
<p>This is a sample built from fictional data, so you can see the layout. The real one has your figures and the full HTML report attached.</p>
<figure><img alt="Sample daily review email" src="data:image/png;base64,"""+b64("img/sample-email.png")+"""" style="max-width:520px"><figcaption>Top of the daily email (sample data)</figcaption></figure>""", "day"))

S.append(sec(5, "How accuracy is protected", """
<p>Accuracy rests on one equation, the <b>tie-out</b>. On the first day of the period you know exactly what you owed. Every day after that:</p>
<pre>owed now  -  all charges  +  all payments  -  payments Monarch has not shown yet  =  the opening balance</pre>
<p>If that is not equal to the opening balance (to the cent), a row is missing, doubled or wrong. A worked example with the fictional sample: owed now $1,846.20, minus charges $454.44, plus payments $130.54, minus the $22.30 payment Monarch has not shown yet, equals $1,500.00, the sample's opening balance. It ties out.</p>
<h3>Four independent checks</h3>
<div class="grid">
<div class="card"><b>1. Sheet vs Monarch</b><br>Every Monarch charge has a sheet row with the same amount and a close date. A charge in Monarch but not the sheet is flagged.</div>
<div class="card"><b>2. Sheet vs Apple emails</b><br>Every payment row has an Apple email with the same amount, and every email has a row. This is the proof a payment really happened.</div>
<div class="card"><b>3. The tie-out equation</b><br>Catches anything the two checks above miss, such as a changed amount or a missing row on both sides.</div>
<div class="card"><b>4. Row sanity</b><br>Statuses are valid, amounts are positive, a Paid charge has a date, bank and account.</div></div>
<h3>Rules that keep your data safe</h3>
<ul><li>Cells you type in (Paid?, Date paid, Paid from, Account, My call, My notes) are <b>never overwritten</b>. Automation only adds new rows and changes the specific status cells it owns.</li>
<li>Monarch is <b>read-only</b> for this system. Hotmail is read-only.</li>
<li>The email goes <b>only to your own address</b>, set in the config and repeated in each task.</li>
<li><b>Real financial data never enters git.</b> The ignore rules, a unit test and a GitHub check all fail if a private file is ever tracked.</li></ul>""", "accuracy"))

S.append(sec(6, "Testing, logging, error handling and alerts", """
<h3>The health check</h3>
<p><code>scripts/health_check.py</code> runs every check, prints a one-line verdict, saves a JSON report and, only when something is wrong, writes the alert email. It exits 0 (all good), 1 (warnings) or 2 (critical), so it also works in any automation.</p>
<table><tr><th>Part</th><th>Check</th><th>Level if it fails</th></tr>
<tr><td>Repo</td><td>All required files present; config valid and the recipient is correct</td><td>Critical</td></tr>
<tr><td>Code</td><td>All unit tests pass</td><td>Critical</td></tr>
<tr><td>Data</td><td>Data file readable; refreshed in the last 36 hours (warning), 60 hours (critical)</td><td>Warning / Critical</td></tr>
<tr><td>Accuracy</td><td>Tie-out equals the opening balance; every payment has an Apple email and the reverse; nothing in Monarch missing from the sheet</td><td>Critical / Warning</td></tr>
<tr><td>Sheet rows</td><td>Valid statuses, positive amounts, Paid rows complete</td><td>Warning</td></tr>
<tr><td>Report and workbook</td><td>Both still build from your data</td><td>Critical</td></tr>
<tr><td>Privacy</td><td>Git tracks no private file</td><td>Critical</td></tr>
<tr><td>Sheet, Monarch, Hotmail, Gmail</td><td>Each can be reached; today's email is in Sent</td><td>Critical</td></tr>
<tr><td>Scheduled tasks</td><td>Each ran in the last 26 hours, succeeded and is switched on</td><td>Critical</td></tr>
<tr><td>Artifacts</td><td>The editable page and HTML report still open</td><td>Warning</td></tr></table>
<h3>What an alert looks like</h3>
<figure><img alt="Sample health alert" src="data:image/png;base64,"""+b64("img/sample-alert.png")+"""" style="max-width:600px"><figcaption>Every finding says what was checked, what was found, and what to do</figcaption></figure>
<h3>The email standard</h3>
<p>Every diagnostic or error email follows one design, enforced by <code>docs/STANDARDS.md</code> and by tests. It must survive dark mode: solid background colours (no gradients), a severity badge made from a coloured table cell, one style block with a dark colour scheme, and a light-and-dark render check before it ships. It always says what was checked, what was found and what to do, and keeps raw error text in a separate box.</p>
<h3>Three layers of notification</h3>
<ol><li><b>Failure inside a task.</b> If the 07:43 or 08:17 task hits an error, it emails you within minutes with the step and the exact error text.</li>
<li><b>Daily audit.</b> The 09:23 health check catches problems a task cannot see in itself: a task that never started, a stale sheet, drift between sources.</li>
<li><b>Task could not even start.</b> If the repo cannot be loaded, the task says so by email instead of failing silently.</li></ol>
<h3>Logging</h3>
<p>Every script writes to <code>logs/run.log</code> (readable lines, rotated automatically) and <code>logs/events.jsonl</code> (one JSON line per event, easy to search). An uncaught error is logged with its full traceback, and you see a single clear line instead of a wall of code. The logs stay on your machine and are not committed. For the scheduled cloud runs, each run's output is kept in that task's run history.</p>
<h3>Run it yourself</h3>
<pre>cd ~/Github/apple-card-engine/apple-card
scripts/gate.sh                                # the full gate: tests, coverage, privacy, end to end
python3 -m unittest discover -s test -v        # unit and component tests only
python3 scripts/health_check.py                # offline checks on your data
python3 scripts/health_check.py --heartbeat    # also write the email even when all is well (Sunday heartbeat)
grep -i error logs/run.log                     # recent problems</pre>""", "health"))

S.append(sec(7, "The code and the repo", """
<table><tr><th>Path (inside <code>apple-card/</code>)</th><th>Purpose</th></tr>
<tr><td><code>scripts/build_report.py</code></td><td>Turns the data file into the tabbed HTML report, the email and the subject line.</td></tr>
<tr><td><code>scripts/build_xlsx.py</code></td><td>Builds the Excel workbook and recalculates it so every formula shows a value.</td></tr>
<tr><td><code>scripts/health_check.py</code></td><td>The checks and the alert email.</td></tr>
<tr><td><code>scripts/runlog.py</code></td><td>Shared logging and clean error handling.</td></tr>
<tr><td><code>scripts/prepare.py</code>, <code>reconcile.py</code>, <code>sheet_io.py</code></td><td>The matching rules as tested code: they turn what the task read into the data file and the exact sheet edits to apply.</td></tr>
<tr><td><code>scripts/analysis.py</code></td><td>Duplicate, large, stale-pending, unpaid-age and due-date alerts, plus confirm-first suggestions.</td></tr>
<tr><td><code>scripts/validate.py</code>, <code>docs/apple-card.schema.json</code></td><td>The data file contract, checked before every build.</td></tr>
<tr><td><code>scripts/privacy_scan.py</code>, <code>gate.sh</code>, <code>e2e.py</code>, <code>.githooks/</code></td><td>The gates: pre-commit, CI and the end-to-end rehearsal (docs/TESTING.md).</td></tr>
<tr><td><code>mcp_server/server.py</code></td><td>Read-only MCP server so Claude Desktop can answer "what is unpaid?" from your data.</td></tr>
<tr><td><code>scripts/seed_app.py</code>, <code>scripts/build_app.py</code>, <code>app/index.template.html</code></td><td>The editable page, its starting data and the builder that fills in your accounts.</td></tr>
<tr><td><code>scripts/build_guide.py</code></td><td>Builds this guide.</td></tr>
<tr><td><code>prompts/DAILY_UPDATE.md</code>, <code>DAILY_EMAIL.md</code>, <code>HEALTH_CHECK.md</code></td><td>The step-by-step instructions each scheduled task follows. Change behaviour by editing these.</td></tr>
<tr><td><code>config/review.json</code></td><td>Recipient, time zone, end date, ids of the sheet, page and tasks.</td></tr>
<tr><td><code>data/sample/</code></td><td>Fictional data for tests and demos. The only data in git.</td></tr>
<tr><td><code>test/</code></td><td>Unit, component, contract and compatibility tests, run by the pre-commit hook and on every push by GitHub.</td></tr>
<tr><td><code>data/</code>, <code>out/</code>, <code>logs/</code>, <code>health/</code></td><td>Your real data and outputs. Ignored by git, on your Mac only.</td></tr></table>
<h3>How a change reaches production</h3>
<p>You edit a script or runbook and commit; the pre-commit hook runs the fast gate. After you push, GitHub runs the full gate on Python 3.10 and 3.12, and only when it is green does it move the <code>stable</code> tag. The scheduled tasks clone the <code>stable</code> tag, so a broken push is never picked up.</p>
<h3>Why the repository is public and holds no private settings</h3>
<p>The scheduled tasks that can read your Claude Sheet run in a session that cannot attach a private repository. So the code lives in a public, code-only repository, and each task begins by cloning it, then writes your private settings (recipient, sheet ids, account id) into <code>config/review.json</code> from the task's own prompt. The committed file holds placeholders such as <code>you@example.com</code>. The health check refuses to run on placeholders, so a task that forgot this step fails loudly instead of emailing the wrong place. CI sets a flag that allows the placeholders, and checks that no real data is tracked.</p>
<div class="callout"><b>An analogy.</b> The repository is a printed recipe book anyone may read. Your actual guest list and addresses are on a sticky note the cook carries, and the cook will not start without it.</div>""", "code"))

S.append(sec(8, "Everyday how-to", """
<table><tr><th>I want to…</th><th>Do this</th></tr>
<tr><td>Mark a charge as paid</td><td>Sheet: Charges tab, set Paid? to Paid, pick the date, bank and account from the dropdowns. The page works the same way.</td></tr>
<tr><td>See today's numbers</td><td>Open the daily email, or open the attached HTML report and use its tabs.</td></tr>
<tr><td>Rebuild the report by hand</td><td><code>python3 scripts/build_report.py data/apple-card.json out</code></td></tr>
<tr><td>Rebuild the Excel file</td><td><code>python3 scripts/build_xlsx.py data/apple-card.json out/Apple-Card-Review.xlsx</code></td></tr>
<tr><td>Run a scheduled task now</td><td>Open it in Claude's scheduled tasks and choose run now.</td></tr>
<tr><td>Change who gets the email</td><td>Update <code>emailTo</code> in the config and in each task's prompt.</td></tr>
<tr><td>Start a new month</td><td>Follow <code>prompts/NEW_PERIOD.md</code>: copy the sheet, set Summary C44, run <code>scripts/new_period.py YYYY-MM</code>, update ids, push.</td></tr></table>""", "howto"))

S.append(sec(9, "Troubleshooting", """
<table><tr><th>Symptom</th><th>Likely cause</th><th>Fix</th></tr>
<tr><td>No daily email</td><td>Task failed or Gmail disconnected</td><td>The health alert or the task's own failure email should already say which. Otherwise open the task run history.</td></tr>
<tr><td>"Does not tie out"</td><td>A missing, doubled or changed row</td><td>Compare the Charges and Payments rows with Monarch and the Apple emails for the difference amount.</td></tr>
<tr><td>Monarch critical</td><td>Connection expired</td><td>Reconnect Monarch in connector settings, check the Apple Card account still syncs.</td></tr>
<tr><td>Payment has no Apple email</td><td>Email search failed, or the payment is not real</td><td>Reconnect Microsoft 365 or look for the email by hand.</td></tr>
<tr><td>Page does not show new rows</td><td>"Pull from sheet" needs your approval of the connector</td><td>Open the page, press Pull from sheet, approve.</td></tr>
<tr><td>Excel shows blank formulas</td><td>Built with <code>--no-recalc</code></td><td>Rebuild without that flag (needs LibreOffice installed).</td></tr></table>""", "trouble"))

S.append(sec(10, "Review: what is strong", """
<div class="grid">
<div class="card"><b>Clear single source of truth.</b> The sheet is the ledger; every other view is derived. That keeps reconciliation simple.</div>
<div class="card"><b>Three-way verification.</b> Monarch, Apple emails and the tie-out equation cross-check one another, so one bad source cannot slip through.</div>
<div class="card"><b>Safe by design.</b> Additive updates, read-only sources, your cells protected, real data kept out of git, one recipient.</div>
<div class="card"><b>Behaviour lives in the repo.</b> Runbooks and scripts are versioned and tested, so a change is a commit, not a hunt through a task's settings.</div>
<div class="card"><b>Failures are loud.</b> Three layers of alert, each saying what was found and what to do.</div>
<div class="card"><b>Reproducible.</b> Fictional sample data lets anyone, including a future you, run the whole thing end to end.</div></div>""", "strong"))

S.append(sec(11, "Review: the 14 recommendations and where each stands", """
<p>Every recommendation from the review was taken up. Here is what was built, and the one that needs a decision from you.</p>
<table><tr><th>#</th><th>Recommendation</th><th>Status</th></tr>
<tr><td>1</td><td>Pin the tasks to a stable tag</td><td><span class="pill p-now">Done</span> CI moves <code>stable</code> only after every gate passes; tasks check it out. Branch protection needs a paid plan on a private repo, so the hook and the tag stand in.</td></tr>
<tr><td>2</td><td>Weekly heartbeat</td><td><span class="pill p-now">Done</span> Sunday email from the health task (<code>--heartbeat</code>).</td></tr>
<tr><td>3</td><td>Opening balance in one place</td><td><span class="pill p-now">Done</span> Sheet cell Summary C44; the prompts no longer carry it.</td></tr>
<tr><td>4</td><td>Durable run history</td><td><span class="pill p-now">Done</span> "Run log" tab, one row per task run.</td></tr>
<tr><td>5</td><td>Matching rules as tested code</td><td><span class="pill p-now">Done</span> <code>reconcile.py</code>, with tests for each rule.</td></tr>
<tr><td>6</td><td>Month as a setting</td><td><span class="pill p-now">Done</span> Period in config, <code>new_period.py</code> and a runbook.</td></tr>
<tr><td>7</td><td>One place to type</td><td><span class="pill p-now">Done</span> The sheet is the source of truth; the page says so and shows drift after a pull.</td></tr>
<tr><td>8</td><td>Data schema</td><td><span class="pill p-now">Done</span> JSON Schema checked by every builder and the health check.</td></tr>
<tr><td>9</td><td>CI on schedule and pull requests, with coverage</td><td><span class="pill p-now">Done</span> Nightly run, Python 3.10 and 3.12, 85% floor on the core modules.</td></tr>
<tr><td>10</td><td>MCP server</td><td><span class="pill p-now">Done</span> Read-only: status, unpaid, payments, health check; tested over real stdio.</td></tr>
<tr><td>11</td><td>Proactive and anomaly alerts</td><td><span class="pill p-now">Done</span> Duplicates, large charges, stale pending, aging unpaid, optional due date.</td></tr>
<tr><td>12</td><td>Confirm-first suggestions</td><td><span class="pill p-now">Done</span> Shown as Info in the email; nothing is changed without you.</td></tr>
<tr><td>13</td><td>More than one card</td><td><span class="pill p-next">Needs you</span> The code is account-agnostic now, but each card needs its own sheet; tell me which cards.</td></tr>
<tr><td>14</td><td>Push notifications for critical alerts</td><td><span class="pill p-now">Done</span> On a critical finding the health task also sends a phone notification when its session offers that tool; email remains the detailed record.</td></tr></table>
<h3>Known limits today</h3>
<ul><li>Monarch lags: its balance does not include a payment until it syncs, which the tie-out accounts for by listing it as "Not yet".</li>
<li>The live path (Monarch, Hotmail, the sheet connector) cannot run in CI; the daily health check covers it.</li>
<li>Early commits in the old private <code>finance-dashboard</code> repository contain your account endings and an opening balance. The public engine repository started with a clean history and has none. Rewriting the private history is possible if you want it.</li>
<li>The sheet's Alerts tab is a snapshot; the daily email is the source of truth for alerts.</li>
<li>Dropdowns and formatting in the sheet are prepared down to row 60.</li></ul>""", "recs"))

S.append(sec(12, "Glossary", """
<table><tr><th>Term</th><th>Meaning</th></tr>
<tr><td>Scheduled task</td><td>A job in Claude that runs on a timetable without you and follows a written runbook.</td></tr>
<tr><td>Runbook</td><td>The step-by-step instructions a task follows. Plain text in the repo.</td></tr>
<tr><td>Connector</td><td>A permissioned link from Claude to one of your apps (Monarch, Gmail, Microsoft 365).</td></tr>
<tr><td>Tie-out</td><td>The equation that proves the numbers agree (section 5).</td></tr>
<tr><td>Artifact</td><td>A page Claude publishes privately for you, such as the editable page.</td></tr>
<tr><td>CI</td><td>Continuous integration: GitHub runs the tests on every push.</td></tr>
<tr><td>MCP</td><td>Model Context Protocol, a standard way to give an AI assistant tools.</td></tr>
<tr><td>Heartbeat</td><td>A regular "still alive" signal, so silence can be noticed.</td></tr></table>""", "glossary"))

toc = "".join(f'<li><a href="#{i}">{t}</a></li>' for i, t in [("what", "What this is"), ("picture", "The whole picture"), ("pieces", "The pieces"), ("day", "A day in the life"), ("accuracy", "How accuracy is protected"), ("health", "Testing, logging and alerts"), ("code", "The code and repo"), ("howto", "Everyday how-to"), ("trouble", "Troubleshooting"), ("strong", "Review: strengths"), ("recs", "Review: recommendations"), ("glossary", "Glossary")])
html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Apple Card Review: how it works</title><style>{CSS}</style></head><body>
<header class="hero"><div class="wrap"><div class="eyebrow">PERSONAL FINANCE AUTOMATION · GUIDE</div><h1>Apple Card Review: how it works</h1><div class="lede">A plain-language tour of the automated review: what each part does, how the numbers are kept accurate, how problems are caught, and where to take it next.</div></div></header>
<div class="wrap"><nav class="toc"><b>Contents</b><ol>{toc}</ol></nav>{''.join(S)}
<footer>Apple Card Review guide · contains no real financial data · source in the project repo under apple-card/</footer></div></body></html>"""
out = os.path.join(DOCS, "guide.html"); open(out, "w").write(html)
log.info("wrote %s (%d KB)", out, len(html) // 1024)
if "--no-pdf" not in sys.argv:
    chrome = next((c for c in ("google-chrome", "chromium", "chromium-browser", "chrome") if shutil.which(c)), None)
    if chrome:
        pdf = os.path.join(DOCS, "guide.pdf")
        r = subprocess.run([chrome, "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={pdf}", "file://" + out], capture_output=True, text=True, timeout=120)
        log.info("wrote %s" if os.path.exists(pdf) else "PDF not written: %s", pdf if os.path.exists(pdf) else r.stderr[-200:])
    else:
        log.warning("Chrome not found; HTML only")
