#!/usr/bin/env python3
"""A small, read-only MCP server over the Apple Card review data.

It lets Claude Desktop (or any MCP client) ask "what do I owe, what is unpaid, did the health check pass" in plain language.
It never writes, never calls the network, and reads only the private data file on this computer.

Run:    python3 mcp_server/server.py            (stdio; the client starts it)
Config: see mcp_server/claude_desktop_config.json (paste its "apple-card" entry into Claude Desktop's config)
Env:    APPLE_CARD_DATA = path to the data file (default: data/apple-card.json next to this repo)
"""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import analysis, validate

DATA = os.environ.get("APPLE_CARD_DATA") or os.path.join(ROOT, "data", "apple-card.json")


def _load():
    with open(DATA) as f: D = json.load(f)
    problems = validate.check(D)
    if problems: raise ValueError("data file does not match the schema: " + "; ".join(problems[:3]))
    return D


def _m(x): return f"${x:,.2f}"


# ---- plain functions (tested directly) ----
def get_status():
    """Amount owed, counts, when the data was last refreshed, and the alerts the daily email would show."""
    D = _load(); unpaid = [c for c in D["charges"] if not c["paid"]]
    an = analysis.analyze(D, D["as_of"][:10])
    return {"as_of": D["as_of"], "owed_now": _m(D["owed_now"]), "charges": len(D["charges"]), "payments": len(D["payments"]),
            "unpaid_charges": len(unpaid), "unpaid_total": _m(sum(c["amount"] for c in unpaid)),
            "payments_waiting_for_monarch": sum(1 for p in D["payments"] if p["in_monarch"] == "Not yet"),
            "alerts": [{"level": a[0], "item": a[1], "detail": a[2]} for a in an["alerts"]]}


def list_unpaid():
    """Charges still marked Unpaid, oldest first."""
    D = _load()
    return [{"date": c["date"], "merchant": c["merchant"], "amount": _m(c["amount"]), "status": c["status"]}
            for c in sorted(D["charges"], key=lambda c: c["date"]) if not c["paid"]]


def list_payments(bank: str = ""):
    """Payments recorded this month, optionally only those from one bank (for example "SoFi")."""
    D = _load()
    return [{"date": p["date"], "amount": _m(p["amount"]), "from": f"{p['bank']} {p['account']}", "settles": p["settles"], "in_monarch": p["in_monarch"]}
            for p in sorted(D["payments"], key=lambda p: p["date"]) if not bank or p["bank"].lower() == bank.lower()]


def run_health_check():
    """Run the offline health checks (data, builds, privacy) and return the verdict line. Writes nothing outside a temp folder."""
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "health_check.py"), "--data", DATA, "--out", t, "--skip-tests"], capture_output=True, text=True, cwd=ROOT)
    return {"exit_code": r.returncode, "meaning": {0: "all checks passed", 1: "warnings", 2: "critical problems"}.get(r.returncode, "unknown"), "output": r.stdout.strip()[-1500:]}


def build_server():
    try:                                        # mcp 2.x renamed FastMCP to MCPServer; 1.x still has FastMCP
        from mcp.server.mcpserver import MCPServer as Server
    except ImportError:
        from mcp.server.fastmcp import FastMCP as Server
    s = Server("apple-card")
    for fn in (get_status, list_unpaid, list_payments, run_health_check): s.tool()(fn)
    return s


if __name__ == "__main__":
    build_server().run()
