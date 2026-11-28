# Carrying the reversing over to a new CS2 build

Valve ships Hammer's DLLs with every CS2 update. Each hand-kept address, doc citation and data
extract here belongs to one build, so after an update they all move. `tools/re/update_build.py`
moves them in one step and checks the result. It needs only the PE files, not Ghidra.

```
python tools/re/update_build.py status          # which tracked DLLs changed, and how
python tools/re/update_build.py run             # dry run: preview under tools/re/out/update_<build>/
python tools/re/update_build.py run --apply     # rewrite the repository for the new build
python tools/re/update_build.py run --apply --ghidra   # also import + name the new hammer.dll in Ghidra
```

## What it tracks

`tools/re/builds.json` is the single record of the current build. It lists every DLL we rely on
(hammer, toolframework2, toolscenenodes, meshsystem, propertyeditor, assetbrowser, assetsystem,
smartprops, worldrenderer, scenesystem): where it ships under `game/bin/win64`, its archived copy
`tools/re/binaries/<stem>_<build>.dll`, SHA-256 and size, plus the history of earlier builds.
`tools/re/paths.py` reads its aliases from it, so every tool follows the current build.

## How a DLL is classified

| class | meaning | what happens |
|---|---|---|
| unchanged | same SHA-256 | nothing |
| restamped | only the PE header, debug directory, CodeView record and signature overlay differ (Valve re-signed it) | addresses carry over as they are |
| rebuilt | code or data differs | every address is remapped |

## How addresses are remapped (`tools/re/fnmap.py`, `tools/re/pe_image.py`)

Every function chunk of both builds is taken from `.pdata`, plus leaf functions found as call
targets, address-taken code and exports, repeated until no new leaf appears. Each chunk gets a
fingerprint of its bytes with the build-dependent fields masked:

- rel32 call/jmp/jcc displacements;
- RIP-relative disp32;
- image-relative disp32 (MSVC switch code `[__ImageBase + idx*4 + rva]`), and the RVA entries of
  switch tables stored inside the function; those tables are not decoded as code;
- bytes covered by base relocations.

The content of every string and import the chunk references is folded in, because those stay
stable across builds. Matching then runs to a fixpoint:

1. **exact**: the fingerprint is unique in both builds;
2. **refs**: two matched functions pair up their call and data targets, in order. Changed
   functions are paired over the aligned runs of their reference sequence. A pair is taken only
   when every vote agrees;
3. **strings**: an unmatched function whose ordered string/import list is unique in both builds;
4. **order**: MSVC keeps link order, so between two matched neighbours, equal-length runs of
   unmatched functions with similar sizes are paired in order;
5. **RTTI anchors**: vtables are found by class name in both builds. One that is still unpaired
   is added. One that contradicts a reference-derived pair is recorded as a conflict.

`translate(va)` maps any address:

- inside an identical function, by offset;
- inside a changed function, by aligned instruction;
- data, through the paired references, else by the shift shared by its two nearest mapped
  neighbours in the same section.

## How the map is checked

The map is accepted only when an independent RTTI check passes: every vtable, found by class name
in both builds, must translate onto the new vtable, and every vtable slot's function onto the new
slot's. On 20261112 → 20261124:

| DLL | functions matched | vtables | vtable slots |
|---|---|---|---|
| hammer | 120,623 / 120,623 | 14,343 / 14,343 | 361,421 / 361,421 |
| toolscenenodes | 54,635 / 54,636 (the miss is a 1-byte junk leaf) | 3,915 / 3,915 | 97,996 / 97,996 |
| assetsystem | 17,554 / 17,554 | 424 / 424 | 4,245 / 4,245 |

After the rewrite it re-extracts `docs/data/bindings.json` from the new hammer.dll with
`bindings.py` and compares it with the remapped copy. That is a second, independent check: the
bind-target scan reads the new PE directly.

## What it rewrites

- `tools/re/names/manual_*.json`, addresses and the addresses quoted in notes. The previous files
  are archived in `tools/re/names/archive/<old>/`;
- the harvested `<stem>_<build>.json` name lists, each with its own DLL's map;
- every hammer.dll address in `docs/*.md`, `docs/re/*.md` and `docs/data/*.json`;
- build ids in the doc headers, README and the trace tool's SHA-256 gate;
- regenerated from the new PE: `out/inv_hammer.json`, the merged/apply name lists
  (`make_names.py`), `docs/ADDRESSES.md` and `docs/VERIFY.md`.

## What it reports

`docs/updates/<old>_to_<new>.md` lists, per DLL, the class, match statistics and check results.
It also lists what to re-read:

- every hand-named function whose bytes changed apart from addresses, and every doc-cited
  function that did, since its behaviour may have changed;
- every address it could not map.

The second list was empty on 20261112 → 20261124. The first was empty too once switch tables were
treated as data. The functions that really changed in that update were the `V_sscanf_s` →
width-limited `V_sscanf` swaps, and the `hammermesh-%s` and `%d "%[^"]" %d` users.

## Checking the current build: `tools/re/verify_names.py`

`python tools/re/verify_names.py --report docs/VERIFY.md` checks every hand-kept entry against the
current build:

- a kind `f` entry sits on a function start;
- a data label is not in code;
- a name that says vtable is a RTTI vtable;
- a string quoted in a note is referenced by the function, a fragment, a caller or a callee
  (two levels);
- no address carries two names.

It also checks that every address cited in the docs lies inside the image. `update_build.py`
runs it after every update.
