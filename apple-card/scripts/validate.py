#!/usr/bin/env python3
"""Check a data file against docs/apple-card.schema.json.

Usage: validate.py data.json     (exit 0 valid, 1 invalid with one line per problem)
Import: validate.check(data) returns a list of problem strings (empty when valid).
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import runlog
SCHEMA = os.path.join(runlog.ROOT, "docs", "apple-card.schema.json")


def check(data):
    import jsonschema
    v = jsonschema.Draft7Validator(json.load(open(SCHEMA)))
    out = []
    for e in sorted(v.iter_errors(data), key=lambda e: list(map(str, e.path))):
        where = "/".join(map(str, e.path)) or "(file)"
        out.append(f"{where}: {e.message[:140]}")
    return out


def require(data, name="data file"):
    problems = check(data)
    if problems:
        raise ValueError(f"{name} does not match the schema ({len(problems)} problems): " + "; ".join(problems[:5]))


if __name__ == "__main__":
    log = runlog.install_excepthook("validate")
    p = check(json.load(open(sys.argv[1])))
    for line in p: print(line)
    print("valid" if not p else f"{len(p)} problems")
    sys.exit(1 if p else 0)
