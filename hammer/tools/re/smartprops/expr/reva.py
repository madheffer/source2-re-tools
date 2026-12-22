"""Small ReVa (:8081) client for the generic_expr RE: xrefs of many addresses, decompile to the shared dump.

    python reva.py xrefs 0x1800d4b70 0x1800d4b90 ...   # address -> referencing functions
    python reva.py dec 0x18008b4f0 ...                 # print decompilation
"""
import json, os, sys, urllib.request

URL = "http://localhost:%s/mcp/message" % os.environ.get("HAMMER_REVA_PORT", "8081")
HEAD = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
PROG = "/smartprops_20261124.dll"


def post(body, sid=None):
    h = dict(HEAD)
    if sid:
        h["Mcp-Session-Id"] = sid
    req = urllib.request.Request(URL, json.dumps(body).encode(), h)
    with urllib.request.urlopen(req, timeout=600) as r:
        sid = r.headers.get("Mcp-Session-Id") or sid
        raw = r.read().decode("utf-8", "replace")
    if raw.lstrip().startswith("{"):
        return json.loads(raw), sid
    last = None
    for line in raw.splitlines():
        if line.startswith("data:"):
            last = line[5:].strip()
    return (json.loads(last) if last else None), sid


def session():
    _, sid = post({"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {
        "protocolVersion": "2025-03-26", "capabilities": {},
        "clientInfo": {"name": "expr_re", "version": "0"}}})
    post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    return sid


def call(sid, tool, args):
    res, _ = post({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                   "params": {"name": tool, "arguments": args}}, sid)
    if "error" in res:
        return "ERROR " + json.dumps(res["error"])
    return "".join(c.get("text", "") for c in res["result"].get("content", []))


def main():
    sid = session()
    if sys.argv[1] == "xrefs":
        for a in sys.argv[2:]:
            t = call(sid, "find-cross-references", {"programPath": PROG, "location": a, "limit": 200})
            try:
                j = json.loads(t)
                refs = sorted({(r.get("fromFunction") or {}).get("entry", "?") + "@" + r["fromAddress"] for r in j["referencesTo"]})
                print(a, " ".join(refs))
            except Exception:
                print(a, t[:300])
    elif sys.argv[1] == "dec":
        for a in sys.argv[2:]:
            print(call(sid, "get-decompilation", {"programPath": PROG, "functionNameOrAddress": a, "limit": 5000}))


if __name__ == "__main__":
    main()
