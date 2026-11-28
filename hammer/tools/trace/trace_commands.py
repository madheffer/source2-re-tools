"""trace_commands.py [--pid N | --attach-name cs2.exe] [--out trace.jsonl] [--filter Ctx] [--args]

Dynamic trace of Hammer command dispatch: hooks every command handler resolved in
docs/data/bindings.json and logs, per call, the bind context, command, callback slot,
`this`, thread id, wall time and duration (and with --args the first 4 integer args). A handler
shared by several bindings also carries `binds` (every [ctx, cmd, slot, bound args]); the bound
argument, if any, is the second integer arg.

The output is the parity reference for a browser implementation: which callbacks fire,
in what order, for a given keyboard/mouse interaction (e.g. press/release pairs on held
commands such as ToolTerrain/ApplyBrush, Cmd on menu actions).

SAFETY / RULES
  * Only for the workshop tools process (cs2.exe launched with -tools, ideally -insecure,
    offline map). Never attach to a cs2.exe that is playing on VAC-secured servers.
  * Ask before running. The script refuses unless HAMMER_TRACE_OK=1 is set.
  * Hash-gated: it checks hammer.dll's SHA-256 against the analysed build before hooking,
    because every address here belongs to build 20261124.
"""
import argparse, hashlib, json, os, sys, time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUILD_SHA = "32c72c7a62b6719e646e6ec7aa29d630c58ec2db1b03f49179cad33c2acdbe40"
BASE = 0x180000000

AGENT = r"""
'use strict';
const HOOKS = %HOOKS%;
const WANT_ARGS = %ARGS%;
function go() {
  const m = Process.findModuleByName('hammer.dll');
  if (m === null) { setTimeout(go, 200); return; }
  let n = 0;
  for (const h of HOOKS) {
    try {
      Interceptor.attach(m.base.add(h.rva), {
        onEnter(args) {
          this.t0 = Date.now(); this.hr = performance.now ? performance.now() : 0;
          this.ev = {ctx: h.ctx, cmd: h.cmd, slot: h.slot, rva: h.rva, self: args[0].toString(), tid: Process.getCurrentThreadId(), t: this.t0};
          if (h.binds) this.ev.binds = h.binds;
          if (WANT_ARGS) this.ev.args = [args[1].toString(), args[2].toString(), args[3].toString()];
        },
        onLeave(ret) { this.ev.ms = Date.now() - this.t0; send(this.ev); }
      });
      n++;
    } catch (e) { send({error: String(e), rva: h.rva}); }
  }
  send({ready: n, base: m.base.toString(), path: m.path});
}
go();
"""


def hooks(filter_ctx):
    """One hook per handler function. ctx/cmd/slot name the first binding; a handler shared by several
    bindings (e.g. PauseGame/UnpauseGame, or one function on several phase slots) also lists all of
    them in `binds` as [ctx, cmd, slot, bound args or null]: the bound argument arrives in rdx
    (log it with --args) and tells the bindings apart. Commands without callbacks (modifiers,
    polled, declared: see docs/data/bindings.json) have nothing to hook here."""
    b = json.load(open(os.path.join(REPO, "docs", "data", "bindings.json")))
    byrva, out = {}, []
    for d in b["descriptors"]:
        if filter_ctx and d["context"] != filter_ctx:
            continue
        for c in d["commands"]:
            for cb in c["callbacks"]:
                rva = int(cb["fn"], 16) - BASE
                bind = [d["context"], c["command"], cb["slot"], cb.get("args")]
                if rva in byrva:
                    if bind not in byrva[rva]["binds"]:
                        byrva[rva]["binds"].append(bind)
                    continue
                byrva[rva] = h = {"rva": rva, "ctx": d["context"], "cmd": c["command"], "slot": cb["slot"],
                                  "binds": [bind]}
                out.append(h)
    for h in out:
        if len(h["binds"]) == 1:
            del h["binds"]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int); ap.add_argument("--attach-name", default="cs2.exe")
    ap.add_argument("--out", default=os.path.join(REPO, "tools", "re", "out", "trace_commands.jsonl"))
    ap.add_argument("--filter"); ap.add_argument("--args", action="store_true")
    a = ap.parse_args()
    if os.environ.get("HAMMER_TRACE_OK") != "1":
        sys.exit("refusing: set HAMMER_TRACE_OK=1 after confirming cs2 runs with -tools (workshop tools), not in a match")
    # second gate: the target must be a workshop-tools cs2 (-tools on its command line), never the game alone
    import subprocess
    q = f"ProcessId={a.pid}" if a.pid else f"Name='{a.attach_name}'"
    cmd = subprocess.run(["powershell", "-NoProfile", "-Command",
                          f"(Get-CimInstance Win32_Process -Filter \"{q}\").CommandLine"],
                         capture_output=True, text=True).stdout
    if " -tools" not in (cmd or ""):
        sys.exit("refusing: target process was not started with -tools")
    import frida
    session = frida.attach(a.pid if a.pid else a.attach_name)
    # hash gate: read the module path from the process and hash the file on disk
    probe = session.create_script("send(Process.findModuleByName('hammer.dll') ? Process.findModuleByName('hammer.dll').path : null)")
    got = {}
    probe.on("message", lambda m, d: got.setdefault("p", m.get("payload")))
    probe.load(); time.sleep(0.5); probe.unload()
    if not got.get("p"):
        sys.exit("hammer.dll not loaded in that process (is Hammer open?)")
    sha = hashlib.sha256(open(got["p"], "rb").read()).hexdigest()
    if sha != BUILD_SHA:
        sys.exit(f"hammer.dll build differs ({sha[:16]}...); port the addresses first")
    hs = hooks(a.filter)
    src = AGENT.replace("%HOOKS%", json.dumps(hs)).replace("%ARGS%", "true" if a.args else "false")
    f = open(a.out, "a", encoding="utf-8")
    def on(msg, data):
        if msg["type"] == "send":
            p = msg["payload"]
            if "ready" in p:
                print(f"hooked {p['ready']} handlers at {p['base']}", flush=True)
            elif "cmd" in p:
                f.write(json.dumps(p) + "\n"); f.flush()
                print(f"{p['ctx']}/{p['cmd']} [{p['slot']}] {p['ms']}ms", flush=True)
            else:
                print(p, flush=True)
        else:
            print(msg, flush=True)
    s = session.create_script(src); s.on("message", on); s.load()
    print("tracing; Ctrl+C to stop", flush=True)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        s.unload(); session.detach()


if __name__ == "__main__":
    main()
