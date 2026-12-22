"""Dump every function of smartprops.dll from the Ghidra project (ReVa :8081) as decompiled C.

    python tools/re/smartprops/dump_decomp.py [out_dir]

One file per function, <address>.c, plus index.tsv (address, size, name, callers, callees).
Skips files that already exist, so a rerun resumes. Read-only against the Ghidra project.
"""
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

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
        "clientInfo": {"name": "sp_dump", "version": "0"}}})
    post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    return sid


def call(sid, tool, args):
    res, _ = post({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                   "params": {"name": tool, "arguments": args}}, sid)
    return "".join(c.get("text", "") for c in res["result"].get("content", []))


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out", "smartprops_decomp")
    os.makedirs(out, exist_ok=True)
    if len(sys.argv) > 2:  # just these addresses: dump_decomp.py <out> 0x180... 0x180...
        for a in sys.argv[2:]:
            fetch(out, {"address": a if a.startswith("0x") else "0x" + a, "name": "?", "sizeInBytes": 0})
        return
    sid = session()
    funcs, start = [], 0
    while True:
        r = json.loads(call(sid, "get-functions", {"programPath": PROG, "filterDefaultNames": False,
                                                    "startIndex": start, "maxCount": 100}))
        funcs += r["functions"]
        if r.get("nextStartIndex") is None or r["actualCount"] == 0:
            break
        start = r["nextStartIndex"]
        if start >= r["totalCount"]:
            break
    with open(os.path.join(out, "index.tsv"), "w") as f:
        for fn in funcs:
            f.write("%s\t%d\t%s\t%s\t%s\n" % (fn["address"], fn["sizeInBytes"], fn["name"],
                                            fn.get("callerCount"), fn.get("calleeCount")))

    def one(fn):
        fetch(out, fn)

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(one, funcs))
    print("functions", len(funcs))


def fetch(out, fn):
    if True:
        path = os.path.join(out, fn["address"] + ".c")
        if os.path.exists(path):
            return
        s = session()
        try:
            r = json.loads(call(s, "get-decompilation", {"programPath": PROG,
                                                          "functionNameOrAddress": fn["address"],
                                                          "limit": 20000}))
            text = r.get("decompilation", "")
            refs = ",".join(x.get("fromAddress", "") for x in r.get("incomingReferences", [])[:40])
            with open(path, "w", encoding="utf-8") as f:
                f.write("// %s %s size=%d refs=%s\n" % (fn["address"], fn["name"], fn["sizeInBytes"], refs))
                for line in text.splitlines():
                    tab = line.find("\t")
                    f.write((line[tab + 1:] if tab >= 0 else line).rstrip("\r") + "\n")
        except Exception as e:  # noqa: BLE001 - report and move on, a rerun retries
            print("fail", fn["address"], e)


if __name__ == "__main__":
    main()
