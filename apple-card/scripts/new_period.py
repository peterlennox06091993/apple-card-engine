#!/usr/bin/env python3
"""Start a new review month.

Usage: new_period.py YYYY-MM [--config PATH] [--archive-data] [--dry-run]
Rewrites periodStart, periodEnd and periodLabel in config/review.json. With --archive-data, moves the current
data/apple-card.json to data/archive/apple-card-<old month>.json (gitignored) and leaves an empty skeleton for the new month.
Prints the manual steps that remain (the new sheet and the opening balance), which are in prompts/NEW_PERIOD.md.
"""
import calendar, datetime as dt, json, os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import runlog
log = runlog.install_excepthook("new_period")


def run(ym, config, archive, dry, data_path):
    start = dt.date(int(ym[:4]), int(ym[5:7]), 1)
    end = start.replace(day=calendar.monthrange(start.year, start.month)[1])
    cfg = json.load(open(config)); old = cfg.get("periodStart")
    if old == start.isoformat(): raise SystemExit(f"{ym} is already the current period")
    cfg.update({"periodStart": start.isoformat(), "periodEnd": end.isoformat(), "periodLabel": f"{start:%B %Y}"})
    steps = []
    if archive and os.path.exists(data_path):
        arch = os.path.join(os.path.dirname(data_path), "archive", f"apple-card-{(old or 'previous')[:7]}.json")
        steps.append(f"archive {data_path} -> {arch}")
        if not dry:
            os.makedirs(os.path.dirname(arch), exist_ok=True); shutil.move(data_path, arch)
            json.dump({"as_of": f"{start.isoformat()} 00:00", "owed_now": 0, "email_checked": False, "email_payments": [], "new_activity": [], "charges": [], "payments": []}, open(data_path, "w"), indent=1)
    steps.append(f"config period -> {start:%B %Y} ({start} to {end})")
    if not dry:
        json.dump(cfg, open(config, "w"), indent=2); open(config, "a").write("\n")
    return steps


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or len(a[0]) != 7: raise SystemExit(__doc__)
    root = runlog.ROOT
    config = a[a.index("--config") + 1] if "--config" in a else os.path.join(root, "config", "review.json")
    for s in run(a[0], config, "--archive-data" in a, "--dry-run" in a, os.path.join(root, "data", "apple-card.json")): print(("[dry run] " if "--dry-run" in a else "") + s)
    print("\nStill to do by hand (see prompts/NEW_PERIOD.md): copy the review sheet, set its Opening balance (Summary C44), update the sheet ids in the config,\nthen run the three scheduled tasks once.")
