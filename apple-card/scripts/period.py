"""The review period (one month) read from config/review.json, so a new month is a config change, not a code change."""
import calendar, datetime as dt, json, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def load(path=None):
    cfg = json.load(open(path or os.environ.get("APPLE_CARD_CONFIG") or os.path.join(ROOT, "config", "review.json")))
    start = dt.date.fromisoformat(cfg.get("periodStart", "2026-12-01"))
    end = dt.date.fromisoformat(cfg["periodEnd"])
    return {"start": start, "end": end, "month": start.strftime("%B"), "abbr": start.strftime("%b"), "year": start.year,
            "days": [start.replace(day=d) for d in range(1, calendar.monthrange(start.year, start.month)[1] + 1)],
            "label": cfg.get("periodLabel", f"{start:%B %Y}"), "cfg": cfg}


def period_for(data=None):
    """Prefer the config; fall back to the earliest charge's month when the config is missing."""
    try: return load()
    except (OSError, ValueError, KeyError):
        d = min(dt.date.fromisoformat(c["date"]) for c in data["charges"])
        start = d.replace(day=1); end = start.replace(day=calendar.monthrange(start.year, start.month)[1])
        return {"start": start, "end": end, "month": start.strftime("%B"), "abbr": start.strftime("%b"), "year": start.year,
                "days": [start.replace(day=i) for i in range(1, end.day + 1)], "label": f"{start:%B %Y}", "cfg": {}}
