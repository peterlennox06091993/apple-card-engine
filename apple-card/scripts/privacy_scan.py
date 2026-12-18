#!/usr/bin/env python3
"""Fail if real financial data is about to be committed.

Usage: privacy_scan.py [--staged] [--history]
Checks the files git tracks (or, with --staged, the files staged for commit):
  1. forbidden paths: real data, outputs, logs, spreadsheets, live snapshots
  2. fingerprints of your private data file (merchant names, amounts, account endings) found inside any other tracked text file
  3. generic patterns: account-number-like strings next to the words account/ending/acct
Never prints the secret itself, only the file, line and which kind of match.
--history also scans every past commit's text (informational: it only warns, because history cannot be changed by a commit).
Exit 0 clean, 1 problems found.
"""
import json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); AC = os.path.abspath(os.path.join(HERE, ".."))
REPO = subprocess.run(["git", "-C", AC, "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip() or os.path.abspath(os.path.join(AC, ".."))
FORBIDDEN = [r"(^|/)apple-card/data/(?!sample/)[^/]+\.json$", r"(^|/)data/snapshot[^/]*\.json$", r"\.xlsx$", r"(^|/)Apple-Card-Review-[^/]*\.html$",
             r"(^|/)apple-card/(out|logs|health|work)/", r"(^|/)live\.json$", r"(^|/)accounts\.json$", r"(^|/)page-seed/"]
ALLOW_FILES = (r"apple-card/data/sample/", r"apple-card/scripts/make_sample\.py$", r"apple-card/config/accounts\.sample\.json$", r"apple-card/test/")
GENERIC = re.compile(r"(?i)\b(?:account|acct|ending|ends? in)\b[^\n\d]{0,12}\b(\d{4,17})\b")
STOP_MERCHANTS = {"apple", "apple card", "payment", "transfer", "amazon", "google", "uber", "target", "walmart"}


def tracked(staged):
    cmd = ["git", "-C", REPO, "diff", "--cached", "--name-only", "--diff-filter=ACMR"] if staged else ["git", "-C", REPO, "ls-files"]
    return [f for f in subprocess.run(cmd, capture_output=True, text=True).stdout.splitlines() if f]


def fingerprints():
    p = os.path.join(AC, "data", "apple-card.json")
    if not os.path.exists(p): return {}
    D = json.load(open(p)); fp = {}
    for c in D.get("charges", []):
        m = c["merchant"].strip()
        if len(m) >= 5 and m.lower() not in STOP_MERCHANTS: fp[m.lower()] = "a merchant name from your data"   # only checked under apple-card/ (see scan)
        if c["amount"] >= 1: fp[f"{c['amount']:.2f}"] = "an amount from your data"
        if c.get("account") and re.fullmatch(r"\d{4}", str(c["account"])): fp[str(c["account"])] = "an account ending from your data"
    for p_ in D.get("payments", []):
        fp[f"{p_['amount']:.2f}"] = "an amount from your data"
        if re.fullmatch(r"\d{4}", str(p_.get("account", ""))): fp[str(p_["account"])] = "an account ending from your data"
    for k in ("owed_now", "expected_opening"):
        if D.get(k): fp[f"{D[k]:.2f}"] = f"your {k.replace('_', ' ')}"
    return fp


def read(path):
    try: data = open(os.path.join(REPO, path), "rb").read()
    except OSError: return None
    return None if b"\0" in data[:4000] else data.decode("utf-8", "replace")


def scan(files, fp):
    bad = []
    for f in files:
        if any(re.search(x, f) for x in FORBIDDEN): bad.append((f, 0, "forbidden path: real data or output must not be tracked")); continue
        if any(re.search(x, f) for x in ALLOW_FILES): continue
        txt = read(f)
        if txt is None: continue
        low = txt.lower()
        for n, line in enumerate(low.splitlines(), 1):
            for key, why in fp.items():
                if why.startswith("a merchant") and not f.startswith("apple-card/"): continue   # the Node project's samples use well-known merchants
                if re.search(r"(?<![\w.])" + re.escape(key) + r"(?![\w])", line): bad.append((f, n, f"contains {why}")); break
        for n, line in enumerate(txt.splitlines(), 1):
            if GENERIC.search(line) and not re.search(r"(?i)sample|example|fictional|0000|1111|\{|<", line): bad.append((f, n, "looks like an account number"))
    return bad


def history_hits(fp):
    if not fp: return []
    hits = set()
    out = subprocess.run(["git", "-C", REPO, "log", "-p", "--all", "--no-color", "-U0", "--", ".", ":(exclude)apple-card/data/sample", ":(exclude)apple-card/test"], capture_output=True, text=True).stdout
    for line in out.splitlines():
        if not line.startswith("+") or line.startswith("+++"): continue
        l = line.lower()
        for key, why in fp.items():
            if re.search(r"(?<![\w.])" + re.escape(key) + r"(?![\w])", l): hits.add(why)
    return sorted(hits)


def main(argv):
    fp = fingerprints(); files = tracked("--staged" in argv); bad = scan(files, fp)
    for f, n, why in bad: print(f"PRIVACY: {f}{':' + str(n) if n else ''}: {why}")
    if "--history" in argv:
        for why in history_hits(fp): print(f"history (cannot be fixed by a commit): earlier commits contain {why}")
    print(("privacy scan: %d problem(s)" % len(bad)) if bad else f"privacy scan clean ({len(files)} files, {len(fp)} private fingerprints{' loaded' if fp else ': none, data file not present so only paths and patterns were checked'})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
