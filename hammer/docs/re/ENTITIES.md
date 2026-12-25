# Entities, FGD game data, ToolAttr property system, entity I/O

Build: hammer.dll 20261124 (see `docs/REVERSING.md`). All addresses are in that build. Names are in
`tools/re/names/manual_entities.json` (478 entries, hammer.dll only). make_names.py applies every
manual file to hammer.dll, so the propertyeditor.dll (§5.5) and smartprops.dll (§6.1) addresses,
which are in their own DLLs' address space, are kept in this document only.

Evidence legend: **D** = I read the decompile (ReVa) or the data bytes; **S** = string/xref only;
**I** = inferred from call shape or usage, not read through. Where the sibling project
`source2-compiler` (resourcecompiler.dll, which statically links the same mapdoclib/fgd code) agrees,
that is noted as **RC**; its addresses belong to its own build.

---

## 1. Game data (FGD) loader

### 1.1 Where the files come from

`CGameData::LoadFromGameInfo` (0x1806ac5c0, D) reads `gameinfo.gi` → `Hammer` block:

- `UnitsFiles` and `ItemsFiles` (`;`-separated lists, Dota-style unit/item KV files) first;
- `fgd` (one string, optional), then every subkey **name** of `fgd_files` whose file exists
  (the value, `"1"` in CS2, is ignored). CS2: `csgo.fgd`, `csgo_internal.fgd` (the latter is not
  shipped; it is silently skipped because the existence check fails).
- No file at all → `Failed to find mod fgd file from the gameinfo.gi file!`.

`CGameData::LoadFGDFile` (0x1806ad0b0, D) resolves the path (search path, then absolute), reads it,
and tokenizes with the break set ``" \t\n\r@()[]{}=&,:*|;'!"``. It also computes a help context
name from the path relative to `GAMEROOT` with `.fgd`→`_fgd` and later `/`→`_`.

### 1.2 Grammar (decompile-verified)

```
file        := { '@' directive }
directive   := classkw class                     ; GD_ClassTypeFromName 0x1806a6740
             | 'include' "path"                  ; recursive LoadFGDFile
             | 'exclude' classname               ; 0x1806ae760 – not for base classes
             | 'gridnav' '(' edge ',' offx ',' offy ',' pickheight ')'   ; 0x1806ae940
             | 'visgroupfilter' '{' KV3 '}'      ; needs filter_type + group
             | 'entitygroup' "name" '{' KV3 '}'  ; 0x1806ae440 (start_expanded …)
classkw     := baseclass | struct | overrideclass | pointclass | solidclass | npcclass
             | filterclass | moveclass | keyframeclass | pathclass | pathnodeclass
             | cableclass | navlinkclass | choreoanchorclass | modelgamedata
             | modelbreakcommand | modelanimevent | vdata | vdataderived     (case-blind)
class       := { helper } '=' name [ ':' description ] '[' { member } ']'
helper      := 'halfgridsnap'
             | 'metadata' '{' KV3 '}'            ; → class metadata (+0xc0)
             | ident '{' KV3 '}'                 ; KV3 helper (helper.isKV3 = 1)
             | 'base' '(' name { ',' name } ')'
             | 'size' '(' x y z ')' | 'size' '(' x y z ',' x y z ')'
             | 'color' '(' r g b ')'
             | 'tags' '(' tag { ',' tag } ')'
             | ident '(' [ param { ',' param } ] ')'   ; generic helper, params are raw tokens
member      := 'input'  ident '(' iotype ')' [ '{' KV3 '}' ] [ ':' description ]
             | 'output' ident '(' iotype ')' [ '{' KV3 '}' ] [ ':' description ]
             | variable
variable    := ident '(' [ '*' ] type ')' [ '[' meta { ',' meta } ']' | '{' KV3 '}' ]
               [ ':' "long name" [ ':' default [ ':' description ] ] ]
               [ '=' '[' { choice } ']' ]          ; only for choices/flags/tag types
meta        := key '=' "string"
```

Details that matter for parity:

- `input(` / `output(` (keyword followed directly by `(`) is a **variable** named input/output
  (0x1806a96d0, D).
- Class types 4..13 get an implicit tag: point, solid, npc (+point), filter, move, keyframe, path,
  pathnode, cable, navlink (0x1806ae110, D).
- Redefinition: error `duplicate class … Use @OverrideClass` unless the new one is
  `@OverrideClass` (merged into the old, 0x1806a5e80); `@OverrideClass` of an unknown class is an error.
- `size(x y z)` (no comma) means a box of that size centred on the origin; with a comma it is
  mins, maxs (0x1806a8de0, D). Default bbox ±8, default colour (220,30,220) (0x1806a4970, D).
- `base=prefix` is accepted with a deprecation warning; an undefined base is an error.
- Variable `(*type)`: the `*` sets metadata `report = true` (D).
- `[ ... ]` metadata keys (0x1806b2270, D): `group`, `min`, `max`, `associated_key` (strings);
  `important`, `randomizable`, `scale_world`, `scale_bone_relative`, `readonly`, `report`, `hidden`
  (booleans). Anything else → `Unrecognized meta key`. The `{ KV3 }` form stores arbitrary metadata.
- Default value: a string or integer literal; for `flags` the default is computed from the items.
  `Flag sets do not have long names`. Choice blocks: `choices`/`intchoices`/`floatchoices`/
  `flagchoices`/`suggestions` → `value : "caption"`; `flags` → `value : "caption" : default`;
  `tag_list`-like types → tags. Missing block for a choices type → `No %s specified`; a block on a
  non-choices type → `Didn't expect '='`.
- Input/output types (`g_GDIOTypeNames` 0x1821ba390, D): void 0, integer 1, bool/boolean 2,
  string 3, float 4, vector 5, target_destination/ehandle 6, color255 7, script 8. Type `api` is
  special: no type, sets metadata `expects_cpp_declaration`. Every I/O gets metadata
  `originating_classname`, `originating_filename`, `originating_linenumber`.
- Errors print as `<file>(<line>): FGD Parse error: <msg> near '<token>' -` (0x1806addc0).
  A class that fails to parse but is followed by another `@` is skipped with a warning; otherwise
  the file fails.

### 1.3 Variable type table (`g_GDVariableTypeTable` 0x1821b98f0, D)

`{GDIVType, name, storage (1 int, 2 string, -2 array/struct), flag (1 takes a `:subtype`, 256 map)}`:

| id | names | | id | names |
|---|---|---|---|---|
| 0x00 | angle | | 0x22/0x23 | tag_list / tag_list_dynamic |
| 0x01 | target_destination | | 0x24/0x25/0x26 | world_point / world_angle / world_transform |
| 0x02 | target_name_or_class | | 0x27/0x28 | local_point / localaxis |
| 0x03 | target_source | | 0x29 | node_id_List |
| 0x04 | integer, int (int) | | 0x2a/0x2b | gameunitclass / gameitemclass (item set) |
| 0x05/0x06 | string / string_instanced | | 0x2c..0x2f | sequence, bodygroupchoices, modelstatechoices, lod_level(int) |
| 0x07/0x08/0x09 | choices / intchoices(int) / floatchoices | | 0x31/0x32 | parentAttachment / materialgroup |
| 0x0a | flags (int) | | 0x33/0x34 | collision_property / surface_properties |
| 0x0b/0x0c | color255 / color255alpha | | 0x35/0x36 | vdata_choice / subclass_choice (subtype) |
| 0x0d | sound | | 0x37..0x3c | model_bone, model_attachment, propdataname, model_bodygroup, model_breakpiece, model_morphchannel |
| 0x0e/0x4d/0x4e | vector / vector2d / vector4d | | 0x3d..0x41 | model_cloth_effect, _vertex_map, _node, model_runtime_cloth_node, model_physics_shape |
| 0x0f | transform | | 0x42 | remove_key |
| 0x10/0x11 | npcclass / filterclass | | 0x43 | curve |
| 0x12 | float | | 0x44 | kv3 |
| 0x13/0x14 | side / sidelist | | 0x45/0x46 | array / struct |
| 0x15/0x16 | vecline / axis | | 0x47 | particle_cfg |
| 0x17 | pointentityclass | | 0x48/0x49 | suggestions / flagchoices |
| 0x18 | node_dest (int) | | 0x4a/0x4b | stringmap / intmap |
| 0x19/0x1a | script / scriptlist | | 0x4c | polymorphic_class (subtype) |
| 0x1b..0x1d | instance_file, instance_variable, instance_parm | | 0x4f..0x52 | panorama_image/_layout/_style/_video |
| 0x1e | boolean, bool | | 0x53..0x59 | animgraph_enum, animgraph, npc_ability_name, animgraph2_identifier, localization_required, animgraph2_clip, animgraph2_graph |
| 0x1f | node_id (int) | | 0x5a | choice_group |
| 0x20/0x21 | resource / resource_name (subtype) | | | |

Aliases (`g_GDTypeAliasTable` 0x1821ba270, filled by 0x180051320, D): `decal`, `sprite`,
`material` → resource:vmat; `studio` → resource:vmdl; `particlesystem` → resource:vpcf;
`ehandle` → target_destination. Resource kind → extension table right before it: texture vtex,
material vmat, mesh vmesh, particle vpcf, model vmdl, collisionmesh vphzc, sky vsky, map vmap,
postprocessing vpost, snapshot vsnap (D).

### 1.4 Object layout

`GDclass` (0x120, D from ctor 0x1806a4970 and SaveKV3 0x1806a78b0):

| off | field |
|---|---|
| +0x08 | rgba colour (bytes), +0x0c class type, +0x10 halfgridsnap, +0x11 size set, +0x12 colour set |
| +0x18 / +0x20 / +0x28 | name / friendly name / description (CUtlString) |
| +0x30 / +0x48 / +0x60 / +0x78 | variables / inputs / outputs / helpers (CUtlVector of ptr) |
| +0x90 / +0x9c | bmins / bmaxs |
| +0xa8 | tags, +0xc0 metadata KV3, +0xd0 base classes, +0xe8 help context name |

`GDinputvariable` (D from parser): +0 item set ptr (choices/flags: items 0x30 bytes, +0 int value,
+0x10 caption, +0x20 bDefault), +8 name, +0x10 long name, +0x18 description, +0x20 full type stack,
+0x58 legacy int default, +0x60 legacy string default, +0x68 using-legacy-default, +0x70 KV3 metadata.
Schema names: m_Name, m_FullType, m_LongName, m_bUsingLegacyDefault, m_LegacyDefaultStr,
m_nLegacyDefaultInt, m_DefaultKV3, m_KV3Metadata, m_pItemSet.

Helper record (0x38, D, 0x1806a8610): name, CUtlVector<CUtlString> params, isKV3, KV3 params.

Class metadata keys seen read by code: `has_static_mesh` (RC), `default_pitch`, `default_yaw`,
`create_entity` (ToolEntity), `static_prop`, `deformable` (S). `global(name)` helpers put the class
into named global groups (post-pass in LoadFGDFile, D).

### 1.5 Address table

| address | name | what | ev |
|---|---|---|---|
| 0x1806ac5c0 | CGameData::LoadFromGameInfo | gameinfo → file list | D |
| 0x1806ad0b0 | CGameData::LoadFGDFile | tokenizer + directive loop, include recursion | D |
| 0x1806ae110 | CGameData::ParseClass | class create/override/duplicate rules | D |
| 0x1806a6b10 | GDclass::ParseHeader | helpers `=` name `:` desc `[` | D |
| 0x1806a9170 | GDclass::ParseHelpers | halfgridsnap/metadata/base/size/color/tags/generic | D |
| 0x1806a96d0 | GDclass::ParseBody | input/output/variable | D |
| 0x1806a8a30 | GDclass::ParseInputOutput | I/O declaration | D |
| 0x1806b1210 | GDinputvariable::Parse | variable declaration | D |
| 0x1806b2270 | GDinputvariable::ParseMetadataBrackets | `[k="v"]` keys | D |
| 0x1806a9eb0 | GDclass::FindVariable | case-blind | D |
| 0x1806ab1e0 / 0x1806abb60 | CGameData::FindClass / GetClass | lookups | I |
| 0x1824d7458 | g_pGameData | global | D |
| 0x180124b80 | CHammerApp::Cmd_ReloadFGDFiles | `ReloadFGDFiles` binding | D |

(more in the JSON: type tables, alias init, KV3 block parser, @exclude/@gridnav/@entitygroup.)

---

## 2. Helpers → editor visuals

Helpers are created by name through a 256-slot registry: `HelperRegistry_Register` (0x18080c810,
D) `{name, tier, flags, factory}`; `HelperRegistry_Create` (0x18080c5e0, D) is case-blind; mode 2
skips tier-0 helpers, mode 1 skips tier < 2, flag bit 1 (set for animated/thinkable helpers:
camera_path, mover_helper, wobbler_helper, lavastream, projectile*, ranger_trap_cables,
hlxcoverpreview) can be filtered; unknown name warns once `Can't find helper '%s' - fgd error?`.
A factory gets `(helperRecord, entity)`: positional params are `record+8` strings, KV3 helpers
read `record+0x28` (e.g. iconsprite reads `image`, `tintKey`, falling back to the first positional
param; D 0x1807d7310). Factories copy the entity origin from `entity+0xa0`.

110 registrations were extracted (all in the JSON as `HelperFactory_<name>`). Tier (r8) / flags (r9):

- tier 0: accompany, arc_range, axis, localaxis, axis_range, axisrotator, camera_path(_node),
  conveyor, cubemap(_fog), door_helper, door_handle, box_oriented / box_world_aligned /
  centered_box_* / size_box_* (one factory), helper_particle_glow, helper_env_sun,
  error_indicator, gameUnitModel, gameItemModel, gradientfog, hyperbolic_helper, lightortho,
  merged_model, orientedwidthheight(fixed), particle_rope, path_position, pathTangents,
  path_vehicle_helper, point / vecline / vecline_local (one factory), postprocessing,
  proxySelectionHelper, pulse_visualize, rectangle, renderPipelineObject,
  smartPropConfigurationHelper, sweptplayerhull, text / text_local, tileHeight/Shape/Toggle,
  vdata_model, vdata_sphere, waterfall, waterplane, wirebox(_local), capsule, frustum/wirefrustum,
  **iconsprite** (CIconHelper, D), **lightcone** (CLightConeHelper, D), **line / selected_line /
  nodelink** (one factory), lodhint, occluder, leansphere, **sphere** (CSphereHelper, D), viewer,
  drawangles(_local), area_footprint, dota_obstruction, sequenceList, reference_map / skybox_map,
  point_deformer, savedcamera_frustum.
- tier 1: editor_model_preview, navlink_anim_preview, **light** (CLightHelper, D), fog, tonemap,
  **editormodel / studio / studioprop** (same factory as `model`), overlay, particle,
  externalHelper, global, dotaskybox, barnlight, rectlight, omnilight.
- tier 2: bakeambientocclusion, bakeskylight, bakeresource, **model**, skybox,
  volumetric_fog_controller, wind_controller, global_map.

Interpretation of tier (I): 0 = editor-only gizmo, 1 = drawn representation, 2 = also needed for
game-view/baking. The helper class families are in RTTI (`C*Helper : CBaseHelper`).

---

## 3. CMapEntity and keyvalues

Class chain (RTTI, D): `CMapEntity : CMapGameDataNode : CMapEntityIONode : CMapNode : CMapPoint :
CMapAtom : CDmElement` (+ IUndoable, IToolRenderCallbacks, IHitTestable, ITransformable,
IMapNodeToolAttrRoot, IToolAttr_Table, IToolAttrNotifyRoot, IRaytraceEnvironmentOwner,
IVDataLookupListener, IToolsResourceListener). `CMapPath : CMapEntity`, `CMapCable : CMapPath`,
`CMapInstance : CMapEntityIONode`. Map nodes **are DmElements**; the vmap is their serialisation.

Storage (D):
- `CMapGameDataNode::OnConstruction` (0x18083b570) declares element attribute
  **`entity_properties`** (handle at node+0x538) and zeroes the `GDclass*` at **+0x550**.
- `entity_properties` is a `CEditGameClassProps` element (type string `EditGameClassProps`) that
  declares only `classname` (string, +0x98, 0x180827f40). **Every other keyvalue is a dynamic
  DmAttribute on that element**, looked up case-blind by walking its attribute list
  (`CMapGameDataNode::GetKeyValueInt` 0x180837740). RC: same (`handle +0x538`, name +0x98).
- Missing key: the FGD default is used; for `flags` the default is OR of items whose bDefault is
  set (D, 0x180837740). Spawnflag by caption: `HasSpawnflag` 0x180839eb0 (D, RC `Fgd_HasSpawnflag`).
- Origin vec3 at node+0xa0 (D in iconsprite factory; RC +0xa0), angles at +0xac (D, ToolEntity reads
  +0xac/+0xb4 before applying default_pitch/yaw). Base ToolAttrs `origin`, `angles`, `scales`
  (section 5) expose them as world_point/world_angle.
- Upgrades act on the element tree, e.g. env_cubemap_box `boxproject_mins/maxs` →
  `box_mins/maxs` (0x1806460c0, D/I).

Creation (D): `CMapDoc::CreateEntity` (0x18087f6f0): FGD class → type → node factory
(`g_MapNodeFactoryByGDClassType` 0x1824d9550, built by 0x18099d6a0 from each factory's list of GD
class types; default CMapEntity), `vf 0x350(origin, angles)`, `vf 0x860 SetClass(classname,0,0)`,
add to world, undo record. Changing class later goes through the same SetClass vfunc (RC: spawnflags
are masked at SetClass).

Keyvalue attribute rules (D):
- Every keyvalue is a DmAttribute of type **5 (string)**. `DmAttribute_GetStringValue` (0x18083a5e0)
  returns null for any other type, and warns `Requested DmAttribute of value of type ...`. So a
  non-string key reads as "" (for example the int `fog_lighting` written by the v23→v24 upgrade, §8).
- Lookup is case-blind and walks the element's attribute list: `GetKeyValue` 0x1808373d0 returns
  null when the key is absent.
- **`SetKeyValue`** (0x18083e420):
  1. Finds the key case-blind.
  2. If found, replaces the value through the interned symbol. This pushes
     `CUndoAttributeSetValueElement` when undo is on, and does nothing if the symbol is identical.
  3. If not found, creates a new string attribute with the caller's exact spelling.
     `CDmElement::AddAttribute` (0x1805c70e0) **prepends** it to the attribute list.
  4. Notifies only when the new value differs from the old one **case-blind** (`V_stricmp`):
     node vf267 `OnKeyValueChanged(key, value)`, and for `targetname` also the doc's name index
     and node vf270. Then it updates the node unless node+0x560 (inside SetClass) is set.
- **Hammer writes FGD defaults into the keyvalues.** `CMapGameDataNode::FillMissingKeysWithDefaults`
  (0x180832b00, D) runs at the end of every SetClass (vf268: CMapEntity 0x1808966f0 -> CMapGameDataNode 0x180828cb0,
  CMapPath 0x18080de00). For each FGD variable
  that is absent on `entity_properties` it calls `SetKeyValue(name, GetDefaultValueString)`.
  - Skipped: `origin`, `angles`, `scales`, and a kv3 key whose `asset_specific_keys_source`
    points at an `asset_specific_keys_destination` variable.
  - `angles`: the default goes to the node's `angles` ToolAttr, and only when the node angles are
    all 0.
  - SetClass runs on creation (`CMapDoc::CreateEntity` calls `SetClass(cls,0,0)`), on a class
    change, and **on load**: `CMapEntity::vf127` PostLoad calls `SetClass(<classname key>, 1, 0)`
    at 0x180895619.
  - With arg2 = 1, SetClass first removes keys that duplicate another key apart from case
    (0x18083c8b0, `Found duplicate attributes: '%s' and '%s', keeping ...`).
  - Consequence: in Hammer every FGD key of the class is materialised. Defaults-on-read
    (`GetKeyValueInt`) is only a fallback for keys that are still missing.
- Typed interpretation exists only at read (`GetKeyValueInt` etc.) and in the property editor
  (§5.4). **No type validation is applied when a value is written**: the string passes through
  unchanged. RC documents the compile-side typing table (`EntityKey_TypeValue`).

---

## 4. Entity I/O

- `CMapEntityIONode` (0x528 bytes, ctor 0x1808117d0, D). `OnConstruction` 0x1809892f0 (D):
  `relayPlugData` (element → `DmePlugList`) at +0x4d0 and **`connectionsData`** (element array of
  `DmeConnectionData`) at +0x4e8. The runtime connections are a CUtlVector of 0x50-byte
  `EntityIOConnection_t` at +0x4a0 (count +0x4a0, data +0x4a8, alloc +0x4b0), table below; the
  plug records are a vector at +0x4b8.
- `DmeConnectionData` (0x1809841a0, D): `outputName` str, `targetType` int (default 2), `targetName`
  str, `inputName` str, `overrideParam` str, `delay` float, `timesToFire` int (no explicit
  default, so the DM default 0 [D] 2026-12-10), plus a dynamic `paramMap` attribute (not declared).
  The DM default, read in build 20261112: `CDmElement::AddExternalAttribute` 0x1805c5f60 → 0x1805dddf0
  calls the type's attribute op vf 0x10 (Construct) on the member's memory, from the table
  0x1824bc1d0[type & 0x3f]. Int (slot 2, set by 0x1800501f0, vtable 0x1816c6180) and float (slot 3,
  0x1800501b0, vtable 0x1816c6238) both use 0x1800ba430 `mov dword [rdx], 0`; string (slot 5, 0x18004fe50,
  vtable 0x1816c65d0) uses 0x1805ca350 `mov qword [rdx], 0` (null CUtlString = ""). Only targetType then
  gets 2 (0x1805ce7f0). So an element without `timesToFire` loads as 0, delay 0.0, strings "". Port already
  matched: `readConnections` (lib/vmap/connections.ts); test "reads missing attributes as the element
  defaults" in connections.test.ts.

### 4.1 `EntityIOConnection_t` (0x50, D)

Evidence: copy-ctor 0x18099f480, operator= 0x18099f5b0, SaveKV3 0x1809a0510, LoadKV3 0x1802072d0,
element load 0x180987350 / save 0x1809876a0, destructor sequence in RemoveConnection 0x180987e40.

| off | type | KV3 / clipboard member | DmeConnectionData attr (elem off, DM type) | notes |
|---|---|---|---|---|
| +0x00 | CUtlString | sourceEntity | — | not saved to the element; load sets it from the node's own targetname (vf 0x7e0) through `SetSourceEntity` 0x1809a1580; null becomes the literal `<<null>>` |
| +0x08 | CUtlString | output | outputName (+0x98, string) | |
| +0x10 | CUtlString | targetEntity | targetName (+0xb8, string) | setter 0x1809a15a0, null becomes `<<null>>` |
| +0x18 | CUtlString | input | inputName (+0xc8, string) | |
| +0x20 | CUtlString | param | overrideParam (+0xd8, string) | `SetParam` 0x1809a11d0 also resets m_paramMap to an empty KV3 table |
| +0x28 | int enum `CEntityIOTargetType_t` | ioTargetType (saved by enum name) | targetType (+0xa8, int) | runtime ctor default **7**, element default **2** |
| +0x30 | KV3 (0x10) | m_paramMap | dynamic `paramMap` | load 0x1809a0c70 / save 0x1809a11b0 |
| +0x40 | float | delay (KV3 double) | delay (+0xe8, float) | |
| +0x44 | int | timesToFire (KV3 int64) | timesToFire (+0xf8, int) | runtime ctor default **-1** |
| +0x48 | bool | relayConnection | — | |
| +0x49 | bool | fromGlobalRelay | — | when set, name fixup skips the target |
| +0x4c | int | — | — | unique serial from the global counter 0x18227b680. It is assigned in the copy-ctor and **not** copied by operator=; handles use it to re-find the connection |

- `CEntityIOTargetType_t` (value table 0x1816d17c0, D): INVALID -1, ENTITYNAME 2, EHANDLE 6,
  ENTITYNAME_OR_CLASSNAME 7.
- **Elements exist only around save and load.** These slots are D, and so are their roles [D 2026-12-11, Ghidra
  build: CMapDoc vtable slot 0 (0x18088d120) stores mapVersion 400 and the build number on the root, then calls vf125
  (+0x3e8) on the world and the other roots: before a save; slot 1 (0x18088c250) calls vf126 (+0x3f0) on them: after it;
  the load setup 0x18088bf20 (it resolves `defaultcamera`) calls vf127 (+0x3f8); CMapNode::vf126 0x180852150 passes
  vf126 on to every child]:
  - `vf125` PreSerialize (0x180984b20) writes the plugs to `relayPlugData`. It then destroys any
    old `connectionsData` elements and creates one `DmeConnectionData` per runtime connection, in
    vector order (0x1809876a0).
  - `vf126` PostSerialize (0x180984dd0) destroys those temporaries.
  - `vf127` PostUnserialize (0x180984a10) reads plugs and connections back, then destroys the
    elements.
  - Element → runtime load order: sourceEntity, delay, targetType, inputName, outputName,
    overrideParam (through SetParam, which resets paramMap), targetName, timesToFire, paramMap.
- Plug record = **`CClassInputOutputBase`** (0x38, D: ctor 0x1806b55a0, vtable 0x1816db140;
  the same record type as FGD inputs/outputs, `GDclass::ParseInputOutput` 0x1806a8a30):

  | off | field |
  |---|---|
  | +0x00 | vtable (`CClassInput` 0x1816db150 derives from it) |
  | +0x08 | KV3 metadata (FGD `{...}`, `originating_classname/filename/linenumber`, `expects_cpp_declaration`) |
  | +0x18 | name → `names` (+0x98) |
  | +0x20 | GDIOType (ctor -1, `api` 0) → `dataTypes` (+0xb8) |
  | +0x24 | plugType → `plugTypes` (+0xd8), 0 for FGD |
  | +0x28 | **origin** (setter 0x18008d090): 1 FGD-declared, 2 relayed copy, 3 user relay plug |
  | +0x30 | description → `descriptions` (+0xf8) |

  - Origin-2 copies come from `EntityIO_CollectRelayedPulseIO` 0x1809287f0. It reads
    `pulse_inparams` / `pulse_outparams` and `relay_origin_entity`, with description
    `"%s (from '%s')"` [D 2026-12-11, Ghidra build 0x180928800: for each relayed input/output of the origin's class the copy gets plugType 4 for an input and 5 for an output (+0x24), the source's name, origin 2, the description = the source's description + " (from '<origin entity name>')" (name from the origin node's vf 0x7e0), metadata `relay_origin_entity` = that name, and the source's `pulse_inparams` / `pulse_outparams` copied: the description is the plug's own +0x30, which the I/O UI shows as for any FGD input/output. Its only caller is CMapWorld::vf265 0x180926a6b: for a world with a name (vf 0x7e0) it walks the world's entities (0x180988820) and, for each that passes 0x18083b0a0, copies its class's relayed I/O (class +0x550) and then its own plug list (+0x570 / +0x578), so a prefab map's relay entities become the prefab's inputs and outputs. The entity test 0x18083b0a0: classname `point_pulse` and key `prefab_relay_interface` true. Sources per such entity: its GD class (+0x550), each component (+0x570 / +0x578; skipped when 0x180837220 and 0x18083eb10 are both true, else its class from 0x180839220), and its pulse graph (+0x1788). The +0x570 entries are the entity's asset-gamedata references (the same list the procedural I/O index walks); one is skipped when its byte +0xd8 (0x180837220) is set and 0x18083eb10 is true (no map doc from vf159 GetMapDoc(0), or 0x180879650(doc) false: doc +0x67c bit 0 set and bit 6 clear); otherwise its class comes from g_pToolFramework2 vf 0x2f0 on the reference's name (0x180839390). Port: nothing to list in CS2: no FGD it ships (core's and csgo's, 14 files) has a `point_pulse` class, so the walk finds no source (`instances/prefab-properties.ts`, `map-check/map-check-outputs.ts`). A game with that class would also need asset-gamedata I/O and the pulse graph's in / out params (+0x1788)].
  - `CMapEntityIONode::AddPlug` (0x180986570, D), arguments (name|null, desc, plugType):
    - an existing name (case-blind) returns the existing record;
    - a null name becomes `V_MakeUniqueName("relayPlug")` (0x1814bb160). The base name is used if
      free, else trailing digits are stripped (unless the run starts with '0') and `%d` from
      N+1 (or 1) is appended until free. So the sequence is relayPlug, relayPlug1, relayPlug2, …;
    - a new record gets origin 3 and is appended.
- `CopyFrom` (vf123 0x180984580, D) copies connections with operator=, so serials are fresh. It
  merges plugs by name (case-blind) and updates description and plugType in place.
- Connection handle (0x10) `{int serial, short kind, short index, node*}`.
  - `Resolve` 0x18099f880 (D): for kind 0, a stale index is re-found by serial.
  - Kinds (D):

    | kind | meaning |
    |---|---|
    | 0 | connection |
    | 1 | procedural **outgoing** connection record (class +0x108 / +0x110) |
    | 2 | procedural **incoming** connection record (class +0xf0 / +0xf8) |
    | 3 | invalid (`{3,-1}`) |

  - For kinds 1/2 Resolve calls node vf 0x800 `GetIOEntry`, then vf 0x820 `HashIOEntry`; on a
    hash mismatch it re-finds the entry through vf 0x808 `FindIOEntryByHash`.
  - `CMapGameDataNode` implements them: 0x18082bc60 / 0x18082bf20 / 0x18082be20.
  - [D 2026-12-11, I_CLOSED_G21_ENTITIES.md §3b: kinds 1 / 2 are not the FGD declarations (those are class +0x48 /
    +0x60) but 0x28-byte connection records {source, output, target, input, param} built only into node+0x1788.]
  - The index runs over the GDclass I/O lists, then each asset-gamedata class in node+0x570
    (through `g_pToolFramework2` vf 0x2f0), then the extra class at node+0x1788.
  - The base `CMapEntityIONode` (and instances, prefabs) return null / 0 / `{3,-1}` (0x18080d7c0).
  - The I/O pane holds kind-1/2 handles for **procedural** rows (I/O from asset gamedata). Those
    rows show "Load Source Asset in Associated Editor".
  - AddConnection returns `{0, index}`.
  - Accessors 0x18099f7a0 / 0x1809a0230 / 0x1809a0340 / 0x18099f9f0 / 0x1809a04e0.
- Clipboard LoadKV3 (0x1802072d0): every member is optional. A missing one is read from the
  null KV (0x182738680), so it becomes 0 / false / "", **not** the ctor defaults [D 2026-12-11: the static
  initializer 0x18006c7d0 sets the null KV's word to (w & 0x7ffffc0002) | 0x2405, type (w >> 2) & 0xf = 1 (null); the
  converters' type-1 branches give "" (0x1813edba0, no text), 0 (timesToFire 0x1802163a0, ioTargetType 0x180215940),
  0.0 (delay 0x180216690) and false (0x1813efd40 → 0x180655840 jump-table entry 0x1806558c8 `xor eax,eax`);
  m_paramMap copies the null KV (0x1813ec180). Port `io-clipboard.ts` matched; test `io-clipboard.test.ts`].
- Name fixup details (0x180984e90, D):
  - The prefix format is `"%s%s"`.
  - `EntityIO_IsFixupableName` 0x180989f40: non-empty, the first character is not `! * ? @`, and
    (when asked) not an FGD class name.
  - The param is prefixed only when it equals (case-blind) a name in the renamed set, by
    0x1809a0c90. String values inside m_paramMap get the same treatment.
  - The warning fires when the target input's I/O type is not 6 (target_destination).
- **Validation** (Check for Problems, `CMapCheck_InvalidOutputs` 0x180bbb8a0, issue vtable
  0x1817fc4a0; D, details read 2026-12-11 in 0x180aaa530: table records all carry 0..4, so the five names pass with no
  input check; port `map-check/map-check-outputs.ts`, test `map-check-outputs.test.ts`):
  - A target is OK when it matches (case-blind) a special name in 0x1821e1240: `!self`,
    `!activator`, `!caller`, `!player`, `!game_mode` (0x24-byte records, index at +0x20 = 0..4).
    `!self` from a CMapPrefab source is OK only when 0x18099a0c0 holds (next bullet).
  - **`!self` permission** `EntityIO_IsSelfTargetAllowed(source)` (0x180aaac10, D). It is true for
    a null source and for any source that is not a `CMapPrefab` (vf 0x770 IsKindOf). For a prefab
    it returns `CMapPrefab_AllowsSelfTarget` (0x18099a0c0), which is true only when all of these
    hold:
    1. the FGD has a class `point_prefab`;
    2. the prefab's `targetName` (vf 0x7e0) is non-empty;
    3. its resolved target (CMapInstance +0x550, read by 0x18098f1e0 without resolving) is a
       world (vf 0x100 IsWorld), i.e. the target map is loaded;
    4. **`prefabRuntimeEntity`** (+0x584) is set.
    The prefab bools sit at +0x580 fixupEntityNames, +0x581 useTargetNameAsPrefix,
    +0x582 loadIfNested, +0x583 loadAtRuntime, +0x584 prefabRuntimeEntity. They are known from
    their GetSet setters: 0x18099bef0, 0x18099c380, 0x18099bf60, 0x18099bf00, 0x18099bfd0. The
    ctor sets the first four to 1, 0, 1, 0.
  - The source must have the output (vf 0x840). Otherwise the target is looked up by name among the **visible** nodes (0x180aa9a90
    with bVisibleOnly 1; class names are not looked up; MAP_CHECK.md "Where names are looked up"). Not found means invalid.
  - Every matching entity must have the input (node vf 0x830 FindInput). Any miss means invalid.
  - The message is `Output connection "%s" to the input "%s" of entity "%s" is invalid.`
    (0x180bba860). The fix deletes the connection.
- **Missing target** (`CMapCheck_MissingTargets` 0x180bbc9c0, issue vtable 0x1817fbfb8, D):
  - Keys checked:
    - with no GD class, only key `target`, with class names not allowed;
    - otherwise every FGD variable of type 1 `target_destination` or 2 `target_name_or_class`,
      with class names allowed.
  - A key is reported when its value is non-empty, is not a special name
    (`EntityIO_GetSpecialTargetIndex` 0x180aab7f0), and `CEntityIOGraph::NameExists` (0x180aa9d00)
    is false. NameExists is true when the value matches any of:
    - the targetname index, case-blind (0x180aa8e10);
    - name set +0x50;
    - the class-name set +0x70, when allowed;
    - with `*` or `?`: `V_CompareNameWithWildcards` against any IO node targetname (0x180aa8f60).
  - Title `Invalid Target`, message `Invalid target: key "%s" is set to value "%s".` (0x180bba2b0).
  - Fix (0x180bba2f0): undo mark, then `SetKeyValue(key, "")`. The key stays, with an empty value.
- **Live I/O pane highlighting** (D; owning widget classes I):
  - Output rows (`UpdateRowIcons` 0x180211a20, validity 0x1802130d0). A row is broken unless,
    for every handle:
    - every source has the output (`EntityIO_AllNodesHaveOutput` 0x180aab2a0, vf 0x840);
    - for kind 2: the source name resolves;
    - otherwise: the target resolves (`IsTargetResolvable` 0x180aab730: `!self` only when
      allowed, other special names OK, else name lookup);
    - and every resolved target has the input (`TargetHasInput` 0x180aaac50;
      `FindEntitiesByName` 0x180aa9660 matches exact case-blind or wildcard).
    - **No parameter-type check.**
  - Output icons:
    - broken `eio_output_link_broken.png`, procedural `eio_output_link_procedural.png`, else
      `eio_output_link.png`; `_mixed` variants with 2+ selected;
    - columns 1 and 3 are drawn yellow (200,200,0) when the matched output / input has origin 2;
    - tab icon `eio_output_empty/_broken/.png`.
  - Input rows (0x180203d80): valid iff the input exists on the target (0x180aab920) and the
    output on the source (0x180aab330). Icons `eio_input_link{,_broken,_procedural}{,_mixed}`,
    tab icon `eio_input{,_broken,_empty}`.
- `DmePlugList` (0x180984370, D): parallel arrays `names`, `dataTypes`, `plugTypes`, `descriptions`
  — the user-defined inputs/outputs of relay / prefab interface entities (events
  EventPlugAddedToNode_t, EventPlugRenamed_t, EventPlugTypeChanged_t …).
- Name fixup `CMapEntityIONode::ApplyNameFixup` (vf157, 0x180984e90, D): prefix the targetname and
  each connection's target and parameter unless empty, starting with `! * ? @`, or equal to an FGD
  class name; warns when a parameter matching an entity name is sent to an input not typed as a
  target. RC rule identical.
- Output widget `CQHammerEntityOutputWidget` (context `EntityOutputWidget`): SelectTargets,
  CreateNew, Copy, Paste, Delete, MakeRelay. `Cmd_MakeRelay` (0x18020d6c0, D): prompts
  "Name for the relay:" with default `relay_<sourcename>_<output>` (lower-cased output, `relay_`
  when the source has no name); creates `logic_relay`, moves the selected connections onto it as
  `OnTrigger` outputs, adds `<output> → relay.Trigger` to the source; one undo `Make Relay`.
- Clipboard/KV3 form of a connection (0x1809a0510, D fields, owner I): sourceEntity, output,
  targetEntity, input, param, ioTargetType (enum), delay, timesToFire, relayConnection.

---

## 5. ToolAttr reflection and the property editor

### 5.1 What a ToolAttr is (D, 0x180861b20)

A ToolAttr is a **static object per (class, property)**, lazily built under `_Init_thread_header`,
vtable from `CConcreteToolAttr<T, Owner>` / `CConcreteToolAttrGetSet` / `...GetForModify`:

| off | field |
|---|---|
| +0x00 | vtable (52 slots for concrete attrs) |
| +0x08 | attribute name (`origin`) |
| +0x10 | owner class name (`CMapNode`) |
| +0x18 | help context (`hammer_embedded_properties`) |
| +0x20 | help id `EmbeddedProperty.<Class>.<name>` (or `Attribute.%s.%s`) |
| +0x30 / +0x38 | group (`Transform`) / display name (`Origin`) |
| +0x58 | sort priority (100) |
| +0x60 | KV3 metadata table (`SetMetadataBool/Int/String` 0x18140c970/ca80/cb80) |
| +0xd0 / +0xe0 | getter / setter callbacks (member-function thunks) |

Metadata keys used: `affects_children`, `allow_linking` (map-variable linkable), `fgd_type`
(GDIVType for editor choice, e.g. origin = 0x24 world_point, angles = 0x25 world_angle),
`serialization_name`, `serialization_disabled`, `participates_in_undo`, `readonly`, `hidden`,
`sort_priority`, `suppressed_field`, `autoexpand_self(_class)`, `no_help_info`,
`override_help_context_name`, `override_help_id`, `override_description`, `default_color`,
`choice_name`, `suggestion_name`, `icon`, `required` (S, used by CStringFGDToolAttr code).

Each node class's vf29 (`GetToolAttrs`) calls `CMapNode::AddBaseToolAttrs` (0x180861b20) and
then its own builder, appending pointers to a CUtlVector. CMapEntity/CMapGameDataNode have **no
static attrs** beyond the base: their keyvalues are wrapped dynamically by `CStringFGDToolAttr`
objects from a pool (`CMapGameDataNode::BuildGameDataToolAttrs` 0x180835170, D): one per FGD
variable of the class, plus one per extra attribute on `entity_properties` not in the FGD. KV3
typed keys use `CKV3FGDToolAttr`.

The editor widget is chosen by a spec string (`CStringFGDToolAttr::GetEditorWidgetSpec`, vf44,
0x180a99d00, D): target types 1–3 → `HammerEntityPicker()`, sound → `SoundPicker()`, filterclass →
`HammerEntityPicker( filterclass )`, instance_file → `AssetBrowse( vmap )`, node_id →
`HammerObjectPicker( [%s] )`, node_id_List → `HammerObjectPicker( list:[%s] )`, text_block →
`TextBlock()`, materialgroup → `ModelMaterialGroupName()`, collision_property →
`CollisionPropertyPicker()`, surface_properties → `SurfacePropPicker()`, curve → `CurveEditor()`,
panorama_* → `Panorama{Image,Layout,Style,Video}()`, animgraph → `AnimgraphPicker()`,
animgraph2_identifier → `ModelAnimGraph2Identifier()`, animgraph2_clip/graph →
`AssetBrowse( vnmclip|vnmgraph )`. `CMapGameDataNode::GetKeyChoicesSpec` (0x18083f6b0, D):
resource → `AssetBrowse( <kind>[, *initialFilterString=<meta initial_filter_string>] )`,
bodygroup/modelstate/lod choices → `Hammer{BodyGroup,ModelState,LODLevel}Choices( <model key> )`,
vdata_choice/subclass_choice → `VDataChoice( <file>[!<field>] )`.

### 5.1a `IBaseToolAttr` slots (vtable 0x1816b7678, 51 slots; D)

How these were settled:
- The default bodies come from `CBaseToolAttr` (0x1816b7818).
- The overrides are `CStringFGDToolAttr` (0x1817bfdb8), `CKV3FGDToolAttr` (0x181a4ab00) and
  `CMapSmartPropParameter` (0x181786ea0).
- The callers are `CToolAttrPropertyDomain` (§5.3) and `CMapNode::GetAttrValueString` 0x1808643f0.
- Every non-trivial slot takes a 0x28-byte **context**:
  - +0x00 IToolAttrNotifyRoot* (CMapNode+0xf0)
  - +0x08 class name (`"CMapNode"`)
  - +0x10 type hash 0x1f736449
  - +0x18 node*
  - +0x20 IToolAttr_Table* (the root, CMapNode+0xe8)

| slot | meaning | CBaseToolAttr default |
|---|---|---|
| 0 | destructor | |
| 1 | GetName | +0x08 |
| 2 / 3 / 4 | owner class name / help context / help id (static) | +0x10 / +0x18 / +0x20 |
| 5 | GetValueType (enum below) | pure |
| 6 | GetEditKind (enum below) | int +0x28 |
| 7 | GetSubtype (resource kind, vdata file …) | +0x48 |
| 8 | GetMetadata (KV3 table) | +0x60 |
| 9 | GetValueInterface → IToolAttr_Value* | null |
| 10 | GetArrayInterface (IToolAttr_Array) | null |
| 11 | GetChildTable (nested root for struct/element attrs; used by domain 6/12) | IBase vf11 |
| 12 | GetKV3Interface (IToolAttr_KV3) | null |
| 14 | GetMapInterface (IToolAttr_Map) | null |
| 13, 15, 23, 35, 43, 45, 46, 49 | not used by the property domain; base returns 0 or false | |
| 16 | IsEditable | true |
| 17 | IsHidden | byte +0x55 |
| 18 | IsSuppressed (row not shown at all) | byte +0x54 |
| 19 | GetDisplayName(ctx, out) | copies +0x38, IBase falls back to GetName |
| 20 | GetAutoExpand (int, ==1 → expanded) | int +0x50 |
| 21 | GetGroup | +0x30 |
| 22 | GetHelpInfo(outContext, outId) | CBase vf22 |
| 24 | GetDescription(ctx, out) | copies +0x40 |
| 25 | GetSortPriority | int +0x58 |
| 26 | IsRequired | byte +0x5c |
| 27 | IsImportant | false |
| 28 | ParticipatesInUndo | byte +0x56 |
| 29 | IsRemovable(ctx, &out) (`remove_attr` allowed) | *out = 0, false |
| 30 | RemoveValue (`remove_attr`) | false |
| 31 | GetInheritState (0 none, 1 overriding a base node, 2 inherited) | 0 |
| 32 | SetOverride(ctx, bOverride) (`override_attr` / `inherit_attr`) | no-op |
| 33 | IsDefault(ctx, &outModified) | *out = 0, false |
| 34 | ResetToDefault (`reset_attr`) | false |
| 36 | CopyValue(srcRoot, dstRoot) | false |
| 37 | GetCommands(ctx, outButtons) (0x60 per button: name, tooltip, icon, …) | no-op |
| 38 / 39 | ExecuteCommand(ctx, name) / with arguments | 0 = not handled |
| 40 | GetDefaultColor | false |
| 41 | GetIcon | CBase vf41 |
| 42 | IsValueEmpty | false |
| 44 | GetEditorWidgetSpec | IBase vf44 |
| 47 / 48 | MarkRebuildOnChange / NeedsRebuildOnChange | byte +0x57 |
| 50 | HandleEditContextQuery(ctx, query) | no-op |

`IToolAttr_Value` (5 slots, vtable at object +8; D for the CStringFGD and SmartPropParameter
versions):

| slot | meaning |
|---|---|
| 0 | SetValueString(ctx, const char*, mode) |
| 1 | GetValueString(ctx, CUtlString&) |
| 2 | GetChoices(ctx, vector of 0x30 items: value, caption, 2 more strings) |
| 3 | GetIntRange |
| 4 | GetFloatRange |

Slots 3 and 4 return `{min, max, biased, step}` or null.

**ToolAttr value type** (slot 5; D from the CStringFGD switch, the domain mapping and the smart
prop table):

| value | type | | value | type |
|---|---|---|---|---|
| 0 | bool | | 10 | color + alpha |
| 1 | int | | 11 | string |
| 2 | int | | 12 | flag choices |
| 3 | float | | 13 | array |
| 4 | vector3 | | 14 | struct |
| 5 | vector2 | | 15 | map |
| 6 | vector4 | | 16 | KV3 / curve |
| 7 | qangle | | 19 | flags / tag list |
| 8 | transform | | -1 | unsupported |
| 9 | color (rgb) | | | |

Value 2 maps like int; which source type produces it was not seen.

**Edit kind** (slot 6):

| value | meaning |
|---|---|
| 0 | plain |
| 1 | ranged (slider) |
| 2 | world gizmo (world_point/angle/transform) |
| 3 | choices |
| 4 | suggestions (editable combo) |
| 7 | sound |
| 8 | vdata choice |
| 9 | resource |

**Change notification** (D):
- Every mutating slot is bracketed by `ToolAttr_BeginChangeNotify` (0x18140ced0) and
  `ToolAttr_EndChangeNotify` (0x18140be30).
- They keep a global nesting count per (root, attr).
- On the outermost begin they call `ctx[0]->vf0`, and on the matching end `ctx[0]->vf1`:
  `IToolAttrNotifyRoot` pre/post change, which are CMapNode 0x180856500 / 0x180856570.

### 5.2 Static attribute names per class (D, extracted from each builder; may miss attrs registered with another code shape, e.g. `smartPropFilename`)

| class | builder | attributes |
|---|---|---|
| CMapNode (all) | 0x180861b20 | origin, angles, scales, uniformScale, transform locked (`transformLocked`), transformPin, force hidden, editor only, customVisGroup, randomSeed |
| CMapPath | 0x180819240 | interpolationType, closedLoop, particleSnapshotSpacing |
| CMapPathNode | 0x1808250a0 | inTangent, outTangent, inTangentType, outTangentType (Weighted/Unweighted) |
| CMapCable | +0x180a0e6d0 | (path attrs) tintColor, lightingOriginName, numSides, tessellationSpacing, radius, textureOrientation |
| CMapMeshBase | 0x1808f4b50 | disableShadows, bakelighting, cubeMapName, emissiveLightingEnabled, steamaudioGeometryMode … (all of them: ENTITY_UI.md §3.4, `lib/vmap/mesh-props.ts`) |
| CMapMesh | +0x1809b1450 | name, rendercolor, renderAmt, physicsType, physicsCollisionProperty, physicsSimplificationOverride |
| CMapStaticOverlay | +0x180904a40 | renderOrder, disabledInLowQuality, lightingOriginName, useBaseNormals, projectionFar, MaterialAdjustmentParamsStruct, projectOnBackFaces, backFacingAngle, projectionMode, Projection Targets |
| CMapTileMesh | +0x1809fee80 | tintColor, Not a Vis Contributor, Tile height scale |
| CMapWorld | 0x18092c840 | Fixup Entity Names By Default, Map Type |
| CMapInstance | 0x18098e960 | tintColor, visexclude |
| CMapPrefab | +0x180998460 | Map File, targetName, fixupEntityNames, useTargetNameAsPrefix, loadIfNested, prefabRuntimeEntity, loadAtRuntime |
| CMapSmartProp | 0x1809ce380 | rendercolor, evaluationLocked, shapeReferences, disableShadows (+ smartPropFilename, S) |
| CMapGroup | 0x1809ec690 | name, deformationMode |
| CMapDeformer / Lattice / Simple | 0x1809dccc0 / 0x180a2c010 / 0x180a30220 | size; flipFaces, numSegments, numDivisionsY/Z, interpolationMode; bendAxis, bendAngle, bendPoint, bendRadius |
| CImagePlaneNode | 0x1809ef930 | Image, Opacity |

`customVisGroup` (Custom Vis Group, group Visibility, no `allow_linking`, no suppressor; get 0x1808642b0, set 0x18086a920)
is edited by HammerCustomVisGroupPicker (CQAttributeEditor_CustomVisGroup, main vtable 0x181e04f50; bind vf51 0x1801a72f0,
read vf52 0x1801a74f0, write vf53 0x1801a75d0): an editable combo box of the document's auto vis groups under "Custom
Groups/" that hold a node, themselves or in a group below, by strcmp (0x1801a6f90). Port: `entities/custom-vis-group.ts`.

### 5.3 Property domains

`IPropertyEditDomain` (31 slots) ← `CToolAttrPropertyDomain` (33, vtable 0x181a48ab8) ←
`CHammerSessionPropertyDomain` (0x181e0e600) ← `CHammerObjectPropertyDomain` (0x181e0e710). The
domain adapts a set of ToolAttr roots (the selection) to propertyeditor.dll
(`PropertyEditorSystem_001`, global 0x182737c38).

**Property paths.** The property editor addresses a row by a 0x30-byte path: the 0x28 context of
§5.1a plus the `IBaseToolAttr*`. Most slots take `(path, elementIndex)`, and
`PropertyPath_ResolveAttr` (0x1814a1040) steps into array element `elementIndex`.

**Domain object** (0x38):
- +0x08 modification listener: vf0 begin, vf1 end, vf2 attr-changed.
- +0x10 rebuild-needed flag.
- +0x12 read-only flag.
- The Hammer object domain adds +0x38 (session-side object) and +0x48 (a "colour edit in
  progress" flag).

**Slots** (D from the decompile of every `CToolAttrPropertyDomain` slot; propertyeditor.dll
confirms slots 8, 18 and 30 by its own call sites):

| slot | address | meaning |
|---|---|---|
| 0 | 0x18149d5a0 | destructor; unregisters from g_pPropertyEditorSystem (vf 0xb0) |
| 1 | 0x18149f450 | GetRootDisplayLabel(path, CUtlString& out) → root IToolAttr_Table vf3. Survey of every table vtable (D): CMapNode and all plain nodes return false; CKV3FGDToolAttr struct tables (0x1814c2120) return the struct's GD class friendly name (+0x20) else its name (+0x18); `CDefaultToolAttrTableForStruct<T>` call a per-struct callback |
| 2 | 0x18149f430 | IsPathStale (`!ToolAttrContext_IsValid` 0x18140c490) |
| 3 | 0x18149f4d0 | GetRootString: root table vf4 → string. In hammer.dll every table vtable uses the default 0x18009f710 = "" (D, survey), so it is always "" |
| 4 | 0x1814a1660 | GetChildProperties(path, out): root vf0 enumerates attrs. It drops attrs whose slot 18 IsSuppressed is true or that domain slot 31 rejects, and appends {ctx, attr} |
| 5 | 0x18149eca0 | GetPropertyType: ToolAttr value type → editor type. bool 0→3, int 1/2→1, float 3→2, vec3 4→9, vec2 5→8, vec4 6→10, qangle 7→11, transform 8→12, color 9→6, color+alpha 10→7, string 11→4, 12→16, 14→14, 15→15, 17→13, 19→17, else 0. An array uses its first element's type |
| 6 | 0x18149db60 | GetPropertyInfo(path, eval, out) — details below the table |
| 7 | 0x18149eef0 | BeginModification(paths, count, name, mode, bUndo) → listener vf0 |
| 8 | 0x18149f570 | EndModification(mode) → listener vf1 |
| 9 | 0x1814a1140 | SetValueString(path, idx, value, mode) — details below the table |
| 10 | 0x18149f9e0 | GetValueString(path, idx, out) → Value slot 1, or `<UNKNOWN>` |
| 11 | 0x18149fb60 | GetValueDisplayString. A vdata choice → `GetVDataChoiceFriendlyNameForValue`. Otherwise the caption of the Value slot-2 choice whose value equals the current string (case-sensitive), else the value |
| 12 | 0x18149fa90 | GetChildRootPath (attr slot 11 → nested root context) |
| 13 | 0x18149ff00 | GetChoices (array slot 5, else Value slot 2) |
| 14 | 0x18149d600 | ArrayOperation(path, idx, op, a, b) — details below the table |
| 15 / 16 | 0x18149f8a0 / 0x1814a0f80 | GetArrayElementPath / GetArrayCount |
| 17 | 0x18149f5a0 | ExecuteAttrCommand(name, paths) — details below the table |
| 18 / 19 / 20 | 0x180165260 / 0x1814a1450 / 0x1814a0df0 | IsEditorRebuildNeeded / SetRebuildNeeded / ClearRebuildNeeded (+0x10) |
| 21 | 0x1814a0b10 | GetHelp: root vf1 (help context, id) and root vf2, then the help system vf 0xd8 |
| 22 / 23 / 24 | 0x18149ec40 / 0x1814a12a0 / 0x18149fe40 | HasKV3Value / SetKV3Value (KV3 slot 1 get-for-modify, copy, slot 2 commit, rebuild check) / GetKV3Value |
| 25 | 0x1814a0ca0 | GetOrAddMapEntryPath (map slot 1) |
| 26 | 0x18149db10 | CopyRootContext |
| 27 | 0x1800969c0 | identity (returns its argument) |
| 28 | 0x1814a0e00 | HandleEditContextQuery: attr slot 50, else root vf10 |
| 29 | 0x1814a0ed0 | HandleDomainQuery (answers with name `CToolAttrPropertyDomain`) |
| 30 | 0x1801d9ae0 | IsReadOnly (+0x12; propertyeditor shows `[READ-ONLY]`) |
| 31 / 32 | 0x18009db60 | false: the attr filter hook for slot 4, and a flag read into info+0x73 |

Details of the larger slots:

- **6 GetPropertyInfo.** It fills, in this order:
  - name (attr slot 1);
  - suppressed: slot 18, or a true KV3 `suppress_expr` evaluated by 0x1814fa310. A suppressed row
    stops here;
  - type (domain slot 5), display name (19) and group (21);
  - expanded (20 == 1);
  - read-only: !slot 16, or `readonly_expr`, or `propattr_force_readonly`;
  - hidden (17), sort priority (25), important (27), undo (28), required (26);
  - `propattr_flatten_into_parent_row` / `_stretch_factor` / `_include_label`;
  - array limits from the array interface chain;
  - override/inherit overlay button from slot 31: 1 → `inherit_attr` "This value is overriding a
    base node.", 2 → `override_attr` "This value is currently inherited from a base node." plus
    read-only;
  - non-default marker (slot 33).
- **14 ArrayOperation** (D):
  - **op 0 InsertElement** (0x18149d780):
    - a plain array (array vf11 ≠ 2) calls array vf2 `Insert(ctx, a)`;
    - a polymorphic array (vf11 == 2) gets the allowed item types (array vf9, 0x38-byte entries
      with name +0x10 and display +0x20) and shows a `New Item Type` picker
      (`CQRichItemListPickerDialog`; beeps when the list is empty), then calls array vf10
      `InsertOfType(ctx, a, type)`.
  - **op 1 RemoveElements(start, count)**: array vf3; the KV3 version is
    `CKeyValues3Array::RemoveMultiple`.
  - **op 2 SwapElements(a, b)**: `IToolAttr_Array` vf4. It is a **swap**, not a move (D):
    - the KV3 version (`CKV3FGDToolAttr`, 0x1814c0b40) calls `KV3Array_SwapElements`
      0x1813eb180(arr, a, b). That exchanges the two element pointers, and only when the value is
      an array and 0 ≤ a, b < count; otherwise it does nothing. Then the attr is re-stored;
    - the `CUtlVector` versions swap the two slots the same way (e.g. 0x1809a9470, shared by the
      CUtlString-vector attrs).
- **9 SetValueString.** Calls Value slot 0. Then, if attr slot 48 NeedsRebuildOnChange, it sets
  the rebuild flag and calls listener vf2.
- **17 ExecuteAttrCommand.** Each path gets:
  - `remove_attr` → slot 30, then rebuild;
  - `reset_attr` → slot 34, rebuild, and listener vf2 if slot 48;
  - `override_attr` → slot 32(1), `inherit_attr` → slot 32(0);
  - `alert_attr` → nothing;
  - anything else → slot 38 or 39. A result other than 1 gives `ToolAttr command '%s' failed.`
    and a beep. `optional_toggle_cmd` rebuilds.

Modification modes (propertyeditor strings `ONE_SHOT`, `BEGIN_INCREMENTAL`, `INCREMENTAL`,
`END_INCREMENTAL`): 0, 1, 2 and 3. The numbering is inferred from the Hammer overrides: undo opens
for mode < 2 and closes for modes 0 and 3.

`CHammerObjectPropertyDomain` overrides (D):
- **6 GetPropertyInfo (0x180157d60, D).** Runs the base, then:
  1. **Spec fallback.** When the info has no editor spec, `GetAttrFgdFullType` (0x180866e60)
     derives a GDIVType for any ToolAttr, static node attrs included:
     - metadata `fgd_type`, else
     - the value type through table 0x181766d10, refined by edit kind: 2 → world_angle /
       world_point / world_transform, 3 → choices, 4 → suggestions, 6 → text_block, 7 → sound,
       8 → vdata_choice, 9 → resource.

     `ApplySpecForFgdType` (0x180157760) then sets the same spec strings as
     `GetEditorWidgetSpec`: target types → `HammerEntityPicker()`, sound → `SoundPicker()`,
     filterclass, `AssetBrowse( vmap )`, `HammerObjectPicker( %s )`, …
  2. **Select Locator.** A world-gizmo attr (edit kind 2) whose node has a locator
     (0x1801579e0) gets the button `map_variable_select_node` "Select Locator"
     (`displacement_tool_move(_activated).png`).
  3. **Map-variable buttons** (`AddMapVariableButtons` 0x180157560), using the linked variable
     from 0x180a8bc90. With node vf 0x790 true (node supports map variables) and the attr's
     `allow_linking`:
     - **linked**: button `map_variable_link_break` "Break Map Variable Link"
       (`break_property_link.png`, row colour 0xff3c91e1). The row is made read-only (info+0x74 = 1,
       +0x71 = 0), its `reset_attr` button is removed, the type is set to string (4) and the spec
       to `HammerEditLinkedProperty()`;
     - **not linked**: `map_variable_link_create` "Create Map Variable Link"
       (`create_property_link.png`).
  4. **Linked but not linkable**: `map_variable_link_break` with
     `property_linked_but_not_allowed.png`, colour 0xff5051ff, tooltip "Broken: Property is
     linked to map variable but the property is not supposed to be linkable. Click to break
     link.", plus the same string type and spec.
  5. Every map-variable case first inserts `show_map_variables` "Show All Map Variables" at
     button index 0.
- **7 BeginModification (0x1801583a0).**
  - If any edited attr is a colour (value type 9 or 10), it suspends a Hammer setting through
    0x18084c060(0) and remembers that in +0x48.
  - If bUndo and mode < 2: `UndoRecordStateWithDesc(session, "Change: <name>")`.
- **8 EndModification (0x180158550).** For mode 0 or 3: closes the undo state, refreshes the
  edited nodes (node vf 0x80), and restores the suspended setting.
- **9 SetValueString (0x1801586d0).** Per root node:
  1. If the attr is linked to a map variable (0x180a8bc90 returns the variable), it writes the
     **variable** instead (0x180a8a950).
  2. Otherwise it compares the new string with the current one, after `FixSlashes('/')` on the
     current one. The compare is case-sensitive.
  3. Mode 2 (incremental) calls 0x180867230 (live preview, no undo element).
  4. Modes 0, 1 and 3 mark the node for undo (`CUndoManager_MarkElement(node+200,
     affects_children)`) when the value changed (mode 1 marks always).
  5. Finally it calls Value slot 0 unless the mode is incremental and nothing changed.
- **14 ArrayOperation (0x180159dd0).** Marks undo, then the base.
- **17 ExecuteAttrCommand (0x180158b80, D).** This replaces the base. For every path it collects
  the node, the map-variable target key (0x180866d90) and the display name (attr slot 19), then
  each command opens its own undo:
  - `map_variable_link_create`:
    1. groups the paths by key;
    2. a picker (0x180228840) on the world's variable set chooses or creates a variable;
    3. undo `Connect key '%s' to new variable '%s'` (new) or `Connect key '%s' to '%s'`;
    4. links with 0x180227c70.
  - `map_variable_link_break`: undo `Disconnect variable from to key '%s'` (sic). Each node is
    marked, then unlinked (0x180a8ad60).
  - `show_map_variables`: opens the Map Properties window at its Map Variables tab: 0x1801593b9 does what Cmd_ShowMapVariablesPopup 0x1801277a0 does (window+0x5f8: setCurrentWidget(+0x98), show, raise) [D 2026-12-23].
  - `map_variable_select_node`: undo `Select locator for '%s'`, selects the locator nodes
    (0x1808a3050).
  - `remove_key`: on nodes that are `CMapGameDataNode` (vf 0x770 IsA) and have the key
    (0x1808372f0). Undo `Remove key '%s'`, mark, remove.
  - `remove_attr`: undo `Remove attribute '%s'`, mark, attr slot 30, rebuild.
  - `reset_attr`: undo `Reset '%s' to default`, mark, attr slot 34, then the property-editor
    refresh (g_pPropertyEditorSystem vf 0x68).
  - Anything else:
    - a registered attr command (0x1809f11f0, from `attr_custom_commands`) supplies its own undo
      text (provider vf3), then undo, mark and execute (vf2);
    - otherwise attr slot 38 per path, with `ToolAttr command '%s' failed.` on failure.
- **28 (0x180158a30).** Answers edit-context queries with "tools code" / "Hammer" and the map
  path.

Multi-selection: one domain over N roots, each value applied per root inside one undo (I beyond
the per-root loop).
`CQHammerObjectPropertyPopup` / `...Pane` / `...DockWidget` host it (`TogglePropertiesPopup`,
`ObjectProperties`).

### 5.4 FGD keyvalues as ToolAttrs: `CStringFGDToolAttr` (D)

**Rows.** `CMapGameDataNode::BuildGameDataToolAttrs` (0x180835170) takes the class's row list
from a per-class cache.
- The cache is `g_GameDataClassVarListCache` 0x1821deee0, looked up with 0x18083a0e0 and built by
  `CGameDataClassVarList::Build` (0x180841b40).
- It creates one pooled attr per row: `CStringFGDToolAttrPool::GetForVariable` 0x180a98fd0, pool
  0x1821def60, keyed by (GDclass, GDvar, row).
- Rows are deduplicated by row name, case-blind.
- Then it adds one attr per extra `entity_properties` key that has no row (0x180a98b30, flag
  +0x28 = 1).

`Build` emits rows in FGD variable order:
- **plain variable**:
  - one row, type -1 (use the variable's own type);
  - metadata `allow_linking = true` and `fgd_type = <GDIVType>`;
  - a kv3 variable whose `asset_specific_keys_source` names a variable with
    `asset_specific_keys_destination` gets no row.
- **flags**:
  - **no row for the key itself**. One bool row per item, named `"<key>#<i>"` (`%s#%i`, i = item
    index);
  - display name = item caption, group = the key name, `allow_linking = false`.
- **tag_list / tag_list_dynamic**:
  - one bool row per item, `"<key>#<tag>"`, display = tag, group = long name,
    `allow_linking = false`;
  - tag_list_dynamic also gets one row per custom tag registered for the class;
  - tag_list_dynamic also gets the string row `"<key>#ATTR_NAME__ADD_CUSTOM_TAG"`, display
    `Add Custom Tag...`, with `allow_linking` and `participates_in_undo` false.

**Object** (0xe0; ctor 0x180a970c0, Init 0x180a9a180):

| off | field |
|---|---|
| +0x10 | provider (`CToolAttrStringFGDProvider<CMapGameDataNode>`, object 0x1821defb0, vtable 0x181761b78) |
| +0x18 | name: the row name, else the GDvar name |
| +0x28 | extra-key flag |
| +0x30 / +0x38 | GDclass* / GDinputvariable* |
| +0x40 | row record: type override {int, nested vector, subtype string +0x60}, +0x68 name, +0x70 display name, +0x78 description, +0x80 group, +0x88 KV3 metadata |
| +0xa0 | int range: min +0xa0, max +0xa4, biased +0xa8, step +0xac |
| +0xb0 | float range: min +0xb0, max +0xb4, biased +0xb8, step +0xbc |
| +0xc0 | rebuild-on-change flag |
| +0xc8 | merged metadata |

The ranges come from GDvar metadata `min`, `max`, `step`, `biased` (0x1806b10e0..0x1806b1130).

The **effective type** (`GetEffectiveType` 0x180a99900, D) works in this order:
1. The row's override type (+0x40) is used when it is not -1 **and** either
   `GDType_TakesSubtype(type)` (0x1806b0910) is false or the row has a non-empty subtype.
   `GDType_TakesSubtype` returns the low byte of the `g_GDVariableTypeTable` flag field (+0x14),
   which is 1 for types taking `:subtype`.
2. Otherwise the GDvar full type.
3. With no GDvar: string (5).

Slots 5, 6 and 7 read it. Flag and tag rows (boolean) and the custom-tag row (string) take no
subtype, so their override always applies.

**Slot behaviour** (§5.1a numbering). Lookups check row metadata first, then GDvar metadata.

| slot | behaviour |
|---|---|
| 5 GetValueType | outer type: angle, world_angle → 7; integer, intchoices, node_dest, node_id, lod_level → 1; float, floatchoices → 3; flags, tag_list(_dynamic) → 19; color255 → 9; color255alpha → 10; vector, vecline, world_point, local_point → 4; transform, world_transform → 8; boolean → 0; curve, kv3 → 16; array → 13; struct → 14; flagchoices → 12; stringmap, intmap → 15; vector2d → 5; vector4d → 6; everything else → 11 string. So a flag row (`#i`, type boolean) is bool |
| 6 GetEditKind | checked in order: GDvar has `min` and `max` → 1; `choice_name` → 3; `suggestion_name` → 4; then by inner type: choices, intchoices, floatchoices, materialgroup, polymorphic_class, animgraph_enum, animgraph → 3; sound → 7; resource(_name) → 9; world_point/angle/transform → 2; sequence, parentAttachment, suggestions, npc_ability_name → 4; vdata_choice, subclass_choice → 8; else 3 if the provider's dynamic choices or the GD item set is non-empty, otherwise 0 |
| 7 GetSubtype | only for string, resource(_name), vdata_choice, subclass_choice: the row subtype, else the full-type subtype (+0x40 of the GDvar) |
| 8 GetMetadata | row metadata merged over GDvar metadata. An extra key gets row metadata + `allow_linking` |
| 9 | Value interface, unless the outer type is array or struct |
| 16 IsEditable | false when the provider says disabled, or GDvar `readonly` |
| 17 / 18 | provider IsHidden / provider IsSuppressed (always false), or `suppressed_field` |
| 19 / 21 / 24 | display name = row, else long name, else name. Group = row, else GDvar `group`. Description = row, else `override_description`, else GDvar description |
| 20 | `autoexpand_self`, or a struct whose class has metadata `autoexpand_self_class` |
| 22 | help context = `override_help_context_name`, else the class help context (+0xe8). Help id = `override_help_id`, else `Attribute.<declaring class>.<name>`. Suppressed by `no_help_info` |
| 25 / 26 / 27 / 28 | `sort_priority` / `required` / `important` / `participates_in_undo` (default true) |
| 29 | IsRemovable = the extra-key flag. Only keys that are not in the FGD can be removed |
| 30 RemoveValue | provider vf12: sets the key to "", then `RemoveKeyAttribute` (0x18083d3c0, D). That removes **every** case-variant of the key from `entity_properties`, and the key's entry in its child element `ELEM_NAME__ENT_ATTR_TYPES` (0x18083a410, 0x18083c650). It also clears the element cache +0xb0/+0xb8 |
| 33 / 34 | provider IsDefault / ResetToDefault |
| 37 / 38 | provider GetCommands / ExecuteCommand |
| 40 / 41 | `default_color` / `icon` |
| 42 | value == "" |
| 48 | the +0xc0 flag, or provider AffectsOtherAttrs, or type polymorphic_class |

`IToolAttr_Value`:
- slot 0 (0x180a97890) forwards the string untouched to provider Set, bracketed by the change
  notifiers;
- slot 1 (0x180a97450) is provider Get;
- slot 2 (0x180a974e0) gives the provider's dynamic choices, else the `choice_name` /
  `suggestion_name` lists, else the GD item set;
- slots 3 and 4 return the int / float range only when both `min` and `max` exist.

**Provider** (`CToolAttrStringFGDProvider<CMapGameDataNode>`, 13 slots 0x18083de20..0x18083e120).
Each slot gets the node from the context (modifying slots go through `TargetCastForModify`) and
the key from attr slot 1. Names carrying a sub-key are split at the first `#` (0x1814bbc60).

| slot | function | rule |
|---|---|---|
| 0 Get | 0x18083fa60 | see the Get rules below the table |
| 1 Set | 0x1808409e0 | see the Set rules below the table |
| 2 ResetToDefault | 0x180840690 | **writes** the default string with SetKeyValue (it does not remove the key). Flag bit → the item's default. Tag → add if the tag is in the default list, else remove |
| 3 IsDefault | 0x1808400d0 | a disabled row counts as default. Plain: the default string (`GetDefaultValueString`) is compared **case-sensitively** with the stored value; boolean variables compare by `V_StringToBool`. Flag bit: `(default & v) == (cur & v)`. Tag: membership equals default membership. Out-param = "modified" |
| 4 IsDisabled | 0x180840450 | GDvar metadata `enabled { variable = "<key>", value = "x" \| values = [...] }` → disabled unless that key's current value (through its ToolAttr, 0x1808643f0) matches case-blind. `enabled { function, functionParams }` → disabled when node vf271 returns false (`fgd-conditions.ts`, MAP_VARIABLES.md §9) |
| 5 IsHidden | 0x18083ff90 | disabled and `hidden_when_readonly` |
| 6 IsSuppressed | 0x18083e040 | false |
| 7 GetChoices | 0x18083ef00 | the GD item set, or dynamic lists: sequence (empty item + model sequences), parentAttachment (empty item + sorted attachments), materialgroup (model groups), animgraph_enum, animgraph, npc_ability_name |
| 8 GetEditorSpec | 0x18083f6b0 | `GetKeyChoicesSpec` (§5.1) |
| 9 GetCommands | 0x18083f3f0 | `attr_custom_commands` (named command providers), `bindable_command_buttons`, and for the custom-tag row a `tag_list_add_custom` button (icon `new_key.png`) |
| 10 ExecuteCommand | 0x18083eb40 | `tag_list_add_custom`: takes the pending text and replaces ' ' and ',' with '_'. It registers the text as a custom tag for the class (0x180831d70) and clears the pending text. Returns 1 when handled |
| 11 AffectsOtherAttrs | 0x18083fe50 | true when another variable's `enabled.variable` is this key, or its `enabled.function` depends on it (node vf272), or the variable has `asset_specific_keys_destination`. The editor then rebuilds after an edit |
| 12 Remove | 0x18083e120 | SetKeyValue(key, "") and remove the attribute (0x18083d3c0) |

Get rules (provider slot 0):
- With no GD class: the raw string of the case-blind attribute, or "" when absent.
- `key#i` on a flags variable: "1" if item i's value v ≠ 0 and `(GetKeyValueInt(key) & v) == v`,
  else "0". An index out of range gives "0". GetKeyValueInt applies the FGD default for a
  missing key.
- `key#tag` on a tag list: "1"/"0" by case-blind membership in the stored comma list. A missing
  key gives "0".
- `key#ATTR_NAME__ADD_CUSTOM_TAG`: the pending custom-tag text (per key, map at node+0x1800).
- Anything else: the raw stored string, or **""** when absent. No default is substituted, which
  is why SetClass fills every missing key first (§3).

Set rules (provider slot 1):
- Flag rows: `SetSpawnflagBits` (0x18083e720) sets the item bits when the value does not start
  with '0', else clears them. It writes `"%d"` of the new int, only if it changed.
- Tag rows: "0" removes the tag, anything else adds it.
- The custom-tag row stores the pending text.
- Everything else: `SetKeyValue(key, value)` **verbatim**, with no parsing, clamping or
  reformatting.

Tag storage (D):
- The value is one comma-separated string. It is tokenised on `,` (0x1813fbc60 / 0x1813fe380).
- `AddTag` 0x1808321f0 appends `,tag`, or just `tag` when the value is empty. It does this **only
  when the key attribute already exists** and the tag is absent: adding to a missing key is a
  no-op.
- `RemoveTag` 0x18083d4f0 rebuilds the list without the tag (case-blind), dropping empty `,`
  tokens.
- On SetClass, values of a tag_list_dynamic key that are not FGD items are added to the
  variable's item set (0x1806b0010).

**Default strings and number formatting** (`GDinputvariable::GetDefaultString` 0x1806b0b00, D):
- flags: `"%i"` of the OR of the items whose bDefault is set.
- int-storage types (table storage 1):
  - a legacy default writes its int as `"%i"`;
  - otherwise the KV3 default is converted to int: a bool gives 0/1, an int its value, a double is
    truncated, a string goes through `V_StringToInt32`. Then `"%i"`.
- string-storage types: the legacy string verbatim, else `KV3_ValueToString` (0x1813edb90):
  - bool: `true` / `false`;
  - int: `%lld`;
  - uint: `%llu`;
  - double: **`%g`** (6 significant digits, so 1.0 → `1`);
  - string: verbatim;
  - float/int vectors: components joined by one space (`%g` / `%d` / `%u`);
  - other values: `<array: %u elements>` / `<table: %u members>`.
- array or struct storage (-2): the output is left untouched (empty).
- `GetDefaultValueString` (0x1808363f0) adds one rule: a materialgroup default that is not one of
  the model's groups is replaced by the first group.

### 5.5 What the property editor writes (propertyeditor.dll by disassembly, D unless marked)

The interface is string-only, so the stored text is exactly what the widget hands over.
**No widget validates or reformats typed text.** Only sliders, scrubbing, checkboxes, combo boxes,
colour pickers and the flag-choices list generate text.

**Inputs from Hammer** (`GetPropertyInfo`, §5.3):

| field | value |
|---|---|
| info+0x00 | editor type |
| info+0x04 | choice mode: edit kind 3 → 2 choices, 4 → 3 suggestions, 1 → 1 ranged |
| info+0x38..+0x44 | min / max / step / biased |
| info+0x68 | editor spec (attr slot 44) |

- Choice modes 5 and 6 (min only / max only) exist in propertyeditor.dll but Hammer never sets
  them.
- The range comes from Value slot 4 (float) for value types 3..7, or slot 3 (int, stored as int)
  for value type 1.
- Default spec (`IBaseToolAttr::vf44` 0x18140c1e0): metadata `editor`, else by edit kind:
  5 `Gradient()`, 6 `TextBlock()`, 7 `SoundPicker()`, 8 `VDataChoice( <subtype> )`,
  9 `AssetBrowse( <subtype> )`. CStringFGD returns its own spec first (§5.1).

**Widget choice** (`CQPropertyEditor::ChooseAttributeEditorFactory` 0x1800373a0), checked in this
order:
1. Raw-edit-mode toolbar action → **Editbox** for every row.
2. The spec, parsed with `(\w+)(?:\((.*)\))?`, names a registered factory (0x18001e860); group 2
   (trimmed) gives the arguments. Built-in factories sit at 0x180157b88..0x1801580f8; Hammer's
   pickers register the same way.
3. Choice mode 2 or 3 → **ComboBox**.
4. Otherwise by editor type (jump table 0x18003765c):

| editor type | FGD types | widget |
|---|---|---|
| 1 int | integer, node_id, … | **EditWithIntSlider** if ranged, else **Editbox** (int mode) |
| 2 float | float | **EditWithFloatSlider** if ranged, else **Editbox** (float mode) |
| 3 bool | boolean, `key#i` flag rows, tag rows | **Checkbox** |
| 4 / 5 / 14 / 15 / 0 | string and everything else | **Editbox** (text) |
| 6 / 7 | color255 / color255alpha | **Color** / **ColorAlpha** |
| 8 / 9 / 10 | vector2d / vector, vecline, world_point, local_point / vector4d | **EditboxVector2/3/4** |
| 11 | angle, world_angle | **EditboxQAngle** |
| 12 | transform | **EditboxTransform** |
| 13 | — | CommandButton |
| 16 | flagchoices | **Flags** |
| 17 | flags / tag_list as a whole key (never shown, §5.4) | NoEditor |

**Write format per widget:**

| widget | writes | display / parse | commit |
|---|---|---|---|
| Editbox (get 0x180028fe0, set 0x180029040) | line-edit text, UTF-8, **verbatim** | `setText` verbatim; mixed selection → placeholder | typing marks modified (0x1800cd560); Return or focus loss commits ONE_SHOT if modified |
| EditWithIntSlider (0x1800295c0, slider 0x18000a380) | text verbatim. Slider: `v += step/2; v -= v % step` (step > 0, C truncation), written as `QString::number(v,10)` | slider position from `toInt` | text as Editbox; slider as below |
| EditWithFloatSlider (0x180029220, slider 0x18000a060) | text verbatim. Slider value written as **`QString::number(v,'g',6)`** — formula below | slider position from the text (0x180029480) | as int slider |
| Checkbox (0x18000c440 / 0x18000c480) | `"1"` / `"0"` | checked iff the value is exactly `"true"` or `V_atoi ≠ 0`; mixed → partial, `(Mixed values)` | every state change commits |
| ComboBox (0x180026670 / 0x180026740) | the current item's choice **value**; else the item / edit text | selects the item by value, else shows the text in red | always editable; every index change commits |
| Color / ColorAlpha (0x180025020 / 0x180025120) | **`"%d %d %d %d"`** r g b a — **alpha is always written**, also for color255 | `V_sscanf("%d %d %d %d")`, missing → 0, alpha 255 | colour-swatch begin / commit if modified / end |
| EditboxVector2/3/4, QAngle, Transform (write 0x18002b6f0, read 0x18002b9a0) | each component's text **verbatim**, joined by one space | split on `" "`; `Mixed` placeholder | Return or focus loss, if modified |
| Flags (0x18006b990) | checked item values in list order joined `" \| "`, then unknown tokens | 0x18006c590 → 0x18006c030 (below) | on change |

Float slider details:
- Value from position p:
  - biased: `min + (p/1000)² · range`, no snap, no clamp;
  - else: `p · min(10^floor(log10(range/1000)), 1) + min`, snapped `floor((v + step/2)/step)·step`
    when step ≠ 0, then clamped to [min, max].
- Ticks: 1000 when biased, else `ceil(range / that unit)`.

Vector multi-select: an empty component field takes that object's own current component, or
`"0"` when that component is missing.

**Flags editor parse** (`SetValue` 0x18006c590 → tokeniser 0x18006c030, propertyeditor.dll, D).
The editor holds items {+0 value string, +0x20 uint64 bits, +0x30 QStandardItem}, 0x38 bytes
each, count at +0x30.
1. `V_SplitString(text, "|", tokens, bIncludeEmpty = false)`. Empty pieces are dropped *before*
   trimming.
2. Each token is trimmed of `\t \r \n` and space (`CUtlString::Trim`). A token of spaces
   therefore survives as `""`.
3. For each item in list order: the **first** token equal to the item value (`V_stricmp_fast`,
   case-blind) marks the item matched, ORs its bits into a mask and is removed from the tokens.
4. Each item's check state:
   - **Checked** (2) when matched;
   - else **PartiallyChecked** (1) when its bits are non-zero and all contained in the mask;
   - else **Unchecked** (0).
   An item whose state changes counts as a change.
5. The remaining tokens are joined `"%s%s"` with `" | "` between them. That string is kept as the
   unknown-token text (+0x70). It is a change when it differs case-blind from the previous one.
   The extra-tokens widget (+0x78, vf 0x58) is shown when it is non-empty.
6. On any change, 0x18009d3d0 refreshes the editor.
A row that matches no token is unchecked, whatever its default.

**Combo box text and Return** (`CQSmartComboBox`, propertyeditor.dll, D).
- **Setup.** The ctor 0x18005b600 makes the combo editable with insert policy **NoInsert** and
  case-insensitive text matching (+0x44 = 0).
- **Insert mode.** `ComboBox::vf51` (0x180025d90) calls `SetAllowInsert(choice mode == 3)`
  (0x18005be40). For **suggestions** this switches on insert mode (+0x40) and Qt's
  InsertAtBottom; **choices** keep NoInsert.
- **Return/Enter** reaches 0x18005be90 two ways: the combo's own keyPressEvent (vf21
  0x18005c640), and the line edit's `returnPressed` → `OnEditReturnPressed` (0x18005ba60).
  0x18005be90 calls `CommitText(currentText)` (vf47 0x18005bbf0):
  1. If the text equals the current item's caption: nothing changes.
  2. Else if an item's caption matches it case-blind: that item becomes current.
  3. Else **in insert mode** (suggestions): **a new item with that caption and no data (no
     value) is appended** and made current. The empty text counts too. It returns 1.
  4. Else (choices): the line edit is reset to the current item's caption, and it returns 3.
- **Fallbacks for result 3.** Try the completer's current completion, then the first row of the
  filter model (the list filtered by the typed text). If neither matches, the text stays
  reverted.
- After Return the edit keeps focus with all text selected.
- **What gets stored.**
  - Suggestions: Return on new text stores that text. The new value-less item becomes current,
    the index change commits, and the writer falls back to the item text.
  - Choices: Return never adds an item, and unknown text is thrown away.

**Combo browse button** (`CQAttributeEditor_ComboBox`, propertyeditor.dll 20261124, D). The ctor 0x180025910
adds a QToolButton `game:tools/images/common/browse.png`, tooltip "Click to browse choices", after the combo.
vf51 0x180025d90 disables it with the row and hides it for a read-only row or when the spec's KV3 options set
`hide_browse_button`. A click runs `OnBrowseChoices` 0x1800269d0, which opens the shared choice popup
(`CQRichItemListPicker` in a QDialog). The popup, its order, filter and keys are in OVERLAYS_NAV_DETAIL.md §1.8.
On OK the picked caption goes through `CommitText` (vf47), so the combo selects that item and commits its
value. Cancel, Esc and a click outside change nothing. Browser: `components/dialogs/browse-choices.tsx`
(popup) and `rich-item-list.ts` (rules), opened from `PropertyValueEditor.tsx` for every choices row (entity
keys and the static overlay's Projection Mode).

**Validators.** `CQSmartLineEdit::SetNumericMode` (0x180068cd0) installs a QInt/QDoubleValidator
only when **exactly one** of min/max is set. Hammer always sets both or neither, so FGD fields
never get one.

**Middle-drag scrubbing** on numeric editboxes (0x1800696d0 / 0x180069470):
- Writes float with `setNum(v,'g',6)` and int with `setNum(v,10)`, starting from `toFloat` /
  `toInt` of the text.
- Value = start + horizontal offset × speed; Shift × 0.25.
- Speed: with both bounds range/150; for 0 → 0.1; otherwise `10^(round(log10|v|)−1)/(width·0.1)`,
  floored at 0.01 when there is no min.
- Clamped to whichever bounds exist; with both bounds the clamp is skipped while Ctrl is held.
- Each step sends INCREMENTAL; release sends END.

**Commit plumbing.**
- `CQPropertyEditor::vf24` 0x1800376a0 → `ApplyToDomain` 0x1800cdf00: for each selected path,
  the widget value goes to domain slot 9 `SetValueString(path, idx, str, mode)`.
- Sliders: press → BEGIN (1), move → INCREMENTAL (2), release → END (3) when an incremental was
  sent (0x1800cd830). Everything else is ONE_SHOT (0).

**Hammer's own pickers** (hammer.dll, `CQAttributeEditor_DomainAgnostic`; shared apply vf47
0x1814b5070 → domain slot 9). vf52 get-value (D):

| picker | writes |
|---|---|
| EntityPicker (`HammerEntityPicker`, 0x1801a89d0) | combo text verbatim |
| SoundPicker (0x1814ec940) | line-edit text verbatim |
| ObjectPicker (0x1801aa710) | in list mode the selected item's value, else / when empty the line-edit or combo text |
| CollisionProperty (0x1814999e0), LocString / LinkedProperty (0x1801fa090) | combo text |
| AnimgraphPicker (0x1801a5100) | maps the combo caption back to its value (case-blind), else the text |
| VDataChoice (0x1814f5f20) / ModelMaterialGroupName (0x1814ea890) / model-name pickers (0x1814e99c0) | the helper widget's current string |
| BodyGroupChoices (0x1801a6b40) | KV3 text of {group name → combo index}, below |

**BodyGroupChoices value** (D).
- **No groups:** with 0 groups the value is `""`.
- **Building the table.** `BodyGroupChoices_SerializeKV3` 0x1810ba2b0 makes a KV3 table:
  - one member per group in widget order, keyed by the group name (+0x1b8[i]);
  - the value is `QComboBox::currentIndex()` of that group's combo (+0x1a0[i]): an int64 of
    sub-type 0x14, so -1 when nothing is selected;
  - the pairs are collected by 0x1810ba5b0, which merges by global symbol, and are set with
    find-or-add (0x1813f7080). A repeated name therefore keeps its first position and takes the
    last index.
- **Text.** It is written by tier0 `SaveKV3Text_NoHeader(kv, NULL, out, 0)` (writer 0x1800d7b10,
  tier0 addresses): `{\n`, then per member TAB + key + ` = ` + `%lld` + `\n`, then `}`. There is
  no header and no trailing newline. Example: `{\n\tbody = 0\n\thead = 2\n}`.
- **Bare or quoted key.** A key is bare when it is non-empty, matches `[A-Za-z_.][A-Za-z0-9_.]*`
  (check 0x180225020, mask `.:A-Z_` + a-z, digits after the first) and has no character from
  ``{}[]=, \t\n'":|;`` or any byte ≤ 0x20 (signed, so non-ASCII is quoted too). Otherwise it is
  written as a double-quoted escaped string (0x180225330; the escape rules were not read).

**AssetBrowse** (assetbrowser.dll `CQAttributeEditor_AssetBrowse`, vtable 0x1802ca2d0;
widget `CQAssetSelectionWidget`; D):
- **Get value** (vf52 0x180139ed0 → 0x18014cd30): the line edit's text as UTF-8, **verbatim**.
- **Set** (vf53 0x18013aa40 → 0x18014da30):
  - shows the stored string (`QString(const char*)`, UTF-8), unless the widget has a name
    converter (+0xf8). In that case a non-empty string is converted first, and a failed
    conversion shows `""`;
  - then looks the asset up by name (asset system vf 0xc0) to show it.
- Commits come from the widget's `editingFinished(bool)` / `valueEdited()` signals.
- **Picking an asset** (0x18014d7f0) puts the asset's own name (`IAsset` vf0, through the same
  optional converter) into the line edit, and that text is what gets stored. IAsset vf0 (assetsystem 20261124 0x180057ad0 →
  0x180093a90) joins the string-table parts packed in the asset id with '/', then adds '.' and the extension: a path with
  its extension. It is counted from the mod's folder (`materials/dev/x.vmat`): of the id's five fields (bits 61-63
  an index into the asset system's string table (+0xd38, read by 0x180093a90), 52-60 mod, 33-51 folder, 10-32 file, 0-9 extension) the first two are always "none" in an asset's own id
  (+0x18, stored by 0x1800502d0), because 0x18008e480 makes that id as the found file's id | 0xfff0000000000000. The same in the
  shipped index: all 142,403 ids of csgo's and 1,630 of core's readonly_tools_asset_info.bin have both fields at "none"
  [D, F 2026-12-23].
- Clear (0x18014d320) stores `""`.

**What a port must store, byte for byte:**

| case | stored string |
|---|---|
| typed text in any editbox (int, float, string, vector components, angles) | verbatim: no trimming, no normalisation, no range check |
| ranged int slider | decimal, step-rounded |
| ranged float slider or scrub | `%g`-style, 6 significant digits (Qt 'g', 6) |
| bool and flag / tag rows | `"1"` / `"0"` |
| choices, intchoices, floatchoices, suggestions | the item value, or the typed text |
| color255 and color255alpha | `"r g b a"`, 4 components |
| flagchoices | `A \| B` |

---

## 6. Smart props and map variables

- `CMapSmartProp : CMapTransform : CMapNode` (254 slots); attrs above; parameters exposed as
  `CMapSmartPropParameter : IBaseToolAttr, IToolAttr_Value` (ToolAttrs, so they appear in the same
  property editor); evaluation via `CMapSmartPropUpdateJob : IProceduralUpdateJob`, environment
  `CMapDocSmartPropEvaluationEvironment : ISmartPropEvaluationEnvironment`, shapes
  `CMapSmartPropShapeMesh/Path`, generated children are `CMapSmartPropLocator` nodes. The runtime
  lives in smartprops.dll behind `SmartPropsSystem_001` (global 0x182737cd0, D). Commands:
  ConvertObjectsToSmartProp, ReplaceSelectedWithSmartProp, BakeSelectedSmartProps.

### 6.1 Smart prop parameters (D unless marked)

**Where they come from.** The parameters are per-instance ToolAttrs, not static ones.
- `CMapSmartProp::GetToolAttrs` (vf29 0x1809bb6f0) adds only the base attrs and
  `CMapSmartProp::AddToolAttrs`.
- The parameters come through the dynamic-attr slots:
  - vf247 `AppendDynamicToolAttrs` 0x1809bdc10 appends every parameter, unfiltered;
  - vf248 `FindDynamicToolAttr` 0x1809bdda0 looks one up by name, case-blind.
- They live in an array at node+0x7e0 (count) / +0x7e8, 0xa0 bytes each.
- `CMapSmartProp::RebuildParameters` (0x1809d9e60):
  1. destroys and reconstructs the whole array;
  2. takes 0xa8-byte descriptors from the definition (node+0x6a0 → vf 0x28);
  3. syncs the value store (node+0x5b0);
  4. runs `InitializeParameter` (0x1809d3390) on each;
  5. notifies the doc.
- It runs from `OnDefinitionResourceLoaded` 0x1809d47e0 when the pending flag +0x6de is set and
  the load state is 3.
- The descriptors are the vsmart's `CSmartPropVariable_*` entries with `m_bExposeAsParameter`.
  Ranges come from `m_nParamaterMin/MaxValue` and `m_flParamaterMin/MaxValue` (Valve's spelling).
  The builder is described under "Descriptor source" below (D by disassembly of smartprops.dll).

Descriptor (0xa8):

| off | field |
|---|---|
| +0 | kind |
| +4 | variable type (kind 0) |
| +8 | parameterID |
| +0x10 / +0x18 | name / display name |
| +0x20 | default (KV3) |
| +0x30 / +0x40 / +0x50 | min / max / step (KV3) |
| +0x60 | model path (kind 1) |
| +0x68 / +0x70 | suppress / readonly expressions |
| +0x78 / +0x80 / +0x98 | choice count / values / captions (kind 4) |

`CMapSmartPropParameter` (0xa0):

| off | field |
|---|---|
| +0x10 | value type (slot 5) |
| +0x14 | edit kind (slot 6) |
| +0x18 | subtype |
| +0x20 | id |
| +0x28 | name |
| +0x30 | display name |
| +0x38 | default KV3 |
| +0x48 / +0x4c / +0x54 | int min / max / step |
| +0x58 / +0x5c / +0x64 | float min / max / step |
| +0x68 | choice vector |
| +0x80 | model handle |
| +0x88 | metadata |
| +0x98 | rebuild flag (slots 47/48) |

**Types** (`InitializeParameter`, table 0x18178c868 = {-1,11,0,1,3,5,4,6,9,7}):
- **Kind 0** maps the vsmart type to a ToolAttr value type: String 11, Bool 0, Int 1, Float 3,
  Vector2D 5, Vector3D 4, Vector4D 6, Color 9, Angles 7.
- **Kind 1, material group:** string with choices (edit kind 3) built from the model's material
  groups.
  - Group 0 has value `""` and caption = its name, or `default` if unnamed.
  - Group i > 0 has value = caption = its name, or `Unnamed Group %i`.
  - With no model there is a single item {"", `default`}.
- **Kind 2 / 3:** string resource (edit kind 9), subtype `vmdl` / `vmat`, editor
  `AssetBrowse( vmdl|vmat )`.
- **Kind 4, enum:** choices of values[i], with caption = captions[i] or the value.
- **Kind 5:** string, editor `SurfacePropPicker()`.

Metadata on every parameter: `editor`, **`allow_linking = true`**, and, when present,
`suppress_expr` / `readonly_expr`. The domain evaluates those two (§5.3, slot 6).

Ranges:
- **Float:** a slider (edit kind 1) when max > min.
- **Int (Valve bug):** the test is `(float)intMax > *(float*)(+0x58)`. That reads the float-min
  field, which is still 0, so an int parameter gets a slider only when **max > 0**
  (0x1809d356d–0x1809d357c).
- Value slots 3 and 4 return a range only for int / float with min < max.

**Other slots:**
- slot 21 group `+Parameters`;
- slot 16 IsEditable ⇔ `GetEvaluationBlockReason` (0x1809c9a50) == 0. Reasons: 1 evaluation
  locked (+0x5a0), 2 definition missing, 3 `evaluationVersion` (+0x580) differs from the
  definition's;
- slot 29 IsRemovable = value type -1.

**Value store.** Values are **typed KV3, not strings**, in a store at node+0x5b0. Entries are
0x20 bytes: {int parameterID, CUtlString parameterName, KV3 value}, found through an id hash
(0x1813b1c70).
- Get (Value slot 0x1809c6390): the stored value, else the default (+0x38), formatted by value
  type.
- Set (Value slot 0x1809c65c0): parses the string with the typed KV3 setter for the value type.
  It writes only to an **existing** id (0x1813b4040), returns "changed" only when the KV3
  differs, and is bracketed by the change notifiers.
- IsDefault (slot 33, 0x1809d4280): stored == default.
- ResetToDefault (slot 34, 0x1809d5ce0) writes the default; the entry stays.
- RemoveValue (slot 30, 0x1809d5590) deletes the entry, so reads fall back to the default.
- CopyValue (slot 36, 0x1809ca330) copies the same id from node to node.

**Sync on definition change** (0x1813b40c0, matcher 0x1813b1a60). **Every exposed parameter gets
an entry, defaults included.**
- Match order: by id when the stored name equals the descriptor name or display name
  (case-blind); else by name or display name; else by id when the stored KV3 type fits.
- New descriptors get {id, name, default}.
- Matched entries take the descriptor's id and name.
- A stored value whose KV3 type no longer fits is reset to the default, and its old string form
  is re-parsed into it. When that fails, the default stays.
- Entries with no descriptor are deleted.

**Re-evaluation** (D). Every successful set, reset, remove or copy:
1. sets node+0x818 |= 2;
2. when node+0x370 is set, calls `CMapNode::MarkProceduralDirty` (0x180867080). That returns
   true at once if node+0x37c ≠ 0; otherwise it returns `CMapDoc::MarkProceduralDirty(doc, node)`
   (0x1808873a0).
3. If that returns true, calls node vf236 = **`CMapNode::InvalidateRender`** (0x180855eb0) with
   bits 1 when (+0x818 & 0xA), else 2.

`InvalidateRender`:
- marks the node's change notifiers through `ChangeNotify_MarkDirty` (0x1814204f0) on node+0x220
  with mask 0xff. `ChangeNotifier_AddDirtyBits` 0x181447660 ORs the bits in and enqueues the
  notifier the first time;
- then calls vf64 on every child.

Because step 1 has just set +0x818 bit 2, a parameter edit always passes **bit 1**; bit 2 alone
comes only from callers that reach vf236 without that flag.

**What the render side does with the bits** (D; the meaning of the binding's lists I). The dirty
notifiers are drained per frame by `CToolScene::UpdateDirtySceneObjects` (0x181444740, eight
lists from 0x1814448c0), one call of `CToolScene_UpdateDirtyBinding` (0x181444210) per binding,
after which every notifier's bits are reset to 0 and its queue slot to -1:
- **bit 1 set: full rebuild.** `RenderableBinding_ReleaseAllSceneObjects` (0x181447270) releases
  the binding's scene objects (list +0xb8/+0xc0) *and* every part's own objects (+0xd0/+0xd8,
  each part's list +0x98/+0xa0). The renderable's build callback (vf0) is called with mode **1**,
  and every part it returns is re-emitted.
- **bit 1 clear (bit 2 only): partial refresh.** `RenderableBinding_ReleaseSceneObjects`
  (0x1814473d0) releases only the top-level list. The build callback gets mode **2**, and a
  returned part whose byte +7 ("changed") is 0 is skipped, so its existing objects are kept.
- The callback is skipped when the binding's scene-object list is of kind 4 [D 2026-12-11: 0x1800ba410 is a folded `return *(int*)(p+8)` getter (162 callers); here p is the list (binding +0x10, ctor 0x1814482e0: +0 owner, +8 kind, +0x10 scene world from g_pSceneSystem vf 0x160). Kinds by their names: 0 "SceneWorld AllViews", 1 AllViewsDirectLight, 2 AllViewsIndirectLight, 3 AllViewsParticles (0x181442ff8); 4 "View ScreenSpace", 5 WorldSpace, 6 ActiveView, 7 Lights (per view, 0x1814421f0). So 4 = a view's screen-space world, not a view type], and
  also when the renderable record's flag +0x18 bit 0 is clear. In that case the record's vf4
  (+0x20) runs instead of the emit sequence.

For a port: bit 1 = rebuild everything the node draws; bit 2 = rebuild only what reports itself
changed.

**Procedural queue** (D):
- `CMapDoc::MarkProceduralDirty` gets pass = node vf102. When the doc is active and pass ≠ -1, it
  sets node+0x37c = 1 and inserts the node into the doc's pass set at doc+0x5d0 + pass·0x20.
  - Passes: default -1; CMapTerrainLayerWorldHeight 0; CMapCable 1; CMapSmartProp 2;
    CMapStaticOverlay 3.
  - node+0x37c: 0 idle, 1 queued, 2 updating.
- `CMapDoc::UpdateDirtyProceduralObjects` (0x180892d70):
  1. with arg2 = 0, first runs `PreProceduralUpdate` (0x18088d370);
  2. takes each pass set in turn (0x18088f3e0; passes 0..3 in index order [D] 2026-12-10, build 20261112
     0x180892d80 / 0x18088f3f0: the loop counter local_200 starts at 0, calls 0x18088f3f0(doc, pass, &list) and
     ends after pass 3 (`if (3 < ++pass) return`). Within a pass the nodes come in the hash set's slot order:
     0x18088f3f0 walks the 0x10-byte slots of doc+0x5d8 + pass·0x20 from 0 up to the capacity (+0x5e4), taking
     the value (+8) of every slot whose key is ≥ 0, then empties the set (used keys → 0x80000000, count +0x5e0 = 0).
     With arg2 = 0, after each pass it also runs doc+0x88's 0x18085eb20(…, 1) and PreProceduralUpdate again, and
     hands the pass's nodes to the doc listeners (0x180870ae0). With arg2 ≠ 0 the progress bar advances by
     count / (sum of the four set counts) · 0.25 after vf1, · 0.5 after vf2 and · 0.25 after vf3. So terrain world
     height (0) runs before cables (1), smart props (2) and static overlays (3). The browser port has no procedural
     queue (no MarkProceduralDirty / UpdateDirtyProceduralObjects counterpart in web/src), so there is no port
     code to change for this order yet);
  3. for each node: sets +0x37c = 2, runs vf103 `CreateProceduralUpdateJobs`, job vf1 on every
     job, then job vf2 (serially, or on the thread pool `UpdateDirtyProceduralObjects` when there
     are 2+ jobs and the threaded flag is set), then job vf3, then resets +0x37c = 0.
- **Threaded flag** `g_bThreadedProceduralJobs` (0x1824cca68, D). It is set once, on the first
  call:
  - the value is `CommandLine()->ParmValue(token 0x3d828e37, 1) != 0` (ICommandLine slot 10,
    tier0 0x18005edf0);
  - ParmValue finds the first argv whose token matches and returns `V_atoi64` of the *next*
    argv. It returns the default (1) when the token is absent, when it is the last argument, or
    when the command line is flagged +0x58.
  - So **threading is on by default**, and `-<switch> 0` turns it off.
  - The argv tokens are built in tier0 0x18005e28d by `MurmurHash2(ASCII-lowercased argv, len,
    0x31415926)`, the leading `-` included (checked: `-tools` 0x0bc4f1a2, `-insecure`
    0x8f74045f, `-dedicated` 0x55a5c01b, all compared in the same function).
  - The switch's name is **not recovered**: see the Open list.
- `CMapSmartPropUpdateJob` (vtable 0x18178c680) Run (0x1809d4850):
  - evaluates with `(+0x818>>1)&1` = parameters changed;
  - clears +0x818 and +0x820 and sets +0x6dc = 1.

**Descriptor source** (smartprops.dll by disassembly, D). The definition's vf 0x28 is
`CSmartProp::vf5` (0x1800082d0). It calls `CSmartPropDefinition_BuildParameterDescriptors`
(0x18001e240):
1. Appends **every `m_Choices` entry** (`CSmartPropChoice`, definition +0x60), with no expose check.
2. Then appends every **`m_Variables`** entry (+0x48) whose `m_bExposeAsParameter` (+0x18) is set.
3. Each descriptor is filled by the parameter's vf4.
4. A variable descriptor with kind -1, id -1 or an empty name is dropped again.

So the order is all choices in vsmart order, then the exposed variables in vsmart order.

Fill rules:
- **Base fill** (0x180021b00): kind = vf7, type = vf8, id = m_nElementID, name = m_VariableName,
  display = m_DisplayName, suppress = m_HideExpression, readonly = m_ReadOnlyExpression, and the
  default from vf6.
- **Int** (0x180021bf0): default, min and max as KV3 int from `m_nParamaterMin/MaxValue`.
- **Float** (0x180021cb0): min and max as KV3 double.
- **No class fills step (+0x50)**, so the step is always null.
- **MaterialGroup** (0x180021d50): model path.
- **Choice** (0x180021df0):
  - kind 4, id, name = m_Name, **no display name**;
  - default = m_DefaultOption;
  - items from m_Choices `{m_Name → value, m_DisplayName → caption}`, skipping empty names
    (0x180021e90).
- **The 14 `CSmartPropVariable_Enum<T>`** (e.g. 0x1800491e0): kind 4. Each vf4 passes its schema
  enum's static `SchemaEnumInfoData` to the item builder 0x18008f390 with "skip suppressed" = 1.
  - The builder walks the enumerators in table order. It skips one whose metadata has
    `MPropertySuppressEnumerator` (lookup 0x18008fb00).
  - Value = enumerator name; caption = the `MPropertyFriendlyName` metadata, else the name.
  - The default (vf6) is the name of the enumerator whose value equals the current value (lookup
    0x18008fa40), else `""`, stored as a KV3 string with subtype 0x1a.
  - The tables are listed below under "Smart-prop enum tables".
- **Defaults** (vf6):
  - String / SurfaceProperty: string with KV3 subtype 0x1a;
  - Model / Material: string with subtype 2 `resource_name` (0x180021da0).

Kind / type by class:

| class | kind | vf8 type |
|---|---|---|
| String, Bool, Int, Float, Vector2D, Vector3D, Vector4D, Color, Angles | 0 | 1, 2, 3, 4, 5, 6, 7, 8, 9 respectively |
| MaterialGroup | 1 | |
| Model | 2 | |
| Material | 3 | |
| the 14 enums (ChoiceSelectionMode, ColorSelectionMode, CoordinateSpace, DirectionVector, DistributionMode, GridOriginMode, GridPlacementMode, OrientationMode, PathPositions, PickMode, RadiusPlacementMode, ScaleMode, TraceNoHit, ApplyColorMode) and `CSmartPropChoice` | 4 | |
| SurfaceProperty | 5 | |

The vf8 type indexes hammer's table 0x18178c868.

**Smart-prop enum tables** (smartprops.dll 20261112 static schema data, D).
- **Layout.** `SchemaEnumInfoData` is 0x50 bytes: +8 name, +0x18 size byte (4), +0x1c u16
  enumerator count, +0x20 enumerators. Each enumerator is 0x20 bytes: +0 name, +8 int64 value,
  +0x10 u16 metadata count, +0x18 metadata. A metadata entry is {name, pointer to the value's
  `char*`}.
- **Suppression.** No enumerator of any enum in the DLL carries `MPropertySuppressEnumerator`.
  Every enumerator becomes an item; their only metadata is `MPropertyFriendlyName` and
  `MPropertyDescription`, and the description is not used for items.
- **Format.** Each row lists the items in order as `value NAME "caption"`. The item value written
  to the KV3 store is NAME.

| variable class (vf4) | schema enum (info VA) | items |
|---|---|---|
| ChoiceSelectionMode (0x1800491e0) | `SmartPropChoiceSelectionMode_t` (0x180155c50) | 0 RANDOM "Random", 1 FIRST "First", 2 SPECIFIC "Specific" |
| ColorSelectionMode (0x180049150) | `SmartPropColorSelectionMode_t` (0x180156490) | 0 SPECIFIC_COLOR "Specific Color", 1 GRADIENT_RANDOM "Gradient Random", 2 GRADIENT_RANDOM_STOP "Gradient Random Stop", 3 GRADIENT_LOCATION "Gradient Specific Value" |
| CoordinateSpace (0x180049420) | `SmartPropSpace_t` (0x180156630) | 0 WORLD "World space", 1 OBJECT "Object space", 2 ELEMENT "Element space" |
| DirectionVector (0x180049390) | `SmartPropDirection_t` (0x180156e40) | 0 FORWARD "Forward direction (+x)", 1 LEFT "Left direction (+y)", 2 UP "Up direction (+z)" |
| DistributionMode (0x180049300) | `SmartPropDistributionMode_t` (0x1801565e0) | 0 RANDOM "Random", 1 REGULAR "Regular" |
| GridOriginMode (0x180048e80) | `SmartPropGridOriginBasis_t` (0x180155c00) | 0 CENTER "Center", 1 CORNER "Corner" |
| GridPlacementMode (0x180048f10) | `SmartPropGridPlacementMode_t` (0x180156720) | 0 SEGMENT "Array", 1 FILL "Fill" |
| OrientationMode (0x180048dd0) | `SmartPropPlaceMeshOrientationMode_t` (0x180156b40) | 0 FIRST_OPEN_EDGE "First Open Edge", 1 FIRST_CLOSED_EDGE "First Closed Edge", 2 UVMAP1 "UV Channel 1", 3 UVMAP2 "UV Channel 2" |
| PathPositions (0x1800490c0) | `SmartPropPathPositions_t` (0x180155d40) | 0 ALL "All positions", 1 NTH "Every N positions", 2 START_AND_END "Only at start and end", 3 CONTROL_POINTS "Path control points" |
| PickMode (0x180048fa0) | `PickMode_t` (0x1801563f0) | 0 LARGEST_FIRST "Largest fitting", 1 RANDOM "Random fitting", 2 ALL_IN_ORDER "Place all in order" |
| RadiusPlacementMode (0x180049270) | `SmartPropRadiusPlacementMode_t` (0x180155b10) | 0 SPHERE "Place in sphere", 1 CIRCLE "Place in circle" |
| ScaleMode (0x180049030) | `ScaleMode_t` (0x180156440) | 0 NONE "No scaling", 1 SCALE_END_TO_FIT "Scale last", 2 SCALE_EQUALLY "Scale equally", 3 SCALE_MAXIMIZE "Maximize scale" |
| TraceNoHit (0x180069820) | `TraceNoHitResult_t` (0x18015b170) | 0 NOTHING "Do nothing", 1 DISCARD "Stop evaluation", 2 MOVE_TO_START "Move to start", 3 MOVE_TO_END "Move to end" |
| ApplyColorMode (0x180069720) | `ApplyColorMode_t` (0x180158480) | 0 MULTIPLY_OBJECT "Multiply object tint", 1 MULTIPLY_CURRENT "Multiply current tint", 2 REPLACE "Replace tint" |

The DLL holds four more schema enums that no `CSmartPropVariable_*` uses:
- `SmartPropDetailFadeLevel_t`: NONE, MOST_AGGRESSIVE, MORE_AGGRESSIVE, NORMAL, LESS_AGGRESSIVE,
  LEAST_AGGRESSIVE (0..5);
- `SmartPropDeformableOrientMode_t`: NONE, FORWARD_NORMAL, UP_NORMAL, BACKWARD_NORMAL,
  MAINTAIN_OFFSET;
- `SmartPropDeformableAttachMode_t`: RELATIVE, SNAP, STIFFEN;
- `ConfigurationHandleShape_t`: NONE, SQUARE, CIRCLE, DIAMOND.

All addresses in this table are smartprops.dll addresses.

**Persistence.** Parameter values are **not DmAttributes and not `variableOverride*`.**
- `SaveNodeDataKV3` (vf245 0x1809be060) writes `markupAttributes`, `evaluationVersion` and the
  store (0x1813b2cd0):
  - `configuration`: only flagged entries {elementPath, randomSeed, choiceValue, m_LocatorConfig};
  - `parameters { values: [ { parameterID:int, parameterName:string, value:<typed KV3> } ] }`
    (0x1813b0ef0), null when there is no parameter set;
  - vertex-data caches.
- Load is vf246 0x1809bea00 → 0x1813b22e0.
- That KV3 travels in the generic node attribute **`nodeData`**:
  - `CMapNode::PreSave` (vf125 0x180851dc0) writes it when non-empty, through
    `WriteNodeData` 0x18086a150;
  - `CMapNode::PostSave` (0x180852130) and `CMapNode::PostLoad` (0x180852420) read it, call vf246
    and remove the attribute (0x180868d80).
- **KV3 → DmElement encoding of `nodeData`** (D). The writer is `KV3ToDmAttribute_Replace`
  0x180b720f0 → `KV3ToDmAttribute` 0x180b73b80. Per KV3 value:
  - **Table** → element attribute (DM type 1) named after the key, pointing to a `DmElement` of
    the same name. Members recurse. A member key `name` is renamed
    `__dmekv3_attribute_will_be_name__`.
  - **Scalar with KV3 subtype 1..7** (resource, resource_name, panorama, soundevent, subclass,
    entity_name, localize; names 0x181a3cd70) → element attribute to a `DmElement` named
    `value_with_specific_type`, holding string `specific_type` = the subtype name and attribute
    `value`.
  - **Plain scalar** (table 0x1817ef028): bool → DM 4, int → 2 (int32), uint → 15, double → 3
    (**float32**), string → 5, blob → 6. Null is not written.
  - **Array** (0x180b71ea0, table 0x1817ef048):
    - homogeneous, subtype 0: bool 36, int 34, uint 47, double 35 (float32), string 37;
    - arrays of equal-length 2/3/4-double arrays → vector2/3/4 arrays 41/42/43;
    - otherwise an element array (33) of `DmElement`s named `array_%i`, each holding `value`.
  - Setter `KV3ToDmAttribute_SetValue` 0x180b72130: **an int64 outside the int32 range leaves 0**.
- **Reader** (`DmAttributeToKV3_ByName` 0x180b74130 → `DmAttributeToKV3` 0x180b73900 →
  `DmElementToKV3` 0x180b72af0 / `DmScalarToKV3` 0x180b72ef0), the inverse:
  - an element array → an array of item.value;
  - a `specific_type` + `value` element → that subtype;
  - a `flags` + `value` element is accepted: flags 2 + string → a flagged string (the writer never
    emits it);
  - any other element → a table of its attributes, iterated from the list tail. Because
    AddAttribute prepends, this restores insertion order;
  - float arrays of fewer than 32 items → a compact float32 array, otherwise doubles.
  - **The round trip turns doubles into float32 precision.**
- `smartPropFilename` is a static GetSet attr: getter 0x1809d30f0, setter 0x1809d6490, display
  "Smart Prop File", subtype `vsmart`.

Map-variable link: every parameter has `allow_linking = true`. The link is the node's binding map (+0x3d0, key →
variable name) [D 2026-12-23]: 0x180a8bca0 (called by CQAttributeEditor_LinkedProperty vf48 0x1801fa170) takes the
attribute's name as the key when the attribute sits in the node's own list (node +0xe8), else the path name
0x18140e130 finds for it from the node ("Ids_"); 0x180a8bbe0 looks the key up case-blind (0x180a8a340) and answers
only a name the owning world's variable set holds (0x180a8ef40).
A smart prop parameter's attribute takes the first way, so its key is the descriptor name [D 2026-12-24]: the node's attribute interface
(+0xe8, slot 0 0x1808562f0) puts vf29's and vf247's attributes into one list under the same object reference, whose +0x20 is node +0xe8
(built so at 0x180a8bca0 too), and CMapSmartProp's vf247 0x1809bdc20 adds the parameters (+0x7e8, 0xa0 bytes each).
- Map variables: `CMapVariableSet : IUndoable` with DmElement storage `CMapVariableSetStorage`,
  `CMapVariableChoiceStorage`, `CMapVariableChoiceGroupStorage` (S: variableNames, variableValues,
  variableTypes, variableSubTypes, variableTypeNames, variableTypeParameters, variableGroupNames,
  variableAndChoiceOrder, m_ChoiceVariables). Properties link to variables through ToolAttr
  `allow_linking`; instances/prefabs override with `variableOverrideNames/Values/Keys`;
  `variableTargetKeys`. Name rules (0x180a92420, D): non-empty, none of `/ \ ? % * : | " < > .`,
  unique. UI: `CQMapVariablesWidget` (AddVariable, AddChoiceGroup, DeleteSelected, MoveUp,
  MoveDown), `CQHammerEntityRelayWidget` (AddRelayPlug, DeleteRelayPlug).

## 7. Entity tool and gallery

- `CToolEntity` commands: DragCreatePoint, TraceAndCreate, TraceAndCreateOriented, Create,
  CancelCreate, ToggleSnapping. `Cmd_Create` beeps when placement is invalid, takes the class
  from the combo's item data and calls `CToolEntity::CreateEntity` (0x180328730, D): undo
  "New Entity"; create; if the FGD class has metadata `default_pitch`/`default_yaw` they replace the
  angles; a `create_entity` metadata block spawns a companion (class_name, subclass_name,
  target_field_name, entity_name, offset, is_parent; 0x1803280b0); optional random yaw
  RandomInt(-180,180) when the UI checkbox is set; select the new node.
- `EntityGallery` → `CMapDoc::CreateEntityGallery` (0x1808893a0, D): confirmation dialog (flags 0x402, warning, Yes / No); every
  FGD class except type 1 (base) and 5 (solid) and `worldspawn` (so includes structs/vdata types),
  placed on the z=0 plane at x,y from -1024 in steps of 128, wrapping x after 1024.

## 8. Entity steps of the vmap upgrade chain

The chain is `g_VmapUpdateSteps` 0x1821b73f0 (current version 40, see DOCUMENT.md §4). The addresses in this section are
build 20261124's; the visitors and helpers lie 0x10 higher in 20261112 (the light visitor is 0x18064a100 there, and
0x18064a0f0 falls into v36→v37).

**Port (2026-12-24)**: `lib/vmap/upgrade-file.ts`, run by `loadVmap`, has every step from version 34 on
(`upgrade-entity-steps.ts`, `upgrade-legacy-lights.ts`); the file is then saved as version 40. CS2's own maps are 35, 37
and 40. Older files are read as they are and keep their version (only v22→v23, `upgrade-variable-types.ts`, runs on them).

A key's text is a symbol of tier0's string table, which has none for "" (GetDmElementTypeSymbolMap's object, vf2, called
natively): an empty key reads as a missing one in every step and gives the default. A typed SetValue does nothing on an
attribute of another type (string 0x1805cf380, float 0x1805ce9d0, vector 0x1805ced90, QAngle 0x1805cf900; 20261112).

Helpers (D):
- `DmxUpdate_SetKeyString(elem, key, value, bCreate)` 0x18062ccf0
- `CDmElement::GetValueString` 0x180156cd0
- `RemoveAttribute` 0x1805c93e0
- `HasAttribute(name, type; 0 = any)` 0x1805c7db0
- `AddAttribute` 0x1805c70e0 (prepends)
- `DmxUpdate_GetKeyFloat(elem, key, default)` 0x1806424f0 [D] (2026-12-11, 20261112 0x180642500; was [I]): the key
  symbol (datamodel vf 0x1a8), FindAttribute; a missing attribute reads a static null string, else the attribute's
  value string (0x180156c00); a non-null string → `V_StringToFloat32(str, default)` (the default on a parse failure),
  else the default. Port: `lib/vmap/upgrade-keys.ts` keyFloat

| step | fn | what it does | ev |
|---|---|---|---|
| v9→v10 | 0x18064d800 | moves `entity_properties.connections` to node `connectionsData` (DmeConnectionData) on CMapEntity, CMapWorld and CMapPrefab. For prefabs: `variableOverrideKeys[i]` → `variableOverrideNames` + the value from entity_properties → `variableOverrideValues`, `targetname` → node `targetName`, then removes `variableOverrideKeys` and `entity_properties` | D |
| v10→v11 | 0x1806445f0 | classname `light` → `light_omni`, `light_sun` → `light_directional`. `bouncescale` "r g b a" → `"%f"` of a/255, or `"1.0"` if it does not parse as 4 ints | D |
| v11→v12 | 0x180644a00 | env_sky `skyname` gets `.vmat` | D |
| v12→v13 | 0x180644c30 | light_omni/spot/directional `_light` "r g b a" (a defaults to 255) → `color` "%d %d %d" + `brightness` "%f" of a/255 | D |
| v13→v14 | 0x180645030 | removes a non-empty `entity_properties.spawnFlags` (that exact case). CMapRootElement int `gridspacing` → float | D |
| v19→v20 | 0x1806460c0 | env_cubemap_box `boxproject_mins/maxs` → `box_mins/maxs` | D |
| v23→v24 | 0x180646620 | light_environment/spot/ortho/omni: writes an **int** `fog_lighting`, 1 only when not light_omni, absent, and node bools `castshadows` and `volumefogenabled` are both set. light_omni is forced to 0. Removes `volumefogenabled`. The int attribute reads as "" through the string getter (§3) | D |
| v24→v25 | 0x180646980 | info_particle_system `snapshot_file` gets `vsnap` | D |
| v25→v26 | 0x180646ba0 | every connectionsData element with an int `targetType` gets it set to **7** | D |
| v26→v27 | 0x180646e60 | env_global_light `ambientcolor3` ← `ambientcolor2`. ent_dota_lightinfo `shadow_secondary_color_day/night` ← `shadow_color_day/night`. Both only if absent | D |
| v31→v32 | 0x1806488e0 | func_physbox spawnflags → keys: 0x240000 `cannotgravitygrab`, bit 17 `enablemotionongravitygrab`, bit 22 `cannotgravitypunt`, bit 19 `enableuseoutput`. Then spawnflags &= 0xff91ffff | D |
| v32→v33 | 0x180648c80 | only CMapEntity classes in `g_GravityGrabPhysicsClassNames` 0x1821b7c20 (attached_prop_physics, item_item_crate, prop_physics, prop_physics_override, prop_physics_respawnable; case-blind), only when `spawnflags` exists. Writes "1" for: (sf & 0x2000040) enablemotionongravitygrab, bit 8 enableuseoutput, bit 9 cannotgravitygrab, bit 18 disablemultiplegravitygrab, bit 20 gravitygrabignoremassandsize. gravity_grab_priority: bit 24 → "2", else bit 23 → "0", else not written. Then spawnflags = `V_Int32ToString(sf & 0xfc6bfcbf)` | D |
| v33→v34 | 0x180649270 | classes **not** in that table, only when `spawnflags` exists. Each key present is removed and ORs its bit: enablemotionongravitygrab 0x40, enableuseoutput 0x100, cannotgravitygrab 0x200, disablemultiplegravitygrab 0x40000, gravitygrabignoremassandsize 0x100000; gravity_grab_priority atoi 2 → 0x1000000, 0 → 0x800000. spawnflags rewritten `%d` | D |
| v34→v35 | 0x180649710 | `disableinlowquality` present and not exactly "0"/"1" → "1" if it equals `true` (case-blind) or atoi ≠ 0, else "0" | D |
| v35→v36 | 0x1806498d0 | scripted_sequence spawnflags → bool keys: 4 repeatable, 8 should_leave_corpse, 0x10 start_on_spawn, 0x20 no_interrupts, 0x40 can_override_npc_state, (one more) no_teleport_at_end, bit 9 high_priority, bit 11 hide_debug_complaints, bit 12 continue_on_death. `spawnflags` is removed | D |
| v36→v37 | 0x180649ee0 | scripted_sequence int `m_fMoveTo` → eWait / eMoveWithGait (+ `move_to_gait` eSlow/eFast) / eTeleport / eWaitFacing | D |
| v37→v38 | 0x18064a0f0 | legacy → new lights: light_omni → `light_omni2`, light_spot / light_ortho → `light_barn` (§8.1) | D |
| v38→v39 | 0x180643ae0 | prefab_root (DOCUMENT.md) | |
| v39→v40 | 0x18064c2f0 | path_node_particle_rope node `pathNodeName` → entity_properties `node_name` | D |

### 8.1 v37→v38 light conversion (0x18064a0f0, D unless marked)

Getters are `DmxUpdate_GetKeyFloat` 0x1806424f0 / `DmxUpdate_GetKeyInt` 0x1806425e0 (default in
parentheses). Other classes are untouched.

**Inputs:**
- B = brightness(1) × brightnessscale(1).
- colour: `color` sscanf `%d %d %d %d` (missing → 255s) → `Color_SRGBBytesToLinear` 0x180bfdbd0
  (/255, clamp, sRGB EOTF 0.04045 / 12.92 / 1.055), then × B.
- Attenuation (omni and spot): att0(0), att1(0), att2(1).
  - If att2 < 0.001, all three become 0; if all are 0, att0 = 1.
  - F = att2·10000 + att1·100 + att0; if F > 0, colour ×= F.
  - d = range·0.15 (≤ 0 → 100); A = d² / (d²·att2 + d·att1 + att0).
- range(1024) is clamped to [0, 56755.84]; innerconeangle(45) ≥ 0; outerconeangle(60) is clamped
  to [1, 89]; inner = min(inner, outer).
- Size term: tan(angulardiameter(0)/2 · π/180) for ortho, otherwise lightsourceradius(0).

All arithmetic below is float32 in the order given. V_tanf, V_atan2f, V_powf, V_log2f and
V_sincosf are tier0 wrappers that jump straight to the statically linked CRT routines
(V_tanf 0x180008300 → 0x1802e7fc0, V_powf 0x1800081a0 → 0x1802e5260, V_log2f 0x180008130 →
0x1802e37b0, tier0 addresses). Angles in degrees are converted with ×0.017453292 (float).

**`V_FloatToString_Unsafe(float, char*)`** (tier0 export 0x18001dee0, D by disassembly). It is
{fmt} v11's `"{}"` formatting of a **float32**:
- The call chain:
  - the export wraps the output pointer in an unbounded {fmt} buffer;
  - it calls the no-spec argument visitor (0x1800203a0) with type id 9 (float);
  - the float writer is 0x1800228e0; Dragonbox float32 is 0x1800247c0.
- The digits are the **shortest round-trip** decimal digits of the float32. Let e be the
  exponent of the first digit.
- **e in [−4, 6]: fixed notation**, '.' as the separator, no trailing zeros and no ".0"
  (fixed writer 0x180024a50):
  - 1 → `1`; 0.5 → `0.5`; 0.0001 → `0.0001`; 1234567 → `1234567`.
- **Otherwise scientific:** the first digit, then `.` and the rest only when there are more
  digits, then `e+` / `e-` and the exponent with at least two digits (three from 100):
  - 1e7 → `1e+07`; 12345678 → `1.2345678e+07`; 1.5e-5 → `1.5e-05`; 3e-38 → `3e-38`.
- Sign `-` when the sign bit is set, so −0 → `-0`. Non-finite values give `inf`, `-inf`, `nan`
  (lower case).
- No locale and no padding. The buffer is NUL-terminated after the last character.
- **For a port.** Use a float32 shortest-digits algorithm (Ryu-f32 or Dragonbox), then lay the
  digits out by the rules above.
  - The shortest `toPrecision(p)` (p = 1..9) of `Math.fround(v)` that rounds back to the same
    float32 matches almost always. It can differ where the rounding interval is asymmetric
    (powers of two).
  - JS `String(x)` is not usable: its thresholds are 1e21 / 1e-7, and it writes `e+7` without
    padding.

**Per kind** (f = clamped range):
- **omni:**
  - colour ×= A; D = 1; softRatio = 0.99999988 (0x3f7ffffe).
  - It also builds a projection (orthographic, x/y ×1/f, z' = z·(−1/(2f)) + 0.5) and the matrix
    product below, but omni never uses the result.
- **spot:**
  - t = V_tanf(outer·π/180).
  - n = **max(nearclipplane(1), 1/t)**. The cone-derived minimum is the cotangent of the clamped
    outer angle, so the near-plane half-size n·t is never below 1 unit.
  - D = n²; colour ×= A/D; softRatio = V_tanf(min(inner, outer)·π/180) / t; shape = 1.
  - P = [[1/t,0,0,0],[0,1/t,0,0],[0,0,f/(n−f),n·f/(n−f)],[0,0,−1,0]].
- **ortho:**
  - w, h = ortholightwidth/height(512); colour ×= 1; D = 0; softRatio = 0.99999988; shape = 0.
  - P = [[2/(0.5w − (−0.5w)),0,0,0],[0,2/(0.5h − (−0.5h)),0,0],[0,0,1/(0 − f),0/(0 − f)],
    [0,0,0,1]].

**Barn frustum → origin / angles / range / size_params** (spot and ortho; D below call level).
- **Matrices.** All are row-major float32 and act on column vectors.
  - M0 = [[0,0,−1,0],[−1,0,0,0],[0,1,0,0],[0,0,0,1]]: a view-space point (x,y,z) becomes the
    Source-local point (−z, −x, y).
  - W = `AngleMatrix(angles, origin)` (0x180bf51e0 → 0x180bf5060, the Source formula with
    sin/cos from V_sincosf) plus the row (0,0,0,1).
  - The node's `angles` attr is used when it is a QAngle (type 12), converted when type 13,
    zero when missing. The node's `origin` is read with 0x18062c6f0.
- **Combined matrix.** M = W · (M0 · P⁻¹).
  - `MatrixMultiply` 0x180bff500 (a, out, b): out[i][j] = `dpps(a.row i, b.col j)`, i.e.
    (a_i0·b_0j + a_i1·b_1j) + (a_i2·b_2j + a_i3·b_3j).
  - `MatrixInverseGeneral` 0x180c00200 is Gauss-Jordan on [P | I] with a row map:
    - per column, the pivot is the remaining row with the largest |value| **> 1e-6** (strict);
    - the pivot row is multiplied by 1/pivot, then the pivot is set to 1.0;
    - every other row gets row[j] += (−row[c])·pivot[j], then row[c] is set to 0.0.
  - If no pivot is found, the inverse returns false without writing. The caller ignores that,
    and the destination was pre-set to identity.
- **Points.** p(v) = (M·v).xyz · (1/(M·v).w), each component computed as
  ((m_r0·v0 + m_r1·v1) + m_r2·v2) + m_r3. The NDC points used are:
  - o = p(0,0,0);
  - X = p(1,0,0) − o, Y = p(0,1,0) − o;
  - Z = p(0,0,1), ZY = p(0,1,1) − Z.
- **Normalising.** fwd = normalize(Y × X) and up = normalize(Y).
  - The length is √(x²+y²+z²).
  - When the length is outside [1e-17, 1e17], the double-precision `VectorNormalize`
    0x180bfcde0 is used instead. A length of exactly 0 gives (0,0,0).
- **Outputs written** (spot and ortho):
  - node **`origin`** (vector3 attr, created when missing) = o;
  - node **`angles`** (QAngle attr) = `VectorAngles(fwd, up)` (0x180bfb5c0), Source's
    pseudo-up version:
    - left = (up × fwd) scaled by rsqrt(|·|² + 1.1920929e-07) with one Newton step
      (0.5·r·(3 − x·r²)); xy = √(fwd.x² + fwd.y²);
    - if xy > 0.001: yaw = atan2(fwd.y, fwd.x), pitch = atan2(−fwd.z, xy),
      roll = atan2(left.z, left.y·fwd.x − left.x·fwd.y);
    - else: yaw = atan2(−left.x, left.y), pitch = atan2(−fwd.z, xy), roll = 0;
    - each angle is ×57.295776;
  - **float** DmAttribute **`range`** in entity_properties = floorf(dot(Z − o, fwd) + 0.5). SetValue_float changes no string
    attribute, so a light that has `range` as text (every light Hammer saved) **keeps its old range**; only a light without
    the key gets the attribute;
  - `size_params = "%f %f %f"` of (|X|, |Y|, (|ZY|/|Y| − 1)/range). The third is computed in
    float and converted to double.
- **Closed form** (equal up to float rounding):
  - Let F, L, U be the forward, left and up columns of AngleMatrix(angles).
  - **spot:** o = origin + n·F; X = n·t·(−L); Y = n·t·U; so fwd = F, up = U, and the angles
    come back renormalised by VectorAngles. range = floor(f − n + 0.5);
    size_params = (n·t, n·t, (f/n − 1)/range).
  - **ortho:** o = origin; X = (w/2)·(−L); Y = (h/2)·U; range = floor(f + 0.5);
    size_params = (w/2, h/2, ≈0). The third value is exactly what the float pipeline yields,
    so a residue of either sign is printed by `%f`.
  - A range of 0 (spot with f − n < 0.5, or f < 0.5) divides by zero in the third value.
- `soft_x = soft_y = V_FloatToString(1.0f − softRatio)`; `shape = V_FloatToString(shape)`.

**Outputs:**
- **omni2:** `size_params = "%f %f %f"` of (size term, 24.0, 0.15000000596).
- **barn:** as above.
- **All kinds:**
  - k = 1 / (1 / (D/(√D + 100)²)) when D > 0, else 1 (the code really does take two
    reciprocals);
  - c = colour·k; m = max(c.r, max(c.g, c.b)) (maxss);
  - `color = "%d %d %d"` of `Color_LinearToSRGBBytes((1/m)·c)` (0x180bfda40). Per channel:
    - x = clamp01(v), where NaN reaches the pow branch;
    - s = x·12.92 when x ≤ 0.0031308, else V_powf(x, 0.41666666)·1.0549999 − 0.055;
    - then s·255, max(·, 0), min(·, 255);
    - **`cvtss2si`: round to nearest, ties to even** (default MXCSR), so NaN gives 0;
    - alpha is 255 and is not printed.
    - Black (m = 0) gives "0 0 0".
  - `brightness_units = "0"`;
  - `brightness = V_FloatToString(V_log2f(m))`, which is "-inf" for black;
  - `directlight` = "3" when directlight(2) == 1 and baked_light_indexing ≠ 0;
  - `bouncelight` = `%d` of indirectlight(1).
- **Fog:**
  - f = fog_lighting(0), forced to 0 when fogcontributionstrength(1) < 1/32;
  - `fog` = "1" for f ∈ {1,3}, "2" for f ∈ {2,4}, else "0";
  - `fogshadows` = "0" for f ∈ {3,4}, else "-1";
  - `fogstrength = V_FloatToString(log2(fogcontributionstrength))`.
- **light_style** from style: 1 flicker_1, 2 slow_strong_pulse, 3 candle_1, 4 fast_strobe,
  5 gentle_pulse, 6 flicker_2, 7 candle_2, 8 candle_3, 9 slow_strobe, 10 fluorescent_flicker,
  11 slow_pulse_nofade, else "".
- **Removed keys:**
  - always: baked_light_indexing, innerconeangle, outerconeangle, falloff, attenuation0/1/2,
    nearclipplane, indirectlight, fog_lighting, fogcontributionstrength, ortholightwidth/height,
    style, lightsourceradius, angulardiameter;
  - when 0 or empty: priority, lightgroup, pattern, shadowtexturewidth/height.

---

## Browser port notes

Must reproduce:
1. **FGD semantics**: the grammar of §1.2 including error tolerance (skip a failed class only
   when the next token is `@`), case-blind keywords and class names, include recursion, `@exclude`,
   `@OverrideClass` merge, implicit tags by class type, `size` single-triple centring, default
   colour (220,30,220) and ±8 box, `input(`/`output(` as variables, the type table and aliases
   exactly (`studio` = resource:vmdl etc.), and metadata (`[k="v"]` whitelist and `{KV3}`).
2. **Keyvalue store**:
   - A case-insensitive string map per entity (`entity_properties`) with `classname`.
   - **Defaults are written, not only read** (§3): on create, class change and load, every FGD
     variable missing from the map is set to its default string (`GetDefaultString` rules, §5.4,
     `%g` for doubles). Origin, angles and scales are the exceptions; angles go to the node
     transform when it is zero.
   - On load, keys that duplicate another key apart from case are removed first.
   - Flags default = `"%i"` of the OR of default-on items.
   - Preserve unknown keys verbatim. A new key is prepended to the attribute list.
   - A change notifies only when the value differs case-blind.
3. **Property editor**:
   - Rows come from the class row list (§5.4). A flags key shows as one bool row per item
     (`key#i`, grouped under the key name). A tag list shows one bool row per tag plus, for
     dynamic lists, custom tags and an "Add Custom Tag..." row. Extra keys get one row each and
     are the only removable ones.
   - Value type and edit kind follow the §5.4 tables; ranges come from `min`/`max`/`step`/`biased`.
   - Get returns the raw stored string. Set stores the widget string **verbatim** (no validation
     or reformatting in Hammer). The widget per type and the exact generated strings are in §5.5:
     - typed text is stored as typed;
     - checkbox `1`/`0`;
     - colour `r g b a` (always 4);
     - slider and scrub floats `'g'`, 6 significant digits; int sliders step-rounded;
     - combos store the item value. For suggestions, Return on new text appends a value-less
       item, so the text is stored; for choices, unknown text is reverted (§5.5);
     - flagchoices `A | B`, parsed back by `|` split, trim and case-blind match, with
       partial-check states (§5.5);
     - BodyGroupChoices: KV3 text `{\n\t<group> = <index>\n…}`;
     - AssetBrowse: the line-edit text verbatim.
   - Map-variable buttons and linked-property rules are in §5.3 (object domain slots 6 and 17).
   - The per-command undo texts are in §5.3 slot 17.
   - Reset writes the default; IsDefault compares case-sensitively.
   - `enabled{variable,value(s)|function}` makes a row read-only, and hidden too with
     `hidden_when_readonly`. Editing a key that others depend on rebuilds the editor.
   - Domain: one undo `Change: <name>` per ONE_SHOT/BEGIN…END bracket. An unchanged value creates
     no undo element. Map-variable-linked attrs write the variable instead.
   - Node base attrs (origin/angles/scales etc.) go in group Transform. Multi-select applies one
     edit to every selected root in one undo.
4. **I/O**:
   - Runtime connections are `EntityIOConnection_t` (§4.1). In the vmap they are written as
     `DmeConnectionData {outputName, targetType, targetName, inputName, overrideParam, delay,
     timesToFire, paramMap}` in vector order; `sourceEntity` is the owner's targetname.
   - Element default targetType 2; v25→v26 sets 7 everywhere. New runtime connections default to
     targetType 7 and timesToFire -1.
   - Validation: special targets `!self !activator !caller !player !game_mode` are always OK,
     except `!self` from a prefab, which needs `point_prefab` in the FGD, a target name, a loaded
     target map and `prefabRuntimeEntity` (§4).
     Otherwise the target name must resolve, and every match must have the input (case-blind).
   - Missing-target check and live pane icons/colours (§4.1). Relay plugs are named relayPlug,
     relayPlug1, …
   - Make-Relay behaviour.
   - Name-fixup rule: `! * ? @` and class names are never prefixed; global-relay targets are
     skipped.
5. **Helpers**: map each FGD helper name to a renderer by the registry list (§2), using positional
   params or KV3 params; unknown helpers are ignored (warn once).
6. **Creation**: default_pitch/default_yaw, create_entity companions, node class by FGD class type
   (path/cable/pathnode classes create path nodes).
7. **Smart prop parameters** (§6.1): one row per exposed vsmart variable, group "Parameters".
   - Values are typed KV3 keyed by parameterID. They are stored in `nodeData.parameters.values`,
     not as keyvalues, and all parameters are present.
   - Reset writes the default; remove deletes the entry.
   - Retype and re-parse on a definition change. The int slider shows only when max > 0.
   - Editing is locked when evaluation is locked, the definition is missing or the version is
     stale.
   - Parameter order: choices first, then exposed variables. Step is always null.
   - The `nodeData` KV3 ↔ DmElement encoding is in §6.1; doubles come back as float32.
   - Ship the 14 smart-prop enum tables of §6.1 as static data: name, friendly name, and
     suppressed (none are).
   - A parameter edit always invalidates the node's rendering with bit 1 (full rebuild).
   - Procedural jobs run threaded unless the unnamed switch is given as 0. That changes no output.
8. **Vmap upgrades** for maps older than v40: the entity steps of §8.
   - The v37→v38 barn conversion needs float32 arithmetic in the order given in §8.1 (dpps
     products, Gauss-Jordan inverse, VectorAngles).
   - It needs {fmt}-style shortest float32 strings for V_FloatToString, and round-half-even
     sRGB bytes.
9. **Brush entities, helpers and names** (§9–§12):
   - Tie to Entity (Ctrl+T) and Move to World (Ctrl+Shift+W) exactly as §9.3 / §9.4: eligibility
     bits, the one existing-entity question, class = user `SolidEntity` option, else gameinfo
     `DefaultSolidEntity` (`trigger_multiple` in CS2) for meshes, `func_brush` for smart/static
     props; origin and angles from the first node; the emptied old solid entity is deleted; undo
     `To Entity` / `Untie from entity`; no material change.
   - The class bar buttons and the SolidClass-only class combo of §9.6.
   - `line` ignores its colour (yellow with one target, orange with several when selected);
     `selected_line` uses it; sphere, point/vecline, iconsprite, drawangles and wirebox as §10.
   - 2D views only: the 24-unit forward line of a selected entity and the "targetname classname"
     label (Show Entity Names, default on). No I/O lines in the viewport.
   - Plain paste keeps names; Paste Special's unique/prefix options run the §12.2 generator and
     rename references inside the pasted set only.

Precompute server-side: parse every FGD once (they change only with the game) into JSON:
classes with resolved bases, ordered variables (type id, storage, subtype, defaults, choices with
bDefault, metadata), inputs/outputs with types and descriptions, helpers (name, params, KV3),
tags, bbox, colour, class metadata, entity groups, vis-group filters. Also ship the helper
registry table and the type/alias tables above as static data. The browser then needs no FGD
tokenizer, only the runtime rules (default fill at SetClass, defaults-on-read fallback, fixup,
validation, row list and widget mapping).

Open (genuinely unresolved, and why):
- **The name of the command-line switch with token 0x3d828e37** (threaded procedural jobs, §6.1).
  - The hash function is confirmed: tier0 hashes each argv with MurmurHash2 over the
    ASCII-lowercased text, seed 0x31415926, the `-` included. Three known switches reproduce
    their constants.
  - No string matches it. Every ASCII and UTF-16 string, and every token of them, from all 22
    archived DLLs was hashed as is, with `-`, and with `+` (about 1.3M candidates). A dictionary
    of 1–3-word combinations of threading/procedural/smart-prop words was hashed too (2.5M
    candidates).
  - Hammer passes only the precomputed token, so the literal is not in hammer.dll; it was
    presumably hashed at compile time.
  - Behaviour is still fully known: the switch defaults to on, and only the `0` value matters.
- **Minor, outside the mapped code:**
  - the form of the name an AssetBrowse pick stores (`IAsset` vf0 in assetsystem.dll);
  - the escape rules for quoted KV3 keys (tier0 0x180225330). BodyGroupChoices keys only reach
    them for non-identifier group names.

## Units and the player hull [D]

- **1 unit = 1 inch.** hammer.dll's own attribute help says so ("In game units, i.e. inches", ModelDoc
  animation compression), and the FBX importer lists `FBX_UNIT_INCHES` / "Inches".
- **Player hull 32 x 32 x 72.** `CSweptPlayerHullHelper` (FGD helper `sweptplayerhull`, factory
  `0x1802c07e0`) bounds the hull in `0x1802c09c0` (it draws cylinders: HELPERS_LIGHTS.md §2.5): min = origin - (16, 16, 0), max = origin + (16, 16, 72)
  (constants `0x181e51d84` = 16.0, `0x181e51dd4` = 72.0). So a standing player is 72 units tall.
- **info_player_start** is drawn by the `editormodel("models/editor/playerstart.vmdl", "fixedbounds")`
  helper (factory `0x1807e46d0`): the crash-test-dummy editor model, with its bounds fixed to the model's
  (see "Model helpers" below). The dummy is 14 x 26 x 71 units (model bounds (-5.97, -13.13, 0.12) to
  (7.66, 13.13, 71.39)), so it stands inside the 32 x 32 x 72 player hull.

## Model helpers (editormodel / studio / studioprop / model) [D unless marked]

Build 20261124 addresses. One factory, `0x1807e46d0`, serves all four FGD helper names; it creates a
`CModelHelper` (0x5d0 bytes, ctor `0x1807e1c20`, vftable `0x181751c38`).

- **Model name.** If the helper's KV3 block has `preview_modelname` (naming an entity key) and the node
  has game data, that key's value wins; a block `model_from_key` with `source_key` / `value_to_vmdl`
  maps a key's value to a model. No model helper in CS2's FGD has a block with these keys (only
  `prop_static`'s `model()` has a block: `static`, `extra_vertex_data`), so the browser ports neither. An entity's
  `extra_vertex_data` element draws whatever the argument (SMART_PROPS_HAMMER.md §5, `extra-streams.ts` `entityStreams`). Otherwise
  the first helper argument is the model name, unless it is empty or one of the six keywords in table
  `0x1821deb30` (`static`, `fixedbounds`, `castshadows`, `nobounds`, `posable`, `postocclusionquery`); then
  the model comes from the entity's `model` key and the keyword scan starts at argument 0 instead of 1.
  The name is stored at helper +0x570. The model load (`0x1807e9ec0`) builds the resource name: with
  no extension (e.g. `models/editor/info_target`) or `.mdl`, `0x18139fb80` sets the extension to
  `.vmdl` (`CBufferString::SetExtension`); any other name goes through `0x18139fa40` as it is.
- **Arguments** (parser `0x1807e9910`, case-blind compares from the start index):
  - bounds mode out-param, stored at helper **+0xf0**: default **1**; `fixedbounds` → **0**; only if
    fixedbounds is absent, `nobounds` → **2**;
  - render flags, default 3: the `editormodel` helper name, or a class with the `editorobject` tag,
    clears bits 0-1 (no shadow casting); any other gets |= 0x20; `static` |= 4; `postocclusionquery` |= 0x100;
    `castshadows` |= 1 (only if bit 0 is still clear); a `PosableSkeleton` model |= 0x10;
  - then `extra_vertex_data`, `lightModeTint` / `lightModeTint2` colour arguments, `defaultAnimation`.
- **Model bounds** (`CHammerModelInstance` +0x18 / +0x24, read by `0x181432770`; computed by
  `0x18142e900`, rerun when body groups change): start as the point (0,0,0) — the origin is always
  inside — then grow by the bounds of every LOD 0 mesh (per-mesh LOD byte 0, or bit 0 set) whose
  `m_refMeshGroupMasks` entry shares a bit with the current mesh-group mask (below). A mesh's bounds
  are its render mesh's (+0x190 / +0x19c: the union of its scene objects' `m_vMinBounds` /
  `m_vMaxBounds`). For info_player_start that is (-5.97, -13.13, 0) to (7.66, 13.13, 71.39).
- **Helper bounds** (bounds update `0x1807eeb30`). Two boxes, offsets from the origin: +0xc0 (local)
  and +0xd8 (world-axis aligned):
  - mode 0 (**fixedbounds**): both = the model bounds unchanged — no angles, no scale;
  - mode 1 (default): +0xc0 = model bounds × scale; +0xd8 = the model bounds scaled and turned by the
    instance angles, re-boxed (`0x180bfc8c0`). When the instance poses a skeleton, `0x181430050` grows
    both: it returns false unless the model has bones and the instance animates or plays a
    sequence / animgraph (`0x18142e510`), so for unanimated models it never applies (the browser
    poses no skeletons);
  - mode 2 (**nobounds**): both = model bounds × scale.
  - The instance (helper +0xb8) is a `CHammerModelInstance`: origin +0x930, angles +0x93c, scale
    +0x948 (default 1,1,1). Its angles are the entity's: `CMapEntity::SetOriginAndAngles` (vf 0x350,
    `0x1808517d0`) stores the CMapPoint origin (+0xa0) and angles (+0xac), then calls every helper
    (entity +0x180 count, +0x188 array) with vf12(origin) and vf13(angles); `CModelHelper::vf13`
    `0x1807eb1d0` hands the angles to the instance (`0x180983ab0`, +0x93c) and reruns the bounds update.
    Scales go the same way through helper vf14 (`0x180851750` → CMapPoint +0xb8).
- **vf61 `0x1807ef900`** hands the +0xd8 box out as origin + offsets (`0x18081fdc0` = origin) to the
  first output; with mode 2 it stops there, so a `nobounds` helper adds nothing to the entity's
  selection / culling bounds.
- **Picking** (IHitTestable vf0 `0x1807ee5b0`): the ray must first hit the helper's bounds box
  (`0x180bfe420` against the box from `0x1807e96f0`); only then is the model itself traced
  (`0x18143af30` on the instance at helper +0xb0). So a model is picked by its triangles.
- **Selection box** (`CModelHelper::vf2` render `0x1807ed8a0`): drawn when **ShowSelectionBounds**
  (settings +0x25d, `0x1824c96cd`, default **true**; "Show selection bounding box") is set, the node's
  selection state (+0x1f0, `0x18081fe80`) is neither 0 (not selected) nor 2 (being transformed:
  `CObjectSelectionSet::vf57` `0x180933750` sets 2 on every selected node and begins each node's
  ITransformable transform; vf62 `0x1809345f0` restores the saved state), the bounds mode is not 2,
  and the context has no pick override (`0x18141d1e0`). It is the **local** box (+0xc0), turned by the
  instance angles (`0x1809833d0` → AngleMatrix `0x180bf5060`) and placed at the origin — so it turns
  with the entity even with fixed bounds — drawn by `0x181412b50` in colour **0xfffad78c =
  (140,215,250)**, render mode 3 in 3D views and 4 in 2D views (mode table `0x181a3e254`: flags 0x01 /
  0x11; flag 1 selects `materials/tools/wireframe_vertex_color.vmat` in `ToolMaterials_GetTable`
  `0x18143dd30`), with depth bias 3.0 in orthographic views (`ctx+0x38 → +0x68 == -1`) and 0 in 3D.
- **Body groups and mesh groups.** CS2 models have no body-group table: the runtime model builds it
  from `m_meshGroups` (meshsystem.dll `0x18001aa00`). For mesh group i: `_#&` starts the choice name,
  `_@` the choice number (`V_atoi`); the text before them is the body-group name, matched case-blind
  (lookup `0x18003a3a0` hashes the lowercased name). Groups are made in order of first appearance;
  each mesh group is appended to its group as the next choice with mask bit i (the number only names
  an unnamed choice, `%d`); the group mask is the OR of its choices (record 0x50 bytes: +8 name, +0x10
  choice masks, +0x28 choice names, +0x40 group mask, +0x48 listed in `m_BodyGroupsHiddenInTools`).
  The mask (`0x1810b9820`): start from `m_nDefaultMeshGroupMask`; for every body group take its choice
  from the entity's `bodygroups` (BodyGroupChoices KV3 text, parsed by `0x1810b9f70`; names are tier0
  global symbols, whose hash lowercases A-Z) — **0 when the group is absent**, or when the choice is
  out of range — and set `mask = (mask & ~groupMask) | choiceMask`. `CModelHelper::vf15` `0x1807eb2f0`
  reacts to `bodygroups` (`0x1807ee900`) and `skin`. The per-group override array at helper
  +0x150/+0x158 (setter `0x1807ee100`) is filled only by the Dota `dota_obstruction` / `ent_dota_tree`
  factory (`0x1807fc030`).
- **Skin (material groups).** `CModelHelper` applies `skin`, `bodygroups`, `directlight` and the model
  state right after the model loads (`0x1807ee7a0`, from the load `0x1807e9ec0`) and again when a key
  changes (vf15 `0x1807eb2f0`). `skin` goes to `CHammerModelInstance` `0x181439350`, which stores it as
  the model state's material-group name (`0x1810ba720`: state +0x28 name, +0x30 lowercased token,
  change flag 4; the state starts as `"default"`, `0x1810b9950`) and reapplies the state (`0x181439b90`).
  The runtime model (meshsystem.dll `0x18001d0d0`, at load) stores each group's lowercased name token
  (+0x298 / +0x2a0) and maps every material of **group 0** to its index there, the first occurrence
  winning (+0x2b0 map, insert `0x18001e960` keeps an existing key). The group index is the first group
  whose token matches (hammer.dll `0x1810aa5b0`); none → −1. `CMeshInstance_Imp::vf3` (SetMaterialGroup)
  → `0x180008b10` remaps every draw: material → index in group 0 → that group's material at the index
  (`0x18003a720`); null when the material is not in group 0, the index is past the group's list or the
  group is −1, and a null entry keeps the draw's material (`0x1800083e0`). Group names come from
  `m_materialGroups` (+0x110 / +0x118 in the runtime model, 0x20 bytes each: name, materials).
- **Model colour** (`CModelHelper::vf2` render `0x1807ed8a0`, passed as the instance tint to
  `0x1814379e0`; helper flag +0x140 bit 8 drops it):
  - in a view whose render mode is 0 (wireframe): the node's render colour `0x180865590` (its colour
    options argument is the render context's +0x80, which only the context constructor `0x18140e8f0`
    writes, to null): selected (selection state +0x1f0 ≠ 0, so also while transformed) →
    **SelectionWireframe** (settings +0x15c, default **(80,200,255)**); not selectable (+0x371 clear) →
    **(100,100,100)** (`0x181766c08`); otherwise **(220,220,220)**, replaced by every node from this one
    up the parents that answers vf 0x550 — only CMapGroup does (`0x1809ebd60`: its colour +0x498 while
    **Usegroupcolors**, settings +0x87, default **true**) — so the outermost group wins;
  - in the other render modes: the node's tint (vf 0x618). `CMapEntity::vf195` `0x180896400` returns
    +0x1824: `rendercolor` parsed by tier0 `V_StringToColor` (`0x18084f3b0`: a 6- or 8-character string
    without whitespace is hex RRGGBB[AA]; else three integers → alpha 255, a fourth sets alpha; fewer
    than three or a value past 255 → (0,0,0,255)), alpha replaced by `renderamt` (+0x1827); white
    (0xffffffff, `0x180811783`) until set. With `color_blend_noise` ≠ 0 (+0x1828) it is blended toward
    `altrendercolor` by noise; no CS2 FGD class has those keys.
  - What the shaders do with the tint (pixel and vertex shaders decompiled from the CS2 vulkan vcs;
    the tint reaches them per instance as RGBA8, RGB sRGB → linear, × a per-view colour):
    - wireframe: generic's `S_MODE_TOOLS_WIREFRAME` and `csgo_tools_wireframe.vfx` (the csgo shaders'
      ToolsWireframe mode) output the tint (csgo: `g_flOverrideColor` instead when its w ≥ 0);
    - RGB: albedo × tint.rgb in generic, csgo_complex, csgo_simple, csgo_unlitgeneric, csgo_foliage,
      csgo_weapon; csgo_vertexlitgeneric: lerp(albedo, albedo × tint.rgb, saturate(mask +
      g_flInverseBlendTint)), g_flInverseBlendTint = F_NOTINT ? −1 : 1 − F_TINT_MASK (an expression in
      its features), mask = `g_tTintMask`.r with F_TINT_MASK, else the colour alpha; csgo_customweapon
      never reads the instance colour;
    - translucent (F_TRANSLUCENT) alpha = tint.a × colour.a × `g_flOpacityScale` in generic,
      csgo_complex, csgo_vertexlitgeneric, csgo_weapon, csgo_character (character: × the instance's
      +0x1c float too);
    - alpha test (F_ALPHA_TEST): discard when colour.a < `g_flAlphaTestReference` (default 0.5) —
      generic in its forward shader, csgo_complex / simple / vertexlitgeneric in their Depth mode
      `csgo_depth_only.vfx`, csgo_weapon / character in their own depth combo;
    - csgo_weapon and csgo_character drop pixels while tint.a < 1: discard when 2·tint.a − 1.5 +
      blue-noise < 0, in every combo (screen-door transparency from `renderamt`);
    - not ported, because they need more than the colour texture: csgo_environment (tint weighted by
      `g_tHeight1`.g and `g_flModelTintAmount` with a luminance-preserving blend), csgo_environment_blend
      (vertex-colour blend masks), csgo_character's RGB tint (mix(1, tint, `g_flModelTintAmount`) ×
      `g_vColorTint`, then its own path), csgo_glass, csgo_foliage's alpha (× a grazing-angle mask and
      alpha boost). The browser draws those untinted and opaque.
    - The `ToolsWireframe` layers in `SetupRenderLayers` are the wireframe overlay on shaded modes
      (view +0xbc ≠ 0; their bool attribute = depth test).
    - Browser: thumbsrv sends each material's shader and parameters (`MaterialLook.cs`, in `/model`
      and `/matinfo`); `lib/vmdl/material-look.ts` holds the rules, `features/models/model-material.ts`
      runs them in the fragment shader (the dither uses a screen-space hash instead of the blue-noise
      texture).
  - A CMapGroup's colour is random, set on every construction (OnConstruction vf10 `0x1809eb8d0`, so on
    creation and on load): hue = `RandomFloat(-0.25, 0.45)`, + 1 when negative, × 360; HSV → RGB
    (`0x180bf9ad0`) with saturation 0.6 and value 0.75; channels × 255 truncated.
- **Material override** (`CModelHelper::UpdateMaterialOverride` `0x1807ef0e0`): reads the entity's
  `materialoverride`; only a name with the `vmat` extension (tag 0x74616d76) is loaded. The loaded
  material is kept at helper +0x510 and replaces the model's materials; an empty or non-vmat value
  clears it.
- **Selected objects** (`CMapView::SetupRenderLayers` `0x180173d60`; settings block `0x1824c9470`,
  loader `0x180848e20`):
  - The selection stencil passes run unless the view's render mode is 0, wireframe — "3d Wire" in a
    3D view and the 2D views (IToolRenderableViewHost slot 4, `+0x88 == 0`; UI.md "View types and
    render modes") — and only when **ShowSelectionOutline**
    (+0x100, `0x1824c9570`, default **true**) is set and the active selection set reports a selection
    (`0x18089f400` → set vf 0x68), or when the active tool's WantsSelectionStencil (tool vf37) is true.
    Selected scene objects go into `SelectionStencilNoDepth` (copied to R) and `SelectionStencil`
    (depth-tested, G); prefab selections into B / A.
  - **SelectionOutline** (`materials/tools/selection_outline.vmat`, shader `tools_selection_outline.vfx`,
    no material params) reads that texture (`InputTexture`) and four colours, set by token hash:
    `OutlineColorA` **(255,183,45) a 1.0**, `OccludedColorA` **(228,210,176) a 0.5**, `OutlineColorB`
    (255,64,45) a 1.0, `OccludedColorB` (228,180,176) a 0.5 (`0x180175cfe`; the alphas are forced, the
    RGB comes from the colour). The active tool may replace both A colours: tool vf38
    GetSelectionOutlineColor — the tool is `view+0x58 → +0x20` (session) `→ +0x120` (CToolManager)
    `→ tools[+0x60]`. Only two tools answer: **CToolLocator** `0x180336e10` → **(128,224,32)**, and
    **CToolWorkPlane** `0x1803cb430` → the colour block's `Grid0` entry (settings +0x128), which is
    never filled by default (the global is zero-filled and `SetDefaultColors` `0x180847d50` skips block
    +8..+0x24; only Custom 2D Colors copy it in), so **black**. Both also return true from vf37.
  - The pixel shader (decompiled from its SPIR-V): s = (sum of the 8 neighbours) × 0.25, c = clamp(s);
    ring = c.xz × (1 − clamp(centre × (s − 1))).xz; discard when max(ring) < 0.001; colour =
    lerp(lerp(OccludedA, OutlineA, c.y), lerp(OccludedB, OutlineB, c.w), ring.x > ring.y ? 0 : 1);
    alpha × max(ring). So the ring is a one-pixel kernel: full strength on the outside pixels next to
    the shape, faded on the inside edge, occluded colour where the depth-tested coverage is missing.
    Its `D_DEPTH_OUTLINE` combo (**SelectionOutlineDepth2**, +0x101, default **false**) adds edges
    where the depth jumps inside the selection.
  - **SelectionOverlayLayer** (stencil ref 5, `tools_selection_overlay.vfx`) outputs the vertex colour
    (with `OverrideColor` / `OverrideColorFactor`, 0 in `selection_overlay.vmat`): it tints tool
    geometry that carries **SelectionOverlay** (255,183,45) with alpha **SelectionOverlayAlpha_2** ×
    255 (`HammerSettings::ColorToRGBAWithAlpha` `0x180847540`) — selected faces, static overlays
    (`COverlayRenderable`), `CBaseHelper` boxes (`0x180820470`). No model-helper code reads the
    overlay alpha, so **selected models get no tint**, only the outline.
    **Corrected (2026-12-01):** COverlayRenderable draws a full-viewport SelectionOverlay rectangle
    into SelectionOverlayLayer, so selected models are tinted at 46/255 while DrawSelectionOverlay is
    on (TOOLBAR.md Appendix B §5).

Browser port: `web/src/features/models/` (helper args and boxes `editor-model.ts`, renderer
`components/EditorModel.tsx`, outline `selection-outline.ts` + `components/SelectionOutlinePass.tsx`
— the same mask as Hammer: the selected meshes alone into the view's own stencil (bit 1 without, bit 2
with the view's depth test), turned into R / G of a mask copied off the drawing buffer, and the shader
as ported; selected world meshes are
outlined too), `web/src/lib/vmdl/` (`model-json.ts`, `body-groups.ts`, `material-groups.ts`), `render-color.ts` and
`web/src/lib/vmap/entity-color.ts` (tint, `V_StringToColor`, group colours — loaded and pasted
CMapGroups get one); geometry from tools/thumbsrv `GET /model?path=…vmdl` (`ModelExport.cs`: LOD 0
meshes with bounds and group masks, mesh groups, material groups, draws; CS2's meshopt-compressed vertex / index buffers are decoded by ValveResourceFormat). Only the
local dev server proxies `/model`; there is no hosted build (the deploy files were removed in 3e2b8f2).


## 9. Brush entities (Tie to Entity / Move to World)

Build 20261124. A brush ("solid") entity is a `CMapEntity` whose GD class has type **5**
(`@SolidClass`, GDclass+0xc; §1.2 implicit tag `solid`) with map nodes (meshes, groups …) as its
**children**. The entity carries the keyvalues and I/O; the geometry lives only in the children
(D: Tie moves the meshes into the entity with node vf57 AddChild, §9.3).

### 9.1 Commands and bindings (D)

| command | context | key | handler | does |
|---|---|---|---|---|
| `TieToEntity` | HammerEditorSession | Ctrl+T | `Cmd_TieToEntity` 0x1801407c0 | session part 0x180141450 → `CMapDoc_TieToEntity` 0x1808889a0 |
| `MoveToWorld` | HammerEditorSession | Ctrl+Shift+W | `Cmd_MoveToWorld` 0x180141390 | → `CMapDoc_MoveToWorld` 0x180887480 |

Both take the active selection set as a node list (0x18089fd10). Labels: viewport context menu
"Tie To Entity" / "Untie From Entity" (CONTEXT_MENU.md §4, 0x18039cb53) and the main menu builder
0x1801d4260 (S). `MovePropsToWorld` (Ctrl+Shift+T, "Move Props to &World") is a different command
(models → editable meshes), not the inverse of Tie.

### 9.2 Which nodes are eligible: `TieToEntity_GetEligibility` 0x18087c940 (D)

Returns a bit set per node:
- **1**: the node is exactly a `CMapMesh` (vf120 IsExactClass "CMapMesh").
- **2**: a `CMapSmartProp` (IsKindOf), or an entity whose GD class has the metadata bool
  **`static_prop`** (`GDclass_IsStaticProp` 0x1806a6e50 reads class metadata +0xc0; CS2's
  `prop_static`).
- A `CMapGroup`, a `CMapDeformer` or a **solid** entity: the OR over its children (+0x1f8 count,
  +0x200 handles), but **0 if any child is 0**.
- Anything else: 0 (point entities, paths, instances …).

### 9.3 Tie to Entity (D unless marked)

Session part (0x180141450):
1. Walk the selection. The **first** node that is a `CMapEntity` with a GD class of type 5 triggers
   one Yes/No question through the message-box hook `g_pfnHammerMessageBox` (0x1824ccb50, called by
   0x18089c2c0 with flags 2 at 0x180141547 [D]). The hook is 0x180127420 (set in AppInit by 0x18089c2d0):
   title `Hammer`; bits 0xa00 → `QMessageBox::critical`, else 0x400 → `warning`, else 0x1000 →
   `question`, else `information`; bit 2 → buttons Yes|No (0x14000) and the result is `pressed == Yes`,
   otherwise Ok (0x400) and true. So flags 2 is an **information** box with Yes / No [D]
   (port `utils/hammer-message-box.ts`, test `hammer-message-box.test.ts`):
   `You have selected an existing entity (a '%s'.)\nWould you like to add the selected objects to the existing entity?\nIf you select 'No', a new entity will be created.`
   (`%s` = that entity's classname, `entity_properties`+0x98). Yes: that entity is the target. No:
   a new one is made. Only that first solid entity is asked about.
2. `CMapDoc_TieToEntity(doc, existingOrNull)`.
3. Re-activate the tool of the current selection mode (`SetActiveTool(g_SelectionModeToToolId[mode], …, 1)`).

`CMapDoc_TieToEntity` 0x1808889a0:
1. Keep the selected nodes whose eligibility (§9.2) is non-zero; `kinds` = OR of their results.
   With **kinds == 1** (meshes only), `TieToEntity_ExpandGroups` 0x180883b20 replaces every selected
   CMapGroup and solid entity by its children (through 0x180878c20, which recurses over `children` +0x1f8 / +0x200 until a node is neither [D 2026-12-11; Ghidra 0x180878c30, this section's addresses are 0x10 lower]; port `expandTieGroups`, test).
2. Nothing eligible: message `There are no eligible selected objects.` (hook flags 1 at 0x180888e9e:
   an information box with OK, 0x180127420 [D]),
   return false. No undo is opened.
3. Undo group **`To Entity`** (`UndoRecordStateWithDesc`).
4. No existing entity, so create one:
   - classname = **`DefaultSolidEntityClass`** (0x180847830) when kinds == 1, else the literal
     **`func_brush`** (smart props or static props, alone or mixed with meshes).
   - `DefaultSolidEntityClass` = the user option **`SolidEntity`** (settings +0x50, General options
     "Default solid entity to create when using tie to entity", default empty; loader 0x180848e20)
     if non-empty, else the game's **`DefaultSolidEntity`** (`HammerGameSettings` +0x35c, read by
     0x18097ccb4 from gameinfo.gi `Hammer` merged with `scripts/hammerinfo.txt`, default empty).
     CS2's gameinfo.gi sets `"DefaultSolidEntity" "trigger_multiple"` (D, data). So **Ctrl+T on
     meshes creates `trigger_multiple`** unless the user option is set.
   - Node factory by the class's GD type (`MapNodeFactory_ForGDClassType`; type 0 when the class is
     unknown, which falls back to the CMapEntity factory). Create, `SetOriginAndAngles(0,0)`,
     `SetClass(name,0,0)` (so §3's default fill runs), add to the world (0x1808794c0), record the
     creation.
   - Then origin = the **first eligible node's origin** (+0xa0) and angles = its angles (+0xac)
     (node vf17 SetOrigin / vf18 SetAngles).
5. Record the state of the moved nodes (0x18086dea0). Then, for each node that is not the entity and
   whose parent is not already the entity: `entity->AddChild(node)` (vf57). If the node's old parent
   is a solid `CMapEntity` that now has **no children** (+0x1f8 == 0), that old entity is deleted
   (`CMapDoc_RemoveNode(old, 3)` 0x18088efa0). Flag bits [D 2026-12-11, Ghidra 0x18088efb0]: 1 records the removal
   (marks the world's element, undo vf 8 on node+200; a recorded node is not destroyed); 2 then removes the parent too
   when the removal leaves it with no children (a solid CMapEntity, or a parent whose vf 0x118 is true and
   0x180866bc0(parent, 0) false), recursively with the same flags; 4 keeps the node in its parent (skips vf 0x1d0);
   8 skips the removal events (0x180870950 / 0x18086f500); an unrecorded node without 4 / 0x10 is destroyed
   (element system vf 0xa0). vf 0x118 is IsGroup (CMapGroup 0x180089680 returns 1, the base 0x18009db60 0) and
   0x180866bc0 = 0x180864c00(p, 0) > 0, the instance referrer count (DEFORMERS.md §path). Port `tieRemovals`
   (tie-eligibility.ts), test. The detach 0x180887ef0 it starts with also removes the **target of a CMapInstance that was
   its last one** (vf 0x858 == 0, 0x180866bc0(target, 0) false after 0x18098fea0 cleared the reference), with the same
   flags, before the emptied parent, after giving the clipboard's instances of it a copy (0x1809f2560) [D 2026-12-23].
   Delete / Cut 0x1808a0570 asks 0x180866bc0 per node when its turn comes. Port `edit/remove-node.ts`,
   `edit/foreign-targets.ts`; a paste copies such a target back (0x18088ad30 → 0x18087ec60).
6. Select the entity, replacing the selection (`CSelection::SelectNode(entity, op 1, notify)`).
7. Fire `EventMeshesTiedToEntity_t {nodes, entity, bCreatedNew}` to the document listeners (S for
   the name, D for the payload). Return true.

No material is touched. The Tie path has no material code, and hammer.dll contains no
`toolstrigger` string at all (D). A tied mesh keeps its materials; Hammer does not paint
`materials/tools/toolstrigger.vmat` onto trigger classes.

FGD class types: the existing-entity question and the old-entity cleanup look only at type 5. The
class can be changed later in the object properties. With a solid entity selected, the class combo
lists **only SolidClass** classes (§9.6).

### 9.4 Move to World / "Untie" (D)

`CMapDoc_MoveToWorld` 0x180887490 (nothing happens for an empty selection; one without an entity still takes the undo
record and ends empty):
1. Undo group **`Untie from entity`**, record the state of the selected nodes.
2. For **every selected `CMapEntity`** (any class; the command does not check type 5), one by one in selection order:
   - collect its children that are map nodes (element IsA check against the CMapNode type symbol
     0x1824ca300);
   - re-parent each to the **entity's parent** (`parent->AddChild(child)`, as its last child) and add it to the
     selection (`SelectNode(child, op 2 add, no notify)`);
   - delete the entity (`CMapDoc_RemoveNode(entity, 3)` 0x18088efb0), even when it had no children; flag 2 takes a
     parent left empty with it, recursively (§9.3).
3. Finally `SelectNode(null, op 1 replace, notify)` (0x1808a2f10, from 0x1808874be's tail). The set's vf7
   0x1809378a0 calls 0x1801e0540 with flags 2: op 1 clears the set (vf 0xb8) and continues as op 2, and the
   add 0x1801e15e0 (flags bit 0 clear) asks vf89 0x1809369b0 about each item, which returns false for a
   null node, so nothing is added and the selection ends empty [D] (port `move-to-world.ts`, test
   `move-to-world.test.ts`).

So Ctrl+Shift+W deletes a selected point entity. The UI offers "Untie From entity" only for solid
entities (§9.6).

### 9.5 Storage and selection

- vmap: the entity is a `CMapEntity` element (`entity_properties` = `EditGameClassProps` with
  `classname` and the keyvalues, `connectionsData`; §3, §4). Its meshes are `CMapMesh` elements in
  the entity's CMapNode **`children`** array (DOCUMENT.md §2 attribute list; D that Tie moves the
  meshes there with AddChild). Nothing in the file marks an entity as "solid": that comes from the
  class's FGD type.
- Whether AddChild converts the child's stored origin to parent space was not read here (open).
- Picking and selection: SELECTION.md §2.3 (D, not repeated). A solid entity captures its children
  in Groups and Objects modes (clicking a tied mesh selects the entity); in Meshes mode the mesh
  itself is selected. Node vf95 `IsSelectionBlocked` blocks entities by class type 5.
- Drawing: tied meshes are ordinary CMapMesh renders. The node render colour walks the parents for
  vf 0x550 and only CMapGroup answers ("Model helpers" above, D), so a solid entity does not tint
  its meshes in wireframe.

### 9.6 Object properties class bar (D)

`CQHammerObjectPropertyWidget` (ctor 0x1801da470) puts three tool buttons next to the class combo,
bound to commands through `CQBindableCommandAction`:

| field | label | command hash | visible when (`UpdateClassBar` 0x1801dca60) |
|---|---|---|---|
| +0x180 | `Tie Selected Meshes to Entity` | 0xbbf4bca1 (TieToEntity) | no game-data node is selected **and** a CMapMesh is selected |
| +0x188 | `Tie Static Objects to Entity` | 0xbbf4bca1 | the first button is hidden **and** every selected node is a mesh, smart prop or `static_prop` entity |
| +0x190 | `Randomize Choices` | (RandomizeChoices) | summary +6: a selected smart prop, a CMapPrefab whose map has choice groups (0x18099a0a0) or a game-data node with a `randomizable` key (0x18083a7e0, FGD metadata 0x1806b27f0); **disabled** (not hidden) while Update To Current Version shows |
| +0x198 | `Untie From entity` | 0x3c06d9d4 (MoveToWorld) | a solid (type 5) entity is selected |
| +0x1a0 | `Update To Current Version` | (UpdateToCurrentVersion) | summary +7: a selected node's vf 0x5c8 is true: only CMapSmartProp has one (0x1809bd830: evaluated with another definition version, definition file not missing). Command 0x180141050, port `features/smart-props/update-version.ts` |

`SummarizeSelectionForClassBar` 0x1801dce30 computes a class-type mask over the selected game-data
nodes (type 5 → 4; the point-like types → 1, 2 or 0x28 through a jump table) plus those bools. The
mask becomes the class combo filter (+0x70) for `CQEntityClassComboBox::Populate` 0x1801b9830:
filter bit 1 (value 2) admits type 5 (solid) classes, bit 0 the point-like types, bits 2/3/4 types
10/11/12. Type 1 (`@BaseClass`) is never listed. So with a solid entity selected the combo shows
only SolidClass classes, and with a point entity only point-like classes.

## 10. Entity helpers for func/trigger/point classes

Common rules: every helper draws in render pass 5 unless noted. `CBaseHelper::vf43` visibility,
**Show helpers** and **Show game objects only** are in TOOLBAR.md §4 (D, not repeated): vf45 classes
hide when Show helpers is off; vf46 classes hide with game-objects-only unless the entity is
selected. "Selected" below means the helper's node selection state (+0x1f0 via 0x18081fe80) is not
0. Colours are RGBA bytes. The settings colour table is settings+0x120 (SELECTION.md §6):
`Selection` +0x14c (255,255,0), `SelectionOverlay` +0x150 (255,183,45), `SelectionAdd` +0x154,
`SelectionWireframe` +0x15c (80,200,255), `Entity` +0x148 (220,30,220), `HandleColor` +0x190
((255,255,255) with WhiteOnBlack, else black). Defaults from SetDefaultColors 0x180847d50 (D);
names from the store order of the Custom2DColors loader 0x180848440 (D).

### 10.1 What CS2's FGDs use (D, game/core and game/csgo *.fgd of the 20261124 install)

Helper counts over all classes: iconsprite 102, line 86, studio 56, sphere 54, editormodel 45,
box_oriented 11, model 10, drawangles_local 7, selected_line 4, vecline_local 3, drawangles 2,
wirebox 1, cylinder 1, keyframe 2, animator 2. The last three are not registered helpers (§2), so
Hammer warns `Can't find helper` once and draws nothing for them [D 2026-12-11, Ghidra build: none of the 194 HelperRegistry_Register calls (0x18080c820) names cylinder, keyframe or animator; HelperRegistry_Create 0x18080c5f0 then returns 0, and in mode 3 keeps a 256-name seen list (0x1824c72d0) so the Warning prints once per name. The entity paths pass doc+0x680 as the mode (0x18085fed0, 0x18089932a), and CMapDocSession's CMapDoc ctor call 0x180163152 sets it to 3].
**door_helper, door_handle, axis, localaxis and axisrotator are used by no CS2 FGD class.** (Smart prop locators use the
rotator: HELPERS_LIGHTS.md §2.12.)

| class | helpers in CS2's FGD |
|---|---|
| func_door | `drawangles_local{ angles_key = "movedir" }` |
| func_movelinear, func_button / trigger_push | `drawangles_local{ angles_key = "movedir" }` / `"pushdir"` |
| func_door_rotating, func_rotating, trigger_multiple, trigger_teleport | none. **trigger_teleport draws no line to its destination** |
| func_brush | `sphere(fademindist) sphere(fademaxdist)` |
| prop_door_rotating | `model()` only |
| point_teleport | `editormodel("models/editor/axis_helper_thick.vmdl")`, no line to its target |
| info_teleport_destination, info_player_start | `editormodel("models/editor/playerstart.vmdl", fixedbounds)` |
| info_player_terrorist / _counterterrorist | `studio("characters/models/shared/spawn/{tm,ctm}_spawnpoint.vmdl")` |
| path_track | `cylinder(…)` (unregistered), `drawangles{}`, `line(255 255 255, targetname, target, targetname, targetname)`, `color(255 192 0)`, `size(16 16 16)` |
| point_servercommand, point_clientcommand | no helper: `size(-8 -8 -8, 8 8 8)` box only |
| logic_auto, logic_case, logic_relay, logic_timer, math_counter, logic_compare, logic_script … | `iconsprite("editor/<classname>.vmat")` |
| ambient_generic | `iconsprite("editor/ambient_generic.vmat") sphere()` |

### 10.2 `line` / `selected_line` / `nodelink`: `CLineHelper` (factory 0x1807ded80, D)

Positional params (tokens): `r g b, findKey, myValueKey [, unused, mySourceValueKey]`; fewer than
5 → no helper. Stored: colour bytes +0x250..+0x252 (+0x253 stays 0), findKey +0xf0, myValueKey
+0xa0, param 6 +0x190 (not read by the paths below), param 7 +0x140; `selected_line` sets +0x254.
- **Targets** (+0x1e0): every entity in the world whose `findKey` equals the value of this entity's
  `myValueKey`. For findKey `targetname` the world's name lookup (0x18092bad0: hashed name index,
  wildcards) returns all matches; for another key `world->vf 0x4e0(key, value)` returns one. Rebuilt
  when `myValueKey` changes (vf15 0x1807df2f0) and fully by vf25 0x1807dfc40; a deleted target is
  dropped (vf26 0x1807df1e0).
- **Sources** (+0x218): the same search with the value of `mySourceValueKey`. Without that param
  the entity itself is the only source.
- Draw (vf2 0x1807df7f0, every pass except 4): for each visible source and each visible target, a
  line between their origins (0x181415d40). `selected_line` draws only while the entity is selected
  (0x180866d80).
- Colour: `line` **ignores its colour parameter**. Unselected: the node render colour
  ((220,220,220), or the outermost group colour; 0x180865590). Selected: **Selection (255,255,0)
  with one target, (255,183,45) with several**. `selected_line` always uses the FGD colour bytes
  (alpha byte 0 [D]; whether the line draw uses that alpha was not read). In the pick pass the line
  gets the helper's pick id, render mode 3 and line width 2.0 [D 2026-12-11: the setter is 0x18141ff20
  (Ghidra's 0x18141ff10 is mid-function); it stores ctx+0xc0, which the batch key FUN_18141cf60 reads, and on a wire
  mode (flags bit 1) a non-zero width adds material flag 0x100 (FUN_181440ce0's wide-line variant)]. Port: `LineHelperPick.tsx`,
  a width-2 pick-layer line of every CLineHelper segment with its entity per segment (`HelperSet.pick`); test.

### 10.3 `point` / `vecline` / `vecline_local`: `CPointHelper` (factory 0x18019dba0, D)

Params: `key` (default `origin`), `r g b` (default white), then the flags `draw_unselected`,
`requires_breakable_model`, `hideifzero`. `vecline_local`: the key's vector is in the entity's
local space. Visible (0x18019e240) when the entity is selected or `draw_unselected` is set; hidden
when `hideifzero` is set and the vector is (0,0,0); with `requires_breakable_model` only when a
model helper's model has `break_list`. Draw (vf2 0x18019e360): a 10-unit marker at the point (pick
id; draggable through CBasePointGizmoHelper) in Selection yellow while its handle is the active one
(+0xc4 == 0), SelectionAdd while hovered (+0xc0 == 0), otherwise the FGD colour [D 2026-12-05]. CPointManipulator
(pointmanipulator.cpp): vf13 0x18019eb10 sets +0xc0 to the hovered handle (−1 none), vf10 0x18019ea40 resets the
previous helper's +0xc0 and creates its gizmo (0x18011cc70); its command SelectPoint (bind PointManipulator/
SelectPoint = LMouse, 0x18019ea00) calls FUN_1800c5370(helper, hovered): +0xc4 = that handle and the gizmo goes
to vf72's position with the frame vf0x230 gives (identity: world axes) and the session's snap settings; vf16
(deactivate) calls it with −1. The gizmo listener: begin 0x1800c5cb0 undo "Transform point" + MarkElement;
ticks 0x1800c5db0 → vf73 0x18019e620: +0xec = the point in entity space; the key gets "%g %g %g" of it carried
back to world space, or of +0xec itself for `vecline_local`, then 0x1808670d0. Port: `features/helpers/
point-handle.ts`, `point-handle-store.ts`, `components/PointHandles.tsx` (the browser's TranslateGizmo on a
world-axes target; the hit square is 2·10 px [D 2026-12-11: the marker builder 0x181415550 draws the sprite at size + size and then, unless the context is 4, a render-mode 0x1f pick quad of (size + size)² at the point through 0x18141eb70; size 10 from vf2's 0x181415920 call]), with alpha
255 when the entity is selected else 128. `hideifzero` applies only to `vecline_local` (+0xf9). Plus a line from the
entity origin to the point in the FGD colour (depth modes 3 and 10 when selected, mode 6 otherwise).

### 10.4 `sphere`: `CSphereHelper` (factory 0x1807f7990, params 0x1807f7a80, D)

Positional: `radiusKey` (default `radius`), `r g b` (each 255 when missing, so white: the factory's yellow
+0xb8 0xff00ffff is always overwritten by 0x1807f7a90 [D 2026-12-05]), then the flags
`singleSelect`, `alwaysRender`, `originKey <key>`. KV3 form: `radius`, `edge_fade`, `color`,
`unselectedColor` (default **(128,128,128)**), `singleSelect`, `alwaysRender`. Draw (vf2
0x1807f80b0) only when radius > 0 and (`alwaysRender` or the entity is selected; with
`singleSelect` only as the single selection, 0x180820170 in 20261112 [D]: the current-mode set holds one item, this entity).
- 3D views: a 12×12 wire sphere (0x18141c200) at the origin (or at the `originKey` point), colour =
  selected ? color : unselectedColor. With `edge_fade`, a second sphere of radius
  max(0, radius − edge_fade) at half alpha.
- 2D views (vf2 hands a 2D view, 0x18141e220 in 20261112, to vf71 0x1807f8290 past the same gate) [D 2026-12-05]:
  a 32-segment circle (0x181413be0) in the view plane (camera right / up, 0x1814223d0 / 0x181422400) at the
  **origin** (not the originKey point), colour = selected ? color : unselectedColor at alpha 0xff; with `edge_fade`
  and a fade value > 0 a second circle of radius max(0, radius − fade) in the **same** colour (no halving). When
  selected (vf70) four white points (0x181415920, size 4.0, style 1) at origin ∓right·r, ±up·r.
- Radius handles: the hit test (sub-object vf0 0x1807f86b0) runs in ortho views only, editable, r > 0, selected:
  s = origin on screen, d = (int)|screen(origin + right·r).x − s.x|; (s.x, s.y − d) within 6 px, then
  (s.x, s.y + d), (s.x − d, s.y), (s.x + d, s.y) within 4 px (|dx| ≤ t and |dy| ≤ t, 0x180939270) → handle 1..4.
  CSphereManipulator (spheremanipulator.cpp, 0x1802bdb40; bind SphereManipulator/Drag = LMouse): cursor
  SizeVer for 1/2, SizeHor for 3/4; begin 0x1802bdc70 in a 2D view: undo "Modify Radius" + MarkElement; tick
  0x1802bdda0: the cursor's world point snapped by CSnapContext(GetGridSize) → CWorkPlane::SnapPointToGrid
  (whatever the snap toggle), the origin through screen and back, radius = |p − o|; 0x1807f8620 rounds it with
  rintf (_fdrint, ties to even) and writes the radius key as `%g`, then 0x1808670d0. Phase 6 (end) is a no-op.
  Port: `features/helpers/sphere-helper.ts`, `helper-shapes.ts sphere` (`HelperView.plane` in 2D views),
  `components/SphereRadiusHandles.tsx`. [D, 2026-12-06] the point size: 0x181415550 puts 2·size in the sprite
  vertex and tools_sprite's GS (F_PER_POINT_SIZE) emits a square that many px wide, so the handles are 8 px
  (`markerPx(4)`, CUT_TOOL.md Part D §0.3).

### 10.5 `iconsprite`: `CIconHelper` (factory 0x1807d7310, D)

Image = the first positional param, or KV3 `image`. KV3 `tintKey` names a colour key. The name is
lower-cased; a name starting `editor/` gets `materials/` prepended; the extension is forced to
`.vmat` (`SetMaterialByName` 0x1807d7e30). Draw (vf2 0x1807d7c30, pass 5, needs a material): a
sprite at the origin through 0x181418de0 with the per-vertex colour +0xc0 [D 2026-12-11, Ghidra build: +0xc0 is a Color, not a size; the ctor 0x1807d7320 sets it from 0x181de9d84 = 0xffffffff (white, NaN when read as a float), vf15 0x1807d7a30 stores the tintKey colour there, and the draw 0x181418df0 copies it into the vertex's last field; the size is +0xb4, from SetMaterialByName (material float, <= 0 → 1.0)]. When selected, a first sprite pass uses the selection sprite material set
(0x1824c58a0 / 0x1824c4dc0); then the sprite is drawn tinted by the node display colour
(0x18085f590). With `tintKey`, the key's colour is converted to HSV, V is raised to at least 0.3,
and converted back (vf15 0x1807d7a20). Visibility: vf46 (hidden with game-objects-only unless
selected, TOOLBAR.md §4).

### 10.6 `drawangles` / `drawangles_local`: `CAnglesHelper` (0x1807f93d0 / 0x1807f9570, D)

KV3 `angles_key` (the key holding the direction, e.g. `movedir`; empty → the node angles +0xac),
`draw_basis_vectors`, `forward_color`. `_local` composes the key's angles with the entity's rotation.
Draw (vf2 0x1807f9830): a forward arrow **16** units long with a cone head (0x181413f50) in
`forward_color` or **HandleColor**; with `draw_basis_vectors` also red, green and blue axis lines.

### 10.7 `wirebox` / `wirebox_local`: `CAlignedBoxHelper` (factory 0x1807d1ae0, D)

Params `minsKey, maxsKey` (other helper names on this factory take six numbers). [D 2026-12-11, Ghidra build]
The factory 0x1807d1af0 copies the key names to +0xa2 / +0xc2, sets +0xa0 = 1 (wire) and +0xa1 = (name is exactly
`wirebox`); vf15 0x1807d1e90 parses the keys into +0xe4 / +0xf0. Draw (vf2 0x1807d1ea0, pass 5): with +0xa1 the keys
are world points, else (`wirebox_local`) the origin is added; there is **no rotation**. The wire box goes out in render
mode 3 through 0x181412b60 in FUN_1808655a0's colour (selected → the selection colour, unselectable 0x646464) with
alpha forced to 0xff. Bounds (vf61 0x1807d23e0) follow +0xa1 the same way. When FUN_18141e220 holds (the render
context's view +0x68 == −1) vf2 calls 0x1807d20c0 instead (a shaded box FUN_180820480 plus a 0x13-mode box in
0x0000ff00, and in pass 6 a centre marker): not ported. No CS2 FGD class uses wirebox. vf46 visibility.

### 10.8 Helpers CS2 does not use (S/I, brief)

- `door_helper` → `CDoorHelper` (factory 0x1800f9dd0; keys `ajarangle`, `spawnpos`, `hinge_axis`;
  vf2 0x1800f9f10): in pass 5, only while the entity's `spawnpos` is 3 [D 2026-12-23]: the entity's local box (node +0x14c)
  in its transform turned by the helper's angles (+0xa8, matrix 0x180bf51f0 about the box frame's origin 0x181dced00, joined
  by 0x180bf8700), in the entity's colour (0x1808655a0); while the entity is selected (0x18081fe90) filled in mode 0x13 with
  alpha 0x40 and outlined with alpha 0x80; unselected it draws nothing. No CS2 FGD class has it, so not ported.
- `door_handle` → `CDoorHandleHelper` (0x1800fa500, key `hardware_key`; vf2 0x1800faeb0).
- `axis` / `localaxis` → `CAxisHelper` (0x1800a0de0): one key holding two points
  `"%f %f %f, %f %f %f"`, with draggable ends (CBasePointGizmoHelper); vf2 0x1800a1180.
- `axisrotator` → `CAxisRotatorHelper` (0x1800a22d0; vf2 0x1800a3410, colours (255,255,0) and
  white, speed text `%0.2f`).

### 10.9 Entity drawing that is not a helper (D)

- **`CMapEntity` IToolRenderCallbacks vf2** 0x1808956e0 runs after `CMapGameDataNode::vf2`, in
  **orthographic (2D) views only**, pass 5:
  - a selected entity gets a **24-unit line** from its origin along its forward vector (angles
    +0xac) in (255,255,0);
  - **Show Entity Names** (settings +0x94, key `ShowEntityNames`, default on; toggled by
    `ToggleEntityNames` 0x18013fef0 → 0x1808920e0, which flips it and invalidates every entity's
    render): the text `"<targetname> <classname>"` (always one space, also with an empty name: vf 0x7e0 0x180829430 gives "" there; so one space
    between) in the node display colour (node vf197: the FGD class colour), drawn by 0x18141c800 at
    the origin with offset (0, 12) and scale 1.0, render mode 0xc.
- **Parent/child lines** (`CMapGameDataNode::vf2` 0x180828380): FGD class metadata
  **`draw_line_to_parent`** and **`draw_lines_to_children`** (node +0x17e0 / +0x17e4) take `NEVER` 0,
  `ALWAYS` 1 or `WHEN_SELECTED` 2 (table 0x1821dee50). A line runs from the entity origin to its
  parent's origin (or to each child's), in Selection yellow when selected, else in the node render
  colour; skipped for a hidden parent or the world. No CS2 FGD class uses these keys.

## 11. I/O in the viewport and related commands

### 11.1 No connection lines in the viewport (D for the paths read)

`CMapEntityIONode`'s render callback is the base `CMapNode::vf2` (0x180853860). `CMapGameDataNode`
and `CMapEntity` add only what §10.9 lists, and none of them walks the connection vector (+0x4a0).
Hammer draws no output → target lines for a selected entity. The only entity-to-entity lines are
the FGD `line` / `selected_line` helpers (§10.2) and parent lines (§10.9). I/O validity shows only
in the I/O pane (§4.1).

Two settings change how the pane treats targets hidden in the map: **ShowHiddentTargetConnections**
(sic; settings +0x13, default on) and **ShowHiddenTargetsAsBroken** (+0x14, default off) (loader
0x180848e20, D). The output validity function 0x1802130d0 reads +0x14 (D); the exact rule was not
read.

### 11.2 Find, select and mark (D)

- **Find Entities** (`FindEntities`, Ctrl+Shift+F, 0x180140720): prompt "Find Entities" /
  `Targetname to find:`, then `CMapDoc_FindEntities` 0x180883130 searches the active prefab world or
  the root with `World_FindNodesByName` 0x18092b4d0, flags 3 = targetname match by
  `V_CompareNameWithWildcards` (0x180989fa0) **or** classname match (0x180833630). Nothing found:
  returns false with no message. Otherwise the matches replace the selection and the views frame
  them (0x180147140).
- **Select Targets / Mark Output Targets** (I/O pane `EntityOutputWidget/SelectTargets` 0x18020c910
  and the "Mark" button, slot `MarkSelectedConnections()`): resolve the selected rows' target names
  (0x1809885c0, wildcard aware). None: `QMessageBox::warning` "No entities found" / "No entities were
  found with that targetname.". Otherwise undo **`Mark Output Targets`** and select them (replace).
  The input pane does the same with **`Mark Input Sources`** (strings D, body I).
- **Entity Report** (`ShowEntityReport`, HammerApp 0x180126ad0, `CQEntityReportDlgUI`) and the
  " Search with Entity Report " button exist (S); the dialog was not reversed.

## 12. Entity names on paste and clone

### 12.1 Plain paste keeps names (D)

`CMapDoc::Paste` 0x1808888a0 calls the paste worker with makeUnique = 0 and prefix = null. Pasted
entities keep their targetnames, and their connections still name the originals' targets.
Connections travel with the nodes (node data copied by CopyFrom, §4).

### 12.2 Paste Special name options (D)

The dialog (0x1802365f0) has copies, start at centre, group copies, workplane alignment, offset and
rotation, **`Make pasted entity names &unique`** and **`Add this &prefix to all named entities:`**
(prefix validator `(?!\d)[\w_]*`). `CMapDoc::PasteSpecial` 0x18088b7a0 passes options +0x30 (unique)
and +0x38 (prefix) to the worker. When either is set, the pasted nodes first go into a temporary
world and `PasteFixupEntityNames` 0x18088f660 runs:
1. Collect the targetname of every game-data node in the pasted set.
2. For each, `World_MakeUniqueEntityName` 0x18092c300(destWorld, old, out, bUnique, prefix, used):
   - out = prefix + old; an empty result becomes **`entity`**;
   - without bUnique, stop here;
   - collision: out equals (case-sensitive) a name already assigned in this paste, or the
     destination world has an entity whose targetname matches it (`V_CompareNameWithWildcards`,
     through the world's 200-bucket name hash at +0x1840, MurmurHash2 seed 0x3501a674 over the
     lower-cased name; a name containing `*` scans the full list at +0x1828);
   - on a collision, strip the trailing digits: with digits, append atoi(digits) + 1, else append
     `1`; test again. So `door` → `door1` → `door2`, and `door7` → `door8`.
3. If the name changed, `pastedRoot->vf65 RenameReferences(old, new)`. `CMapEntity::vf65`
   0x180894f90 replaces every keyvalue, connection target, connection source and connection
   parameter that matches `old` (wildcard compare) with `new`, then recurses into the children. Only
   the pasted set is renamed, so connections between pasted entities follow the new names while
   connections to entities outside the paste keep their old targets.

### 12.3 Clone fixups (D unless marked)

`CMapEntity::vf77 CloneFixupPass1` 0x180897180 (vtable 0x18175bd00 slot 77; called by
CMapDoc_CloneObjects 0x18087cf50, e.g. Shift-drag; DOCUMENT.md vf77) [D]:
- CloneObjects calls it as `source->vf77(clone, parent, &ctx)` (0x18087d36a: rcx = the filtered input
  node, rdx = the clone 0x18085ff20 made from it), before the clones join the world. ctx (rbp-0x70):
  +0 the source's world, +8 the source → clone hash table the cloner fills with one entry per cloned
  node, children included (0x18085ff20 param 5), +0x30 the flags. ctx **+0x18 is that table's used
  count** (0x1800f7560 resets and recounts `[4]`), so "mode 1" = **exactly one node was cloned**.
- For `path_corner`, `path_track`, `info_blob_spit_path`, `zip_line_node`, `payload_path_marker` and
  `snd_event_box_helper`, when ctx +0x18 is 1: N = `World_MakeUniqueEntityName(world, source's
  targetname (vf 0x7e0) or "path", bUnique 1)` (0x18092c310); the **clone** gets it:
  `clone->SetTargetName(N, 1)` (vf 0x7e8 0x1808295f0, flag 1 = SetKeyValue "targetname").
- Classes starting with `info_node` (except `info_node_link`) get `nodeid` on the clone = the world's
  counter world+0x2b8c, which is then incremented (any clone count; the CMapNode base vf77 0x1808502e0 runs the
  hook on every child pair first, through the source → clone table) [D]. The counter: 1 from the world ctor
  (0x180925ad1), raised after a load by FUN_18092a810 (0x18092acc5: max with V_atoi("nodeId") + 1 of every
  CMapEntity, FUN_18089b040), taken post-increment by vf77 (0x1808974b3), vf78 0x180897500 and vf69
  OnAddedToWorld 0x180896bf0 (an info_node* without "nodeid"); a C++ member, so undo leaves it. Port
  `info-node-id.ts` (per session and world, seeded in `load-session.ts` addLoaded), `info-node-clone.ts`,
  `info-node-hooks.ts`, test `info-node-clone.test.ts`. No CS2 class (csgo.fgd and includes, 354 classes)
  starts with info_node and none has a node_dest variable [F], so in CS2 none of this fires; vf78 / vf69 are not
  wired into the browser's create and paste paths.

Port: `features/entities/clone-fixups.ts` (from `cloneObjects` in `features/viewport/gizmo-shift.ts`),
`features/entities/unique-entity-name.ts` (0x18092c310 with the world's lookup: a name holding `*`
scans every entity I/O node (+0x1828), others the bucket MurmurHash2_Bind(lower-cased, 0x3501a674) %
200 that 0x18092dfd0 adds named nodes to and 0x18092b0b0 moves them to on a rename; match =
V_CompareNameWithWildcards(name, targetname) via 0x180989fb0). Test `clone-fixups.test.ts`. Cost: one
O(nodes) pass, only when one path entity is cloned (20k nodes: median 4.4 ms, p95 10 ms over 25 runs,
node micro-benchmark); any other clone returns at once.

Open: whether AddChild keeps a tied mesh's world position by rewriting its origin (§9.5); the
Entity Report dialog; the exact hidden-target rule of §11.1.

## 13. Follow-up: corrections and answers to the §9–§12 open items

### 13.1 Tied meshes do get a material: FGD metadata `auto_apply_material` (D; corrects §9.3)

§9.3 says nothing assigns a material on Tie. That was wrong: the Tie path itself has no material
code, but the re-parenting does.
- `CMapNode::AddChild` (vf57 0x18084f640) calls `child->SetParent(parent)` (vf63 0x18084f8d0), and
  SetParent calls the child's **vf82 `ApplyEntityMaterialOverride`** (DOCUMENT.md vf82).
  `CMapMesh::vf82` (0x1809a20f0): if the new parent is a `CMapGameDataNode`, it calls
  `CHammerPolyMesh::SetWholeMeshOverrideMaterial(GDclass metadata auto_apply_material)` (getter
  `CMapGameDataNode_GetAutoApplyMaterial` 0x180836390, "" when the class has none), then node vf237(2).
- The same happens when a mesh is added to the document under an entity (`CMapMesh::vf71`
  0x1809a1bf0, so also on load), and for every mesh child when the entity's class changes: the
  class-change routine 0x180840d10 and `CMapGameDataNode_ApplyAutoMaterialToChildren` 0x180841a50
  (called by 0x180833fb0, the Paste Keys path of ENTITY_UI.md, right after its SetClass).
- `SetWholeMeshOverrideMaterial` (0x1808e7db0) stores the name at polymesh +0x34e8 (no-op when equal,
  case-blind) and rebuilds the mesh render through a `SetWholeMeshOverrideMaterial` mesh operation.
  The faces keep their own material indices; the override is baked only when the mesh is exported
  for the map compile (`BakeWholeMeshOverrideMaterial` 0x1808bd390, called only from
  `CMapMeshBase::ConvertMeshForBuilder` 0x1808ef630).
- `CMapWorld` is itself a `CMapGameDataNode` (RTTI), so Move to World re-applies the worldspawn
  class's value (none), which clears the override. A mesh moved into a plain `CMapGroup` keeps its
  override, because vf82 only acts for game-data parents [D 2026-12-11: CMapMesh::vf82 0x1809a2100 (Ghidra build) tests parent vf 0x770 IsKindOf("CMapGameDataNode"); CMapNode's vf82 0x180070df0 is a shared no-op; CMapGroup's RTTI bases have no CMapGameDataNode, the game-data classes are CMapCable, CMapChoreoAnchor, CMapEntity, CMapNavLink, CMapPath, CMapPathNode, CMapWorld. Port fix: `auto-material.ts` isGameDataParent; it used to clear the override under a group].
- CS2's FGDs (D, data): the base class `TriggerOnce` (`base(Targetname, Parentname, EnableDisable,
  Global)`, the base of `Trigger`, so trigger_multiple, trigger_teleport, trigger_push …) has
  `metadata { auto_apply_material = "materials/tools/toolstrigger.vmat" collision_group = "trigger"
  physics_only_model = true }`. Others: func_precipitation `toolsprecipitation.vmat`,
  trigger_autosave / trigger_changelevel / trigger_transition `toolstrigger.vmat`,
  markup_volumes.fgd `toolsmarkupvolumeai.vmat` and `toolsnavattribute.vmat`, postprocess volumes
  `materials/tools_postprocess_volume.vmat`, env_cs_place `tools/tools_cs_place.vmat` and
  `toolsnavattribute.vmat`.
- **Metadata is inherited** [D]: after the FGDs load (`LoadFromGameInfo` 0x1806ac5d0 / 0x1806ad050),
  0x1806a5920 runs on every class in parse order and calls `GDclass::AddBase` 0x1806a55f0 for each
  `base(...)` entry in order (list +0xd0/+0xd8, filled by `GDclass::ParseBase` 0x1806a8230, which
  rejects a base not defined yet, so a base is already flat). AddBase ends with
  `FUN_1813f43b0(class+0xc0, base+0xc0, 0, 0)`: with flags 0 / 0 a key the class already has is left
  alone (any type; tables are not merged deeper), a missing key is copied. So the class's own
  metadata wins, then the first base's, and `GetAutoApplyMaterial` 0x1808363a0 (own +0xc0 only)
  sees TriggerOnce's value on trigger_multiple. Port: `web/scripts/sync-game.mjs` flatMeta through
  `lib/kv3/kv3-merge-absent.ts` (the old merge let a later base override an earlier one; CS2's FGDs
  have no such conflict, so only key order changed for 4 classes), test `kv3-merge-absent.test.ts`.

So Ctrl+T on meshes in CS2 gives a trigger_multiple whose meshes **display and compile with
toolstrigger.vmat** while their stored face materials are unchanged.

### 13.2 Tie does not rewrite origins: node transforms are world space (D)

`CMapNode::AddChild` 0x18084f640 only checks for cycles (0x1808667b0), moves the node between worlds
when needed (0x18092f410 remove / 0x1809292d0 add) and calls SetParent. `CMapNode::SetParent`
0x18084f8d0 removes the handle from the old parent's `children` (+0x1f8), stores +0x198, inserts
into the new parent at `GetChildInsertIndex` (vf62) or appends, and calls vf82 / OnChildRemoved /
OnChildAdded. Neither touches origin, angles or scales. A node's transform is built from its own
fields only: `CMapPoint::GetLocalTransform` 0x1809eb270 = `AngleMatrixWithOrigin(+0xac, +0xa0)`,
with no parent term. So stored origins are world-space and a tied mesh stays where it was.

### 13.3 Clone fixups of path entities (D)

`CMapDoc_CloneObjects` (0x18087cf50) calls, for every (source, clone) pair, node vf77
`CloneFixupPass1` (0x18087d36a, before the clones are added) and later vf76 `CloneFixupPass2`
(0x18087d5a2, `source->vf76(clone, clones, &ctx)` right after that clone is parented), the path parts
only when ctx +0x18 (the clone table's count) is 1, i.e. one node cloned (§12.3). For `path_corner`, `path_track`, `info_blob_spit_path`, `zip_line_node`,
`payload_path_marker`, `snd_event_box_helper`:
- Pass 1 (`CMapEntity::vf77` 0x180897180): name N = `World_MakeUniqueEntityName(world,
  this.targetname or "path", bUnique = 1)`; `other->SetTargetName(N)` (vf 0x7e8 0x1808295e0).
- Pass 2 (`CMapEntity::vf76` 0x180896d30): key K = `NextPath` for info_blob_spit_path, `target`
  for the others; zip_line_node instead sets `other.connection_1 = this.targetname`. Otherwise:
  v = this.K; if present, `other.K = v`, or "" when v equals other's or this's own targetname; then
  `this.K = other.targetname`.

`this` is the original and `other` the clone at both call sites (0x18087d36a / 0x18087d5a2: rcx from
the input list `local_230`, rdx from the clone list `local_240`) [D], so the clone is inserted into the
chain: it gets a new unique name (`path_track_1` → `path_track_2`), takes over the original's next
link, and the original now points at the clone (A → A' → B). info_node* classes (not info_node_link)
get `nodeid` = world+0x2b8c (post-increment) in pass 1; pass 2 then calls 0x18089b5b0(clones, source
+0x300, clone +0x300) for them, any clone count [D]: unless the two ids are equal, in each top-level clone a
CMapEntity sets every key of a `node_dest` variable (GD type 0x18) whose V_atoi is the source's node id to the
clone's id, another node passes it to its children (FUN_18089b430). Port `info-node-clone.ts`.

### 13.4 Hidden targets in the I/O pane (D)

- `CEntityIOGraph::CountMatchingEntities` 0x180aa8f60(name → total, outsideWorld, visible,
  inNameSet, any): without `*`/`?` it walks the targetname index (+0x30) entry, else every IO node
  (+0xc list); a node counts when `V_CompareNameWithWildcards` matches its targetname; `visible`
  counts nodes with +0x370 set; `outsideWorld` counts nodes whose owning world (0x180865250)
  differs from the graph's (+0); `inNameSet` = the name (or a wildcard match) is in the extra name
  set +0x50; `any` = total > 0 or inNameSet.
- `CEntityIOGraph::FindEntitiesByName` 0x180aa9660(name, bVisibleOnly, out): with bVisibleOnly it
  skips nodes whose +0x370 is 0. `IsTargetResolvable` 0x180aab730 and `TargetHasInput` pass the
  flag through; special names (`!self` only when allowed) are always resolvable.
- The output validity function `CQHammerEntityOutputWidget::IsRowValid` 0x1802130d0 passes
  **"as broken"** (`0x1824c9484`, key `ShowHiddenTargetsAsBroken`, default off) as bVisibleOnly.
  So: as broken off → a connection to hidden targets is valid; on → it is broken when every
  matching target is hidden. "Show hidden" (`0x1824c9483`, key `ShowHiddentTargetConnections`,
  default on) only decides whether such rows are listed (ENTITY_UI.md §4.2).
- The Properties-page Outputs / Inputs buttons (§13.6) compute their state with the separate
  setting `Visible Map Errors` (settings +0xf, default off) as the flag [D argument, I meaning].

## 14. Entity I/O pane and Map Relays editor

ENTITY_UI.md §4–§5 already covers the Outputs and Inputs widgets (edit form, columns, buttons,
show hidden). This section adds only what is not there.

### 14.1 The Entity I/O pane (pane mode 4, D)

Pane-type row "Entity I/O" (table 0x18227fa20) → the pane builder (0x1801ed1ba) creates
`CQHammerEntityIOWidget` (ctor 0x1802058c0):
- `QVBoxLayout` holding one `QTabWidget` (+0x30, stretch 1). Tabs in `addTab` order: **`Outputs`**
  = a new `CQHammerEntityOutputWidget` (+0x38; built by `CQHammerEntityIOSharedBase` ctor
  0x180205ea0 then 0x18020a960) and **`Inputs`** = `CQHammerEntityInputWidget` (+0x40, 0x1802032e0).
  No relay-plug page, no splitter.
- Signals: `Inputs.RequestPageChangeToOutput(list)` → `Outputs.ActivateAndSelectConnections(list)`
  and `Outputs.RequestPageChangeToInput(list)` → `Inputs.ActivateAndSelectConnections(list)`. (In
  the popup both go to the popup's own slot, ENTITY_UI.md §1.)
- `CQHammerEntityIOSharedBase` (0x180205ea0): a `QWidget` with one `QTableWidget` (+0x70):
  `setStretchLastSection(true)`, vertical header hidden, alternating row colours, SelectRows, no
  edit triggers, sorting enabled, `Qt::NoFocus`.

### 14.2 Tab and button icons (D)

- In a tab widget: at the end of the row-icon pass (`UpdateRowIcons` 0x180211a20 for outputs,
  0x180203d80 for inputs) the widget finds its parent `QTabWidget` and sets its own tab icon:
  **no rows → `eio_output_empty.png` / `eio_input_empty.png`; any broken row →
  `eio_output_broken.png` / `eio_input_broken.png`; otherwise `eio_output.png` / `eio_input.png`**
  (all `game:tools/images/hammer/`). This applies in the Entity I/O pane and in the popup.
- On the Properties page (`CQHammerObjectPropertyWidget` refresh 0x1801dcc70), the Outputs action
  (+0x1c0) and Inputs action (+0x1c8) get the same three icons from the selected IO nodes:
  `EntityIO_GetOutputStatus` 0x180aab370 / `EntityIO_GetInputStatus` 0x180aaadc0 return 0 / 1 / 2;
  any node at 2 → broken, else any at 1 → normal, else empty [D icons and loop, I that 2 = broken].

### 14.3 Map Relays: `CQHammerEntityRelayWidget` (D)

Relay plugs are edited in the **Map Properties popup** (`CQHammerWorldPropertyPopup`, built from
0x1801f6e00; inner tab widget 0x1801f71c0 with tabs `Properties`, `Outputs`, `Inputs`,
**`Map Relays`** (icon `hammer/map_relays_tab.png`) and `Map Variables` (`map_variables_tab.png`)),
not in the Entity I/O pane. Widget (ctor 0x1801c2450), bind context `MapVariablesEditor`:
- `QTableWidget`, 3 columns **`Name`, `Direction`, `Description`** (0x181e09a70), sorting enabled;
  `itemSelectionChanged` → `OnPlugSelectionChanged`, `cellDoubleClicked` → `OnTableCellDoubleClicked`.
- Edit form: `Name` line edit (`SetNameValueDirty` / `SetCurrentNameValue` on editingFinished),
  `Direction` combo, `Description` line edit (`SetCurrentDescriptionValue`).
- Direction items (table 0x18227b460, {value, enum name, caption, tooltip}): **3 `Omni (LEGACY)`**
  "Allow both Inbound and Outbound connections. Legacy, prefer to avoid."; **4 `Inbound`**
  "Parent map entities will see this Input, a corresponding Output will be sent inside the Prefab.";
  **5 `Outbound`** "Prefab entities will see this Input, a corresponding Output will be sent outside
  in the Parent map."; **6 `Local`** "Prefab entities will see this Input, a corresponding Output of
  the same name will be sent inside the Prefab." The value is the plug's `plugType` (§4 plug record
  +0x24, DmePlugList `plugTypes`).
- Buttons: **`Add`** = `AddRelayPlug` (0x5c4b6b63, `Cmd_AddRelayPlug` 0x1801c18e0): on the active
  world (`CMapDoc_GetActiveWorld` 0x180885630: the open prefab's world, else the root), undo
  **`Add relay plug to nodes`**, mark, `CMapEntityIONode::AddPlug(null, null, 4)` → a new plug named
  `relayPlug`, `relayPlug1`, … (§4) with direction Inbound. **`Delete`** = `DeleteRelayPlug`
  (0xc60b5b26, `Cmd_DeleteRelayPlug` 0x1801c1970): the current row's name and type, undo
  **`Delete plug '%s'`**, `CMapEntityIONode_RemovePlug` 0x180989a70 (case-blind name match).
- Other undo texts: **`Rename relay plug '%s' to '%s'`** (0x1801c1f20), **`Set relay plug
  description`** and **`Set relay plug direction`** (0x180077d90). Events
  `EventPlugAddedToNode_t`, `EventPlugRemovedFromNode_t`, `EventPlugRenamed_t`,
  `EventPlugDescriptionChanged_t`, `EventPlugTypeChanged_t` (S).
- Stored on the world as `relayPlugData` (`DmePlugList`: `names`, `dataTypes`, `plugTypes`,
  `descriptions`, §4).

## 15. Entity Report dialog (`CQEntityReportDlgUI`, D unless marked)

Opened by `ShowEntityReport` (`CHammerApp::Cmd_ShowEntityReport` 0x180126ad0; Map menu builder
0x1801d11b0). Ctor 0x180107e90; objectName `EntityReportDialog` (0x180107c30); title
**`Entity Report`**; `resize(1082, 1000)`. Layout: a results tree on top, filter groups below.

- **Results**: `QTreeWidget`, 12 columns: `Class`, `Name`, `Key`, `Value`, `Output`, `Target`,
  `Input`, `Param`, `Anim Event`, `Event Value`, `Source File`, `Map Name`; sorting enabled,
  uniform row heights, alternating row colours; columns 2–9 (Key … Event Value) start hidden
  (eight `setColumnHidden(i, true)` after `setHeaderLabels` in 0x180107e90) and each fill shows them
  while the matching filter is set (§16.4, 0x18010c190) [D]. `itemSelectionChanged` →
  `OnListSelectionChanged`; `itemDoubleClicked` → `SelectAndGotoEntity`. A `QTimer` (+0x108) →
  `OnTimerUpdate` is the typing debounce of §16.1 (restarted by the text fields, interval
  `hammer_entity_report_refresh`, then the full refresh) [D]; `finished` → `OnClose`. Port
  `entity-report.ts` `visibleColumns`, `REPORT_REFRESH_MS`; test `entity-report.test.ts`.
- **Filter** groups (all fire on edit, no Apply button):
  - `Objects To Include`: radio buttons `E&verything`, `Entities`, `&Brush entities`,
    `&Point entities`, `Class:` + an entity class combo (min width 240; `SetFilterClass`)
    (`buttonPressed(int)` → `SetFilterType`); check boxes `Include hidden objects`
    (`SetIncludeHidden`) and `Include objects inside instances and prefabs` (`SetIncludeNested`).
  - `Key / Value` (min width 400): `Key:` line edit (placeholder `(Any Key)`), `Match exact key`
    check box, comparison combo `Contains`, `Is`, `Does not contain`, `Is not`, `<`, `>`, `<=`,
    `>=` (`SetFilterComparisonOp`), `Value:` line edit (`(Any Value)`).
  - `Entity I/O`: `Output:` `(Any Output)`, `Target:` `(Any Target)`, `Input:` `(Any Input)`,
    `Param:` `(Any Param)`.
  - `Animation Events`: `Event Type:` `(Any Type)`, `Value:` `(Any Value)`.
  - `Asset` (min size 200×240): an asset-type filter titled `Asset Filter` over `vmat`, `vmdl`,
    `vpcf`, `vmap` (`CQEmbeddedAssetPicker`, §16.2 item 6) [D].
- The property editor's " Search with Entity Report " entry and `AssetCommandEntityReport` (asset
  browser command, RTTI) open it pre-filled (S).
- Not read: the match rules behind each filter, the row building, and what SelectAndGotoEntity
  does beyond selecting (presumably select and frame).

Open after this pass: `OnTableCellDoubleClicked` on the I/O tables; the Entity Report filter
semantics; FGD metadata inheritance for `auto_apply_material`.

## 16. Entity Report: matching rules (adds to §15)

### 16.1 Refresh pipeline (D)

- Text fields (Key, Value, the four I/O fields, the two animation fields) store the new text when it
  differs case-blind, set a dirty flag (+0x1c1) and (re)start a single `QTimer` with the interval of
  convar **`hammer_entity_report_refresh`** (default **300** ms, registered at 0x18004a3e0);
  `OnTimerUpdate` then refreshes. So typing is debounced. The radio buttons, check boxes, the
  comparison combo and the class combo refresh at once (slot dispatcher 0x1800742e0 calls
  `EntityReport_Refresh` 0x18010ea80 directly).
- `EntityReport_Refresh` 0x18010ea80 rebuilds everything, no incremental batches: it collects the
  active session's nodes with their instance/prefab path (0x1808607b0, 0x58-byte records), builds
  the eight `CFilterString`s (key, value, output, target, input, param, anim type, anim value; §16.3),
  runs `EntityReport_MatchNode` 0x18010cfc0 on each node, then fills the tree
  (`EntityReport_FillList` 0x18010c190: clear, sorting off, `insertTopLevelItems`, sorting on, so
  Qt re-sorts by the header's current sort column; the first one is column 0, descending (§16.5) [D]).
- **One row per matching node**, not per key or connection.

### 16.2 What a node must pass (`EntityReport_MatchNode` 0x18010cfc0, D)

1. **Include hidden** off (default): the node must be visible (+0x370) and the path check
   0x1808a4ab0 must pass. **Include nested** off: the node's instance/prefab path must be empty
   (0x1808a4aa0), i.e. objects inside instances and prefabs are skipped.
2. **Objects To Include** (filter type +0x94 of the dialog state): 0 **Everything** = any map node;
   1 **Entities** = any `CMapEntity`; 2 **Point entities** = a `CMapEntity` whose GD class type is
   one of the point-like types 4…14 accepted by the jump table in 0x180107820; 3 **Brush entities**
   = a `CMapEntity` whose GD class type is 5; 4 **Class** = `V_stristr(classname, text)`, i.e.
   **case-insensitive "contains"** against the node's class name (classname for game-data nodes,
   the node type's display name otherwise).
3. **Key / Value** (applied when either text is non-empty): walk the entity's keyvalues; a key
   matches when the key filter matches the key name **or the FGD variable's long name**, and the
   value filter matches its value. The first pass over keyvalues sets the row's Key / Value; if no
   keyvalue matched, the node's ToolAttrs (properties such as origin, the `CMapNode` attribute
   table via 0x18140dab0) are tried the same way. [D 2026-12-24, ported:
   `node-attrs.ts`; every attribute by its name path, structs joined by `/`, the last match fills the row, see I_CLOSED_G28_REST.md.] No match → the node is excluded.
4. **Entity I/O** (applied when any of Output / Target / Input / Param is non-empty): walk the
   node's outputs (0x180987a60); a connection matches when all four filters match its output name,
   target name, input name and parameter. The row's Output/Target/Input/Param columns take the last
   matching connection: the loop over 0x180987a70's list has no break and every match overwrites the
   four strings (row +0x30..+0x48) [D] (test `entity-report.test.ts`). No match → excluded.
5. **Animation Events** (either field non-empty) [D 2026-12-24]: `EntityReport_MatchAnimEvent` 0x18010cbf0, §16.5. Ported:
   `matchAnimEvent`, the events from thumbsrv's `/modelevents` (`ModelEvents.cs`). Where a sequence's events come from
   (animationsystem.dll 20261124, vf 0xb0 count, vf 0xb8 item of 0x40 bytes): `CAnimResourceSequence` copies the animation's
   `m_eventArray` (0x180082550); an S1 or multi sequence takes those of the first animation it plays (vf 0xc8), or of all
   of them with the sequence key `blend_anim_events` (0x18007db51, init 0x18007dbf0); a `CBindPoseSequence` has none. Each
   copy (0x18007d870) keeps `m_EventData` (+0x18), or builds it from the text `m_sOptions` when it is null: KV3 when the text
   starts with `{`, else by the reader registered for the event type (0x1804af320; `lib/vmdl/anim-event-data.ts`). Base
   CS2: 102 events in 35 of 14,007 models, none with such a text.
6. **Asset** [D 2026-12-23]: when an asset is chosen, its vf 0x30(1) name, or when that is empty its vf 0x30(0) name with
   the extension replaced by the asset type's, made a resource name (0x18139f930), must be among the references of the node, of any
   class: 0x180865530 fills the same `CMapResourceRegistrationTable` as the map check's "Missing reference"
   (docs/re/MAP_CHECK.md §4), lookup 0x18099edc0 by the name's 128-bit id. Port: `EntityReportDialog.tsx` over
   `map-check-references.ts` `nodeReferences` (with what that list still lacks). The widget is the asset browser's vf 0x80 (embedded picker,
   assetbrowser.dll 0x18006e4c0, ASSETBROWSER.md §2.2; `Asset Filter`; vmat, vmdl, vpcf, vmap; Remove shown): `EmbeddedAssetPicker.tsx`.

### 16.3 `CFilterString` semantics (tier0.dll 20261124, D)

Hammer builds each filter as `CFilterString(text, op, case = 0)` (0x18010eb76): Key uses op
**1 (Is) when Match exact key is on, else 0 (Contains)**; Value uses **op = the comparison combo
index**; all other fields use op 0. `DoesMatchString` (tier0 0x18009c150):
- an **empty filter matches everything**; a non-empty filter never matches an empty or missing
  subject;
- op 0 **Contains**: the filter is trimmed, split on `|` into alternatives and each alternative on
  spaces into terms; a term starting `-` must be absent; an alternative matches when all its terms
  hold (substring test, ASCII case-insensitive); any alternative → match;
- op 1 **Is** / op 3 **Is not**: whole-string equality / inequality, ASCII case-insensitive;
- op 2 **Does not contain**: the negation of op 0 (tail 0x18009c7fc: `al ^= 1` when the op is not 0,
  §16.5) [D];
- ops 4–7 **< > <= >=**: the filter is parsed once as a double (leading whitespace and `+`
  allowed, the whole string must parse, else the filter never matches); the subject is parsed the
  same way per call; non-numeric subjects fail; compared as float32: `<` subject < filter, `>`
  subject > filter, `<=`, `>=`.

### 16.4 Columns and actions (D)

- Row fields → columns: Class ← class name; Name ← `targetname` (left empty when the value is the
  literal `(null)`); Key/Value ← matched key (its FGD display name when only that matched); Output/Target/Input/Param ← matched connection;
  Anim Event/Event Value ← matched event; **Source File** ← the values of keys whose FGD variable
  has metadata **`report`** (the `*` mark of §1.2), appended with nothing between them, newest attribute first; **Map Name** ← the map name, or
  for nodes inside a prefab `<prefab file>#<node id path>` (0x180999f40, 0x1800ae000).
- After each fill: columns 2–3 (Key, Value) are shown only while the key or value text is
  non-empty; 4–7 (Output … Param) only while an I/O field is non-empty; 8–9 only while an
  animation field is non-empty (0x18010c190).
- A summary line is rebuilt (0x18010b590, port `summary`) [D 2026-12-24]: `N visible objects of class "x" where key "k"
  contains "v" with output "o" …`, every part followed by a space; a key name alone is shown with the value's operator, a
  value alone as `where any key value `, the asset last, and `where event value is ` never shows: it is added to a copy that
  is dropped, only the quoted value follows (strings `visible `, `entities `, `brush entities `,
  `point entities `, `objects `, `where key `, `where a key name `, `with output `,
  `where target is `, `using input `, `with param `, `with animation event `,
  `where event value is `, `referencing asset: `).
- Selecting rows: undo **`Modify Selection`**, then `CSelection::ApplyToActiveSet(nodes, op 1
  replace)` — the map selection follows the list.
- Double-click (`SelectAndGotoEntity` 0x18010f130): wait cursor; if the node is inside a prefab the
  prefab context is entered first [D 2026-12-11, Ghidra build 0x18010f130: the row (0x1801112c0) carries its node's edit-scope path (the int list at +0x330); when that differs from the document's scope stack doc+0x98 (compare 0x1808a3c70) 0x180890cd0 sets the stack to it (0x180932710); the node is then looked up by handle in the active scope's world (0x18092bfc0: handle 1 = the world, else the +0x2b28 handle table). The rows come from 0x1808607c0: CMapNode::vf171 0x180853990 appends each child no instance targets, with the current path, and walks it; CMapInstance::vf171 0x18098c650 (instances and prefabs) then appends its target with path + itself and walks it. Map Name for a node under a prefab is the innermost prefab's file + '#' + its id path joined by '.' (0x1800ae000). Port (2026-12-11): entity-report-collect.ts (closed prefabs walk their prefab-maps.ts map), report-goto.ts (close the steps that differ, open the rest, select); tested, and checked in the browser on an in-map instance and on a prefab (enter on a nested row, select its materialized entity, exit on a top-level row); the report refreshes when a prefab map finishes loading (usePrefabMaps version)]; then select the node (replace)
  and frame the views on it (0x180147140, the same call as Find Entities).
- **No buttons**: the dialog has no OK/Close/Go buttons; `finished(int)` → `OnClose`.

## 17. Map Properties popup (`CQHammerWorldPropertyPopup`, D unless marked)

- Built at start-up (0x1801f6e00, called from 0x1801cddc6) and kept in the app UI at **+0x5f8**
  (the object popup is +0x5f0, ENTITY_UI.md §1); objectName `HammerObjectPropertyDockWidget`.
  Inner tab widget (0x1801f71c0; RTTI-derived name of its vtable is unreliable) with tabs
  **`Properties`**, **`Outputs`**, **`Inputs`**, **`Map Relays`** (`map_relays_tab.png`, §14.3),
  **`Map Variables`** (`map_variables_tab.png`); `resize(800, 600)`. Outputs/Inputs are wired to
  `ActivateAndSelectConnections` like the object popup; `currentChanged` → `OnCurrentTabChanged`.
- **Title** (0x1801f7b30): `Map Properties`, or **`Prefab Properties: <file name>`** while a
  prefab's world is the active world (`V_UnqualifiedFileName` of the prefab path).
- **Node**: the tabs edit the active world, i.e. the `CMapWorld` of the open prefab or the root map
  [D 2026-12-23: 0x1801f7b30 sets the three tabs' node to 0x180885640(doc): the world of the innermost entry of
  the document's active-instance list (doc+0x98, 0x180931a90) that has one, else the root world doc+0x88; 0x1801cbbd0 only fills
  the instance bar above the tabs]. `CMapWorld` is a `CMapGameDataNode`
  (RTTI), so worldspawn's keyvalues are the world element's own **`entity_properties`**
  (`EditGameClassProps`, `classname` = `worldspawn`), with its connections in `connectionsData` and
  its relay plugs in `relayPlugData` on the same `CMapWorld` element (§3, §4; the browser's
  `web/src/lib/vmap/world.ts` already reads it that way).
- **Opening**: `ShowMapPropertiesPopup` (Ctrl+Shift+P, 0x1801277f0), `ShowMapVariablesPopup`
  (Ctrl+Shift+M, 0x1801277a0) and `ShowMapRelaysPopup` (0x180127840) each do
  `tabs->setCurrentWidget(page); popup->show(); popup->raise()` — **show, not toggle**.
- **Keys**: its bind descriptor uses context **`HammerObjectPropertyPopup`** (class
  `CQHammerWorldPropertyPopup`, command `HidePropertyWindow`, bindings.json), so the object popup's
  keys apply: Alt+Enter, Alt+NumEnter, Esc hide it.
- **Map Variables tab**: `CQMapVariablesWidget`, bind context `MapVariablesEditor`; ported, see
  MAP_VARIABLES.md. Correction: the set is the **root element's `mapVariables`** (`CMapVariableSet`),
  there is no `mapvars` element on the world.

### 16.5 Closing the §16 opens (D unless marked)

- **Default sort.** Hammer never calls `sortByColumn` / `setSortIndicator` on the report tree; it only
  toggles `setSortingEnabled` around the fill (0x18010c190). Qt 5's `QTreeView::setSortingEnabled(true)`
  sorts by the header's indicator (`sortByColumn(header()->sortIndicatorSection(), …Order())`), whose
  library default is **column 0 (Class), descending** (qtbase v5.15.2 `qheaderview_p.h`
  QHeaderViewPrivate: `sortIndicatorOrder(Qt::DescendingOrder), sortIndicatorSection(0)`; Hammer ships
  Qt5Widgets 5.15.2) [D]; a header click changes it and it then persists across refreshes. Port
  `DEFAULT_SORT`.
- **Does not contain** (tier0 0x18009c3c0 tail 0x18009c7fc): the Contains result is computed, then
  inverted when the op is not 0. So op 2 = NOT Contains, with the same `|` / space / `-` syntax.
- **Animation events** (`EntityReport_MatchAnimEvent` 0x18010cbf0): the first helper of the entity
  that casts to `CModelHelper`; its model (0x1807e89e0); every animation of the model (first
  0x1810aa180, get 0x1810ad630, next 0x1810ac340); every event of each (vf 0xb0 count, vf 0xb8 get).
  The **type filter** matches the event's type string (event +0x38); the **value filter** is tried on
  the event data (KV3 at +0x18) keys **`name`, `attachment`, `overridesound`, `chainname`,
  `morph_name`** in that order (table 0x181def4f0); the first key that matches wins, and the row's
  Anim Event / Event Value get the type and that value. Entities without a model helper never match.
- **Asset name form** (in 0x18010cfc0): the asset object's name (vf 0x30(1), else vf 0x30(0)) with its
  extension stripped, then `.` (0x181de5bb8) and the asset type's extension (`type->vf 0x78`) appended;
  that name goes through 0x18139f920 into a resource name and is looked up (0x18099edb0) in the set
  the node fills through `EnumerateResources` (0x180865520) [D calls, I that vf 0x78 is the type's
  extension].

### 17.1 Map Variables tab layout (`CQMapVariablesWidget`, build 0x180224f40, D)

Superseded by MAP_VARIABLES.md (§7), which was read function by function.

- A `QSplitter` holding:
  1. a `QTableWidget`, **5 columns `#`, `Name`, `Type`, `Value`, `Override`** (0x181e180c0), sorting
     enabled, last section stretched, columns 3–4 Stretch, icon size 16×16; `itemSelectionChanged` →
     `UpdatePropertyEditorAndReferenceList`, `itemChanged` → `OnTableDataChanged`;
  2. a panel with a **`Variable Properties`** group (property editor over the selected variable,
     `CMapVariableToolAttrs`) and a **`Choice Group`** group;
  3. the reference list (`HammerMapVariableReferenceList`, header `HammerMapVariableReferenceListHeader`,
     builder 0x180222750, min width 200; header text `%1: %2 references%3`; double-click →
     `OnListItemDoubleClicked`).
  Two nested splitters, table over the rest and properties beside references, each `setSizes(1, 1)`.
- Tool buttons (bound `CQBindableCommandAction`s, context `MapVariablesEditor`, bind target
  registered at 0x180223770): **`Add Variable`** (`AddVariable`, 0x180224340, undo `Add new map
  variable`), **`Add Choice Group`** (`AddChoiceGroup`, 0x1802244d0, undo `Add new map choice group`),
  **`Delete`** (`DeleteSelected`, 0x1802245a0; asks `Really remove referenced map variable?` when the
  variable is referenced), **`Move Up`** / **`Move Down`** (`MoveUp` 0x180224b60 / `MoveDown`
  0x180224bb0, undo `Reorder map variables`).
- Cell edits use the undo texts `Rename Variable`, `Rename Choice Group`, `Set Variable Value`,
  `Set Choice Group`; the Type of a **choice group's** row is `(Choice Group)` (0x1802262d0); a driven
  variable keeps its own type and shows the current choice's value, italic and read-only.
