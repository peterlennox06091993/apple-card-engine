# How the Apple Card review works

![Workflow](workflow.svg)

The picture above is `workflow.svg`. The two Mermaid diagrams below show the same system in text form; GitHub draws them for you.

## The big picture

```mermaid
flowchart TB
  subgraph SRC["Where the facts come from"]
    M["Monarch Money<br/>Apple Card account<br/>charges, payments, balance"]
    E["Apple payment emails<br/>Hotmail, read-only"]
    P(["Peter<br/>marks Paid, bank, account,<br/>notes, calls"])
  end

  subgraph T1["07:43 task: Apple Card sheet auto-update"]
    U1["Read Monarch + emails + sheet"]
    U2["Append new charges and payments<br/>Pending to Posted<br/>In Monarch? to Yes<br/>owed now + date labels"]
    U3["Accuracy checks<br/>charges = Monarch<br/>emails = payments<br/>opening balance ties out"]
    U1 --> U2 --> U3
  end

  SHEET[("Claude Sheet<br/>Summary / Charges / Payments / Alerts<br/>source of truth")]

  subgraph T2["08:17 task: Daily email"]
    D1["Attach this repo, read sheet,<br/>refresh Monarch + Apple emails"]
    D2["data/apple-card.json<br/>private, never committed"]
    D3["scripts/build_report.py"]
    D4["report.html + email.html + subject"]
    D1 --> D2 --> D3 --> D4
  end

  MAIL["Gmail to the configured recipient<br/>email + dated HTML report attached"]

  subgraph APP["Editable page (claude.ai artifact)"]
    PAGE["app/index.template.html<br/>tabs, dropdowns, add and remove rows"]
    DB[("Page storage<br/>saves every edit")]
    PAGE <--> DB
  end

  subgraph LOCAL["Your Mac and the repo"]
    X["scripts/build_xlsx.py<br/>Excel copy, same layout"]
    REPO["GitHub: finance-dashboard<br/>code, prompts, docs, sample data<br/>real data is gitignored"]
  end

  M --> U1
  E --> U1
  U3 -->|"writes only fields it owns"| SHEET
  P -->|"edits"| SHEET
  P -->|"edits"| PAGE
  SHEET -->|"read"| D1
  M --> D1
  E --> D1
  D4 --> MAIL
  SHEET -->|"Pull from sheet<br/>adds rows, never overwrites yours"| PAGE
  SHEET -.->|"export values"| X
  D3 -.->|"code lives in"| REPO
  X -.-> REPO
  T1 -.->|"runbook: prompts/DAILY_UPDATE.md"| REPO
  T2 -.->|"runbook: prompts/DAILY_EMAIL.md"| REPO
```

## One day, in order

```mermaid
sequenceDiagram
  autonumber
  participant P as Peter
  participant S as Claude Sheet
  participant U as 07:43 update task
  participant M as Monarch
  participant H as Hotmail (Apple emails)
  participant D as 08:17 email task
  participant R as Repo scripts
  participant G as Gmail
  participant A as Editable page

  P->>S: marks charges Paid, picks bank and account (any time)
  Note over U: 07:43 Jamaica time
  U->>S: read Charges, Payments, Summary
  U->>M: read Apple Card transactions and balance
  U->>H: search "Your payment has been received"
  U->>S: append new rows, set statuses, In Monarch?, owed now, labels
  U->>U: check totals, email coverage, opening balance
  Note over D: 08:17 Jamaica time
  D->>R: attach repo, read prompts/DAILY_EMAIL.md
  D->>S: read the updated sheet
  D->>M: refresh balance and new activity
  D->>H: verify payments again
  D->>R: build_report.py data.json
  R-->>D: report.html, email.html, subject.txt
  D->>G: send email with the report attached
  G-->>P: Apple Card Daily Review
  P->>A: open the editable page
  A->>S: Pull from sheet (read only)
  P->>A: edit rows; storage saves each change
```

## Who may change what

| Thing | Peter | 07:43 update task | 08:17 email task | Editable page |
|---|---|---|---|---|
| Paid?, Date paid, Paid from, Account, My call, My notes | yes | never when filled | never | yes, in its own copy |
| New charge and payment rows | yes | appends | never | can add rows in its own copy |
| Status Pending to Posted, In Monarch? | yes | yes | never | yes, in its own copy |
| Summary owed now and period labels | yes | yes | never | owed now in its own copy |
| Monarch | read only | read only | read only | not used |
| Hotmail | read only | read only | read only | not used |

## Why it is built this way
- The sheet stays the one place the daily jobs agree on. The page and the Excel file are views you can edit or carry around.
- A page can read the sheet but cannot write to it, so the page keeps its own saved copy and "Pull from sheet" brings new rows across without touching what you set.
- The code (this repo) holds everything that must be right: totals, alerts, layouts. The scheduled tasks only say "attach the repo and follow the runbook", so changing behaviour means a commit, not a prompt edit.
- Real transactions never enter git. `apple-card/data/` and `apple-card/out/` are ignored; only `data/sample/` (fictional) is committed.

## Failure map
| Symptom | Look at |
|---|---|
| No email | the 08:17 task's last run; Gmail approval or Hotmail sign-in |
| Sheet did not update | the 07:43 task's last run; its final reply lists each check |
| "Balance does not tie out" warning | a charge or payment is missing or mistyped; compare sheet, Monarch and Apple emails |
| Page says "Not saving" | open it from your claude.ai artifacts list while signed in |
| Excel cells look blank | rebuild with `scripts/build_xlsx.py` (it recalculates with LibreOffice) |

## Health check and alerts
A third scheduled task (09:23) runs `prompts/HEALTH_CHECK.md`: it rebuilds the day's data, collects live facts (can each connector be reached, did both tasks run and succeed, is today's email in Sent) and runs `scripts/health_check.py`. All good means no email. A warning or critical finding means one alert email listing what was found and what to do. The 07:43 and 08:17 tasks also email a failure notice themselves. Full explanation: [guide.html](guide.html) / [guide.pdf](guide.pdf).
