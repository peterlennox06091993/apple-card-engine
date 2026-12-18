"""Shared logging for the Apple Card scripts.

Every script writes two things under apple-card/logs/ (gitignored, override with APPLE_CARD_LOGDIR):
  run.log       readable lines, rotated at 200 KB, 5 files kept
  events.jsonl  one JSON object per event, for searching later
An uncaught error is logged with its traceback, printed as one clear line, and exits 1.
"""
import json, logging, os, sys, time, traceback
from logging.handlers import RotatingFileHandler

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LOGDIR = os.environ.get("APPLE_CARD_LOGDIR") or os.path.join(ROOT, "logs")


def get(name):
    log = logging.getLogger(name)
    if log.handlers:
        return log
    log.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S")
    try:
        os.makedirs(LOGDIR, exist_ok=True)
        fh = RotatingFileHandler(os.path.join(LOGDIR, "run.log"), maxBytes=200_000, backupCount=5)
        fh.setFormatter(fmt)
        log.addHandler(fh)
    except OSError:
        pass  # a read-only folder must never stop a build
    sh = logging.StreamHandler(sys.stderr)
    sh.setFormatter(fmt)
    sh.setLevel(logging.WARNING)
    log.addHandler(sh)
    return log


def event(kind, **fields):
    """Append one structured event. Never raises."""
    try:
        os.makedirs(LOGDIR, exist_ok=True)
        rec = {"t": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "kind": kind, **fields}
        with open(os.path.join(LOGDIR, "events.jsonl"), "a") as f:
            f.write(json.dumps(rec, default=str) + "\n")
    except OSError:
        pass


def install_excepthook(name):
    log = get(name)

    def hook(etype, e, tb):
        log.error("failed: %s: %s\n%s", etype.__name__, e, "".join(traceback.format_tb(tb)))
        event("error", script=name, error=f"{etype.__name__}: {e}")
        print(f"{name} failed: {etype.__name__}: {e} (details in {LOGDIR}/run.log)", file=sys.stderr)
        sys.exit(1)

    sys.excepthook = hook
    return log
