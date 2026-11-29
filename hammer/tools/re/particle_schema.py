"""particle_schema.py [schema.json] [--out docs/data/particle_schema.json] -- the Particle Editor's schema extract.

Input: schema_dump.py's output for particles.dll (out/schema_particles.json). Output: the classes and
enums the editor and the browser Particle Editor need (libs particles and particleslib), compacted:

  {"source", "format": {"name", "guid"}, "categories": {function base class: system list field}, "enums": {name: {"size", "items": [[name, value, meta]]}},
   "classes": {name: {"base", "size", "meta", "fields": [[name, type, meta]], "defaults": {...}}},
   "input_defaults": {input class: defaults}}
  "pet": pet.dll's bind contexts and the default keys of pet_key_bindings.txt.
  A function class also has "function": {"name" (PET's list name), "n28", "list" (the system list)}.

* meta is the schema metadata as {key: value}; numeric values (MPropertySortPriority,
  MParticleMin/MaxVersion) become ints, valueless keys become true.
* "defaults" are the constructor's values (schema_defaults.py) for every field of the instance,
  base class fields included. A field whose type is an input class
  (CPerParticleFloatInput ...) stores only what differs from that class's "input_defaults" entry,
  which is the value most operators construct it with.
* "format" is the KV3 format particles.dll registers for vpcf resources (name + GUID stored together:
  particles 20261124 0x1804d86e8 -> "vpcf66", the 16 GUID bytes after the name pointer).
"""
import argparse
import collections
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

LIBS = ("particles", "particleslib")
INT_META = ("MPropertySortPriority", "MParticleMinVersion", "MParticleMaxVersion")


def meta(ms):
    out = {}
    for m in ms:
        k, v = m["name"], m["value"]
        if k == "MGetKV3ClassDefaults":
            continue
        if isinstance(v, dict):
            v = v["i32"] if k in INT_META else v.get("ptr")
        elif v is None:
            v = True
        out[k] = v
    return out


def format_id(dll):
    import pefile
    pe = pefile.PE(dll, fast_load=True)
    img = pe.get_memory_mapped_image()
    base = pe.OPTIONAL_HEADER.ImageBase
    at = img.find(b"\0vpcf")
    while at >= 0:
        name = img[at + 1:img.find(b"\0", at + 1)].decode()
        if name[4:].isdigit():
            ptr = struct.pack("<Q", base + at + 1)
            p = img.find(ptr)
            if p >= 0:
                g = img[p + 8:p + 24]
                d1, d2, d3 = struct.unpack_from("<IHH", g)
                rest = g[8:].hex()
                return {"name": name, "guid": "%08x-%04x-%04x-%s-%s" % (d1, d2, d3, rest[:4], rest[4:])}
        at = img.find(b"\0vpcf", at + 1)
    return None


def function_definitions(dll, inv):
    """CParticleFunctionDefinitionTyped<T> instances: one static object per function class, found by
    its vtable (RTTI), {+0 vtbl, +0x20 const char* name, +0x28 int (-2 for most; -1/0/1/3 for a few,
    meaning not yet read)}. The name is what PET lists the function as."""
    import schema_dump as sd
    im = sd.Image(dll)
    out = {}
    pre = "?$CParticleFunctionDefinitionTyped@V"
    for k, v in json.load(open(inv))["rtti"].items():
        if not k.startswith(pre):
            continue
        cls = k[len(pre):].split("@")[0]
        needle = struct.pack("<Q", int(v["vtables"][0]["addr"], 16))
        i = im.img.find(needle)
        while i != -1:
            name = im.s(im.q(im.base + i + 0x20))
            if name:
                out[cls] = [name, im.i(im.base + i + 0x28)]
                break
            i = im.img.find(needle, i + 1)
    return out


CATEGORIES = {"CParticleFunctionPreEmission": "m_PreEmissionOperators", "CParticleFunctionEmitter": "m_Emitters",
              "CParticleFunctionInitializer": "m_Initializers", "CParticleFunctionOperator": "m_Operators",
              "CParticleFunctionForce": "m_ForceGenerators", "CParticleFunctionConstraint": "m_Constraints",
              "CParticleFunctionRenderer": "m_Renderers"}


def pet_commands():
    """pet.dll's bind contexts (bindings.py -> out/bindings_pet.json: context, class, commands, each
    command's handler) and the default keys PetApp loads (0x180022a50 names
    tools/keybindings/pet_key_bindings.txt)."""
    import keybindings
    desc = json.load(open(os.path.join(paths.OUT, "bindings_pet.json")))
    contexts = {}
    for d in desc["descriptors"]:
        contexts[d["context"]] = {"class": d["class"], "commands": [
            {"command": c["command"], "handlers": [cb.get("fn") if isinstance(cb, dict) else cb for cb in c.get("callbacks", [])]}
            for c in d["commands"]]}
    kb = keybindings.parse(open(os.path.join(paths.GAME, "core", "tools", "keybindings", "pet_key_bindings.txt"),
                                encoding="utf-8", errors="replace").read())
    return {"contexts": contexts, "bindings": kb["bindings"], "macros": kb["macros"]}


def chain(classes, name):
    out = []
    while name in classes and len(out) < 32:
        out.append(name)
        b = classes[name]["bases"]
        name = b[0]["name"] if b else None
    return out


def diff(v, base):
    if not isinstance(v, dict) or not isinstance(base, dict):
        return v
    return {k: x for k, x in v.items() if base.get(k) != x}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("schema", nargs="?", default=os.path.join(paths.OUT, "schema_particles.json"))
    ap.add_argument("--out", default=os.path.join(paths.REPO, "docs", "data", "particle_schema.json"))
    a = ap.parse_args()
    d = json.load(open(a.schema))
    libs = [l for l in d["libs"] if l["lib"] in LIBS]
    classes = {c["name"]: c for l in libs for c in l["classes"]}
    enums = {e["name"]: e for l in libs for e in l["enums"]}

    # the value each input class is most often constructed with, across every class that holds one
    seen = collections.defaultdict(collections.Counter)
    for c in classes.values():
        for f in c["fields"]:
            if f["type"] in classes and f["type"].startswith(("CPerParticle", "CParticle")) and "defaults" in c:
                v = c["defaults"].get(f["name"])
                if isinstance(v, dict):
                    seen[f["type"]][json.dumps(v, sort_keys=True)] += 1
    input_defaults = {t: json.loads(cnt.most_common(1)[0][0]) for t, cnt in sorted(seen.items())}

    out_c = {}
    for name, c in sorted(classes.items()):
        e = {"base": c["bases"][0]["name"] if c["bases"] else None, "size": c["size"], "meta": meta(c["metadata"]),
             "fields": [[f["name"], f["type"], meta(f["metadata"])] for f in c["fields"]]}
        if "defaults" in c:
            # every field the instance has, bases included: abstract bases (CParticleFunction …) have
            # no defaults run of their own, so their fields' values live in each derived class
            types = {}
            for b in reversed(chain(classes, name)):
                types.update({f["name"]: f["type"] for f in classes[b]["fields"]})
            e["defaults"] = {k: diff(v, input_defaults.get(types.get(k))) for k, v in c["defaults"].items()}
        out_c[name] = e
    out_e = {name: {"size": e["size"], "items": [[i["name"], i["value"], meta(i["metadata"])] for i in e["items"]],
                    "meta": meta(e["metadata"])} for name, e in sorted(enums.items())}
    dll = d["dll"] if os.path.isabs(d["dll"]) else os.path.join(paths.RE, d["dll"])
    funcs = function_definitions(dll, os.path.join(paths.OUT, "inv_particles.json"))
    for cls, (fname, n) in funcs.items():
        c, cat = cls, None
        while c and c in out_c and not cat:
            cat = CATEGORIES.get(out_c[c]["base"])
            c = out_c[c]["base"]
        if cls in out_c:
            out_c[cls]["function"] = {"name": fname, "n28": n, "list": cat}
    out = {"source": os.path.basename(dll), "format": format_id(dll), "categories": CATEGORIES, "enums": out_e,
           "classes": out_c, "input_defaults": input_defaults, "pet": pet_commands()}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=None, separators=(",", ":"), ensure_ascii=False)
    print(a.out, len(out_c), "classes", len(out_e), "enums", os.path.getsize(a.out), "bytes", out["format"])


if __name__ == "__main__":
    main()
