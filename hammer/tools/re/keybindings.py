"""keybindings.py -- extract the key-binding tables Hammer loads into docs/data/keybindings.json.

    python keybindings.py [--game <game dir>]

hammer.dll loads three KV3 files (docs/re/APP.md §5): tools/keybindings/hammer_key_bindings.txt
(CHammerApp::LoadKeyBindings), shared_tool_key_bindings.txt (CBindableCamera, once) and
global_key_bindings.txt (context "GlobalTopLevel"). Each has m_InputMacros [{m_Name, m_Input}] and
m_Bindings [{m_Context, m_Command, m_Input}]. ParseBindingsKV3 replaces an input equal to a macro
name by the macro's text before parsing the chord. Only the facts (names, order, inputs) are kept.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

FILES = ["hammer_key_bindings.txt", "shared_tool_key_bindings.txt", "global_key_bindings.txt"]
ENTRY = re.compile(r"\{([^{}]*)\}", re.S)
FIELD = re.compile(r'(m_\w+)\s*=\s*"((?:[^"\\]|\\.)*)"')


def parse(text):
    text = re.sub(r"//[^\n]*", "", text)
    out = {"macros": {}, "bindings": []}
    mi = text.find("m_InputMacros")
    bi = text.find("m_Bindings")
    for sect, start in (("macros", mi), ("bindings", bi)):
        if start < 0:
            continue
        lb = text.index("[", start)
        depth, i = 0, lb
        while True:
            if text[i] == "[":
                depth += 1
            elif text[i] == "]":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        for m in ENTRY.finditer(text, lb, i):
            f = dict(FIELD.findall(m.group(1)))
            if sect == "macros" and "m_Name" in f:
                out["macros"][f["m_Name"]] = f.get("m_Input", "")
            elif sect == "bindings" and "m_Command" in f:
                out["bindings"].append({"context": f.get("m_Context", ""), "command": f["m_Command"],
                                        "input": f.get("m_Input", "")})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game", default=paths.GAME)
    ap.add_argument("--out", default=os.path.join(paths.REPO, "docs", "data", "keybindings.json"))
    a = ap.parse_args()
    res = {"source": "core/tools/keybindings/*.txt (game install)", "files": {}}
    for f in FILES:
        p = os.path.join(a.game, "core", "tools", "keybindings", f)
        if os.path.exists(p):
            res["files"][f] = parse(open(p, encoding="utf-8", errors="replace").read())
            print("%s: %d macros, %d bindings" % (f, len(res["files"][f]["macros"]), len(res["files"][f]["bindings"])))
    json.dump(res, open(a.out, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
