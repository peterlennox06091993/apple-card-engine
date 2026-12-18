#!/usr/bin/env python3
"""Print the one `writeCells` edit that appends a row to the sheet's Run log tab.

Usage: run_log.py NEXT_ROW "YYYY-MM-DD HH:MM" TASK RESULT CHARGES_ADDED PAYMENTS_ADDED "CHECKS" ["NOTES"]
NEXT_ROW = number of filled rows in Run log column A (header included) + 1.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import sheet_io as S
a = sys.argv[1:]
if len(a) < 7: raise SystemExit(__doc__)
print(json.dumps(S.run_log_edit(int(a[0]), a[1], a[2], a[3], int(a[4]), int(a[5]), a[6], a[7] if len(a) > 7 else "")))
