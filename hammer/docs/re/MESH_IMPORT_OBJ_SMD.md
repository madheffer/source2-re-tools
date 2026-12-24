# OBJ / SMD import (hammer.dll build 20261112)

Port: `web/src/lib/mesh-import/` (obj-reader, obj-delta, obj-mesh, obj-mtl, export-tags, smd-reader,
smd-skeleton, smd-triangles, msvc-qsort, msvc-stable-sort, dm-elements, dm-vertex-fields, dm-model-ops,
dme-delta-state, dme-corrected-deltas, dme-combination, mesh-normals, polygon-triangulate, f32-math,
f32-parse, tier0-parse, crt-sincosf, fma-f64, c-text). Names: `tools/re/names/manual_import_objsmd.json`
(hammer.dll only; the tier0 addresses of §10a are listed there, not in a names file).
Tags: [D] decompiled / disassembled, [S] tier0 / CRT semantics (not in hammer.dll, from the SDK / UCRT),
[U] unsettled.

## 1. Loader 0x180136fb0

- OBJ branch [D]. CDmObjSerializer fields:
  - +8: mtl vector of 0x20-byte entries {name, mapKd, mapD, material handle -1}
  - +0x20: directory
  - +0x28 / +0x30: delta list
  - +0x40: CUtlSymbolTable (case-insensitive)
  - +0xac = 0: the "reuse a matching mtl material for unknown names" flag, off
  - Call: `ReadOBJFile(ser, path, 0, true, 1)`.
- The three flag arguments of ReadOBJFile 0x181147210 [D]:
  - arg3 = 0: no base-mesh pointer
  - arg4 = true: read sibling delta files as deltas
  - arg5 = 1: forwarded as ReadOBJ param_8 (delta mode / combination flag)
- ReadOBJFile [D]:
  ```
  FixSlashes(path); ReadFile(path) -> text buffer; base = V_FileBase(path)
  root = ReadOBJ(ser, buf, fileId, base, path, NULL, &mesh, 1)
  if base contains '=' or its last '_' suffix stricmp "_zero":
    glob "<dir>/<base up to that char>_*.<ext>"; per other file: name after first '_', '+' -> '_';
    a name with no further '_' creates DmeCombinationOperator "combinationOperator" (root.combinationOperator);
    ReadDeltaOBJ 0x181144af0 per file; 0x18115cda0(combo, mesh); 0x1811498a0(mesh)
  ```
  Ported in full (section 3a). The directory listing is injected (`listDir` option of readObj).
- SMD branch [D]. CDmSmdSerializer fields:
  - +8: model, initially 0
  - +0x10 = 1: skeleton and weights on
  - +0x11 = 0: node names keep their paths
  - +0x12 = 0: no animation
  - +0x14 = 30.0f: frame rate. It is used only when +0x12 is set, so there is no effect here.
  - +0x18 / +0x20: prefix strip / add, both empty
  - `SetUpAxis(s, 2)` 0x1811408f0 runs while +8 is 0, so it is a no-op.
  - `ReadSMDFile(s, path, 0)` 0x181140320 then calls `ReadSMD(s, buf, fileId, path)` 0x18113ee90.

## 2. Text reading [S]

- Text buffer read: CRT text mode, so "\r\n" becomes "\n" and the read stops at Ctrl-Z. Put includes a
  NUL, hence the OBJ loop condition `get < put-1`.
- GetLine: up to and including '\n', at most 4095 chars; the rest of a longer line is dropped.
- A NUL at the read position does not advance. ReadOBJ warns "early exit ... embedded null" and breaks.
- sscanf, atoi and the FileBase / StripExtension / SetExtension / StringAfterPrefix (case-insensitive)
  helpers follow the SDK and UCRT.
- Floats are read by sscanf %f directly to float: UCRT parse_floating_point<float> rounds the decimal (or
  hex) value once, to nearest even. The port does the same with exact BigInt arithmetic (f32-parse.ts), so
  inputs near a float midpoint, where double-then-float rounding differs, match too.
- tier0 V_atoi (tier0 0x18000a730, disassembled): skips ' ' and '\t' only, one sign, then "0x" hex, a
  quote (the next char's code) or decimal digits, 64-bit wrap, low 32 bits returned.

## 3. ReadOBJ 0x181144ea0 (base path) [D]

```
root = DmElement "root"; model = DmeModel "model"
root.skeleton = model; root.model = model
makefile = DmeDCCMakefile "makefile"; root.makefile = makefile
AddSource(makefile, "DmeSource", path)            // name relative to CONTENTROOT/GAMEROOT, else path
tags = DmeExportTags "exportTags"; Init(tags, "obj2dmx", "1.0"); tags.cmdLine = CommandLine; tags.pwd = cwd with '/'
root.exportTags = tags
clear mtl list
loop while get < put-1:
  GetLine; if no advance: warn, break
  t = line after ' ' / '\t'
  if sscanf(RAW line, "v %f %f %f") == 3:     // an indented 'v' falls through
      if dag: FLUSH (fail -> return NULL); reset ranges / index lists; BUILD_FACE_SETS(mesh);
              symbols cleared; faceList = dag = mesh = NULL
      positions += p                           // positions, normals, texcoords are global to the file
  elif sscanf(t, "vn %f %f %f") == 3: normals += n
  elif sscanf(t, "vt %f %f") == 2: texcoords += uv        // only without a base mesh; a 3rd value is ignored
  elif path && (r = V_StringAfterPrefix(t, "mtllib")):
      name = Trim(r, "\t\r\n "); read <dir(path)>\<name>   (fail: "Unable to read mtl file: %s")
      MTL pass (section 4); if material == "" and mtl list non-empty: material = mtl[0].name
  elif sscanf(t, "usemtl %4096s") == 1:
      if len != 0 and ends with "SG": drop it
      if dag: FLUSH (fail -> NULL); BUILD_FACE_SETS; reset (as for 'v')
      material = word
  elif sscanf(t, "g %4096s") == 1: group = word           // first word only
  elif t[0]=='f' && t[1] in ' \t':
      if !dag: name = file base (the wrapper always passes it, even "")
               dag = DmeDag(name); mesh = DmeMesh(name); first mesh -> out param
               dag.shape = mesh; AddJoint(model, dag); AddChild(model, dag)
      if !faceList: faceList = symbols[material || group || "default"]   // stricmp, first spelling kept
      tokens = CUtlBuffer(t after spaces, text) ParseToken with breaks "/\\"
      per token v: vt = vn = 0
        if peek in breaks: ParseToken('/')
            if peek not in breaks: vt = atoi(ParseToken); if peek not in breaks: goto done
            ParseToken('/'); vn = atoi(ParseToken)
        faceList += PI.count
        for (x, data, list) in (v,P,PI), (vn,N,NI), (vt,T,TI):
            if x != 0: i = (x < 1 ? data.count : -1) + x; list += i; min/max track i
      faceList += -1
  (o, s, l and anything else are ignored; smoothing groups are ignored)
EOF: BUILD_FACE_SETS(mesh); FLUSH; null mesh / failure -> NULL
     CaptureJointsToBaseState(model, "bind"); return root
```

### FLUSH (inline in v / usemtl; 0x181144790 at EOF) [D]

```
n = posMax - posMin + 1; if !mesh || n < 1: fail
vd = FindOrCreateBaseState(mesh, "bind"); SetCurrentBaseState(mesh, "bind")
AddVertexIndices(vd, PI.count); vd.flipVCoordinates = true
field position$0: data P[posMin .. posMax], indices PI - posMin
if normal range > 0: NI.count must equal PI.count, else warn "Cannot add vertex data block with different
   number of normal indices (%d) and vertex indices (%d)" and fail; field normal$0 likewise
if texcoord range > 0: same with texcoord$0 ("... texcoord indices ...")
if (N.count == 0 || NI.count == 0) && mesh.faceSets.count > 0: ComputeNormalsFromScratch(mesh)
```

- There is no scaling, no axis conversion and no V flip; only the flag is set.
- Mid-file flushes run before their face sets exist, so only the EOF mesh gets computed normals.
- Out-of-range indices read past the data in the binary (undefined behaviour); the port does not
  emulate this.

### BUILD_FACE_SETS 0x181144250 [D]

Symbols are walked in id order and each non-empty list is processed:

```
path = SetExtension(strncpy(name, 260), ".vmat") with '/' slashes; base = FileBase(path)
entry = first mtl entry with stricmp(entry.name, name) == 0
no entry (flag +0xac == 0): mat = DmeMaterial(base); mat.mtlName = path
entry: mat = entry.material, else { DmeMaterial(base); mtlName = path; cache;
       "$DiffuseColor" = mapKd if non-empty; "$TransparentColor" = mapD if non-empty }
fs = DmeFaceSet(base); fs.faces = list; fs.material = mat; mesh.faceSets += fs
```

## 3a. Delta / combination OBJ files [D]

The serializer is a stack object built by the loader for each file (0x180136fb0: symbol table constructed
with case-insensitive = true), so its delta list starts empty for every load.

ReadOBJFile 0x181147210, after the base ReadOBJ returned a root and a first mesh:
```
p = strrchr(base, '='); if !p: p = strrchr(base, '_') and stricmp(p, "_zero") == 0, else done
pattern = base[0:p] + "_*." + V_GetFileExtension(path)      // ext cut to the 257-char buffer
ser.dir = V_ExtractFilePath(path)
for name in FindFirst/FindNext(dir + pattern) while name non-empty:     // listDir in the port
  fb = V_FileBase(name); skip if stricmp(base, fb) == 0; skip unless FileExists(dir + name)
  d = strchr(fb, '_'); if d[1]: d = d+1 and every '+' in it becomes '_'   (else d stays "_")
  if no '_' in d and no combo yet:
     combo = DmeCombinationOperator "combinationOperator" (root's file); root.combinationOperator = combo
  entry = deltaList[AddString(d)]  // 0x20 bytes: file name, base mesh, combo (as it is now), delta cache
  ReadDeltaOBJ(d, 1)
if combo: AddTarget(combo, mesh) 0x18115cda0; ComputeAllCorrectedPositionsFromActualPositions(mesh)
```
A '_' in the base name before the '=' ends up in the delta name (base "my_head=", file "my_head_smile"
gives "head_smile", a combination name). The port reports and skips a listed name without '_' (the
binary dereferences NULL there).

ReadDeltaOBJ 0x181144af0(name, 1):
```
symbol not found -> NULL; entry.delta set -> return it
read ComposeFileName(ser.dir, entry.file), FixSlashes; fail -> NULL
if entry.combo and no '_' in name: FindOrCreateControl(combo, name, stereo false, raw true)
r = ReadOBJ(buf, mesh fileId, name, path, deltaBase = entry.mesh, NULL, 1); entry.delta = r if DmeVertexDeltaData
```

ReadOBJ in delta mode (deltaBase set): no root / model / makefile / tags; the mtl list is still cleared;
only "v" and "vn" lines are read (vt, mtllib, usemtl, g, f are inside `if (!deltaBase)`); "v" never
flushes since no dag exists. At the end the delta builder 0x181143600(base mesh, 1, name, P, N) makes the
result; nothing is captured.

Delta builder 0x181143600:
```
P empty -> NULL; vd = FindBaseState(mesh, "bind") 0x18114be10 (stricmp); no vd / no position field -> NULL
vd position$0 count != P.count -> NULL
P[i] -= base[i] (float); keep i with any |c| >= 0.00024414062 (compacted in place, index list = i)
delta = FindOrCreateDeltaState(mesh, name, true) 0x18114c2b0
delta.flipVCoordinates = true; delta.corrected = !flag (= false)
field = CreateStandardField(delta, position)       // no index resize on delta data
AddVertexData(field, kept); SetVertexData(0, kept, P'); SetVertexIndices(0, kept, idx)
normal field of vd present and N.count equal: N[i] -= baseN[i] and compacted in place -- then return.
```
The normal deltas are computed and never stored: no call follows that loop (checked in the disassembly
from 0x181143e98 to the `ret`). Delta states therefore hold position$0 only.

FindOrCreateDeltaState 0x18114c2b0(mesh, name, sorted) and 0x18114bf40: stricmp over deltaStates by name,
then (sorted, '_' in name) by SortDeltaName(name); else a new DmeVertexDeltaData named
SortDeltaName(name) (mesh's file) appended to deltaStates. SortDeltaName 0x18114d560: CSplitString on the
separator string 0x181a01ea0, which is "\\" (one backslash, not '_'), UCRT qsort with strcmp
(0x18076bfd0), joined with '_' skipping empty pieces. Names without a backslash come back unchanged.

CDmeCombinationOperator::FindOrCreateControl 0x18115db50(name, stereo, raw):
```
controls entry with stricmp name -> its index
control = DmeCombinationInputControl(name) (operator's file); stereo attr = stereo; controls += control
controlValues += (0, 0, 0.5); controlValuesLagged += (0, 0, 0.5); runtime "default" flag += 1
raw: any raw control of any control stricmp name (runtime table 0x18115e6f0) -> warn "Attempted to add the
       same remapped control \"%s\" twice!", return
     control.rawControlNames += name unless present; wrinkleScales += 0
     0x18115ee00: default flag set -> controlValues[i] = (v, v, old z), v = 0.5 if 2 raw controls else 0
     (same for Lagged); 0x18115e6f0 rebuilds the runtime raw-control table
```
AddTarget 0x18115cda0 appends the mesh to targets, then 0x18115cf40 builds runtime per-target delta
records (0x18115cdf0, 0x18115dfb0, 0x18115d9b0; reads deltaStateWeights / Lagged, writes no attribute).

ComputeAllCorrectedPositionsFromActualPositions 0x1811498a0:
```
bind = GetBindBaseState(mesh); none -> done
list = ComputeDependentDeltaStateList 0x18114b150:
   0x18114a5d0: entry {delta index, dim = 1 + count('_')} per delta; UCRT qsort by dim (0x1805bd220)
   0x181148c60: control lists: entries with dim 1 at the front each add their name as a control; every
     later entry splits its name at each '_' (empty pieces kept), looks each piece up (V_stricmp_fast) or
     appends it, and qsorts its list ascending when longer than 1 (0x1806fbd70)
   for i >= 1, j < i: stop at the first j with dim[j] == dim[i]; list[j] subset of list[i] (sorted merge
     walk) -> deps[i] += delta index of j
for each entry e (list order): delta = deltaStates[e]; skip if delta.corrected
  for field in (position, normal): needs the bind field (vector3[] attr) and the delta field
    n = bind data count; n <= 0 -> skip
    buf = n zero vectors
    for k < delta indices count: j = max(j_prev, idx[k]) (cmovge; j_prev starts 0); buf[j] = data[k]
    for each dep: for k < dep data count: j = max(j_prev, depIdx[k]); buf[j] -= depData[k]
    compact buf (1/4096); RemoveAllVertexData(field); kept -> AddVertexData + Set data / indices
  delta.corrected = true
```

## 4. MTL pass [D]

```
cur = -1; mtlBase = FileBase(name)
until buffer error: GetLine; strip leading ws
  "newmtl" (prefix, case-insensitive): strip both ends; len > 2 && ends "SG" -> drop; cur = AddMtl(name) (always appends)
  else "map_Kd": strip; if cur < 0: cur = AddMtl(mtlBase); entry.mapKd = value
  else "map_d" (also matches "map_disp"): same into entry.mapD
```

## 5. Element constructors (OnConstruction, after "name") [D]

| type | attributes in order |
| --- | --- |
| DmeDag / DmeJoint (0x181152c20) | transform (element, new DmeTransform named ""), shape (element), visible (bool true), children (element[]), disableOverride (bool false) |
| DmeModel | Dag attributes, then jointList (element[]), baseStates (element[]), upAxis (string "Y"), axisSystem (element, new DmeAxisSystem: upAxis int 2, forwardParity int 2, coordSys int 0) |
| DmeMesh | visible (bool true), bindState, currentState (element), baseStates, deltaStates, faceSets (element[]), deltaStateWeights, deltaStateWeightsLagged (vector2[]) |
| DmeVertexData | vertexFormat (string[]), jointCount (int 0), flipVCoordinates (bool false) |
| DmeFaceSet | faces (int[]), material (element) |
| DmeMaterial | mtlName (string) |
| DmeTransform | position (vector3), orientation (quaternion 0,0,0,1) |
| DmeTransformList | transforms (element[]) |
| DmeDCCMakefile | sources (element[]) |
| DmeSource | (none) |
| DmeExportTags (0x18115fa70) | date, time, user, machine, app, appVersion (string) |
| DmeVertexDeltaData (0x18114def0) | vertexFormat, jointCount, flipVCoordinates (as DmeVertexData, inlined), corrected (bool false), renderVerts (bool false, flag 0x80) |
| DmeCombinationOperator (0x18115bd80, element vtable at +8; CDmeOperator 0x1812194c0 adds none) | controls (element[] DmeCombinationInputControl), controlValues, controlValuesLagged (vector3[]), usesLaggedValues (bool), dominators (element[], flag 0x200), targets (element[]) |
| DmeCombinationInputControl (0x18115b890) | rawControlNames (string[]), stereo (bool), eyelid (bool), wrinkleScales (float[]) |

The DmeTransform of a DmeDag and the DmeAxisSystem of a DmeModel are made with
`CreateElement(type, NULL, fileId)`. CDataModel::CreateElement (vtable 0x1816c4648: vf 0x98 0x1805bc190
→ vf 0x90 0x1805bbef0 → 0x1805bbb50) replaces a NULL name with "" (`lea r13, [0x181dce98c]` = "";
`cmovne r13, name`) before the factory runs, so both are named "" [D].

Notes:
- ReadOBJ appends cmdLine and pwd (string) to the export tags.
- Export-tags Init 0x18115fcd0 [D]:
  - date `%04d/%02d/%02d`
  - time `%02d:%02d:%02d %2s`, with h%12 (0 becomes 12) and "pm" when h > 11, else "am"
- CreateField 0x18114f700:
  - adds "<f>$0" and then "<f>$0Indices" (int[], sized to the vertex count unless the element is
    DmeVertexDeltaData, vf 0x78), and appends the name to vertexFormat
  - AddVertexData 0x18114f070 grows the data; on delta data the indices are resized to the new data count.
    RemoveAllVertexData 0x1811504e0 empties the data, and on delta data the indices.
  - standard types: position/normal vector3[], tangent vector4[], texcoord vector2[], color color[],
    blendweights float[], blendindices int[]
- CreateJointWeightsAndIndices 0x18114f9c0:
  - sets jointCount = n, then blendweights$0 (float[]) and blendindices$0 (int[])
  - both names go into vertexFormat; there are no Indices arrays

## 6. Normals from scratch 0x18114a700 [D]

```
vd = bindState ?? baseStates["bind"]; CreateField(normal); normalIdx = positionIdx (copy)
tris = for each face set, each face with > 2 corners: TriangulateFace
  3 corners: as is
  else: pts = P[posIdx[faces[k]]]; N = ComputePolygonPlane(pts); TriangulatePolygon(pts, N, (n-2)*3); map back
ComputeNormals: per tri (a,b,c): e1 = Pb-Pa, e2 = Pc-Pa; n = e1 x e2; len = sqrt((nz²+ny²)+nx²)
  len in [1e-17,1e17]: n *= 1/len; len 0: zero; else double normalize
  acc[normalIdx[corner]] += n; count++
per normal: count < 1 -> (0,1,0) else n *= 1/count; VectorNormalize ((y²+z²)+x²)
```

## 7. Triangulator 0x180d25020 [D]

- ComputePolygonPlane 0x180bfb320 (Newell):
  - with j = (i+1)%n: nx += (yi-yj)(zi+zj), ny += (xi+xj)(zi-zj), nz += (xi-xj)(yi+yj)
  - N = n / (sqrt((ny²+nz²)+nx²) + 1.1920929e-7)
- Fewer than 3 corners: returns 0 triangles.
- Quads (capacity must be at least 6):
  - Score each split with QuadDiagonalScore 0x180d21700: split A = (0,1,2),(0,2,3) with diagonal 0-2;
    split B = (0,1,3),(1,2,3) with diagonal 1-3.
  - A split is invalid {0, kind 0} if either triangle has cross² < 1e-14 or the diagonal² < 1e-14.
  - Otherwise it scores {diag², kind 3}, or kind 2 if either triangle normal has N·c <= 0.
  - Both splits invalid: return 0.
  - Exactly one valid: for u = 2..5, `DistToSegment(p[u-2], p[(u-1)%4], p[u%4])` and
    `DistToSegment(p[u-2], p[u%4], p[(u+1)%4])`. Any result < 1e-7 returns 0.
  - Choose A if B.kind <= A.kind and A.len <= B.len*1.01, else B. When B is the invalid split, this
    still picks B.
- Ear clipping:
  ```
  idx = 0..n-1; score[i] = EarScore(i)
  loop:
    if cap <= emitted+2: return emitted
    k = first max score > 0; none -> return 0 (the whole face fails)
    emit idx[(m-1+k)%m], idx[k], idx[(k+1)%m]; remove k; m--
    rescore (m-1+k)%m and k%m
    if m < 3: return emitted
  ```
- EarScore 0x180d25fa0, with prev/cur/next = idx[i-1], idx[i], idx[i+1]. Each product below is
  N·(u×v), summed as (cy·Ny + cz·Nz) + cx·Nx.
  ```
  score = -1
  s = N·((cur-prev)×(next-prev)); s < 1e-7 -> not an ear
  any other loop position q inside the triangle (PointInTriangle) and not exactly equal to prev/cur/next -> not an ear
  m > 3: s = min(s, N·((cur-n2)×(next-n2))), n2 = idx[(i+2)%m]
  m > 4: s = min(s, N·((prev-p2)×(cur-p2))), p2 = idx[(i+m-2)%m]
  c = norm(next-cur) [(z²+y²)+x²]; a = norm(cur-prev) [(z²+y²)+x²]; b = norm(next-prev) [(y²+z²)+x²]
  mx = max(b·a, max(c·a, c·b)); s = max(s, 1); score = (1/s + (1-mx)) + (1-mx)
  ```
- PointInTriangle 0x180d22c20: true if all three edge terms N·((C-B)×(Q-B)), N·((A-C)×(Q-C)) and
  N·((B-A)×(Q-A)) are > -1e-7. Otherwise true if DistSqrToLine for AB, BC or CA is < 1e-14 with t in [0,1].
- DistSqrToLine 0x180bf6190 and ClosestPointOnSegment 0x180bf5f00:
  - t = (d·P - d·A)/|d|², or 0 when |d|² < 1e-5
  - the segment version clamps t to [0,1]

## 8. ReadSMD 0x18113ee90 [D]

```
root = DmElement "root"; model = DmeModel "model"; ser.model = model; SetAxisSystem(model, 1)   // (3,-2,0)
model.name = FileBase(path) if non-empty
root.skeleton = model; root.model = model (no animation)
state = 1; per line (line number counted):
  GetLine; clear the LAST char only if it is '\n' or '\r'; p = skip isspace; empty -> next
  1: ParseUpAxisComment(p) -> next ("//" comment; split "=" no empties; "// %511s" stricmp "UPAXIS",
        "%511s" first char Y/y -> 1, Z/z -> 2)
     else strnicmp(p, "version", 7) == 0: if upaxis: SetAxisSystem(model, upaxis == 1 ? 2 : 3); state = 2
     else warn "preamble : expecting comment"; > 10 errors -> abort to the end (root still returned)
  2: stricmp(p, "nodes") -> 3, "skeleton" -> 4, "triangles" -> 5 (else ignored)
  3: "end" -> CreateJoints; state 2
     sscanf(p, "%d \"%[^\"]\" %d") != 3 -> warn malformed
     name: skip ws, strncpy 260, strip trailing then leading quotes
     id < 0 -> warn; id known -> warn "already defined"; else insert {id, name, max(parent,-1), line}
  4: (spaces skipped) "end" -> 2; sscanf "%d %f %f %f %f %f %f" == 7 -> SetJointTransform
     ("time n" lines fail the scan and are ignored; every frame line applies, the last wins)
  5: "end" -> reset triangle; 2
     sscanf "%d %f %f %f %f %f %f %f %f" == 9:
        n < 3: store {pos, normal, uv}; ParseVertexWeights; mesh = mesh ?? CreateMesh; AddTriangle (after every vertex)
        else warn "Too many vertices in triangle"
     else sscanf "%1024s" == 1: material = StripExtension(word); reset triangle
     else warn "unexpected data in triangles"; reset triangle
end: CaptureJointsToBaseState(model, "bind"); ConvertToAxisSystem(model, 0)
```

- CRLF only works because of the text-mode read [S]. Only one trailing char is cleared, and
  "nodes\r" would not match.
- The 30 fps rate, "time" frames, `__posLog` / `__rotLog` channels and FUN_181142200 belong to the
  animation path (+0x12), which is off.

### ParseVertexWeights 0x18113d150 [D]

```
slots = 3 x {-1, 0}
tok = strtok(line, " \t\n")
if tok.count <= 10: return            // count stays 0: no weights at all (no fallback)
for i = 10; i < count; i += 2:        // tok[i+1] past the end reads "" -> 0
  id = V_strtoi32(tok[i], NULL, 0); w = V_StringToFloat32(tok[i+1], 0.0f, NULL, NULL, 0, NULL)
  if id >= 0 && w >= 1e-6: ji = JointIndexForNodeId(id); ji < 0 -> warn, else list += {ji, w}
qsort(list, cmp 0x181140e90: joint < 0 last, then descending weight)    // UCRT qsort
count = 0; sum = 0; take first <= 3: slot = e; sum += w; count++
if count && sum > 1e-6: slot.w /= sum for slots with joint > -1
else: ji = JointIndexForNodeId(bone); count = ji < 0 ? 0 : 1; slot0 = {ji<0 ? -1 : ji, ji<0 ? 0 : 1}; slots 1,2 = {-1,0}
```

- V_strtoi32 (tier0 0x18000a670, disassembled): clamp(strtoll(str, end, base 0)) to int32. strtoll is
  the statically linked UCRT one: isspace, one sign, "0x" hex / leading-0 octal / decimal, saturating.
- V_StringToFloat32 (tier0 0x180018ff0, disassembled): skips chars 9-13 and ' ', skips one '+', parses
  with 0x180019930 = fast_float from_chars_advanced, parse_options {general = 5, '.'}, to double. Without
  an end pointer the whole rest must be consumed; otherwise (or on a parse error) it returns the default
  0. A success is converted with cvtpd2ps, so the weight is rounded twice (double, then float).

### Mesh and triangles [D]

- CreateMesh 0x18113bf50:
  ```
  dag = DmeDag(FileBase(path) || "mesh"); AddChild(model, dag)
  mesh = DmeMesh(dag.name + "Shape")
  vd = FindOrCreateBaseState "bind" + SetCurrent; flipVCoordinates = true
  CreateField position, normal, texcoord; CreateJointWeightsAndIndices(3)
  dag.shape = mesh; AddJoint(model, dag)
  ```
- IsValidTriangle 0x181140bc0: n == 3, and no two of (v1,v0), (v2,v1), (v0,v2) are equal in pos,
  normal, uv, count and weights up to count. An invalid triangle is not reset, so later vertices hit
  "Too many vertices" until the next material line.
- AddTriangle 0x18113c200:
  ```
  fs = face set whose material.mtlName strcmp == material, else DmeFaceSet(FileBase(mat)) +
       DmeMaterial(FileBase(mat)) mtlName = mat (no .vmat); mesh.faceSets += fs
  per vertex: vi = AddVertexIndices(1)
    p = Find(position$0, pos) (exact float ==); new -> append, blendweights += w0..w2, blendindices += j0..j2
    position$0Indices[vi] = p; fs.faces += vi
    normal / uv: Find or append, set index
  fs.faces += -1; reset triangle
  ```
  A shared position keeps the first vertex's weights.

### Joints [D]

- CreateJoints 0x18113e480:
  - Collect the nodes in RB-tree storage order, which is insertion order.
  - Apply std::stable_sort with `less(x,y) = x.parent < 0 ? x.id < y.id : x.parent < y.parent`.
    The comparator is not a strict weak order, so the MSVC steps are reproduced exactly
    (msvc-stable-sort.ts), see "MSVC stable_sort" below.
  - Per node: node.index = i; CreateJoint 0x18113ddf0.
- MSVC stable_sort (inlined in 0x18113e480 plus out-of-line parts, comparator 0x181140920 `setl`) [D]:
  ```
  n <= 32: _Insertion_sort_unchecked (inlined)
  buffer = _Optimistic_temporary_buffer(n - n/2): stack (512 pointers) when the request fits, capacity =
           the request; else heap (halving on failure). So capacity = ceil(n/2) unless allocation fails.
  ceil <= capacity: _Buffered_merge_sort_unchecked 0x18113b920 on [0,ceil) and [ceil,n)
           (32-element insertion chunks; chunked merge 32 to temp; then loop: chunk*=2, merge back;
            chunk*=2; stop if n <= chunk; merge to temp. _Merge_move: right wins only when strictly less)
  else _Stable_sort_unchecked 0x18113be40 recursion (allocation failure only)
  inlined _Buffered_inplace_merge_unchecked(first, mid, last):
    advance first while !less(*mid, *first) (reaching mid: done)
    retreat last while !less(*(last-1), *(mid-1)); reaching mid: rotate *mid to first, done
    count1 == 1: rotate *first to last-1, done
    0x18113b5b0: count1 <= count2 && count1 <= cap: buffer left (left half to temp; *first = *mid;
                   merge forward; the last left element goes to the end)
                 else count2 <= cap: buffer right (right half to temp; *(last-1) = *(mid-1); merge
                   backward; temp[0] goes to first)
                 else 0x18113b2c0 divide and conquer (needs cap < a half: not reachable)
  ```
  The buffer-right loop has no bound when the trimmed right range is one element and the comparator says
  that element is not less than a left one; the binary then reads before its buffer (undefined
  behaviour). The port throws there; 20000 random SMD skeletons of 33-132 nodes never reach it.
- CreateJoint 0x18113ddf0, starting from `DmeJoint(name)`:
  - parent < 0: AddChild(model) and bool "__rootJoint" = true.
  - parent == id: warn "is its own parent" and return NULL.
  - parent unknown: warn "has invalid parentId" and return NULL.
  - parent has no joint: same warning, the joint stays unparented.
  - otherwise: AddChild(parentJoint).
  - A non-NULL result sets node.dag = joint and runs AddJoint(model, joint).
- JointIndexForNodeId 0x18113cdb0 returns node.index, which is the sorted position (not the jointList
  position), or -1.
- SetJointTransform 0x18113ea10:
  - position = (x, y, z)
  - orientation = AngleQuaternion(QAngle(fround(ry*57.295776), fround(rz*57.295776), fround(rx*57.295776)))
- AngleQuaternion 0x180c01a00:
  ```
  sincos(a0*0.008726646) -> sp, cp; a1 -> sy, cy; a2 -> sr, cr      (V_sincosf [D], §10a)
  x = (sr*cp)*cy - (cr*sp)*sy; y = (cr*sp)*cy + (sr*cp)*sy
  z = (cr*cp)*sy - (sr*sp)*cy; w = (cr*cp)*cy + (sr*sp)*sy
  ```

## 9. CaptureJointsToBaseState 0x1811418f0 [D]

```
list = baseStates[name] ?? new DmeTransformList(name) appended
grow transforms with DmeTransform(joint.name) / shrink to jointList.count
per joint i: M = QuaternionMatrix(o, pos) (no scale attrs); transforms[i].SetTransform(M)
SetTransform 0x181153d20: {q, pos, s} = MatrixDecompose(M)
  s = column lengths sqrt((m0c²+m1c²)+m2c²); basis columns *= 1/len (1 when 0); q = MatrixQuaternion(basis)
  lo/hi of |s|: hi-lo <= 1e-4 -> if |hi-1| > 0.001 add float "scale" = hi
  else add vector3 "vscale" = (lo, |sy|, |sz|)   // x slot holds the min (binary overwrites it)
QuaternionMatrix 0x180c033a0 (from SSE lanes): x2=x+x...; xx=x*x2, yy=y*y2, zz=z*z2
  row0 = (1-yy-zz, y2*x - z2*w, y2*w + z2*x, px)
  row1 = (z2*w + y2*x, 1-xx-zz, z2*y - x2*w, py)
  row2 = (z2*x - y2*w, x2*w + z2*y, 1-xx-yy, pz)
MatrixQuaternion 0x180c01f50: tr = (m00+m11)+m22
  !(0 > tr): s = sqrt(tr+1); r = 0.5/s; q = ((m21-m12)r, (m02-m20)r, (m10-m01)r, s*0.5)
  m22 > m00 && m22 > m11: s = sqrt((m22-(m00+m11))+1): q = ((m20+m02)r, (m21+m12)r, s/2, (m10-m01)r)
  m22 <= m00 && m00 >= m11: s = sqrt((m00-(m22+m11))+1): q = (s/2, (m10+m01)r, (m20+m02)r, (m21-m12)r)
  else: s = sqrt((m11-(m22+m00))+1): q = ((m10+m01)r, s/2, (m21+m12)r, (m02-m20)r)
```

## 10. Axis systems [D]

- Predefined table DAT_1821f23e0: [(3,1,0), (3,-2,0), (2,2,0), (3,-2,0), (2,2,0), (3,-2,0)].
- SetAxisSystem 0x181143540 → 0x181153530 validates and writes upAxis / forwardParity / coordSys.
- ConvertToAxisSystem 0x181141c60 (to 0):
  ```
  if current == target: done
  M = ConversionMatrix (0x1811533f0: Basis(to) * Basis(from)^T, basis 0x1811532c0)
    (3,-2,0) -> (3,1,0): out = (-y, x, z);  (2,2,0) -> (3,1,0): out = (z, x, y)
  q = MatrixQuaternion(M)      // (0,0,.70710677,.70710677) / (.5,.5,.5,.5)
  TransformRootChildren 0x181142900, per model child c:
    c.transform.position = VectorRotate(pos, M)      // out_r = m[r][2]*z + (m[r][1]*y + m[r][0]*x)
    c.transform.orientation = QuaternionMult(q, dot(q,o) sign bit set ? -o : o)
    j = index of c in jointList; j < bind.transforms.count -> same on bind.transforms[j]
    (FUN_181142200: animation channels only; vertex data is NOT transformed)
  model.upAxis = "axisSystem"; axisSystem = (3,1,0)
  ```
- QuaternionMult 0x180c03450 (p*q, from SSE):
  ```
  x = ((pw*qx + px*qw) + py*qz) - pz*qy
  y = ((pw*qy - px*qz) + py*qw) + pz*qx
  z = ((pw*qz + px*qy) - py*qx) + pz*qw
  w = ((pw*qw - px*qx) - py*qy) - pz*qz
  ```
- OBJ does no conversion: the model keeps upAxis "Y" and axis system (2,2,0).

## 10a. tier0 CRT sinf / cosf (V_sincosf) [D]

V_sincosf calls tier0's CRT sinf 0x1802e66a0 and cosf 0x1802e0ea0 (tier0 20261112). Both are the AMD
libm float routines, statically linked: float in, evaluated in double, one vcvtsd2ss at the end.
Port: `lib/mesh-import/crt-sincosf.ts` (FMA3 path) + `fma-f64.ts` (exact binary64 FMA); used by
`angleQuaternion` in `f32-math.ts`.

Dispatch (0x1802de320, CRT init): CPUID.1:ECX & 0x18001000 == 0x18001000 (FMA, OSXSAVE, AVX) and
XGETBV(0) & 6 == 6 set the dword 0x1803ab28c to 1; sinf / cosf (and the other dispatched CRT math
routines) test it on entry: 1 -> FMA3 path (sinf 0x1802e6a40, cosf 0x1802e1180), 0 -> SSE2 path.

The FMA instructions are binary64 (vfmadd*sd / vfnmadd*sd), not float: a*b+c of doubles with one
rounding. `fma-f64.ts` uses the Boldo-Melquiond emulation (Dekker product, TwoSum, low part rounded to
odd, one RN add; proved exact without under/overflow) and a BigInt fallback outside 2^-900..2^900.

FMA3 sinf (|x| as double bits, x = (double)xf; constants by bit pattern):
```
inf/nan              -> _handle_errorf("sinf") -> NaN
|x| <  2^-13         -> return xf (the mulss/addss into xmm1 only raises inexact)
|x| <  2^-7          -> fnma((x*x)*x, 1/6, x)                         = RN(x - x3/6)
|x| <= pi/4          -> sinpoly(x)
|x| <  16779436.0    -> n = (int)trunc(fma(|x|, 2/pi, 0.5)); r = fma(-n, 3ff921fb54400000, |x|)
                        - n*3dd0b4611a626331; region = n & 3
else                 -> integer Payne-Hanek (below), r = hi * pi/2 (3ff921fb54442d18)
region odd: cospoly(r, fma(r*r, -0.5, 1)); even: sinpoly(r)
negate when (region in {2,3}) xor (x < 0); return (float)
sinpoly(x): x2=x*x; p=fma(x2,S4,S3); p=fma(p,x2,S2); p=fma(p,x2,S1); fma(p, x*x2, x)
  S1 bfc5555555555555, S2 3f81111111111111, S3 bf2a01a01a01a01a, S4 3ec71de3a556c734
cospoly(x, h): x2=x*x; p=fma(x2,C4,C3); p=fma(p,x2,C2); p=fma(p,x2,C1); fma(p, x2*x2, h)
  C1 3fa5555555555555, C2 bf56c16c16c16c16, C3 3efa01a01a01a019, C4 be927e4fb7789f5c
```
FMA3 cosf: |x| < 2^-13 -> 1.0f; < 2^-7 -> fnma(x*0.5, x, 1); <= pi/4 -> cospoly(x, 1 - (x*x)*0.5);
< 3373259520.0 -> the same medium reduction; else 0x1802e8fb0. Region odd -> sinpoly(r), even ->
cospoly(r, 1 - (r*r)*0.5); negate when ((region+1) >> 1) & 1. (The second compare at 0x1802e12d5
makes the 0x1802e91a0 reduction unreachable from cosf.)

Payne-Hanek (sinf inline 0x1802e6b70, cosf 0x1802e8fb0; 2/pi bits little-endian at 0x1803403b0):
```
e = unbiased exp(|x|); off = 0x86 - (e >> 3); m = 53-bit mantissa
(r10:r9:r8) = m * qword[off .. off+24) mod 2^192        (three 64x64 muls, carries as in the code)
cl = 54 - (e & 7); region = r10 >> cl; cf = bit cl-1 of r10
cf: r10, r9, r8 = ~r10, ~r9, ~r8; sign = 1 << 63; region += 1   (adc); region &= 3
keep the low cl bits of r10; normalize (r10:r9:r8) by bsr to 53 bits (truncating);
hi = sign | (exp << 52) | mantissa                         (sinf: r = hi * pi/2)
0x1802e8fb0 also builds lo from the next 52 bits of r9 (implicit bit dropped by the shift) and returns
  h4 = hi & fffffffff8000000; t = hi - h4; x5 = hi*pi/2; x3 = h4*ph - x5; x3 = fma(t, ph, x3);
  x3 = fma(h4, pt, x3); x3 = fma(t, pt, x3); x4 = fma(hi, 3c91a62633145c06, lo*pi/2);
  r = x5 + (x3 + x4)      ph 3ff921fb50000000, pt 3e5110b460000000
```
Undefined corners copied as x86 behaves: bsr of a zero r9 leaves rcx (= exp << 52) unchanged; a zero
r10 and r9 after the shift (bsr of 0 twice) throws in the port (cannot happen for float inputs: the
fraction of a float times 2/pi never has 64+ leading zero bits).

SSE2 path (not ported; flag 0):
- sinf: same tiny return; x - ((x*x)*x)*(1/6) unfused; the pi/4 polynomial in Estrin shape,
  ((S4*x2 + S3)*x4 + (S2*x2 + S1))*x3 + x, no FMA; medium reduction for |x| < 16000000.0 with
  n = (int)(|x|*2/pi + 0.5) unfused and a three-part Cody-Waite (3ff921fb54400000, 3dd0b4611a626331;
  when the exponent drops by more than 15 also 3dd0b4611a600000 / 3ba3198a2e037073), separate
  branches for tiny reduced r (exponent <= 0x3de / < 0x3f2), larger |x| through __remainder_piby2
  0x1802e9960.
- cosf: the same structure with the medium limit 500000.0 and 0x1802e93c0 for larger |x|.
- Against the FMA3 results on 632034 random floats over every exponent: sinf differs on 13 (all in
  the 2^23..2^24 medium range), cosf on 3 (2^-8..2^-7, 1 - x^2/2 rounding).

Verification: the routine bytes (sections mapped into memory, flag set, no DllMain or imports) were
called natively on this FMA3 CPU for 6952068 floats (every exponent -30..127, both signs, edges at
each branch limit): the port matches every sinf and cosf result bit for bit. The previous
fround(Math.sin / Math.cos) differed on 0.11 %. The test file pins a table of those binary results
and checks both reductions against an exact x mod pi/2 (640-bit Machin pi).

## 11. CRT / tier0 semantics and what is left

- Exact from the disassembly (hammer.dll or tier0.dll 20261112): V_atoi, V_strtoi32 (wrapper),
  V_StringToFloat32 (wrapper), V_stricmp_fast (folds 'A'-'Z' only; the port's stricmp now does the same),
  V_sincosf = sinf + cosf (tier0 CRT, FMA3 path ported instruction by instruction, §10a), the UCRT qsort structure (n < 2, cutoff 8, mid = size >> 1), and the MSVC
  stable_sort steps.
- Exact by documented UCRT / library behaviour [S] (statically linked, structure identified, the
  algorithm itself taken from the UCRT / fast_float sources):
  - sscanf (tier0 V_sscanf → __stdio_common_vsscanf 0x1802bda88): %f into a float is one correctly
    rounded conversion (implemented exactly); %d reads a 64-bit value (saturating) and stores the low
    32 bits; %s / %[ / literals as UCRT.
  - strtoll for V_strtoi32; fast_float general parsing for V_StringToFloat32 (out-of-range input, e.g.
    1e400, follows the fast_float version: the port returns inf, a result_out_of_range error would
    return the default 0 instead).
- From the Source SDK sources, not re-checked against tier0 / filesystem_stdio in this pass [S]:
  - text-mode file read (filesystem_stdio is not in tools/re/binaries): "rt" read, so CRLF becomes LF
    and Ctrl-Z ends the file;
  - CUtlBuffer::GetLine / ParseToken, V_FileBase, V_SetExtension, V_StripExtension, V_StringAfterPrefix,
    V_GetFileExtension, V_ExtractFilePath (tier0 exports);
  - CUtlSymbolTable case-insensitive matching taken as ASCII folding.
- sinf / cosf (AngleQuaternion, SMD joint rotations): ported exactly on the FMA3 path (§10a). The SSE2
  path, taken only on CPUs without FMA3 / AVX, is documented there and not ported; on such a CPU the
  binary differs from the port on about 2 in 100000 random inputs (sinf 13, cosf 3 of 632034).
- Caller-supplied inputs: DmeSource name (`sourceName`; the CONTENTROOT-relative name), export-tag
  clock / user / machine / command line / cwd (`env`), the directory listing (`listDir`: FindFirstFile
  order and wildcard matching) and file reads (`readFile`).
- Out-of-range OBJ indices are undefined behaviour in the binary and are not emulated.
