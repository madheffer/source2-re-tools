"""capture_modelbox.py <addon> <map> [--out file.json] [--switches "-world -fshallow"]: what the model box getter
18174ef00 (0923) reads when 1802847e0 sets a prop record's world bounds (ledger 370's open item).

18174ef00(info, min, max) returns the box at info+0x30 / +0x3c unless all six floats are 0, then the one at +0x18 /
+0x24. Each call is logged with its caller RVA, the model path 1802847e0 last handed 181c1e960, and the 13 floats at info+0x14 .. +0x48 (so the boxes can be matched
against the compiled models' m_modelInfo), and the result written to min / max (read on leave).
Installed build mapped from 0923 with rva_map.installed. CS2 must be closed; the map's package is backed up and
restored as capture_entitylist.py does.
"""
import argparse
import filecmp
import json
import os
import shutil
import subprocess
import threading

import frida

from capture_navgen import BIN, CS2, running
from rva_map import installed

GET = installed("resourcecompiler", 0x174ef00, "20260923")
BOUNDS = installed("resourcecompiler", 0x2847e0, "20260923")
NAME = installed("resourcecompiler", 0x1c1e960, "20260923")

AGENT = r"""
'use strict';
const events = [];
function flush() { if (events.length) send({ev: events.splice(0)}); }
function hook() {
  const rc = Process.findModuleByName('resourcecompiler.dll');
  if (rc === null) { setTimeout(hook, 5); return; }
  let inside = 0, name = null;
  Interceptor.attach(rc.base.add(NAME), { onEnter(args) { if (inside > 0) { try { name = args[1].readCString(); } catch (x) { name = null; } } } });
  Interceptor.attach(rc.base.add(BOUNDS), { onEnter() { inside++; }, onLeave() { inside--; flush(); } });
  Interceptor.attach(rc.base.add(GET), {
    onEnter(args) {
      this.min = args[1]; this.max = args[2];
      const f = [];
      try { for (let o = 0x14; o <= 0x48; o += 4) f.push(args[0].add(o).readFloat()); } catch (x) {}
      this.r = {caller: this.returnAddress.sub(rc.base).toInt32(), inBounds: inside > 0, model: name, f: f};
    },
    onLeave() {
      try {
        this.r.min = [0, 4, 8].map(o => this.min.add(o).readFloat());
        this.r.max = [0, 4, 8].map(o => this.max.add(o).readFloat());
      } catch (x) {}
      events.push(this.r);
      if (events.length > 500) flush();
    } });
  setInterval(flush, 1000);
  send({hooked: true});
}
hook();
"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("addon")
    p.add_argument("map")
    p.add_argument("--out")
    p.add_argument("--switches", default="-world -fshallow")
    a = p.parse_args()
    if running("cs2.exe"):
        raise SystemExit("CS2 is running; not starting")
    if running("resourcecompiler.exe"):
        raise SystemExit("another resourcecompiler is running; not starting")
    out = a.out or os.path.join(os.environ.get("TEMP", "."), "modelbox_capture", a.map + "_modelbox.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    vpk = os.path.join(CS2, "game", "csgo_addons", a.addon, "maps", a.map + ".vpk")
    backup = out + ".vpk.bak"
    had = os.path.exists(vpk)
    if had:
        shutil.copy2(vpk, backup)
    events, hooked = [], threading.Event()

    def on_message(msg, data):
        if msg.get("type") != "send":
            print("agent:", msg.get("description") or msg)
        elif msg["payload"].get("hooked"):
            hooked.set()
        else:
            events.extend(msg["payload"]["ev"])

    source = os.path.join(CS2, "content", "csgo_addons", a.addon, "maps", a.map + ".vmap")
    argv = [os.path.join(BIN, "resourcecompiler.exe"), "-nop4", "-game", os.path.join(CS2, "game", "csgo"),
            "-i", source] + a.switches.split()
    agent = AGENT.replace("add(GET)", "add(" + hex(GET) + ")").replace("add(BOUNDS)", "add(" + hex(BOUNDS) + ")").replace("add(NAME)", "add(" + hex(NAME) + ")")
    dev = frida.get_local_device()
    pid = dev.spawn(argv, cwd=BIN, stdio="pipe")
    ses = dev.attach(pid)
    sc = ses.create_script(agent)
    sc.on("message", on_message)
    sc.load()
    done = threading.Event()
    ses.on("detached", lambda *x: done.set())
    dev.resume(pid)
    while not done.wait(2):
        if running("cs2.exe"):
            subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True)
    json.dump(events, open(out, "w"), indent=0)
    print(out, len(events), "calls,", sum(e.get("inBounds", False) for e in events), "inside 1802847e0",
          "(hooked)" if hooked.is_set() else "(NEVER HOOKED)")
    if had:
        shutil.copy2(backup, vpk)
        ok = filecmp.cmp(backup, vpk, shallow=False)
        print("restored", vpk, "(cmp ok)" if ok else "(CMP FAILED)")
        if ok:
            os.remove(backup)
    elif os.path.exists(vpk):
        os.remove(vpk)
        print("removed the package this compile made", vpk)


if __name__ == "__main__":
    main()
