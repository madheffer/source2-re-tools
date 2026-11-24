"""capture_targetname.py <addon> <map> [--out file.json] [--switches "-world -nav -fshallow"]: how CMapEntity's
GetTargetName (vf 0x7e0, 0923 180f23eb0) answers during a standalone compile (ledger 390: point_nav_movable_mesh's
ref_ent search found no named entity).

Events, in order:
  get       180f23eb0: caller RVA, entity node id (+0x300), the props handle (+0x538), the returned string (null kept)
  fill      1801c01d0 called from inside a get (the cache at element +0xb0 was empty): the element and the attribute
            names its list holds (node[4], next node[0])
  set       180f24070 (SetTargetName, clears the cache): entity node id
  pnm_enter / pnm_leave   the point_nav_movable_mesh collector 180fb5ce0 (markers)
  bake_enter / bake_leave MapDoc_BakeInstances 180f60740 (markers)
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

ADDRS = {"GET": 0xf23eb0, "ATTRS": 0x1c01d0, "SET": 0xf24070, "PNM": 0xfb5ce0, "BAKE": 0xf60740}
ADDRS = {k: installed("resourcecompiler", v, "20260923") for k, v in ADDRS.items()}

AGENT = r"""
'use strict';
const events = [];
let flushAt = 0;
function flush() { if (events.length) { send({ev: events.splice(0)}); } }
function str(p) {
  try { return p.readCString(); } catch (x) {
    let raw = null; try { raw = Array.from(new Uint8Array(p.readByteArray(16))); } catch (y) {}
    return {err: String(x), p: p.toString(), raw: raw};
  }
}
function id(p) { try { return p.isNull() ? null : p.add(0x300).readU32(); } catch (x) { return null; } }
function hook() {
  const rc = Process.findModuleByName('resourcecompiler.dll');
  if (rc === null) { setTimeout(hook, 5); return; }
  const rva = p => { try { return p.sub(rc.base).toInt32(); } catch (x) { return null; } };
  let depth = 0;
  Interceptor.attach(rc.base.add(GET), {
    onEnter(args) {
      this.e = args[0]; depth++;
      let h = null; try { h = args[0].add(0x538).readU32(); } catch (x) {}
      this.r = {k: 'get', caller: rva(this.returnAddress), id: id(args[0]), h: h};
    },
    onLeave(ret) {
      depth--;
      let s = null;
      if (!ret.isNull()) s = str(ret);
      this.r.ret = s; events.push(this.r);
      if (events.length > 500) flush();
    } });
  Interceptor.attach(rc.base.add(ATTRS), {
    onEnter(args) { this.on = depth > 0; this.el = args[0]; },
    onLeave(ret) {
      if (!this.on) return;
      const names = [];
      let n = ret;
      for (let i = 0; i < 200 && !n.isNull(); i++) {
        let s = null;
        try { const p = n.add(0x20).readPointer(); s = p.isNull() ? '' : str(p); } catch (x) { s = {err: String(x)}; }
        names.push(s);
        try { n = n.readPointer(); } catch (x) { break; }
      }
      events.push({k: 'fill', el: this.el.toString(), names: names});
    } });
  Interceptor.attach(rc.base.add(SET), { onEnter(args) { events.push({k: 'set', id: id(args[0])}); } });
  Interceptor.attach(rc.base.add(PNM), {
    onEnter() { events.push({k: 'pnm_enter'}); }, onLeave() { events.push({k: 'pnm_leave'}); flush(); } });
  Interceptor.attach(rc.base.add(BAKE), {
    onEnter() { events.push({k: 'bake_enter'}); }, onLeave() { events.push({k: 'bake_leave'}); } });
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
    p.add_argument("--switches", default="-world -nav -fshallow")
    a = p.parse_args()
    if running("cs2.exe"):
        raise SystemExit("CS2 is running; not starting")
    if running("resourcecompiler.exe"):
        raise SystemExit("another resourcecompiler is running; not starting")
    out = a.out or os.path.join(os.environ.get("TEMP", "."), "navgen_capture", a.map + "_targetname.json")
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
    agent = AGENT
    for k, v in ADDRS.items():
        agent = agent.replace("add(" + k + ")", "add(" + hex(v) + ")")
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
    kinds = {}
    for e in events:
        kinds[e["k"]] = kinds.get(e["k"], 0) + 1
    print(out, kinds, "(hooked)" if hooked.is_set() else "(NEVER HOOKED)")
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
