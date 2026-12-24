# CS2 Hammer FBX import (hammer.dll build 20261112)

Marks: [D] decompiled or disassembled from the binary. [S] FBX SDK documented behaviour, used only to name
things. [U] cannot be settled statically (the reason is given each time).

**Binaries.** hammer.dll 20261112 (tools/re/binaries/hammer_20261112.dll; Ghidra/ReVa and capstone). The FBX SDK
is **not** statically linked. hammer.dll imports `libfbxsdk_2020_3_1.dll` (CS2's copy in game/bin/win64), and every
SDK address in this file is an address in that DLL; the sections say which binary each address is in.
FbxManager::GetVersion(true) = "2020.3.1 Release (325fc9c4c)". tier0.dll (CBufferString / V_* path helpers) is CS2's
copy too.

Port: web/src/lib/mesh-import/fbx-*.ts, tier0-path*.ts and the shared dm*/dme-* helpers. Names (hammer.dll only):
tools/re/names/manual_import_fbx.json. Sections 1-10 are the import flow. Section 11 is the status of every item
that was open. Sections 12-16 are the detailed notes of the passes that closed those items; where they refine
sections 1-10, they win.

## 1. Call chain [D]
```
Cmd_ImportFile 0x180125590 → HammerImport_LoadFile 0x180136fb0 ("fbx")
  CFbxImporter ctor 0x18068ef10: FbxManager + IOSettings; verbosity 0; skeletonOnly/textures/sortDeltaNames off;
    scale 1.0 (no FbxSystemUnit conversion); axis preset 2 = FbxAxisSystem(Y up, ParityOdd, RightHanded);
    material search paths empty
  Import 0x18069f840:
    LoadScene 0x18069ece0: FbxImporter::Initialize(path); IMP_FBX_{MATERIAL,TEXTURE,LINK,SHAPE,GOBO,
      ANIMATION,GLOBAL_SETTINGS} = true; Import(scene)
    ConvertFbxSceneToDme 0x180695840
```

## 2. ConvertFbxSceneToDme 0x180695840 [D]
```
model = DmeModel(ExtractFileBase(path)); root = DmElement("root"); root.skeleton = root.model = model
FbxGeometryConverter::RemoveBadPolygonsFromMeshes (libfbxsdk 0x18038fab0; pre-order; RemovePolygon in §15; a mesh
  with no polygons left is destroyed and its node loses its attribute)
(Houdini creator check: unit conversion only for Houdini files; no unit conversion otherwise)
FbxAxisSystem(preset 2).ConvertScene(scene)                         // §4
makefile = DmeDCCMakefile("makefile"); root.makefile = makefile
  makefile file = the FBX path's file (FindOrCreateFileId 0x1805be6a0); sources (§16): GetDccSourceFiles 0x1806a2a70
  (Original|FileName unless equal to DocumentUrl, then Original|ApplicationNativeFile), then the FBX path;
  DmeSource name = GetSourceName 0x18115f7f0(path); duplicate names (stricmp) are skipped
exportTags = DmeExportTags; SetStandardTags("fbx2dmx", sdkVersion); cmdLine; pwd; root.exportTags = exportTags
model["__rootElement"] = root (DONTSAVE)
pose = scene.GetPose(0) if it is a bind pose, else null
for c in rootNode.children: BuildSkeleton(model, c, pose)          // §5
CaptureJointsToBaseState(model, "bind")
for c in rootNode.children: SkinChildren(c)  (0x1806a1680 → SkinMesh 0x1806a0580)       // §9
                            ConvertBlendShapesRecursive(root, c) (0x180691690 → 0x18068f4b0)  // §10
```
Strings [D]: "root" DAT_1816ca1f4, "bind" DAT_1816cd0e8, "pwd" DAT_1816d8208.

## 3. Element shape produced (attributes in creation order)
```
DmElement "root" { skeleton→model, model→model, makefile, exportTags [, combinationOperator] }
DmeModel <file base> { transform, shape(null), visible, children[], jointList[], baseStates[DmeTransformList "bind"], __rootElement }
  DmeDag/DmeJoint <node name> { transform DmeTransform <same name> {position, orientation}, shape, visible, children, [__rootNode=true] }
    DmeMesh <geometry name | node name | "unnamed_mesh"> { ..., bindState(null), currentState→bind, baseStates[bind],
        deltaStates[], faceSets[], [__unnamed_shape] }
      DmeVertexData "bind" { vertexFormat, jointCount, flipVCoordinates=true, <field>$N, <field>$NIndices ... }
      DmeFaceSet <vmat base> { material DmeMaterial <vmat base> {mtlName = full vmat}, faces[... -1] }
DmeCombinationOperator "combinationOperator" { controls, controlValues, controlValuesLagged, usesLaggedValues,
    dominators, targets, __converted__ }
  DmeCombinationInputControl <channel> { rawControlNames, stereo, eyelid, wrinkleScales, flexMin, flexMax }
DmeVertexDeltaData <channel> { vertexFormat, jointCount, flipVCoordinates, corrected, renderVerts, position$0, position$0Indices }
```
Field order in vertexFormat: position, texcoord$N…, normal, split colours, colours, foliage, blend params, then
blendweights / blendindices from skinning. [D]

## 4. Axis conversion (FbxAxisSystem::ConvertScene) [S, checked against the DLL structure D]
```
M = conversion from scene axis (GlobalSettings Up/Front/Coord axis+sign) to Y-up RH odd
if scene axis == target: nothing
for c in root.children: T' = M·T, R' via RotationActive fix-up / PreRotation ·= M, RotationOffset/Pivot rotated
for each pose entry: P' = M·P (entries re-appended)
GlobalSettings updated to the target axis
```
Z-up example: (x, y, z) → (x, z, −y); a root child gets a −90° rotation about X. Only root children change;
mesh points stay in node space.

## 5. BuildSkeleton 0x18069f370 / CreateDag 0x180698590 [D]
```
BuildSkeleton(parent, node, pose):
  switch attrType:
    eNull:     dag = CreateDag(linkedByCluster(node) ? DmeJoint : DmeDag)
    eSkeleton: dag = CreateDag(DmeJoint)
    eMesh:     dag, mtx = CreateDag(DmeDag, wantMatrix); CreateMesh(node, dag, mtx)
    other:     warn "Ignoring Unsupported FBX Node Attribute Type"
  if dag: model.jointList += dag; nodeMap[node] = (dag, mtx)
  for c in children: BuildSkeleton(dag ?: parent, c, pose)
CreateDag(parent, node, pose, type):
  if pose && IsValidBindPose(pose, node, 1e-4) (§13) && pose.Find(node) >= 0: world = pose.matrix; GetElements(world) → T, Q
  else world = EvaluateGlobalTransform(node, infinite time) (§13: limits, rotation orders); T = GetT; Q = GetQ
  dag = type(GetFbxNameNoNamespace 0x18069cec0(node.name))   // text after the LAST ':' (strrchr) unless it is the last char
  if parent is DmeModel: dag.__rootNode = true (DONTSAVE); local = (T, Q)
  else local = ConcatTransforms(MatrixInvertTR(parent.GetAbsTransform()), QuaternionMatrix(Q, T)) → MatrixQuaternion
  out = Inverse(Matrix3x4ToFbxMatrix(dag.GetAbsTransform())) * world     // FbxMatrix product, asm-confirmed
```
Matrix3x4ToFbxMatrix 0x1806a33f0: storage row i = column i, row 3 = translation. ConcatTransforms 0x180bf88a0
(float): ((a[r][2]·b[2][c] + a[r][1]·b[1][c]) + a[r][0]·b[0][c]) (+a[r][3]). MatrixInvertTR 0x180bfa9b0:
transpose with the translation inverted, scaled by 1/|col0|² when |l2−1| ≥ 0.001 and l2 ≠ 0. [D]

## 6. CreateMesh 0x180698b90 [D]
```
geo = GeometricTranslation/Rotation/Scaling; geomToDag = mtx · TRS(geo)
sign = 1.0; GetElements(geomToDag, …, &sign); flip = sign < 0
name = geometry.GetNameOnly() || node name (fromNode) || "unnamed_mesh"
mesh = DmeMesh(name); vd = DmeVertexData("bind"); flipVCoordinates = true
BuildMaterialFaceSets                                                  // §7
blend = GetDeformerCount(eBlendShape) > 0
normals: no layer-0 normals → GenerateNormals (faceted; ByPolygon/ByEdge smoothing applies);
         blend → remap/expand to ByPolygonVertex: ComputeEdgeSmoothingFromNormals, ComputePolygonSmoothingFromEdgeSmoothing,
         GenerateNormals (§12)
classify colours (split groups §8) and UV sets (foliage, blend params, plain)
user-data layers → per-corner index functors, then AddUserDataStreams 0x180692950 (§12)
for each polygon (reversed corner order when flip): per corner append the accessor index for
  position, UVs, normal, split groups, colours, foliage, blend params
positions/normals transformed by geomToDag (normals by the inverse-transpose)
if fromNode && mesh.name == dag.name: mesh.__unnamed_shape = true
dag.shape = mesh; bindState stays null (FUN_18114cff0 only tests)
```

## 7. Materials: BuildMaterialFaceSets 0x180697b30, AddFaceSet 0x180692560, GetFbxMaterialPath 0x18069bff0 [D]
```
default = fixed(mesh name + ".vmat")   (0x18139fe20 then 0x18139f010 → FixupResourceNameExt 0x18139f140)
element = layer-0 material element
if none / unsupported mapping / AllSame: one face set for material 0 (name = material.GetName() or default)
ByPolygon: idx < 0 → error slot (= material count); one face set per used slot in slot order;
  the error face set reuses the last looked-up material
AddFaceSet(path, base): faceSet(base) added to mesh, then material = cache[mat] or DmeMaterial(base){mtlName=path}
GetFbxMaterialPath(mat):
  vmatPath / FBX_vmatPath property: exact Find, then case-blind scan; must be a string → fixed name
  else FindVmatByName 0x18069b950: fixed "<name>.vmat" exists in CONTENT as given, then in GAME as the compiled
       name "<name>.vmat_c" (0x18139f820 / 0x18139e790, §16); returns the fixed name
  else diffuse textures ("DiffuseColor" OP connections; Texture or LayeredTexture) → FindVmatFromTexture 0x18069c730 [host]
  else log "GetFbxMaterialPath Failed!" + "   - Searched %s"; use the default
```

## 8. Streams [D]
- AddUVStream 0x180693990: texcoord$N, V flipped by flipVCoordinates.
- AddColorStream 0x180691cc0: color$N. The field name comes from the mesh's "DmxSemanticName" compound
  property: a user string child (flag U) named after the layer.
- AddSplitColorStream 0x180691840: only when there are more than 3 colours. Names are "export_<rest>_r/_g/_b/_a"
  (case-blind, rest length > 2), and all 4 channels need equal counts.
  byte = (int)(((g+r)+b)/3·255) & 0xff; identity indices.
- AddFoliageStream 0x180693350: only with ≥4 UV sets. Exactly 3 channels "foliage" + r/g/b; removed from the UV list.
- AddBlendParamsStream 0x180693d20: bytes ((int)(u·255), (int)(v·255), 0, 255) with identity indices. Collected
  from the end of the UV list, so the order is reversed; "export_" is stripped.
- UV prefixes [D]: "vertexpaint", "foliage", "data" (DAT_1816cfe80).

## 9. Skinning: SkinMesh 0x1806a0580, NormalizeVertexWeights 0x18069fa00 [D]
```
skin = first eSkin deformer with clusters, else return
for cluster: link → nodeMap dag; must be a DmeJoint in jointList; (linkMode & ~2) == 0
  for (cp, w): if (float)w >= 1e-4: infl[cp] += (jointIndex, w)
jointCount = max influences; per vertex: pad with (-1, 0) at the front, SortWeights 0x18068ed20 ascending,
NormalizeVertexWeights: sequential float sum; 1 = zero sum, 2 = negative sum; divide when ||sum|−1| > 1e-4
blendweights$0 / blendindices$0 appended to vertexFormat
```

## 10. Blend shapes: ConvertBlendShapes 0x18068f4b0 (details in fbx-shapes.md) [D]
```
SetupCombinationOperator 0x1806a1b10: root.combinationOperator (create), __converted__ = false (DONTSAVE);
  "morph_controls"/"morph_rules" generic nodes → controls / DmeFlexRules (§14)
M = mesh matrix · geometric TRS
for channel: name = V_GetFileExtension(channel name) ?: name
  pick the target: FullWeights[0] >= 100 → single (scale 100/w0) else the in-between pair around 100
  delta per cp = M·(to − from)·s; kept when |delta| > 1e-6
  delta = FindOrCreateDeltaState 0x18114c2b0(name, bSortDeltaNames = false: stricmp lookup 0x18114bf40)
  flipVCoordinates = true; CreateStandardField(position) 0x18114f9a0, AddVertexData 0x18114f070,
  SetVertexData 0x181150560, SetVertexIndices 0x181150650 (the same calls as the OBJ delta builder: shared
  dme-delta-state.ts / dme-combination.ts)
  normal deltas (when the mesh has normals): GetNormals 0x18069cf80, neighbour sets 0x180694d30/0x180694a30,
  SetDeltaNormals (§12)
  converted || AddMorphControl 0x18069be10 (FindOrCreateControl 0x18115db50(name, stereo 0, addRaw 1); flexMin 0,
  flexMax 1) → delta.corrected = true
flex rules made by this call ? flexRules.SetTarget 0x181156080(mesh) : AddTarget 0x18115cda0(mesh)
```

## 11. Status of the items that were open

| # | item | status |
|---|---|---|
| 1 | User-data streams (AddUserDataStreams 0x180692950, functor tables 0x1816d9578..0x1816d9690, reader) | [D] §12 (fbx-user-data*.ts) |
| 2 | Morph normal deltas, ComputePolygonSmoothingFromEdgeSmoothing, GenerateNormals(ByCtrlPoint) | [D] §12 (fbx-morph-normals.ts, fbx-smoothing.ts, fbx-normals-gen.ts) |
| 3 | IsValidBindPose, pose.Find | [D] §13 (fbx-bind-pose.ts) |
| 4 | TRS limits, the evaluator | [D] §13 (fbx-evaluate.ts) |
| 5 | Rotation orders; FbxMatrix::Inverse operation order; other matrix ops | [D] §13 (fbx-matrix.ts, fbx-amatrix.ts) |
| 6 | morph_controls / morph_rules generic nodes | [D] §14 (fbx-morph-rules.ts, fbx-props.ts) |
| 7 | RemovePolygon (full edge and element fix-up); GetAt past the end | [D] §15 (fbx-remove-polygon.ts) |
| 8 | FBX 6 files | [D] §15 (fbx-scene-v6.ts) |
| 9 | Namespaces | [D] §15 (fbx-names.ts): the readers never set a namespace; GetFbxNameNoNamespace takes the text after the last ':' |
| 10 | "_c" compiled name 0x18139e790, DmeSource naming 0x18115f7f0 | [D] §16 (fbx-source-name.ts, tier0-path*.ts, fbx-materials.ts) |
| 11 | DONTSAVE | [D] no effect, see below |

**DONTSAVE (item 11).** FATTRIB_DONTSAVE is an attribute flag that only the datamodel serializers read. The
attributes are still created and readable in memory, in Hammer as in the port. Hammer's import never saves this
tree: Cmd_ImportFile 0x180125590 runs the loader, then the model walk 0x1809fa870 (which converts in memory), then
g_pDataModel vf 0x318 unloads the file (MESH_IMPORT.md §1). The port does the same: features/sessions/import-readers.ts
wraps the root in a DmFile for the model walk and never writes it. So the flag cannot change the import result. It
would only matter if someone wrote this tree to DMX with lib/dmx, which neither Hammer nor the port does; such a
writer would then have to drop __rootElement, __rootNode, __converted__, renderVerts and the other flagged attributes.

**What stays [U], and why** (each is behaviour the DLLs themselves do not define):
- The FBX 6 material converter's node config map hashes config bytes that include heap pointers (0x1803b4180),
  so which config fills a material slot changes between SDK runs. The port takes the first face's config, one of
  the DLL's outcomes (§15).
- ComputePolygonSmoothingFromEdgeSmoothing with an edge array holding two edges on one control-point pair
  (a duplicate entry, both halves of an edge, or bad "Edges" values read as 0): ComputeComponentMaps writes past
  its polygon -> edges array (heap overflow; the DLL crashes on such meshes). The port keeps the pair's first
  edge (§15, fifth pass).
- The datamodel symbol table could return an earlier-interned spelling (case) of the file name (§16).

## 12. User-data streams and morph normal deltas (items 1, 2)


Important correction to the brief: the FBX SDK is **not** statically linked. hammer.dll imports
`libfbxsdk_2020_3_1.dll` (307 imports). Every SDK address below is in that DLL (image base 0x180000000),
copy at scratchpad/agA/fbx.dll. ReVa was down for most of the pass, so the work used capstone
(fbxsdk/fd.py, fbxtools/fdis.py) plus a ctypes **oracle** (agA/fbxo.py) that calls the real DLL. Rules marked
"oracle" were matched against the DLL on random meshes (scripts agA/probe_*.py).

### 1. User data

#### Reader: FbxReaderFbx7_Impl 0x180200630, LayerElementUserData [D]
```
for each "LayerElementUserData" (the record's index is ignored):
  id = FieldReadI("UserDataId", 0)
  pass 1: for each "UserDataArray": name = UserDataName, type = GetDataTypeFromName(UserDataType) (0x180012db0)
    any type not in {9 bool, 10 int, 11 float, 12 double} -> element NOT created; the code jumps to the next
    FieldReadBegin without FieldReadBlockEnd/FieldReadEnd. Effect on the rest of the read: [D] by oracle,
    see "Follow-up 2" at the end (deterministic from the file; not ported, needs files outside agent A's set)
    no UserDataArray at all -> an element with 0 channels
  el = Create(container, "", id, types, names); Name (Version >= 101) via StripPrefix 0x180059510
  mapping via 0x1801ebba0; ref "Index" 1, "IndexToDirect" 2, else 0
  pass 2, channel r: data = "UserData" read as the channel type (n values, 0 if missing)
    resize channel r (flag 1) + copy
    checks on: E = ExpectedNbItems(mapping), but E = n when ref == 2, mapping 0 or 5; n != E ->
      "Bad number of elements", n = 0
    every channel Resize(n) flag 0 (0x180331650 -> 0x180335640): a shrink zeroes the tail, a grow adds zeros
  ref == 2: "UserDataIndex"; checks on: count != ExpectedNbItems, or a value outside (lower, channelCOUNT)
    (lower -2 for mapping 2..4 else -1; the upper bound is the number of channels, an SDK quirk) ->
    warning + Clear
  Clear = FbxLayerElementUserData::Clear 0x180046400 [D]: destroys every channel array, frees names/types,
    clears the pointer and index arrays -> 0 channels
```
GetDataTypeFromName [D]: registry FbxCharPtrSet 0x180924d68, _stricmp; then strcmp "bool" 9, "int" 10,
"double" 12, "float" 11. Names with types 9..12 are in fbx-user-data-types.ts. Value conversion per type
(bool != 0, int trunc, float fround) follows the FieldReadArray variant chosen by type; the exact bool
conversion of a non-0/1 value was not traced [U-minor].

#### CreateMesh 0x180698b90 record + functors [D]
0x60-byte record per GetElementUserData(i): functor from the tables
(5,0) 0x1816d9578 -> 0x180070e00 = 0; (1,0) 0x1816d95b0 -> 0x1806a1890 = cp; (1,2) 0x1816d95e8 -> 0x1806a1850
= GetAt(index @+0x38, cp); (2,0) 0x1816d9620 -> 0x1806a18e0 = pv; (2,2) 0x1816d9658 -> 0x1806a18a0 =
GetAt(index, pv); else 0x1816d9690 -> 0 + "Warning! Unsupported FBX VertexColor Mapping/Reference Mode %d/%d".
A failed GetAt returns the low dword of a stack pointer [U, uninitialised]; port uses 0.
Polygon loop: every corner pushes functor(cp, pv). After AddBlendParamsStream: AddUserDataStreams(rec, vd).

#### AddUserDataStreams 0x180692950 [D]
```
return unless element, index count, channel count > 0
groups (FUN_18069b670): case-insensitive CUtlSymbolTable of base names, entry {type 0, idx[4] = -1}
  per channel i: suffix table 0x1821b9770 {_x,_y,_z,_w} then {_0,_1,_2,_3}; first _V_strEndsWith (case-blind)
  match: base = name[:-2]; AddString(base); if type == 11 and entry.type in {0, 11}: entry.type = 11,
  entry.idx[k] = i (later wins); break both loops
  entries with >= 3 leading valid idx: mark every valid idx consumed
plain pass (channel order): not consumed, type 9..12: CreateField(name, 9/10 -> int[] 0x22, 11/12 -> float[] 0x23),
  AddVertexData(n), SetVertexData(0, n, valueType 4/2/3/3, data), SetVertexIndices(0, rec count, rec idx).
  SetVertexData is a no-op on a type mismatch (CDmArrayAttributeOp vf9 0x1805fd7e0:
  valueType == (attrType & 0x3f) - 0x20) -> a bool channel gives an int[] of zeros
group pass (symbol order): type 11/12 and leading count 3/4: CreateField(symbol, 0x2a / 0x2b);
  FUN_1806a0350 (vec3) / FUN_1806a0140 (vec4) build from GetAt float, count = x channel count; Add/Set/SetIndices
CreateField 0x18114f700: -1 for blendweights$0/blendindices$0 (case-blind); add data + Indices attrs if
  missing; vertexFormat append if no case-blind match; valid only if data is an array and Indices int[];
  non-delta: Indices resized to vertexCount
```

### 2. Normals / smoothing (libfbxsdk) [D, oracle]

* BuildMeshEdgeArray 0x180343370: first corner of each undirected pair in corner order (oracle 300).
* GetMeshEdgeVertices 0x180343890: (pv[E[e]], pv[next corner]); invalid e/corner leaves outputs unset [U].
* GetMeshEdgeIndexForPolygon 0x1803436e0 after Begin 0x1803435c0 (FillMeshEdgeTable 0x180349540, callback
  0x18034a770): table[first corner of each pair] = first index of that corner in E or -1; other corners 0.
  Lookup over the corners at v = pv[k] (corner order): prev point == w -> table[prev]; else next point == w ->
  table[corner]; stop at first != -1 (oracle 400, random E arrays included).
* ComputeEdgeSmoothingFromNormals 0x18038b040: normals layer 0 mapping 1/2, ref != 1; build edges if 0;
  needs polygons; new ByEdge Direct zeros replaces the first smoothing element (else added). ByCP: all 1.
  ByPV: map (v0,v1)->e (first wins); per corner i, next j: (v,w) else (w,v) flipped; skip if s0.a == -1;
  store (corner at v0, corner at v1) in the first slot that is (0,0), a third use sets s0.a = -1.
  Edge smooth iff s0.a != -1, s1 != (0,0), N[s1.a]==N[s0.a] and N[s1.b]==N[s0.b] (FbxVector4 ==, ref 2 via
  index). Oracle 300 meshes.
* ComputePolygonSmoothingFromEdgeSmoothing 0x18038b980: ported 1:1 [D], see "Follow-up 1" at the end.
* GenerateNormals 0x18033f330 (overwrite, byCP, cw=false):
  - no layer 0 -> false; existing normals Cleared (vtable[0]).
  - byCP -> GenerateNormalsByCtrlPoint 0x18034a520: normalize(sum/count) or (0,0,0,1); ByCP Direct (oracle 200).
  - else faceted per corner (ComputeNormalsPerPolygonVertex 0x18034a050); with smoothing elements:
    perCP = ComputeNormalsPerCtrlPoint 0x180349c70 then normalize(x / count) (0x18033f450); per element a
    corner list: ByPolygon (0x18033f554): q = p (Index/IndexToDirect: index[p]; failed GetAt -> stale [U]),
    value[q] > 0 -> corners start(p) + j, j < size(q). ByEdge (0x18033f820): e = GEIP(p,k), e != -1 and
    value[e] > 0 -> GetMeshEdgeVertices(e) = (a,b); corners of p whose point, **clamped to
    [0, polygonCount-1]** (0x18033f924: unsigned compare against mesh+0x110 count, a Valve/SDK bug), equals a
    or b. Listed corners get perCP[pv[c]]. Then InitNormals 0x18032dad0 (pvCount): ByPV if pvCount > 0 and
    != cpCount else ByCP; Direct; value normalize(x / count). Oracle 400 incl. random edge arrays.

### 3. ConvertBlendShapes 0x18068f4b0 normal deltas [D]
Morph points: base copy points untransformed; a changed vertex = M.MultNormalize(P) + dv (0x18068ff24).
Gate: deltas && base normals element 0 mapping 1/2, ref 0/2 && bind normal$0Indices count != 0.
baseCopy = Copy + CESFN + CPSFES(…,0). morph = Copy(baseCopy) with morph points; GenerateNormals(true,
byCP = baseMap == 1, false); mNL.mapping == baseMap -> N = Fbx2Dmx_GetNormals 0x18069cf80 (meshMatrix, not
M): identity -> float(v), else normalize(Transpose(Inverse(mat)).MultNormalize(v)); bind normal$0 count == N
count -> SetDeltaNormals 0x18114d1b0 / ComputeDeltaFromBind 0x18114a1c0: N[i] -= bind[i] (float), keep
0.0001f <= x²+y²+z² (float) with index i; normal$0 created (vertexFormat after position$0) or emptied.
Else "FBX Mesh \"%s\" Morph \"%s\" Will Not Have Morphed Normals". Consequence (Valve): a mesh with
pvCount == cpCount generates ByCP morph normals, so a ByPV base gets no normal deltas.
CreateMesh blend path: mapping != 2 and RemapIndexTo(2) < 1 -> CESFN(mesh), CPSFES(mesh, 0),
GenerateNormals(true, false, false), all on the mesh itself (ported).

### Files
New: fbx-smoothing.ts, fbx-normals-gen.ts, fbx-user-data.ts, fbx-user-data-types.ts, fbx-morph-normals.ts,
fbx-normals-gen.test.ts, fbx-user-data.test.ts. Changed: fbx-mesh.ts, fbx-shapes.ts, fbx-geometry.ts
(FbxUserData type, userData: FbxUserData[], readUserData). fbx-streams.ts unchanged.

### Follow-up 1: ComputePolygonSmoothingFromEdgeSmoothing 0x18038b980 [D]
Port: web/src/lib/mesh-import/fbx-smoothing.ts computePolygonSmoothingFromEdgeSmoothing; tests
fbx-poly-smoothing.test.ts (5 tests, DLL values). Oracle model scratchpad/agA/cpsfes_model.py.
```
precondition: smoothing[0] ByEdge (+8 == 4) Direct (+0xc == 0), else false; no edges -> BuildMeshEdgeArray;
  still no edges or no polygons -> false
pe[p] = sorted GetMeshEdgeIndexForPolygon(p, k); ep[e] = polygons ascending (ComputeComponentMaps 0x180345990)
G[P] = 0, vis[P], inq[P]
for p with !vis[p]: allHard = 1, used = 0, pairs = [], comp = [], stack = [p], lo = INT_MAX, hi = -1
  while stack: q = pop newest; comp += q; vis[q] = 1; mask = 0
    hard edge e (value 0): r in ep[e], r != q, vis[r]: r in comp -> conflict; mask |= G[r]
    smooth edge: allHard = 0, remember e
    conflict -> comp.pop, vis[q] = 0 (q stays flagged queued, so it waits for a later seed); continue
    used |= mask; smooth e, r in ep[e]: inq[r] skip; !vis[r] -> push, inq[r] = 1, lo/hi; else pairs += (r, q)
  clear inq[lo .. hi) (hi exclusive: DLL off-by-one, reproduced)
  allHard -> groups stay 0
  bit = lowest bit not in used; none -> return false (0x18038c82c)
  G[comp] = bit
  per pair (r, q): first b not in used with G[r] & b -> G[q] |= b; else first b such that no polygon across
    r's hard edges has b -> G[r] |= b, G[q] |= b; none of 32 -> return false (0x18038c859)
success: mapping = ByPolygon (3), Direct Clear + Resize(P), G copied as int32 (bit 31 -> negative)
failure: element untouched (still ByEdge Direct; "fail but changed" never seen on the oracle)
```
Checks against the real DLL (ctypes): grids 300 + rings 200 against the model, then the TS port against 300
fresh DLL results (scratch agA/dump_cps.py -> cps_dump.json, compared by a throwaway node script): 0 mismatches. 32+ groups: N triangles around
one hard edge A-B (all other edges smooth, scratch agA/fan_cps.py): N = 32 -> groups 1, 2, 4 .. 2^30,
-2147483648; N = 33 and 40 -> false, element unchanged (bit search is only 32 wide, nothing wider in the DLL).
Consumers: GenerateNormals reads ByPolygon `value > 0` signed (neg_gen.py: groups [1, 2, -2^31] give the third
polygon faceted normals, same as [0, 0, 0]); the port's markedCorners already uses `> 0`. A false return
leaves ByEdge, which GenerateNormals reads with its ByEdge rule (same in the port). Hill-climb search for
deep masks on rings reached 23 bits (no failure found on planar meshes; the fan is non-manifold).
[U] only: a GetMeshEdgeIndexForPolygon result of -1 (only possible with a foreign edge array) reads as hard.

### Follow-up 2: unsupported UserDataType [D, ported in Follow-up 3]
Instructions (FbxReaderFbx7_Impl 0x180200630, LayerElementUserData pass 1):
* 0x1802006e0: r14b = 1 (all types supported).
* per UserDataArray, type of the last added entry vs 9 (0x180200916), 10 (0x18020094f), 11 (0x180200984);
  none matched -> 0x1802009bd `cmp eax,0xc ; cmovne r14d,r13d` (r13d = 0): flag cleared, sticky.
* after the last UserDataArray, 0x1802009f3 `test r14b,r14b ; jne 0x180200a3f` (create path). Fall-through
  frees the name / type arrays and `jmp 0x180201755` = FieldReadBegin("LayerElementUserData") of the next
  loop turn. Skipped: FieldReadEnd 0x18020164f (UserDataArray), FieldReadBlockEnd 0x180201661 and FieldReadEnd
  0x1802016ce (the LayerElementUserData block).
* caller: layer-element reader 0x1801fcd50 (call 0x1801fcede), which then reads the other elements and the
  "Layer" records by FieldReadBegin.
Why it was [U]: FbxIO keeps a scope stack; leaving it one level deep means every later FieldReadBegin
searches the wrong block. That depends on the reader's state, which the port's record tree does not model,
not on anything readable off one record. Settled now with the SDK importer on the DLL (scratch agA/imp.py,
ASCII 7.4 files from agA/ud/mk.py; IOSettings as Hammer passes them):
| file | result |
| good (2 meshes, Float user data) | 2 geometries, each normals/uv/userdata, both connected |
| bad (mesh 1 has ColorRGB) | 1 geometry left, normals 0 uv 0 userdata 0 (Layer records missed, nothing attached), not connected; models kept |
| badfirst (user data before normals) | same as bad |
| badsecond (mesh 2 has ColorRGB) | mesh 1 keeps its elements, both geometries lose their connections |
| mixafter / mixbefore (+ material, pose, null) | material kept, pose lost, later geometries lost |
So the effect is deterministic from the file: the element block is never closed, the Layer records and all
later Objects / Connections of the affected passes are missed. Port needs: fbx-geometry.ts (stop the layer
pass after the bad element: no Layer attach), fbx-reader.ts / fbx-scene.ts (drop the later objects of the
geometry / pose passes and the Connections). Those files are not agent A's; the full pass order of the
Objects reader is not mapped beyond "models and materials survive".

### Follow-up 3 (coordinator pass, owner of fbx-geometry / reader / scene* / shapes* for this pass)
All checks are against the real DLL through ctypes / the SDK importer (scratch agA/lay/*.py, agA/chk3*.py,
agA/chk4.py). Tests: fbx-layers.test.ts (new, 10), fbx-poly-smoothing.test.ts (+2), fbx-scene-v6.test.ts
(+1), fixtures in fbx-reader / fbx-scene-v6 / fbx-user-data / fbx-normals-gen tests given real Layer
entries. Suite fbx-* + tier0-* + import-end-to-end: 178/178, check-layout ok.

#### 1. Unsupported UserDataType [D, ported]
fbx-geometry.ts: readMesh stops at the bad LayerElementUserData; nothing is attached to that geometry
(layer count 1). `unsupportedUserData(rec)` exported. fbx-scene.ts (FBX 7): from the first Mesh geometry with
it, the later Geometry objects and all Pose objects are dropped and no Connection is read (models and
materials stay). fbx-scene-v6.ts: the Connect records are not read (importer on an ASCII 6.1 file: elements
unattached, root children 0, same mechanism). With no connection nothing hangs under the root, so Hammer
imports an empty model. Not modelled (unreachable once the connections are gone): which other object
classes of the later passes are lost.

#### 2. Layer / LayerElement records [D, ported] (fbx-layers.ts, new)
Importer results (ASCII 7.4 and 6.1, same in both):
* layer 0 always exists after the import (no Layer record, even no element at all: 1 layer);
* "Layer: n" when layer n is missing appends ONE layer and looks n up again: n = count attaches, n > count
  or n < 0 adds a layer and attaches nothing (Layer 2 alone -> 2 layers, nothing; Layer -1 -> 2 layers;
  Layer 1, 3, 2 -> 3 layers, attached on 1 and 2);
* TypedIndex = position in record order (records n1, n0 + TypedIndex 1 -> n0); out of range / -1 -> nothing;
* later entry of the same type on a layer wins (also a second "Layer: 0");
* one element on two layers is the same object;
* Material TypedIndex 0 with no LayerElementMaterial: a new AllSame element per entry (different objects);
* unreferenced elements are not on the geometry;
* GetElementNormal(i) / GetElementUserData(i) count the layers holding the type, in layer order.
Port: the element lists become the elements in layer order (shape unchanged for consumers); FbxMesh.layers
added; fbx-mesh.ts hasLayer0 now reads m.layers (always true for read meshes) instead of "has a Layer
record" (one-line change there).
[U] left: a shared element sits twice in m.normals etc., so RemoveBadPolygons processes it twice; that the
SDK RemovePolygon does the same (it walks layers) was not run on the DLL.

#### 3. Corrections from D [D, applied]
* fbx-normals-gen.ts: ByPolygon smoothing index past the index array -> 0 (DLL: index [1] on 3 polygons =
  index [1, 0, 0]; GetAt 0x180331d70 memset 0x180331e1a).
* fbx-smoothing.ts edgeVertices: invalid edge -> [-1, -1] (DLL: edges 5, 99, -1 of a 5-edge mesh). Callers
  no longer test for null.

#### 4. v6 Shape without "Vertices" [D]
Importer: v6 Shape with Indexes only, or empty -> 0 control points, GetControlPoints null; with Vertices ->
base count. FBX 7 Shape geometry with / without Vertices / Indexes -> always the base count (so
shapePoints' base copy was right for FBX 7, now [D]). ConvertBlendShapes 0x18068f4b0 reads the target's
GetControlPoints (vtable 0xf0, 0x18068feb4 / 0x180690474) and walks it for the base count with no count
check: a null-pointer read, Hammer crashes once that target is used. Port: fbx-shapes-v6.ts marks such a
shape (V6_SHAPE_NO_POINTS record) and fbx-shapes.ts shapePoints throws (the import stops with an error).

## 13. Bind pose, evaluator, TRS limits, rotation orders, matrix rounding (items 3-5)


**Correction to the brief.** The FBX SDK is *not* statically linked. hammer.dll imports LIBFBXSDK_2020_3_1.DLL.
Every SDK address below belongs to that DLL, using the copy CS2 ships:
`game/bin/win64/libfbxsdk_2020_3_1.dll`, image base 0x180000000. That DLL exports the C++ names, so the
addresses carry their real names. I disassembled it with capstone, because ReVa was down. Hammer-side addresses
are in hammer.dll.

### CreateDag 0x180698590 (hammer) [D]

```
if (pose && IsValidBindPose(pose, node, 1e-4, null) && (i = pose.Find(node)) >= 0)
    world = pose.GetMatrix(i); GetElements(world) -> T, Q
else
    world = node.EvaluateGlobalTransform(this+0x10, eSourcePivot, applyTarget=false)
    T = GetT(world); Q = GetQ(world)
```

The time at this+0x10 is FBXSDK_TIME_INFINITE. The CFbxImporter ctor sets it at 0x18068ef2b; I found no other
writer.

Ported in fbx-dag.ts `createDag`. The validation and lookup are in the new file fbx-bind-pose.ts.

### FbxPose [D]

**Find 0x1802aacd0.** Returns the first entry whose node pointer is `node`, else -1. It runs
UpdatePosInfoList 0x1802ac060 first when the pose is dirty.

**Add 0x1802aa6b0.** Called as (node, M, local, multiple=true). If the node is already present it returns that
index and does not add an entry. A null node gives -1.

**FBX 7 PoseNode reader 0x1801f5a60** (called from 0x1801ee630):
- Node: read with FieldReadLL as an id. An object that is not an FbxNode is rejected.
- Matrix: read with FieldReadArray, up to 16 values. Missing values are zero-filled. A missing Matrix field
  gives the identity.
- Local: read only when the pose is not a bind pose. Bind-pose entries get local = false.

**Port.** `convertSceneAxis` now dedups every pose in file order before it converts anything (`dedupPose`), so
the first entry per node wins. It also drops non-Model nodes. `poseEntries` and `findPose` are in
fbx-bind-pose.ts.

### IsValidBindPose 0x1802ab3b0 -> IsValidBindPoseCommon 0x1802ac130 [D]

The missing/wrong arrays and the status are null. `root` = the node CreateDag is creating. tol = 1e-4.

```
if pose.type != 'b' (+0x78) or !root: false
sceneRoot = root node of the pose's scene
A = visited set (shared by both passes); B = node -> entry index

pass 1, for each entry i (node n):
    B[n] = i
    if n in A: next
    add n to A
    for p = n.parent; p && p != root && p != sceneRoot; p = p.parent:
        if p in A: continue
        if pose.Find(p) >= 0: add p to A
        elif p.parent == root && !root.GetGeometry() && !root.GetSkeleton():
            add p to A   // IsIdentity 0x18009f750 can only set result=1, so it never fails here
        else: return false   // "Not all the parents are stored"

pass 2, for each entry (node n, matrix Pn) where n has geometry:
    for each GetDeformer(i, eSkin), each cluster with a link L:
        if L not in B: false
        add L to A
        walk L's ancestors as in pass 1, but with no exemption: false if one is missing
        rel = FbxAMatrix::Inverse(Pl) * Pn
        ref = Inverse(TL) * T        // GetTransformLinkMatrix / GetTransformMatrix
        if Compare(ref, rel, tol) != 0: false
return true
```

- **Compare 0x1800a4610.** When tol == 0 it does a memcmp. Otherwise it returns 1 if any |a-b| > tol; a NaN
  difference counts as equal.
- **Cluster matrices.** ConvertScene's AdjustCluster replaces T, TL and AssociateModel with M*X. I record M per
  scene in a WeakMap (`sceneAxisMatrix`) and apply it when reading the cluster.
- **[A] Missing cluster field.** A cluster without a Transform / TransformLink field reads as the identity. I
  did not trace the FbxCluster ctor default.
- **Geometry and skeleton tests.** GetGeometry is approximated as attr.cls === 'Geometry'. GetSkeleton is
  approximated as a LimbNode, Limb or Root attribute.

### FbxMatrix::Inverse 0x1800a3e00 [D] (fbx-matrix.ts `inverse`)

1. result = identity; a = copy of m.
2. LU 0x1800a4980(a, piv) works on T[i][j] = a[j*4+i], with piv starting as [0,1,2,3].
3. If it returns 0, the result stays the identity.
4. Otherwise solve 0x1800a4dc0 once per identity row k: out[k*4+j] = x_j.

The exact pivot comparisons and operation order are written in the code, quoted from the disassembly:
- Every multiply-subtract and its operand order is as in the binary.
- The pivot 0 step uses the reciprocal (multiply); step 2 uses a division.
- A pivot fails only when it is exactly 0. A NaN pivot passes.

### FbxAMatrix [D] (new file fbx-amatrix.ts)

**amul (op\* 0x18009ee00, op\*= 0x18009f030).**
- R[i][j] = (B[i][0]A[0][j] + B[i][1]A[1][j]) + B[i][2]A[2][j].
- Row 3 adds A[3][j] last.
- Column 3 is (0,0,0,1).

**ainverse (Inverse 0x18009f230).**
- c00 = m11 m22 - m12 m21.
- det = (c00 m00 - (m01 m22 - m02 m21) m10) + (m01 m12 - m02 m11) m20.
- If !(det > eps || -eps > det), with eps = DBL_EPSILON, return the identity.
- Adjugate times 1/det, entry order as in the code.
- Translation entries: o12 = -((o4 m31 + m30 o0) + o8 m32), and likewise for o13 and o14.

**setQOnly (SetQOnly 0x18009fcd0).**
- s = 2/(((x²+y²)+z²)+w²); s = 0 when that sum is 0.
- Entries:
  - [0] = (1-yy)-zz, [1] = xy+wz, [2] = xz-wy
  - [4] = xy-wz, [5] = (1-xx)-zz, [6] = yz+wx
  - [8] = xz+wy, [9] = yz-wx, [10] = (1-xx)-yy
- **SetQ 0x18009de20** keeps GetS and T and overwrites the whole 3x3 through SetQOnly. On the identity it equals
  SetQOnly.

**setROrder (SetR(v, order) 0x1800a0350).**
- Starts from the identity. An order outside 0..5 becomes 0.
- AxisTable (i,j,k) per order:
  - 0 = (0,1,2)
  - 1 = (0,2,1)
  - 2 = (1,2,0)
  - 3 = (1,0,2)
  - 4 = (2,0,1)
  - 5 = (2,1,0)
- Order table 0x1806c85f0 = [0,2,4,6,8,10]: parity is odd for orders 1, 3, 5, and no order repeats. Odd parity
  negates all three angles.
- Angles are multiplied by D2R. ci/si come from a0, cj/sj from a1, ch/sh from a2.
- cc = ch ci, cs = sh ci, sc = ch si, ss = sh si.
- Entries [row][col]:
  - [i][i] = cj ch, [j][i] = sj sc - cs, [k][i] = sj cc + ss
  - [i][j] = sh cj, [j][j] = sj ss + cc, [k][j] = sj cs - sc
  - [i][k] = -sj, [j][k] = cj si, [k][k] = cj ci

**v2m (V2M 0x1800a6f50).**
- Order 0: SetROnly.
- Order 6:
  - Half angles use k = 0.008726646259971648.
  - q = ((cy sx)cz, sy cx + sz sx, sz cx - sy sx, (cy cx)cz).
  - The matrix is SetQ(q).
- Orders 1..5: SetR((R[i], R[j], R[k]), order).
- Test: all six orders match the composition of single-axis rotations.

### Verified rounding in fbx-matrix.ts [D]

**mul** (FbxMatrix op\* 0x1800a3410). Already matched (the sum is commutative per pair).

**setR** (SetROnly 0x18009fb50). Matched.

**getR** (GetR 0x18009d040). One fix: the row Length 0x1800a9c20 uses xyz only.
- Each row is divided by (x²+y²)+z²'s root. All 4 components are divided.
- The row is negated unless IsRightHand 0x1800a0ae0 holds: Cross(r0,r1)·r2 >= 0. A NaN counts as left-handed.
- Degenerate threshold: 1.9073486328125e-06.

**getQ** (GetQ 0x18009d4a0). Computed as GetUnnormalizedQ 0x1800a00c0(SetROnly(GetR(m))). The existing quatOf
matched.

**getElements** (GetElements 0x1800a2fd0, internal 0x1800a5330). Three fixes:
1. Length, Dot and Normalize are xyz-only:
   - Dot 0x1800a9730 = (y y' + x x') + z z'.
   - Normalize 0x1800a9ce0 divides xyz only. A zero length gives 0.
2. shy = dot(r2, r0) and shz = dot(r2, r1) are both taken *before* r2 is reduced.
3. The sign uses FbxAMatrix::Determinant 0x1800a0bc0:
   - det = ((m11 m22 - m12 m21) m00 - (m01 m22 - m02 m21) m10) + (m01 m12 - m02 m11) m20.
   - det < 0: negate all 16 entries, then [3][3] = 1.
   - det = 0 or NaN: the sign is left unwritten (1).

**multT** (MultT 0x18009e850). Matched.

### Evaluator [D] (new file fbx-evaluate.ts; it replaces orderMatrix, localRotation, localTranslation and evaluateGlobal from fbx-transform.ts)

**ComputeTRSLocal 0x1802c56c0.**
- Static Lcl values (anim layers are skipped at infinite time).
- If TranslationActive: T = Apply(TranslationLimits, T).
- If RotationActive:
  - With RotationSpaceForLimitOnly:
    1. R = LRM2DoF(DoF2LRM(R, false), true)
    2. Apply the limits
    3. R = LRM2DoF(DoF2LRM(R, true), false)
  - Otherwise: Apply.
- If ScalingActive: S = Apply(ScalingLimits, S).

**FbxLimits::Apply 0x1800a6e70.** Per axis: if the min bit (1<<(1+i)) is set, v = min > v ? min : v. Then, if
the max bit (1<<(4+i)) is set, v = max < v ? max : v.

**Limits come from the properties** (UpdatePivotsAndLimitsFromProperties 0x180351440):
- Properties: TranslationMin/Max with the TranslationMinX..MaxZ enables, and the same for Rotation and Scaling.
- Its skip-update condition can't happen on a fresh read.

**DoF2LRM 0x1800a7ad0.**
- If RotationActive && (!RotationSpaceForLimitOnly || forLimits):
  - lrm = V2M(order, R)
  - Pre(nonzero): lrm = SetROnly(pre) * lrm
  - Post(nonzero): lrm = lrm * Inverse(SetROnly(post))
- Else: SetROnly(R).

**LRM2DoF 0x1800a7c10.**
- Same gate. M = Inverse(PreRM) * M, then M = M * PostRM, then M2V 0x1800a7120:
  - Order 0: GetROnly 0x18009ffa0 (GetR without normalising, threshold 1.9073486328125e-06).
  - Orders 1..5: GetR(order) 0x1800a0630, scattered back through AxisTable.
    - Threshold 3.552713678800501e-15.
    - Non-degenerate: (atan2(m[j][k], m[k][k]), atan2(-m[i][k], cy), atan2(m[i][j], m[i][i])).
    - Degenerate: (atan2(-m[k][j], m[j][j]), atan2(-m[i][k], cy), 0).
    - Negated for odd orders.
- If the gate fails: GetROnly.
- **[U] Spheric order:** M2V has a quaternion branch at 0x1800a7191 (Normalize, Conjugate, Product, asin). I
  disassembled it but did not port it. It is reached only when RotationOrder = 6, RotationActive and
  RotationSpaceForLimitOnly are all set. The port then leaves R unlimited.

**ComputeGlobalTransform 0x1802c5c20** (node with a parent; the scene root is the identity with S = 1):

```
PGX, PS = parent's global and its limited S
PGRM = SetROnly(GetR(PGX))
LRM  = DoF2LRM(R, false)
GRM  = PGRM * LRM
PGSM = Inverse(PGRM) * PGX
LSM  = diag(S)
GSM  = LSM2GSM 0x1800a7d70 on translation-free copies a=PGSM, b=LSM, c=LRM:
         0: a*b
         1: ((c^-1 * a) * c) * b
         2: ((c^-1 * (a * diag(PS)^-1)) * c) * b
LT   = DoF2LT 0x1800a79d0 = T + SumPivots
GT   = MultT(PGX, LT)
GX   = GTRSM2GX 0x1800a8050:
         0:   (GRM with T = GT) * GSM
         1/2: (Tm(GT) * GRM) * GSM
```

All products use FbxAMatrix.

**SumPivots 0x1800a8140.** The flag byte is FbxTransform+0. Each setter sets its bit when its vector is nonzero
(NaN counts as nonzero):
- SetROffset 0x1800a77b0: bit 1
- SetRPivot 0x1800a7800: bit 2
- SetSOffset 0x1800a7850: bit 4
- SetSPivot 0x1800a78a0: bit 8

```
v = 0
if Sp:            v = (1 - LSM[i][i]) * Sp[i]
if Soff:          v = Soff + v
if Rp:            v = Rp + MultT(LRM, v - Rp)
elif Sp or Soff:  v = MultT(LRM, v)
if Roff:          v = Roff + v
LT = T + v
```

The old code summed (T + o) + Roff. The binary computes T + (o + Roff).

### Limits [U]

**CRT functions.** UCRT sin 0x18063a650, cos 0x18063a0d0, atan2 0x1806397e4 and asin 0x18063afd0 are replaced
by Math.*. These can differ in the last ulp.

### Follow-up pass (lead items 1-3)

#### 1. Cluster matrices with missing fields [D]
- FBX 7 Deformer reader 0x180202a70 (from 0x1801f7c38); FBX 6 reader 0x1801de200 (FieldReadDn("Transform", ptr, null, 16)).
- Transform: fresh FbxMatrix (identity). If present: FieldReadArray, min(n,16) values, rest zero (count <= 0: all zero). SetTransformMatrix unconditionally.
- TransformLink: read/set only if present; else the FbxCluster ctor 0x180025a90 value (identity; Reset 0x1803298e0 also identity).
- Then the reader stores T := Get(TL) . Get(T) (amul) - the file Transform is relative to the link.
- Every Get*Matrix (0x180329e10 / 0x180329f20) returns SetTRS(GetT, GetR, GetS) of the stored matrix: recomposed TRS, shear dropped. GetS 0x18009d600 = row lengths, all negated if not IsRightHand.
- AdjustCluster 0x180296ea0 (axis conversion): stores amul(M, Get(X)) for T, TL, AssociateModel; M is the left operand.
- Port: fbx-bind-pose.ts clusterMatrices / clusterGet; isValidBindPose uses TL^-1 . T. Tests in fbx-bind-pose.test.ts.
- [A] FBX 6 FieldReadDn short-array fill not traced (assumed same as FBX 7).

#### 2. Spheric order (6) with RotationSpaceForLimitOnly [D]
- M2V branch 0x1800a7191: GetQ, Normalize 0x1800a5f40 (zero if DBL_EPSILON >= len), Conjugate 0x1800a5ff0, Product 0x1800a5df0; constants -0.9999999999, 1e-10, 4.0, 0.5, 114.59155902616465, 57.29577951308232; m00 not > C gives (180,180,180).
- Port: fbx-evaluate.ts m2vSpheric; lrm2dof never returns null now; trsLocal limit path goes through it. Tests in fbx-evaluate.test.ts.

#### 3. Transcendentals [D]
- The CRT is statically linked into libfbxsdk_2020_3_1.dll (imports only KERNEL32/ADVAPI32); ucrtbase/tier0 not involved.
- sin 0x18063a650 / cos 0x18063a0d0 test flag 0x1809297a8 (set by 0x18065d320: CPUID1.ECX & 0x18001000 and XCR0&6==6) and jump to FMA3 bodies 0x18063a9b0 / 0x18063a460. Reductions 0x18065d8f0 (|x| < 2e7) and 0x18065d700 (Payne-Hanek, 2/pi table 0x180781a30).
- atan2 0x1806397e4 and asin 0x18063afd0: single SSE2 body, no FMA. atan tables 0x180773d20 / 0x1807744b0 (241 each, idx-16).
- Ports: crt-libm-trig.ts (crtSin/crtCos), crt-libm-atan.ts (crtAtan2/crtAsin), crt-atan-table.ts. Used in fbx-matrix.ts setR/getR, fbx-amatrix.ts, fbx-evaluate.ts.
- Verified natively (ctypes calling fbx.dll at base+RVA): 0 mismatches of 15430 inputs incl. specials and Payne-Hanek range; Math.sin differs on 98. Samples in crt-libm.test.ts.

Checks: 162/162 tests (fbx-*, crt-*, import-end-to-end), layout ok, tsc clean, all files under 300 lines.

#### FBX 6 short cluster arrays [D] (was [A])
- FBX 6 reader 0x1801de200: Transform via 0x18018e120 (FieldReadBegin, then FieldReadDn(ptr, 16); absent → leaves the identity, the default pointer is null); TransformLink / TransformParent via FieldReadBegin + FieldReadDn 0x18018df70.
- FieldReadDn reads 16 values one at a time through FbxIOFieldInstance value read 0x1801a14d0 (index post-incremented). That read returns 0 when: index >= the field's value count (so a short field is zero-filled, same as FBX 7); the value type byte is neither 'D' nor 'F' (type via 0x1801a0e60; 'F' widened); or logb(v) (0x180641ad0) < -1021, i.e. |v| < 2^-1021 (subnormals and the lowest normal binade flush to 0; NaN / inf pass). ASCII values go through 0x1805f615c (atof).
- Port: fbx-bind-pose.ts clusterField (exported) applies the flush for FBX 6 scenes (buildScene's v6 test repeated); test in fbx-bind-pose.test.ts. 163/163, layout ok, tsc clean.
- [A] Not traced: whether the FBX 6 binary loader expands a typed 'd' array record into per-value 'D' entries (if not, FieldReadDn on a 'd' array would read zeros). The port treats array elements as values.

## 14. morph_controls / morph_rules (item 6)


The FBX SDK is NOT statically linked: hammer.dll imports libfbxsdk_2020_3_1.dll (calls through the IAT,
e.g. `libfbxsdk_2020_3_1!?GetGenericNode@FbxScene...`). SDK addresses below are in
`D:/Steam/steamapps/common/Counter-Strike Global Offensive/game/bin/win64/libfbxsdk_2020_3_1.dll`
(image base 0x180000000), read with capstone (scratch script c_dis.py). ReVa went down mid-pass; the
hammer.dll parts were checked in the raw DLL with capstone too.

Port: web/src/lib/mesh-import/fbx-props.ts (FBX property tree), fbx-morph-rules.ts (SetupCombinationOperator
from the generic node on), fbx-morph-rules.test.ts (8 tests).

### 1. Finding the node [D]
- FbxScene::GetGenericNode(const char*) 0x1802aead0 = `scene.RootProperty.FindSrcObject(FbxCriteria::ObjectType(FbxGenericNode::ClassId), name, 0)`.
  FindSrc 0x1800600c0: for i in src objects matching the criteria: `strcmp(obj.GetName(), name) == 0` → first hit.
- The FBX 7 object reader 0x1801ee630: record name "GenericNode" → FbxGenericNode::Create(mgr, name) (0x1801f0a1f), reads
  Version, then the Properties70 reader 0x180204d40, then `scene.RootProperty.ConnectSrcObject(obj)` (0x1801f277c).
  So: the first Objects record `GenericNode` whose name (binary "Name\0\1GenericNode" / ASCII "GenericNode::Name")
  equals the string, in file order. Port: `getGenericNode` over scene.objects (cls === 'GenericNode').
- No change to fbx-scene.ts is needed: the port reads `obj.rec` (Properties70 records) directly.

### 2. Properties70 reader 0x180204d40 [D]
Per "P" record, file order:
```
name = field0, strncpy 0x3fe chars; type1 = field1 (0x3fe); type2 = field2
dt = type2 != "" ? GetDataTypeFromName(type2) : invalid;  if !dt.IsValid: dt = GetDataTypeFromName(type1)
if !dt.IsValid: skip the record
flags field chars (jump table 0x205c10/0x205c2c): 'A' eAnimatable 2, 'U' eUserDefined 0x10, '+' eAnimated 4,
  'H' eHidden 0x20, 'L<hex>' lock bits <<7 (mask 0x780), 'M<hex>' mute bits <<11 (mask 0x7800)
p = obj.Root.Find(name, "|", caseSensitive=true)      // FbxPropertyHandle::Find 0x180063160 → FbxPropertyPage::Find 0x18004b290:
                                                        //   strcspn at '|', FastFind(head, any type), recurse
if !p: k = strrchr(name, '|')
   if k: parent = Root.Find(name[..k], "|"); if parent.IsValid: p = FbxProperty::Create(parent, dt, name[k+1..], "", checkDup=false)
   else: p = FbxProperty::Create(obj, dt, name, "")
   if p.IsValid: p.ModifyFlag(eImported 8, true)
p.ModifyFlag(2/0x10/4/0x20) set or cleared to match the flags field (only when different)
if dt (of the record) is FbxEventDT / FbxActionDT / FbxCompoundDT: no value; else value by p's own GetType()
  (eFbxDouble: FieldReadD, eFbxString: FieldReadS, eFbxBool: FieldReadB 0x18018d4f0 = int field != 0)
```
- FastFind 0x180049030: first direct child (fast name map, then id-ordered scan) with the name; case-sensitive = interned
  FbxStringSymbol pointer compare; when a type is given, the entry's type-info handle must be that DataType exactly.
- GetChild 0x18004dec0 / GetSibling 0x180050e00: next property id (> current) whose parent matches → creation order.
- GetDataTypeFromName 0x180012db0: FbxCharPtrSet lookup of the registered names (case flag +0x15 = 0 from the
  ctor 0x18008df90 → stricmp 0x18008e640), else exact fallbacks bool, int, ColorRGB, ColorRGBA, KTime, KTimeCode,
  enum, double, Vector2D, Vector3D, Vector4D, float, matrix4x4, else FbxUndefinedDT.
- Registered names (0x1800188e0, each `FbxXxxDT = FbxDataType::Create(name, type)` unless already registered):
  FbxDoubleDT "Number", FbxStringDT "KString", FbxBoolDT "Bool", FbxCompoundDT "Compound", FbxEventDT "event",
  FbxActionDT "Action", ... full list in fbx-props.ts REGISTERED. "Real", "Weight" etc. are distinct DataTypes
  (eFbxDouble storage but != FbxDoubleDT), so they never pass Hammer's `== FbxDoubleDT` checks.
- Not modelled [stated, not guessed]: PropertyTemplate pages (FastFind also searches the instanceOf page, +0x28),
  the L/M bits (no reader of them here), FieldReadS/FieldReadD on a field of another kind (port: non-string → "",
  non-number → 0).

### 3. SetupCombinationOperator 0x1806a1b10 after "__converted__" [D, decompile + a1b10.asm]
All Find calls pass caseSensitive = 1 (`mov byte ptr [rsp+0x20], 1`). Strings: 0x1816d96d0 "morph_controls",
0x181e20d08 "min", 0x181e20db8 "max", "morph_controls_name", "uses_lagged_values", "morph_rules", "morph_rules_name".
```
gn = GetGenericNode("morph_controls"); if !gn return false
P = gn.Root.Find("morph_controls", FbxCompoundDT, true); if !P return false
any = false
for C = P.GetChild(); C.IsValid; C = C.GetSibling():
  if C.GetParent() == P && C.GetPropertyDataType() == FbxDoubleDT && C.GetFlag(0x10):
    mn = C.Find("min", FbxDoubleDT, true); if mn.IsValid && mn.GetFlag(0x10):
      mx = C.Find("max", FbxDoubleDT, true)
      if mx.IsValid && mn.GetFlag(0x10) /*min checked twice; max's flag is not checked*/ && C.GetNameAsCStr() != "":
        a = (float)mn.Get(eFbxDouble); b = (float)mx.Get(eFbxDouble)
        idx = comboOp.FindOrCreateControl(C.name, stereo=false, autoAddRaw=true)
        if 0 <= idx < controls.count && controls[idx] IsA DmElement:
          ctrl["flexMin"] (float, AddAttribute type 3 if missing) = a; ctrl["flexMax"] (float) = b
        any = true
if !any return false                       // __converted__ stays false, nothing else read
s = gn.Root.Find("morph_controls_name", FbxStringDT); if valid: comboOp name (element+0x18) = s
b = gn.Root.Find("uses_lagged_values", FbxBoolDT); if valid: comboOp.usesLaggedValues (attr at element+0x110) = b
comboOp.__converted__ = true
if targets.count == 0 || !AreAllTargetsFlexRules:      // 0x180fdda10 / 0x18115ef20
  gr = GetGenericNode("morph_rules"); if !gr return true
  R = gr.Root.Find("morph_rules", FbxCompoundDT); if !R return true
  name = "flexRules"; n = gr.Root.Find("morph_rules_name", FbxStringDT); if valid: name = n
  fr = CreateElement(DmeFlexRules, name, comboOp fileId); *ppFlexRules = fr
  for S = R.GetChild(); valid; S = S.GetSibling():
    if S.GetParent() == R && S.type == FbxStringDT && S.GetFlag(0x10):
      N = S.name; V = S.Get(eFbxString)
      if V_stricmp_fast(N, V) == 0: rule = DmeFlexRulePassThrough(N)
      else: rule = DmeFlexRuleExpression(N); rule.SetExpression(sprintf("%s = %s", N, V))
      fr.AddRule(rule)                 // 0x181155b50: fr.deltaStates += rule; fr.deltaStateWeights += (0,0) (FUN_1805dae90)
  comboOp.AddTarget(fr)                // 0x18115cda0: targets += fr (+ runtime remap)
return true
```
AreAllTargetsFlexRules 0x18115ef20: every target resolves, IsA DmElement and IsA DmeFlexRules.

SetExpression 0x181155db0: if the string is non-empty: CSplitString(str, "=") (tier0 0x180163130: separator found
case-blind; bIncludeEmpty = false → empty tokens dropped). Exactly 2 tokens → expr (storage element+0xb0) = token[1]
with leading and trailing \t \n \v \f \r and space removed; then the element's attribute-changed call. Otherwise
nothing is set (expr stays "").

### 4. Elements [D, ctors]
| element | ctor | attributes after name |
|---|---|---|
| DmeFlexRules | 0x1811546d0 | deltaStates element[] (0x21); deltaStateWeights vector2[] (FUN_1805e2270 → type 0x29); target element (1) |
| DmeFlexRuleExpression | 0x181154320 | result float (3), 0; expr string (5, name at 0x181a02e90), "" |
| DmeFlexRulePassThrough | 0x181153f20 (CDmeFlexRuleBase) | result float, 0 |
| DmeCombinationInputControl | 0x18115b890 | rawControlNames string[]; stereo bool; eyelid bool false; wrinkleScales float[] (0x23); then flexMin, flexMax float |

The flex rules hang from comboOp.targets (and from no other attribute). Rule elements hang from fr.deltaStates.

### 5. ConvertBlendShapes 0x18068f4b0 with rules [D, f4b0.asm]
- `alreadyConverted` = SetupCombinationOperator's return (0x18068f65e). flexRules local [rbp+0xc8] is zeroed per call
  (0x18068f652).
- Per channel (0x1806913a2): `if alreadyConverted || AddMorphControl(comboOp, dname, 0.0, 1.0): delta.corrected = true`.
  With morph_controls present, AddMorphControl is skipped: no per-channel controls; every delta corrected = true.
- End (0x18069152a): `if flexRules: flexRules.SetTarget(mesh)` (0x181156080: fr.target = mesh, the mesh is NOT added to
  comboOp.targets) `else if comboOp: comboOp.AddTarget(mesh)`.
- 2nd and later meshes: SetupCombinationOperator returns the stored __converted__ (true when controls were made) and no
  flexRules, so their deltas are corrected = true and the mesh is appended to comboOp.targets (after fr).

### 6. Hook-up for fbx-shapes.ts (owner: agent A)
Replace line 41 (`if ([...scene.objects.values()].some(...)) log.push(...)`) and line 42 with:
```ts
  const { converted, flexRules } = setupMorphControls(scene, op)
  return { op, converted, flexRules }
```
(import `setupMorphControls` from './fbx-morph-rules.ts'; the early return for an existing __converted__ becomes
`return { op, converted: conv.value === true, flexRules: null }`; the return type gains `flexRules: DmElement | null`).
In convertBlendShapes destructure `flexRules` too and replace the last line `els(op, 'targets').push(mesh)` with
`if (flexRules) set(flexRules, 'target', T.Element, mesh); else els(op, 'targets').push(mesh)`.
fbx-shapes.ts's private findOrCreateControl / inputControl duplicate fbx-morph-rules.ts's exported ones; A may import
those instead.

## 15. RemovePolygon, FBX 6, names (items 7-9)


### The brief's premise is wrong
hammer.dll does NOT link the FBX SDK statically: it imports LIBFBXSDK_2020_3_1.DLL (281 imports). All SDK
addresses below are in that DLL (image base 0x180000000), read with capstone (scratch fbxsdk/fd2.py,
callers.py, strx.py). 0x18038fab0 in hammer.dll is unrelated.

### Item 7: FbxMesh::RemovePolygon 0x18033c7d0 [D]
Layer element: +8 mapping, +0xc ref, +0x30 direct array, +0x38 index array. Mesh: +0x110 polygons
{start,size,group}, +0x118 pv, +0x120 edges.
```
if p<0 || p>=polyCount: return -1
for each layer, each material element: ConvertDirectToIndexToDirect 0x180335fc0
   (if ref==Direct: ref=IndexToDirect; n=direct.count; index.Resize(n) (new 0); InsertAt(i,i) for i<n
    -> index = [0..n-1, old[0..n-1]])
edge fix-up: for i in edges: c=E[i]; if c in polygon p:
   a=pv[c]; b=clampU(pv[next corner in p], E.count)        // clampU: (unsigned)v>=n ? n-1 : v
   search q!=p, k: x=clampU(pv[s+k]), y=clampU(pv[s+(k+1)%n]); (x,y)==(a,b) or (b,a) -> E[i]=s+k
   else removed.push(i)
   erase removed (descending)
start = sum max(size,0) of polygons < p; size = GetPolygonSize(p)
per element (RemoveAt 0x180331b40 = no-op outside [0,count) or on type mismatch):
  normals/tangents/binormals/colours/polygon groups/UV (RemoveUVIndex 0x180347b30)/textures:
     ByPolygon: RemoveAt(p) on index (ref 1,2) or direct (ref 0); ByPolygonVertex: size x RemoveAt(start)
  material: same, index array only, ref 1/2 only
  smoothing: ByPolygon as above; ByEdge: ref2 index / ref0 direct / ref1 nothing, per removed edge reversed
  visibility: basic rules + ByEdge like smoothing
  crease (edge): ByEdge only
  user data: ByEdge ref2 index / ref0 every array of EFbxType 9..12; ByPolygon / ByPolygonVertex:
     ref1/2 index, ref0 RemoveFromAllDirectArrays 0x1800552d0 (types 9..12)
  holes: not touched
compaction: erase `size` pv at start (pop when start past end); erase polygon record;
  later polygon starts -= max(size,0); edges >= start -= max(size,0)
```
RemoveTextureIndex 0x180347980 taken to follow the RemoveUVIndex rules [A, not read instruction by instruction].

#### GetAt past the end 0x180331d70 [D mechanism, value U]
Returns false and leaves the destination untouched when index<0, >=count, or array null. Hammer's
functors FUN_18068de30 / FUN_18068df60 read into their home slot (caller's shadow slot 0), so on failure
the value is stale stack: usually the previous successful read, unless another direct callee spilled rcx
there. Depends on the run-time stack, so it can't be settled statically. Lives in fbx-streams.ts /
fbx-materials.ts (not mine).

#### Mesh read failures [D]
PolygonVertexIndex loop (FBX 7 0x1801f90bf, FBX 6 0x1801d5602): ~raw for negative, 0x7ffffffe for
INT_MIN; index outside [0,cp-1] -> ReadMesh false -> caller Destroys the geometry (0x1801ef703 / 0x1801d2c2f).
Unterminated tail stays a polygon. Edges: InitEdges 0x180343c40 resizes without clearing; an invalid
entry keeps uninitialised heap (warning) [U: heap content].

### Item 8: FBX 6 reader (Read 0x1801c5fa0) [D unless marked]
- Objects named "Class::Name" (binary through FbxIO 0x1801a0f90); full-name map; "Model::Scene" root.
- Model type -> attribute in 0x1801d2870 (exact compares: LodGroup Null Marker OpticalMarker IKEffector
  FKEffector Root Limb LimbNode Effector Nurb Patch Mesh Light Camera CameraStereo CameraSwitcher Optical);
  attribute name StripPrefix(NodeAttributeName) 0x1801d2580; mesh from the Model record (0x1801d5550).
- Properties60 "Property": name, type, flags, values (0x1801e1150).
- Connections 0x1801cc560: OO/OD remapped by 0x1801e4880 (Deformer/GeometryWeightedMap to node -> node
  attribute; Texture to light/camera likewise) then ConnectSrcObject unless connected; OP to a property.
- DecodeScene 0x1803c3940 runs unconditionally (call at 0x1801c6e58).
- [A] generic Model types after Optical, v6 layer-element dispatch 0x1801d8b10 (read as the FBX 7 fields),
  shapes 0x1801d3f50, duplicate full names (first kept), textures/videos/takes: not traced.
- ASCII v6 plain comma-list arrays now parsed as arrays.

### Item 9: names [D]
- FbxNameHandler +8 initial, +0x10 current, +0x18 namespace. SetName 0x1800591a0 / SetInitialName
  0x180059270 parse nothing. Namespace setters 0x1803b7c40 / 0x1800592c0 are called only by renaming
  strategies; FBX 7 runs none; FBX 6 DecodeScene sets it from a fresh (empty) handler. So GetNameOnly
  0x180059340 == GetName for every read object: names keep ':' and '|'.
- StripPrefix 0x1800594a0: after the FIRST "::".
- DecodeDuplicate 0x1803c7270, DecodeCaseInsensitive 0x1803c7550 (negative masks loop forever in the DLL;
  port caps at 32 bits), DecodeString 0x1803c3dd0.
- GetFbxNameNoNamespace 0x18069cec0 (hammer.dll) uses strrchr(':') -> text after the LAST ':'.
  Change needed: fbx-mesh.ts fbxNameNoNamespace and fbx-dag.ts dagName: indexOf(':') -> lastIndexOf(':').

---------------------------------------------------------------------------------------------------
## Second pass (follow-up). Tool: Ghidra 12.1.3 headless on the shipped libfbxsdk_2020_3_1.dll, in a
## private scratch project (scratchpad/gh/proj, -noanalysis, functions created on demand; the shared
## "hammer" project was not touched) plus capstone. Decompiles in scratchpad/gh/out/<addr>.c.

### CORRECTIONS to the first pass
1. GetAt past the end does NOT leave the destination untouched: it ZEROES it. [D]
   FbxLayerElementArray::GetAt 0x180331d70:
   ```
   180331d7f mov rax,[rcx+0x18]        ; data holder
   180331d92 test rax,rax / je 180331e1f   ; no holder -> return false, dest untouched
   180331d9b test r8,r8   / je 180331e1f   ; null dest pointer -> same
   180331da0 test edx,edx / js 180331e11   ; index < 0
   180331da4 mov rcx,[rax+8]; test; je 180331e11 ; no buffer
   180331dad cmp edx,[rcx] / jge 180331e11 ; index >= count
   ...
   180331e11 movsxd r8,[rax+0x10]      ; element size of the array type
   180331e15 xor edx,edx
   180331e17 mov rcx,[rsi]             ; *dest
   180331e1a call 0x1805e0470          ; memset(*dest, 0, size)  (0x1805e0470: CRT memset, movabs 0x0101.. * dl)
   180331e24 xor al,al ; return false
   ```
   The holder is never null: the constructor 0x180330c40 always FbxMalloc(0x18)s it into +0x18 (element size
   at holder+0x10, 8 for pointer type 0x14), and Clear 0x1803315b0 keeps it. So every index outside
   [0, count) reads as 0 (int) / zero vector.
   Hammer's functors: 0x18068de30 / 0x18068df60 (index readers) and 0x1806a1850 / 0x1806a18a0 (user data):
   `lea rcx,[rsp+0x40]; mov [rsp+0x50],rcx; lea r8,[rsp+0x50]; mov r9d,0xa; call [GetAt]; ... mov eax,[rsp+0x40]`
   (0x1806a1850: `lea rcx,[rsp+0x48]; mov [rsp+0x38],rcx; lea r8,[rsp+0x38]; call; mov eax,[rsp+0x48]`). The local
   is not initialised (0x1806a1850 even spills r9 into it first), but GetAt's memset writes 4 zero bytes
   into it on failure, so the functor returns 0. FbxMesh::GenerateNormals 0x18033f330 reads its smoothing
   index / values through the same GetAt (calls at decompile lines 161, 179, 319): also 0.
2. Invalid "Edges" entries are 0, not heap garbage. [D]
   0x180343c40 is SetMeshEdgeCount (`add rcx,0x120; xor r8d,r8d; jmp 0x180089b50`), not an InitEdges.
   0x180089b50 = FbxArray<int>::Resize(n, reserveOnly=false): when n != capacity it calls Allocate 0x180044a70
   (FbxRealloc; a fresh array gets count 0 / capacity 0, capacity is not changed), then
   `cmp ebx,[rdx+4]; jle` / `lea rcx,[rdx+0x10+count*4]; r8=(n-count)*4; xor edx,edx; call 0x1805e0470` (memset 0),
   then capacity = count = n. Both readers (FBX 6 0x1801d571f, FBX 7 0x1801f9204) store an entry only when
   0 <= v < polygon-vertex count; others keep the zero and raise "[Mesh] Bad value in array (Edges) would
   cause an out of bounds access" (status only, the read goes on). Ported in fbx-geometry.ts readMesh.
3. RemoveTextureIndex 0x180347980, read in full [D] (was [A]): mapping ByPolygon (3): ref 1/2 ->
   RemoveAt(index array +0x38, p, type 10 int); ref 0 -> RemoveAt(direct array, p, type 0x14 pointer).
   ByPolygonVertex (2): only when 0 <= p < polygon count; size = polygons[p].size; ref 1/2 -> size x
   RemoveAt(index, start); ref 0 -> size x RemoveAt(direct, start) (null direct array: the SDK's
   "mDirectArray is NULL" throw). Other mappings: nothing. Same as the 'basic' family. [D]
4. GetMeshEdgeVertices 0x180343890: an edge index outside the edge array, or an edge whose corner is outside
   the polygon-vertex array, sets BOTH outputs to -1 (not unset). [D]

### Item 1a: FBX 6 shapes [D]
ReadMesh 0x1801d5550 order: GeometryVersion, 0x1801d5810 (Smoothness ... display fields), Vertices,
PolygonVertexIndex, Edges, layer elements 0x1801d8b10, embedded "Link" clusters 0x1801d3e20, Shapes 0x1801d3f50.
```
0x1801d3f50: if !IOSettings["Import|AdvOptGrp|FileFormat|Fbx|Shape"] (default 1; Hammer sets IMP_FBX_SHAPE): return 1
  bsName = ""; bs = FbxBlendShape::Create(""); geometry.AddDeformer(bs)
  i = 0
  while FieldReadBegin("Shape"):
    name = StripPrefix(FieldReadC()); chName = name
    k = name.ReverseFind('.')
    if k != -1: chName = name.Right(len - k - 1)
    if i == 0 && k != -1: bsName = name.Left(k)
    shape = FbxShape::Create(name); 0x1801d74b0(reader, shape, geometry)   // returns 1 always
    ch = FbxBlendShapeChannel::Create(chName); bs.AddBlendShapeChannel(ch)   // 0x180317610
    if !ch.AddTargetShape(shape, 100.0 /*0x1806c8450*/): destroy shape, ch
    FieldReadEnd; i++
  bs.SetName(bsName); if bs.GetBlendShapeChannelCount()==0: destroy bs
0x1801d74b0 (shape reader): if !FieldReadBlockBegin: return 1 (empty shape)
  "Indexes": v<0 || v>=geometry cp count -> SetCode("Bad value in array (Shape) …"), v = 0; appended
  "Vertices": shape.cp = copy of geometry.cp (0x1800be9f0); n = count/3;
     if shape cp count < n: SetCode("[Shape] Bad number of elements in array (Control Points)"), n = cp count
     if index count < n: same message, n = index count
     for i<n: cp[idx[i]].xyz += read3
  if geometry type == eMesh && IOSettings LayerElementNormal: shape layer 0 normal element, mapping
     ByControlPoint / Direct (8-byte write of 1), direct = copy of the geometry's layer-0 normals (if any);
     if that count != 0 and "Normals": for i < count/3: normal[idx[i]] += read3 (no clamp of i to the index
     count). fbx2dmx never reads shape normals, so this is not kept.
```
Ported: fbx-shapes-v6.ts + the hook in fbx-scene-v6.ts (DecodeScene decodes the blend shape and channel names).
Left for fbx-shapes.ts (not mine): a v6 shape with no "Vertices" (or no block) has 0 control points in the SDK;
v6ShapeRecord then gives a record without Indexes / Vertices, which fbx-shapes.ts shapePoints() treats as the base
points. What ConvertBlendShapes 0x18068f4b0 does with an empty shape is not traced here.

### Item 1b: textures / videos
- Texture reader 0x1801d7a70 reads "TextureName", "FileName", "RelativeFilename", "Media" as children of the
  Texture record, so fbx-materials.ts (FileName / RelativeFilename children) works on v6 records unchanged. [D]
- OP connections (Connect "OP", texture, material, "DiffuseColor") are kept by fbx-scene-v6.ts. [D]
- NOT ported: the post-read passes in Read 0x1801c5fa0 (decompile lines 559-616):
  FbxScene::ReindexMaterialConnections, BuildTextureLayersDirectArray 0x1802b08c0 (per geometry, 17 texture
  types 0xe..0x1e), FixInheritType, FbxMaterialConverter::ConnectTexturesToMaterials 0x1803af8c0 (which first
  calls FbxScene::ConnectMaterials 0x1802b1bd0, then per node 0x1803afbe0, 1521 decompiled lines).
  Reason: they work on LayerElementTexture elements (the v6 per-type reader 0x1801dad80, Layer assignment by
  sTextureNames), which neither reader port reads, and 0x1803afbe0 clones materials per (material, texture
  set) through a hash of 0xd8-byte LayerConfig records, AddMaterial / RemoveAllMaterials, re-indexes the
  material element and connects textures per channel (ConnectTextures 0x1803b2350). It's a port of its own.
  [D] parts: when no layer of the geometry has any texture element, 0x1803afbe0 returns after the scan at
  0x1803afe46 (no change). ConnectMaterials turns a Direct material element into IndexToDirect and
  InsertAt(i, i) for i < direct count (0 for read files), so the index array fbx-materials.ts reads is
  unchanged; it destroys the material elements of a geometry with no node.

### Item 1c: Model types after "Optical" [D]
0x1801d2870 tail (0x1801d39b0-0x1801d3baf): "Optical" (8-byte compare) -> FbxOpticalReference; else
"NurbsSurface", "NurbsCurve", "TrimNurbsSurface" (strcmp 0x1805fb0f0), "Subdiv" (7-byte compare) and any
other string -> `xor eax,eax` : no attribute. MODEL_ATTRS in fbx-scene-v6.ts already matched this.

### Item 1d: v6 layer-element dispatch 0x1801d8b10 [D]
The same two-step scheme as FBX 7: first one reader per type collects every LayerElement<Type> record
into a list (material 0x1801d9580, normal 0x1801d9850, binormal 0x1801da210, tangent 0x1801d9d30, colour
0x1801da700, polygon group 0x1801db920, smoothing 0x1801dbe30, user data 0x1801dc1e0, visibility 0x1801dd2c0,
edge crease 0x1801dd670, vertex crease 0x1801dd9d0, hole 0x1801ddd30; textures 0x1801dad80 / UVs 0x1801db2b0
per texture type 0xe..0x1e), each gated by its IOSettings bool (default 1). Then each "Layer: n" record's
"LayerElement" blocks ("Type", "TypedIndex") set element TypedIndex of that Type on layer n (CreateLayer
when missing). Material / texture with TypedIndex 0 and no element read: a new element, mapping AllSame
(8-byte write 5). The FBX 7 material reader 0x1801fd6f0 fills the same kind of list.
Normal readers compared instruction by instruction: v6 0x1801d9850 vs FBX 7 0x1801fd9e0: same Version>100
name, mapping converter, Index / IndexToDirect reference, count check (SetCode 3 + element vtable[0]), the
index read only for ref 1 / 2. Difference: FBX 7 reads "NormalsW" (0x1801fdcbd), v6 does not -> ported
(fbx-geometry.ts skips NormalsW when the geometry record is a v6 Model). The other per-type readers were
not compared one by one.
NOT ported (fbx-geometry.ts belongs to agent A, and the rule is shared with FBX 7): the port attaches every
LayerElement<Type> in record order and reads index 0 as layer 0. The SDK attaches only elements named by a
Layer / LayerElement entry, at that layer. Exact change for fbx-geometry.ts: collect each type's records
in order, then for each "Layer" record (props[0] = layer n) and each "LayerElement" child, take
Type / TypedIndex and put element[TypedIndex] of that type at layer n. Element arrays (m.normals …) become
"per layer" (layer n's element at index n, empty slots allowed); records no Layer references are dropped.

### Item 1e (not asked, found): embedded "Link" clusters 0x1801d3e20
With IOSettings "…|Fbx|Link" (IMP_FBX_LINK, set by Hammer): every "Link" field inside the Mesh Model creates
an FbxCluster (reader 0x1801de200: Mode "Normalize"/"Additive", UserData, Indexes, Weights, Transform,
TransformLink, AssociateModel/Transform, TransformParent; the link node name kept at cluster+0x88) added to
the geometry's first FbxSkin (created when the geometry has none). How the stored link name is resolved to a
node after the read was not traced, so this is not ported (FBX 6.1 writers use Deformer objects, which are).

### Changes needed in files I don't own
- fbx-streams.ts:20, fbx-user-data.ts:21, fbx-materials.ts:125: the past-the-end read is 0 [D] (code already
  uses 0; mark [D], cite GetAt 0x180331d70 memset at 0x180331e1a).
- fbx-normals-gen.ts:56: ByPolygon smoothing index past the index array reads 0, not "skip":
  `sm.index[p] ?? -1` -> `sm.index[p] ?? 0`. Line 62 (value past the direct array) is 0 -> not smooth (code right; mark [D]).
- fbx-smoothing.ts edgeVertices: out of range -> `[-1, -1]` instead of null (GetMeshEdgeVertices 0x180343890);
  callers then compare control points with -1.
- fbx-geometry.ts: Layer / LayerElement attachment (above).

### Third pass (D)

#### 1. LayerElementTexture and the FBX 6 material passes [D]
- FBX 7: the layer reader 0x1801fcd50 never fills the texture lists. A Layer entry with TypedIndex 0 makes an empty AllSame/Direct element, and the converter is never called (its only FBX 7 caller is the writer, 0x18022c830). Hammer reads nothing different. Oracle: agD/t7.py, t7b.py.
- FBX 6 reader 0x1801dad80, one record name per type 0xe..0x1e (table 0x180716110). Only Index/IndexToDirect elements read TextureId, with strict checks (Hammer leaves RelaxedFbxCheck off, so reader+0x111 = 1, set at 0x1801c56a2): lower < v < upper and count == ExpectedNbItems, else Destroy. Direct elements are dropped. New file: fbx-v6-textures.ts. fbx-layers attaches textures by the Material rule, and the R9 oracle shows the auto-created element.
- Passes in Read's order: Reindex 0x1802b26d0, BuildTextureLayersDirectArray(ForLayerType 0x1802b3630), ConnectMaterials 0x1802b1bd0, then converter 0x1803afbe0 with HasGoodMappingModes 0x1803b1c50, HasPerFace 0x1803b2430, SetTextureUVSets 0x1803b2520, ConvertToPerFace 0x1803b3850, GetTextures 0x1803b1960. New files: fbx-v6-convert.ts and fbx-v6-material-converter.ts. They run from fbx-reader readMeshes before RemoveBadPolygons (reader restructured: read all meshes, then the passes, then removal; log order kept).
- Oracle: T1-T5 and R1-R12 are in fbx-v6-convert.test.ts. A 40-file fuzz (agD/fz.py, fz/cmp.ts) matches on 39. The 40th, plus T4, flips between SDK runs: the node config map hashes the config bytes including pointers (0x1803b4180), so which config fills a material slot depends on heap addresses. The port takes the first face's config, which is one of the DLL's outcomes.
- Not ported [A]: the ADSKAssetReferenceID swap, channel property names other than DiffuseColor, the non-diffuse UV-set layer move, and the scene-level destroy of orphan materials.

#### 2. FBX 6 binary typed arrays [D, decompile]
FieldReadGetCount counts properties, so a typed array is ONE value. FieldReadD/Dn return 0.0 unless the tag is D or F. FieldReadI checks no tag, so on an array it reads the element count. Only FieldReadArrayD 0x18018f720 and its siblings expand arrays, and only the FBX 7 reader calls them. Port: fbx-v6-binary.ts packs the per-value fields (ARRAY_KINDS) for v6 binary docs. fbx-test-writer now writes v6 binary arrays per value by default (perValueArrays). Not modelled [A]: a scalar read with the mismatched tag.
A real-DLL run on a hand-made v6 binary file failed ("File is corrupted", footer/header check not found), so this item rests on the decompile only.

#### 3. Shared element and RemoveBadPolygons [D, DLL]
agD/sh.py ran FbxMesh::RemoveBadPolygons 0x180340400 on an imported 7.4 file where one normal element and one material element sit on 2 layers. Each element is processed twice: [0,1,2,3] with polygons 3 and 1 removed gives [0]. The port already does the same. Test added in fbx-layers.test.ts.

### Fourth pass (D): the five pieces left [A] in the third pass

#### 1. ADSKAssetReferenceID swap [D, ported, DLL]
ConnectMaterials 0x1802b1bd0: after the Direct -> IndexToDirect step, each material of the node (loop i < n over
the live list) that has a string property "ADSKAssetReferenceID" is disconnected from the node; the material
index array is left as it is. A material swapped once is swapped again on the next node. Oracle agD/t3.py:
A1 (KString property) -> the material leaves node.materials, index [0,1] kept; A2 the same on a second node;
A3 (type KStringX) -> kept. Port: fbx-v6-convert.ts connectMaterials (uses isString from fbx-materials.ts).
Tests A1-A3 in fbx-v6-convert.test.ts.

#### 2. Channel names other than DiffuseColor [D, ported, DLL]
sTextureChannelNames, table 0x180926750 (read from the loaded DLL, agD/ch.py): DiffuseColor, DiffuseFactor,
EmissiveColor, EmissiveFactor, AmbientColor, AmbientFactor, SpecularColor, SpecularFactor, ShininessExponent,
NormalMap, Bump, TransparentColor, TransparencyFactor, ReflectionColor, ReflectionFactor, DisplacementColor,
VectorDisplacementColor. ConnectTextures 0x1803b2350 looks each up with the case-sensitive Find and connects
only when the property is valid. Which properties exist depends on the class the v6 material reader
0x1801d7e60 creates from ShadingModel (default "Phong", case-blind): Phong / Blinn -> FbxSurfacePhong
0x18037f0d0, Lambert -> FbxSurfaceLambert 0x18037d7b0, anything else -> FbxSurfaceMaterial 0x18037e0b0
(no channel properties unless Properties60 lists one as a dynamic property). The same check drops v6 OP
connections to a missing DiffuseColor. Oracle agD/t3.py: S1 ShadingModel "foo" -> no diffuse texture;
S2 "foo" + Properties60 DiffuseColor -> diffuse; S3 Blinn -> diffuse; S4 OP to DiffuseColor on "foo" dropped.
Port: fbx-v6-material-class.ts (new: shadingClass, hasChannel), fbx-v6-material-converter.ts (CHANNEL_PROPS,
clone connections guarded), fbx-scene-v6.ts (OP guard). Tests S1-S4.

#### 3. Non-diffuse UV sets moved to new layers [D, ported, DLL]
Hammer reads UVs with GetElementUVCount(eUnknown) (call 0x180699755, edx = 0) and GetElementUV(i, eUnknown)
(call 0x1806997c8, r8d = 0). SDK GetElementUV 0x18032f370 with type 0 counts every UV type 0xe..0x1e, layer by
layer and in type order inside a layer, so UV sets of every texture channel reach CreateMesh. Both readers
(FBX 7 0x1801ff6b0, FBX 6 0x1801db2b0) read one record name per type (table 0x180716210: LayerElementUV,
LayerElementDiffuseFactorUV ... LayerElementVectorDisplacementUV; fields UV / UVIndex). Port: fbx-layers.ts
UV_RECORDS and per-type UV slots, fbx-geometry.ts reads them, m.uvs = layer by layer, type order.
Converter tail (after DisconnectAllSrcObject 0x1803b1576): over the original layer count, for t = 1..16, a UV of
type t moves to the diffuse slot of its layer, or to a new layer (CreateLayer) when that slot is taken. Then the
material direct arrays are cleared (nothing Hammer reads). SetTextureUVSets names "" UVs "UVSet<n>" over all UV
types of a layer. Oracle agD/uv.py: UV7 (FBX 7, layer 0 Specular+UV, layer 1 Specular) -> [d0, s0, s1];
UV6a -> [d0, d1, s0], 3 layers; UV6b -> [s0]; UV6c (no texture: converter not run) -> [d0, s0, d1];
UV6d -> [UVSet0, UVSet1]. Port: fbx-v6-material-converter.ts tail loop; fbx-v6-convert.ts recomputes m.uvs.
Tests UV6a-d (fbx-v6-convert.test.ts), UV7 (fbx-layers.test.ts).

#### 4. Scene-level destroy of orphan materials [D, no effect]
0x1803af8c0 (lines 118-122 of its decompile): a material is Destroyed only when GetDstObjectCount(FbxNode) == 0,
i.e. no node holds it any more. Hammer reaches materials only through node.materials (GetMaterialCount /
GetMaterial of the node), so a material no node holds is never read. Nothing ported.

#### 5. Scalar reads with a mismatched stored type [D, ported, decompile]
FbxIO binary per-value getters: GetValueD 0x1801a14d0 (FieldReadD 0x18018d860, Dn 0x18018df70, 3D 0x18018e000):
'D' -> double, 'F' -> float widened, any other tag 0. GetValueF 0x1801a12c0 (FieldReadF 0x18018d760): 'F', or 'D'
rounded to float, else 0. Both end in 0x180641ad0, which sets |v| < 2^-1021 to 0 (ASCII values too).
FieldReadI 0x18018d580 and GetValueLL 0x1801a16e0 (FieldReadLL 0x18018d670): raw 4 / 8 bytes at the value,
no tag check (a 'D' read as I gives its low dword). Port: fbx-parse-binary.ts keeps each v6 property's tag and
data offset (FbxRecord.v6raw); fbx-v6-binary.ts perValueField reads through them; normalizeV6 runs over every
v6 document. Test in fbx-v6-binary.test.ts. This also settles agent B's [A] (FBX 6 short cluster arrays): a
typed 'd' array is one value with tag 'd', so FieldReadDn reads 0 for all 16 entries. Not run on the DLL: the
SDK rejects hand-made v6 binary files ("File is corrupted").

#### Also in this pass
- Every .ts file in web/src/lib/mesh-import/ that had CRLF line ends was rewritten with LF (sed 's/\r$//'),
  including files of other agents (c-text, crt-*, dm-*, dme-*, obj-*, smd-*, tier0-*, msvc-* ...). Line ends only.
- Checks: fbx-* + tier0-* + crt-* + import-end-to-end 205/205, all mesh-import tests 241/241, layout ok, tsc clean.

### Fifth pass (D): Link clusters, foreign edge arrays, texture file names

#### 1. FBX 6 embedded "Link" clusters 0x1801d3e20 [D, ported, DLL]
0x1801d3e20 (from ReadMesh, before the Shapes, only with IOSettings "Import|AdvOptGrp|FileFormat|Fbx|Link",
default on, set on by Hammer's LoadScene): for each "Link" field of the Mesh Model, FbxCluster::Create, then the
Deformer reader 0x1801de200 (the same one the v6 Deformer objects use: Mode, UserData, Indexes, Weights,
Transform, TransformLink with T := TL.T, AssociateModel, TransformParent). The Link's own value (the link name)
goes to cluster+0x80, AssociateModel's name to +0x88. The first cluster creates an FbxSkin when the geometry has
no skin deformer yet (always: the Connections are read after the Objects), and every cluster is AddCluster'ed
(0x1803666f0) to it. A Link field with no block keeps its cluster (no indexes, mode 1).
Nothing resolves cluster+0x80 to a node: after the import GetLink() is null for every embedded cluster.
DLL importer (agD/mklk.py, lk.py) on ASCII 6.1 files:
| file | result |
| L1 Link "Model::Bone" | 1 skin, 1 cluster, link null, mode 2 (Total1), idx [0,1] w [0.5,1], T = TL.T |
| L2 bare name "Bone", L3 missing node, L6 + AssociateModel | same: link null (+88 holds the AssociateModel name) |
| L4 two Links | one skin, 2 clusters, both link null |
| L5 no Transform / TransformLink | identity matrices |
| L7 Link + a connected Deformer Skin / Cluster | 2 skins: the Link's skin first (link null), then the Deformer skin (link Bone) |
| L8 a Link with no block + one with a block | 2 clusters, the first empty with mode 1 |
Hammer's SkinMesh 0x1806a0580 takes the FIRST FbxSkin of GetDeformer(i, eSkin) and stops there, even when it
has no clusters (0x1806a0852 / 0x1806a0b90; the port took the first skin with clusters: corrected in
fbx-skin.ts), and skips a cluster whose GetLink() is null. So a v6 file with Link fields gets no skin weights,
even when it also has Deformer clusters. Bind pose and BuildSkeleton only see linked clusters, so no other effect.
Port: fbx-scene-v6.ts (one Skin + one Cluster object per Link, record = the Link field, connected before the
Connections; no link node); fbx-skin.ts (first skin only). Tests in fbx-scene-v6.test.ts (scene and end to end).

#### 2. Edge index -1 from a foreign edge array [D, ported, DLL; one [U] left]
CPSFES 0x18038b980 does not call GetMeshEdgeIndexForPolygon: its maps come from ComputeComponentMaps
0x180345990 (call 0x18038ba4e). Checked on the DLL by reading both maps after CCM and the CPSFES results on ring
meshes whose built edge array was truncated, thinned (80-90 % kept) and shuffled (agD/fe_dump.py, fe_ccm2.mjs,
fe_cmp.mjs: 900 meshes, 0 mismatches, results the same across processes):
- an edge is found by its control-point pair; edge -> polygons lists every polygon with a corner on that pair,
  polygons ascending; a corner whose pair has no edge adds nothing (the -1 is never used as an index);
- polygon -> edges is filled from that list, edge by edge, into slots sized by the polygon (FbxMalloc + memset), so
  it holds the polygon's edges ascending and then a zero (edge 0) per corner with no edge.
GetMeshEdgeIndexForPolygon on the same arrays gives 0 for some missing corners (port and DLL agree), which is why
the old -1 / hard model was wrong. Port: fbx-smoothing.ts componentMaps; CPSFES uses it. Tests in
fbx-poly-smoothing.test.ts.
[U] An edge array with two edges on one pair (a duplicate entry, both halves of an edge, or bad "Edges" values,
which read as 0): edge -> polygons then lists the polygon for each edge, the polygon -> edges fill writes more
edges than the polygon has slots, into the next polygon's slots and past the array. Heap overflow: the DLL
crashed on such meshes (fe_dump.py with duplicates, exit 127 after 10-20 meshes). The port keeps the pair's first
edge.

#### 3. Texture FileName rewrite on load [D, ported, DLL]
Both texture readers (FBX 6 0x1801d7a70, FBX 7 0x1801fb4dc..0x1801fb665) SetFileName("FileName") and
SetRelativeFileName("RelativeFilename") (0x1803786d0 / 0x180378740: empty strings refused, stored as given).
Then, with "Import|AdvOptGrp|FileFormat|Fbx|ExtractEmbeddedData" (default on, not set by Hammer) and no
embedded-file callback (GetHaveEmbeddedFileCallback 0x1801912a0; Hammer sets none): if
FbxFileUtils::Exist(GetFileName()) fails (0x18008f070: _wstat == 0, so a file or a folder, path as given),
s = Clean(FbxIO::GetFullFilePath(GetRelativeFileName())), and if Exist(s) and not FbxPathUtils::Exist(s) (a
folder), SetFileName(s).
FBX 6 only: after the objects, Read 0x1801c5fa0 calls 0x1801d1050 (with "…|Fbx|Texture", on in Hammer): every
FbxFileTexture gets SetFileName(Clean(GetFileName())), and when GetRelativeFileName() is "", SetRelativeFileName(
FbxIO::GetRelativeFilePath(cleaned name)). The rest of 0x1801d1050 is camera media names.
FbxIO::GetFullFilePath 0x18018c930 = Bind(folder, p, true); FbxIO::GetRelativeFilePath 0x18018c820 =
FbxPathUtils::GetRelativeFilePath(folder + "/", p); folder (FbxIO +0x98) = GetFolderName(FbxFile::GetFilePathName())
(0x180191522), the full path of the opened file (importer results identical for absolute, relative, "/" and ".."
names; the open path itself was not traced [A]).
FbxPathUtils::GetRelativeFilePath 0x18009b850 and GetRelativePath 0x18009b2a0 (private Ghidra project, removed):
both paths through _wfullpath (static UCRT 0x180635ab8, 260 wide chars; ported as crt-wfullpath.ts, matched against
the OS on 8000 random paths), drive = up to the LAST ':' (strrchr, upper-cased) or the UNC root (0x18009cab0),
different drives -> `to`; else folder-without-drive segments (0x18009cc10), common lead by _stricmp, "../" per
remaining segment, the rest of `to`, its file name. DLL check: both functions called on 3000 random pairs
(agD/rp.py): 0 mismatches except device paths ("\\.\"), which _wfullpath port does not model [A].
Importer check: 24 ASCII 6.1 / 7.4 files (agD/mktx.py: missing / relative / empty FileName, existing file, folder,
absolute and folder RelativeFilename, empty RelativeFilename, mixed case) against textureFileNames with real fs
hooks (agD/tx_cmp.mjs): 24/24.
Port: fbx-texture-path.ts (textureFileNames, fbxRelativePath, fbxRelativeFilePath, fbxFilePathName), crt-wfullpath.ts;
fbx-materials.ts tryTex passes the SDK's names to findVmatFromTexture; FbxScene.fbx6 marks v6 scenes.
Hooks: new FbxTexturePathHost.fileExists (FbxFileUtils::Exist); directoryExists (existing, FbxPathUtils::Exist);
currentDirectory (existing, the working folder). FbxMaterialHost extends FbxTexturePathHost.
Tests: fbx-texture-path.test.ts, crt-wfullpath.test.ts.

#### Still [U] after this pass
- Heap-address config map (third pass, item 1): the node config map of the FBX 6 material converter hashes config
  bytes that include pointers (0x1803b4180); T4 and the 40th fuzz file flip between SDK runs. The port takes the
  first face's config, one of the DLL's outcomes.
- Datamodel spelling (agent E): the datamodel symbol table can return an earlier-interned spelling of a name.
- Two edges on one control-point pair in CPSFES (item 2 above): heap overflow in the DLL.

Checks: all mesh-import tests 252/252, layout ok, tsc clean. No line-ending rewrites in this pass.

## 16. DmeSource naming and the compiled vmat name (item 10)


Files: web/src/lib/mesh-import/fbx-source-name.ts (+ .test.ts), tier0-path.ts, tier0-path-root.ts (+ tier0-path.test.ts),
fbx-reader.ts (source wiring), fbx-materials.ts (host contract + compiledName / vmatCheckPath).

### (a) Makefile sources

#### Call sites [D]
ConvertFbxSceneToDme 0x180695840:
1. `fileId = g_pDataModel vf 0x310 FindOrCreateFileId(path)` (CDataModel 0x1805be6a0, vtable 0x1816c4648). The makefile is
   created in that file (vf 0x98 with fileId), so its +0x58 is NOT -1: FUN_18115f750 always gets a file name.
   File name = 0x1805bb8a0(path): FixupPathName('\\'); if V_IsAbsolutePath → as is; else fs vf 0x148
   RelativePathToFullPath(s, "CONTENT") → that; else CBufferString::MakeAbsolutePath(s, fs vf 0x218 GetCurrentDirectory).
   GetFileName (vf 0x320, 0x1805bf5e0) returns that symbol string.
2. `GetDccSourceFiles(&vec, scene)` 0x1806a2a70, then for each: FixSlashes('/') → AddSource(makefile, "DmeSource", s).
3. FBX path: fs vf 0x148 RelativePathToFullPath(path, NULL, out, 0, 0); non-null → FixSlashes('/') on it; else the path
   as given → AddSource. So order = DCC files, then the FBX path.

GetDccSourceFiles 0x1806a2a70 (DocumentInfo offsets from libfbxsdk ConstructProperties 0x1802a6050: +0x78 DocumentUrl,
+0x88 SrcDocumentUrl, +0xd8 Original|FileName):
```
list = [ norm(Original|FileName) ]           // norm = FixupPathName('\\') + FixSlashes('/'), FbxProperty::Get eFbxString
if norm(DocumentUrl) byte-equal (len + memcmp 0x181661850) list[0]: pop it
if FindPropertyHierarchical("Original|ApplicationNativeFile", FbxStringDT, caseSensitive) valid: push norm(value)
for e in list: if e empty skip
   r = FUN_181404b50(e) → push r; else FUN_181405990(e, tmp, NULL, &rel) → push rel; else push e
```
SDK side [D]: FbxImporter ImportProcess 0x1800b52a0 sets only SrcDocumentUrl (+0x88) = FbxPathUtils::Clean(GetFileName())
after the read; DocumentUrl comes from the file's SceneInfo. (The SceneInfo-reading functions found by string xref contain
no FbxProperty::Set call.)

FUN_181404b50(path, out) → FUN_181405380: fs vf 0x158 GetSearchPath("GAMEROOT", false, buf, -1), V_PathContainsPath(buf,
path, true) → rest = path + len(buf); else same with "CONTENTROOT"; else fail. From rest: skip to and past the first
separator (an immediate '/' or '\\' counts as an empty first folder; end of string → out ""). If V_stristr_fast(rest,
"_addons") hits before that point and hit[7] is a separator, skip the next folder too. out = remainder, FixSlashes('\\').

AddSource 0x18115f3b0: non-empty path and FindSource 0x18115f560 → return null (no new source). FindSource: name =
FUN_18115f7f0(path); a source with type "DmeSource" and V_stricmp_fast(name) == 0 exists. New source name =
FUN_18115f7f0(path), or the path when that is empty.

#### FUN_18115f7f0(makefile, path, out) [D]
```
out = ""; if !path || !*path return
if F670(path, "CONTENTROOT", tmp, out) return      // literal strings: no search-path lookup in F670
if F670(path, "GAMEROOT", tmp, out) return
if F990(path, tmp2, tmp, out) return
dir = F750(makefile)                                // FixupPathName('\\'), then CBufferString::ShortenPath(false)
out = dir ? MakeRelativePath(path, dir, false) (null → out stays cleared "") : path
FixupPathName(out, '\\')
```
F670 = 0x181405670 and F990 = 0x181405990 as in the brief; F990 stops at "." (string at 0x181de5b98), name test is
V_UnqualifiedFileName(dir) vs "content"/"game" (V_stricmp_fast), an empty dir uses "" (never matches).
_V_strEndsWith flag 1 = case-SENSITIVE (flag 0 is the stricmp path). MoveFrom empties the source.

#### tier0 ports [D] (tier0_20261112.dll)
V_PathContainsPath 0x180014750, V_stricmp_fast 0x180009060, MakeRelativePath 0x180055690 → 0x1800141a0 (flag false
only), RemoveFirstDir 0x1800557a0, MoveFrom 0x180053e70, _V_strEndsWith 0x18000b120, ComposeFileName 0x180054e10,
FixSlashes 0x180054b40, StripTrailingSlash 0x180054990, _V_StripLastDir 0x1800130b0, V_UnqualifiedFileName 0x1800132b0,
ShortenPath 0x180055320, the root classifier 0x180012120 (third arg 0), V_IsFakePath 0x180014970. Pseudo code is in the
doc comments of tier0-path.ts / tier0-path-root.ts. MakeRelativePath: matching case-blind with '/'=='\\', one "..\\" per
separator left in base plus one when base's rest does not end with a separator, then full's rest with '\\'; full ending
at the match drops the last char. ShortenPath: "C:\\a\\b" → "C:\\a", "C:\\b" → "C:\\", bare root → "".

g_pFullFileSystem slots (CFileSystem_Stdio vtable 0x1801b0ca0 in filesystem_stdio.dll): 0x148 RelativePathToFullPath
(0x18005d720), 0x158 GetSearchPath (0x180054950), 0x218 GetCurrentDirectory (0x18005ebe0: Plat_GetCurrentDirectory).

#### Open [U]
- 0x1805bb8a0's relative-path fallback CBufferString::MakeAbsolutePath (V_MakeAbsolutePathBufferUnfixed 0x180013b90 →
  ExtendPath, V_RemoveDotSlashes, cwd from vf 0x218) is not ported: a non-absolute import path that
  RelativePathToFullPath("CONTENT") cannot resolve keeps its fixed relative name as the makefile file name. Hammer's
  Cmd_ImportFile passes the dialog's absolute path, so this only matters for hosts passing relative paths.
- The datamodel symbol table could return an earlier-interned spelling of the file name (case); not modelled.

### (b) vmat existence [D]
FUN_18139f820(name, kind, outFull): kind 1 → path = FUN_18139e790(name), pathId "GAME"; kind 0 → path = name, "CONTENT".
fs vf 0x148 RelativePathToFullPath(path, pathId, outFull, 0, 0) non-null → true. FindVmatByName 0x18069b950 tries kinds
{0, 1} in order and returns the fixed name (not the full path).
FUN_18139e790(name, out): ext = V_GetFileExtension(name); out = name if ext null or (strlen(ext) > 2 and ext ends with
'_' 'c', case-sensitive); else name + "_c" (string at 0x181a38598) via AppendConcat.

### Hook contract
```ts
// fbx-materials.ts FbxMaterialHost
assetExists?(path: string, pathId: 'CONTENT' | 'GAME'): boolean   // path final: 'x.vmat' for CONTENT, 'x.vmat_c' for GAME
// fbx-source-name.ts FbxSourceHost (FbxImportOptions extends both)
fullPath?(path: string, pathId: string | null): string | null      // vf 0x148; pathId null (FBX path) or 'CONTENT'
searchPath?(pathId: 'GAMEROOT' | 'CONTENTROOT'): string           // vf 0x158; '' when unknown
```
Removed from FbxImportOptions: sourceName, relativePath.

### Tests needing a change in a file I do not own (fbx-reader.test.ts)
- line 66: sources for 'C:/content/props/quad.fbx' are now ['quad.fbx'] (F990 finds "content", strips mod "props").
- line 109: the GAME check now receives the compiled name: `p === 'wood.vmat_c'`.

### Follow-up: MakeAbsolutePath fallback [D] (closes the [U])
tier0-abs-path.ts. 0x1805bb8a0 non-absolute, RelativePathToFullPath("CONTENT") failed → MakeAbsolutePath(s, cwd from
fs vf 0x218) 0x1800555d0 → V_MakeAbsolutePathBuffer 0x180013f30:
```
Unfixed(path, base) 0x180013b90:
  path starts "vpk:"/"ugc:" (case-blind) → path
  type = root(path).type (0x180012120); type 2 → path
  out = base ? Unfixed(base, NULL) : GetCurrentDirectoryW (UTF-8) or "." on failure
  type 4: out.TruncateAt(3) (Plat_FatalError if shorter); path++
  type 3: base NULL → path; fold(base[0]) != fold(out[0]) → path (asm compares the BASE's byte, not the path's
          drive: a Valve quirk, kept); else path += 2
  path non-empty → ExtendPath(out, path, '\', false) 0x1800551a0 (non-empty out: trailing sep replaced by '\' or
          '\' appended; then path) ; else out gets a trailing '\' ('/' replaced)
Buffer: non-empty out → FixSlashes('\') + V_RemoveDotSlashes('\'); failure → out = path with '\', returns false
        (ignored by the caller).
```
Hook: FbxSourceHost.currentDirectory?(): string (vf 0x218; also stands for GetCurrentDirectoryW, read only when that
folder is relative). Without the hook the name stays as fixed.

### Follow-up 2: FindVmatFromTexture 0x18069c730 ported (vmatFromTexture hook removed)

Files: fbx-vmat-search.ts (new), fbx-sdk-path.ts (new), tier0-unicode.ts (new), fbx-vmat-search.test.ts (new, 15 cases);
fbx-materials.ts (FbxMaterialHost extends FbxVmatSearchHost, tryTex → findVmatFromTexture, MaterialCtx.srcDocumentUrl);
fbx-reader.ts (one line: ctx.srcDocumentUrl = fbxPathClean(bytesOf(path))).

Flow [D]: GetFileName → empty: false. V_UnicodeValidate else V_UnicodeRepair(policy 1 = drop bad sequences).
FbxPathUtils::Exist(s) (Clean, _waccess==0 && _wstat S_IFDIR → a FOLDER test, so false for texture files) false
and FUN_181405c00(s) type 3 and FUN_181405c00(SrcDocumentUrl) type 2 → s = Bind(GetFolderName(url), GetRelativeFileName, true).
Repair again. Absolute → FUN_181405990 rest. FUN_18139f750(s,'vmat',out,0) = FixupPathName('\'), FixSlashes('/'),
CBufferString::SetExtension(ext,false) (cuts at a '.' at index 0 too, unlike V_SetExtension) → GenerateResourceNameFromFileName
0x18139f360: type check 0x18139ebd0 (ext lower, cut at '_', 1..8 chars); relative → lower; absolute → rest under a CONTENTROOT
search path (0x181405490: GetSearchPath split on ';' by 0x181404ef0, each through FUN_181405670), else V_UnqualifiedFileName.
"_c" branch (vf 0x210 "GAME") unreachable here. FindVmatByName; else first "_color." → "." (FbxString::FindAndReplace,
strstr, case-sensitive) and FindVmatByName again.
FUN_181405c00: FixupPathName('\'); fs vf 0x340 0x1800615e0 = strlen>=0x104 || strchr('~') (ported, no hook) → 6/5;
relative → 0 / 4 (0x1814060d0 chars: a-z 0-9 _ - \ /, '.' not after '.'); absolute → MakeRelativePath vs the whole
CONTENTROOT search-path string → 2, GAMEROOT → 1 (result starting '.' skipped; bad chars → 4), else 3.
SrcDocumentUrl: FbxIOBase::Initialize stores the name as given; ImportProcess sets SrcDocumentUrl = Clean(GetFileName()).
Hooks: searchPath (vf 0x158, shared with FbxSourceHost), directoryExists (FbxPathUtils::Exist, Clean'ed path, UTF-8),
assetExists (unchanged, via FindVmatByName).
[U] The FBX SDK reader may rewrite a texture's FileName on load; the scene layer passes the record's FileName as read.

