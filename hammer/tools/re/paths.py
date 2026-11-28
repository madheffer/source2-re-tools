"""Where the Hammer reverse-engineering tools read and write.

Everything we write lives in this repository: scripts here and in tools/ghidra_scripts,
the name lists (tools/re/names), and (gitignored) copies of Valve's DLL builds
(tools/re/binaries) and tool output (tools/re/out). Third-party installs stay outside,
under HAMMER_GHIDRA_ROOT (default D:/tools): Ghidra, its project databases, the pyghidra venv.

The Ghidra project is "hammer" (separate from source2-compiler's "cs2" project, so the two
can be served at once). Its ReVa server listens on 8081 (cs2's uses 8080).
"""
import os

RE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(RE))

BINARIES = os.environ.get("HAMMER_BINARIES", os.path.join(RE, "binaries"))
STAGING = os.path.join(BINARIES, "staging")
NAMES = os.path.join(RE, "names")
OUT = os.path.join(RE, "out")
GHIDRA_SCRIPTS = os.path.join(REPO, "tools", "ghidra_scripts")

GHIDRA_ROOT = os.environ.get("HAMMER_GHIDRA_ROOT", r"D:\tools")
GHIDRA_INSTALL = os.environ.get("GHIDRA_INSTALL_DIR", os.path.join(GHIDRA_ROOT, "ghidra_12.1.3_PUBLIC"))
GHIDRA_PROJECTS = os.path.join(GHIDRA_ROOT, "ghidra_projects")
GHIDRA_PROJECT = "hammer"
REVA_PYTHON = os.path.join(GHIDRA_ROOT, "reva-venv", "Scripts", "python.exe")
REVA_PORT = int(os.environ.get("HAMMER_REVA_PORT", "8081"))

GAME = os.environ.get("CS2_GAME", r"D:\Steam\steamapps\common\Counter-Strike Global Offensive\game")
BIN = os.path.join(GAME, "bin", "win64")

# Builds analysed, by alias, from builds.json (kept by update_build.py). hammer.dll ships in
# bin/win64/tools. The literal table below is only the fallback when builds.json is missing.
MANIFEST = os.path.join(RE, "builds.json")
ALIASES = {
    "hammer": "hammer_20261112.dll",
    "tf2": "toolframework2_20261112.dll",
    "tsn": "toolscenenodes_20261112.dll",
    "ms": "meshsystem_20261112.dll",
    "pe": "propertyeditor_20261112.dll",
    "ab": "assetbrowser_20261112.dll",
    "as": "assetsystem_20261112.dll",
    "sp": "smartprops_20261112.dll",
    "wr": "worldrenderer_20261112.dll",
    "ss": "scenesystem_20261112.dll",
}
BUILD = "20261112"


def manifest():
    import json
    with open(MANIFEST, encoding="utf-8") as f:
        return json.load(f)


if os.path.exists(MANIFEST):
    _m = manifest()
    BUILD = _m["current"]
    ALIASES = {a: "%s_%s.dll" % (d["stem"], d["build"]) for a, d in _m["dlls"].items()}


def binary(name):
    """A DLL by file name or alias, else the path as given."""
    name = ALIASES.get(name, name)
    for d in (BINARIES, STAGING):
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    return name
