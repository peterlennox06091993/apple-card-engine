# Starting a new month

The daily tasks follow `config/review.json`, so a new month is a short checklist. Do it on the 1st, before the 07:43 update runs.

1. Know the new opening balance: the balance on the Apple Wallet app (or last statement) for the 1st. It is real data, so it goes in the sheet, never in git.
2. In the Claude sheet: duplicate the review sheet, clear Charges A2:K and Payments A11:H (the ranges, not the headers), set Summary C44 to the opening balance, and retitle B2.
   Keep the sheet's dropdown columns; they are prepared down to row 60.
3. On the computer with the repo:
   `python3 scripts/new_period.py 2027-01 --archive-data`
   It rewrites the period in `config/review.json` and archives last month's private data file.
4. Put the new sheet's `docId` and `nodeId` and the new page and report links into `config/review.json`, then commit and push (`git add config/review.json`).
5. Wait for CI to go green, then it moves the `stable` tag by itself. The scheduled tasks only run tagged code, so they pick the new month up on the next run.
6. Fire the three tasks once from the scheduled-tasks list and read their last status. The health check will say what is still wrong.

A run on a date after `periodEnd` does nothing and says "Review period ended", so forgetting step 4 is safe but silent for a day: the Sunday heartbeat is how you notice.
