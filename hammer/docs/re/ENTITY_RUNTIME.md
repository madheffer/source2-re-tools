# Entity runtime: I/O core and common map entities (server.dll)

Build: **server.dll 20261105** (Ghidra/ReVa program `/server_20261105.dll`, file
`D:/tools/cs2bins/server_20261105.dll`, image base `0x180000000`). Every address in this document is
in that build. The DLL has no symbols, so all names here are ours. Nothing was renamed in Ghidra.

This is the game side. The editor side of I/O (`EntityIOConnection_t`, `DmeConnectionData`, the
Outputs tab) is in `docs/re/ENTITIES.md` §4 and is not repeated here.

Evidence legend: **D** = I read the decompile (ReVa) or the data bytes; **S** = string/xref only;
**I** = inferred from call shape, naming or the FGD, not read through. Where a table row has no mark,
the section heading's mark applies.

---

## 1. Where entity I/O lives in CS2

The engine-side I/O is in the statically linked entity2 library (the 0x18137xxxx–0x1813bxxxx range).
Classes keep **no Source-1 `DATADESC` input functions**. The three pieces are:

| piece | what it is | evidence |
|---|---|---|
| **Inputs** | Per class, a static table of 0x50-byte binding entries named `<Class>_API::<Input>` (for example `CBaseButton_API::PressIn`). The same table feeds Pulse graphs. The handler gets the target entity, an input host carrying activator and caller, and the parameter. The handlers log `PulseAPIFromLegacyBindingAnnotate: %s` (0x1803e7550), so they are the old I/O inputs carried over into the binding system. | D |
| **Outputs** | Per class, a visitor function stored next to the binding table. It registers each output as (member name, member offset, output name, type function). Example: CBaseButton 0x180d08b00 registers `m_OnPressed`/0x948/`OnPressed`. | D |
| **Keyvalues** | Classic `datamap_t` key fields (member name, offset, field type, external key name) built by static-init functions. Example: CBaseTrigger 0x1803be1c0 has `m_bDisabled`↔`StartDisabled` and `m_iFilterName`↔`filtername`. | D |

Binding-table descriptor (example CBaseButton at 0x181e28660, D): `+0x00` next (static list head
`0x182350418`), `+0x08` domain `"BaseDomain"`, `+0x14` entry count, `+0x18` entry array, `+0x30`
`"CBaseButton_API"`, `+0x38` output visitor.

Binding entry (0x50 bytes, D): `+0x00` qualified name `"CBaseButton_API::Press"`, `+0x08` display
name (`"Press In"` for PressIn), `+0x10` description, `+0x18` parameter-type function, `+0x20` a
second signature function, `+0x30` parameter descriptor, `+0x38` flags, `+0x48` handler.

- Entries become entity-I/O inputs only when byte `+0x3a` ≠ 0, byte `+0x39` ≠ 0 and
  `(dword +0x3c & ~2) == 0`. Registration is in `FUN_1813b2fc0`, which also registers every
  `MPulseLegacyName` metadata value as an alias (`FUN_1813b2bc0`). Pulse-only queries such as
  `CBaseTrigger_API::IsTouching` (flags `0x4000010000`) are left out. D
- **The input name is the part after `::`.** Matching is case-blind. D
  1. `FUN_1813b2fc0` appends `entry+0x00` to the class signature's name list (`+0xb0/+0xb8`).
  2. `FUN_1813b2970` walks that list. For each name it calls `FUN_1815a2230`, which runs
     `strstr(name, "::")` and returns the text after it, or the whole name if there is no `::`.
     It then calls `FUN_1813b03e0`.
  3. `FUN_1813b03e0` adds the result to the case-insensitive symbol table `0x182331de0` and to
     the name→index map at `+0x78`. That is the map `FUN_1813b1000` searches at dispatch.

  So `CBaseButton_API::PressIn` is fired as `PressIn`, `pressin`, `PRESSIN` and so on. The display
  name `"Press In"` is never a key. Legacy aliases have no `::` and are used whole.
- Flag `0x200000000` (dword +0x3c = 2) marks inputs whose handler reads activator and caller from the
  input host, for example logic_relay `Trigger`. Inputs without it (relay `Enable`, `Disable`,
  `Toggle`, `CancelPending`) are still inputs. I

## 2. I/O core

### 2.1 Connection record (entity side, 0x50 bytes) — D

Built by `FUN_181392920` (ctor), copied by `AddConnection` `FUN_180ebf120`, fired by `FireOutput`
`FUN_181392440`.

| off | field | notes |
|---|---|---|
| +0x00 | target name (interned symbol) | |
| +0x08 | input name (symbol) | |
| +0x10 | value override (symbol or null) | an empty param string becomes null (`FUN_180c017f0`) |
| +0x18 | target ehandle | used only for target type 6 |
| +0x1c | target type | `ENTITY_IO_TARGET_INVALID`=-1, `ENTITYNAME`=2, `EHANDLE`=6, `ENTITYNAME_OR_CLASSNAME`=7 (enum table 0x181a5aed0) |
| +0x20 | times to fire | -1 = infinite |
| +0x24 | delay (float, seconds) | |
| +0x28 | param map (KV3) | |
| +0x40 | byte "remove" flag | when set, the next fire removes the connection without firing it |
| +0x48 | next | singly linked; `CEntityIOOutput` holds the head at `+0x08`, its descriptor at `+0x10` |

`AddConnection` **prepends** (`new->next = head; head = new`, D).

### 2.2 Loading connections from the map — D

- Spawn path `FUN_1813b1a40`, from `CEntityKeyValues`.
  - The source records are 0x40 bytes: `+0x08` target type, `+0x10` target, `+0x18` input,
    `+0x20` param, `+0x28` delay, `+0x2c` times, `+0x30` param map. The output name is matched
    separately (`FUN_181394d00`).
  - It walks the records **in order** and prepends each one to its output, so at fire time an
    output's connections run in **reverse lump order**.
  - Outputs not resolved yet go to a pending list (`+0x28` of the I/O block). That list is not
    reversed.
- KV3 path `FUN_1813b1da0` (save/restore and class data), with field parser `FUN_181392d00`.
  - Keys: `output`, `target_type` (default **7**), `target`, `input`, `value_override`,
    `times_to_fire` (default **0**), `delay` (default 0.0), `m_hTarget`, `m_paramMap`.
  - It walks the array **backwards** and prepends, so order is kept. It reverses its pending list at
    the end.
- `times_to_fire` 0 does not mean "never". FireOutput decrements it to -1, which is not 0, and -1
  then means infinite. So 0 behaves like -1 after the first fire. D, from the decrement code.
- Output and input names go through a **case-insensitive** `CUtlSymbolTable` (`0x182331de0`,
  constructed at 0x180129a30 with `caseInsensitive=true`). Output lookup by name is
  `FUN_1813b1000`/`FUN_1813aca70`. Unknown output names stay in the pending list. D

### 2.3 FireOutput — `FUN_181392440(output, activator, caller, value, extraDelay, eventData, overrideValue)` — D

Wrappers: `FUN_1802a66e0(output, activator, caller)` (no value) and others.

1. Every registered `IEntityIONotify` listener gets vtable `+0x18` (output about to fire). The
   listener vector is entity system `+0xc18`/`+0xc20`. The `ent_messages` listener `CEntityIONotify`
   (vtable 0x1819413e0) prints `Entity Output (%0.2f): ...` from slot 0 (0x180bc7b60).
2. For each connection in list order:
   - Remove flag set: skip firing.
   - **Parameter:**
     - Value override non-null → the event value is that **string** (variant type 0x1e). It
       replaces the output's own value completely.
     - Otherwise, if the caller passed `overrideValue` → that.
     - Otherwise → the first element of the fired value, if any. No value means an empty variant.
   - **Delay:** `connection.delay + extraDelay`.
   - **Queue:** target type 6 → `AddEventByHandle` `FUN_18137b850`; anything else →
     `AddEventByName` `FUN_18137bd40(type, &target, &input, activator, caller, &value, delay, ...)`.
     **Nothing fires synchronously. Even delay 0 goes through the event queue.**
   - Listener vtable `+0x00` (connection fired).
   - **Times:** if `times != -1`, decrement. When it reaches 0, or the remove flag is set, the
     connection is unlinked and freed, after listener `+0x10`.

### 2.4 Event queue — D

Entity system: head sentinel at `+0xb20`, first event `+0xc08`, mutex `+0xb10`.

- **Event** (0xf8 bytes):

  | off | field |
  |---|---|
  | +0x00 | the caller identity's `+0x38` id (per-group clock) |
  | +0x04 | fire time |
  | +0x08 | target type |
  | +0x10 | target name |
  | +0x18 | input name |
  | +0x20 | activator ehandle |
  | +0x24 | caller ehandle |
  | +0x28 | target ehandle (-1 = by name) |
  | +0x30 | variant |
  | +0x40 | event data |
  | +0xd0 | param map |
  | +0xe8 / +0xf0 | next / prev |

- **Insert** (`FUN_18137b240`): the new event goes after every event whose fire time ≤ its own.
  Equal times run **FIFO**. A connection list fired at one instant therefore reaches the targets in
  list order.
- **Service** (`FUN_18138e480`):
  - Walk from the head and process every event whose time has come.
  - For each event: resolve the targets, call `AcceptInput` on each, notify listeners (`+0x08`, the
    `Entity Input (%0.2f)` print), then unlink and free it and **restart from the head**.
  - Events posted with delay 0 during service therefore run in the **same** service pass.
  - A safety cap of **10000** events per pass calls `FUN_18137edf0` and returns.
- **No target or no input handler:** logs on the I/O channel
  `unhandled input: (<input>) -> (<target>), from (<caller class>,<caller name>); target entity not found | target input not found`.
- Marked-for-deletion entities (identity flags `+0x30` bit 9) are skipped.

### 2.5 Target resolution — `FUN_181384290(type, &name, callerEnt, activatorH, callerH, outHandles)` — D

- Target types other than 2, 6 and 7 log `Encountered unknown entity i/o target type!`.
- `FUN_181383f30` checks the name in this order:
  1. **Starts with `!`:** a procedural lookup through entity-system vtable `+0x68`
     (pSearching = caller, activator, caller). It returns **one** entity.
  2. **Contains `*`:** iterate all entities with `V_CompareNameWithWildcards(name, targetname)`
     (`FUN_1813ad200`).
  3. **Otherwise:** an exact lookup in the name→handle map at entity system `+0xaf0`. The key is the
     interned symbol pointer.
- If nothing matched **and the type is 7**, fall back to classname:
  - with `*` in the name → scan every entity with `FUN_1813ac980` (classname wildcard match);
  - otherwise → the entity-class list for that exact classname (`FUN_181383a60`, class `+0x110`
    list).
- **Type 2 never falls back to classname.** The editor's runtime default is 7 and its element default
  is 2 (ENTITIES.md §4.1). A connection's type therefore decides whether a classname target works.

**Procedural names.** Server override `FUN_180bfdea0`, which falls back to the entity2 base
`FUN_181384580`. The `!` is stripped and the rest compared with `V_stricmp_fast`:

| name | result | evidence |
|---|---|---|
| `!player` | player 1 (`FUN_180cbce60(0)`). If none: when command-line hash `0x16627b76` is absent, an RTTI cast of the searching entity (special case) | D |
| `!pvsplayer` | first player in the PVS of the searching entity, else of the activator, else player 1 | D (calls), I (meaning) |
| `!picker` | what player 1 looks at (vtable `+200` of `DAT_1821ba1c0` with player 1) | D (call), I (meaning) |
| `!parent` | move-parent of the searching entity (`FUN_1803d9790`) | D |
| `!owner` | owner of the searching entity (`FUN_1809299d0`) | D |
| *(game hook)* | any other name goes next to `DAT_18218bff8` vtable `+0xa0` | D (call), meaning unresolved |
| `!activator` | activator | D |
| `!caller` | caller | D |
| `!self` | the **searching** entity. Inside the event queue that is the **caller** of the event | D |
| `!<anything else>` | the ehandle stored in the searching entity's attribute `__procedural_adopted_targetname_<anything>` (attribute map at identity `+0x48`, MurmurHash2 key) | D |
| else | logs `Invalid entity search name %s` | D |

- **No `!game_mode`, `!speechtarget`, `!target1..8` in the global resolver.** `!target1..8`
  (`+0x4b8..`) exist only in one entity's own `FindEntity` override (0x180f6e5a0 / 0x180f6e0c0,
  scripted-sequence style). That override also accepts `Player`/`!player`/`!activator`. D
- **Matching case:**
  - procedural names: case-blind (`V_stricmp_fast`, D);
  - wildcards: `V_CompareNameWithWildcards(..., 0)` (I: case-blind, as Source 1 `Matcher`);
  - **exact targetnames: case-blind (D).**
    - Every entity string (targetnames, connection target/input/override) is interned through
      `FUN_18137d560` → `FUN_180535520` on the entity system's string table (`+0x1f50`).
    - That table hashes the **lower-cased** text (`FUN_18054ba10`: `ToLowerFast`, then MurmurHash2
      with seed `0x31415926`). It confirms a hit with `_V_strnicmp_fast` (`FUN_180524c70`).
    - So `Door1` and `door1` intern to the same symbol pointer. The first spelling interned is the
      one stored, and the pointer compare in §2.5 step 3 therefore matches regardless of case.

### 2.6 Input dispatch — `AcceptInput` `FUN_1813ac4d0(target, &input, activator, caller, value, eventData, outputId)` — D

The first handler that answers wins:

1. **Class bindings, walking up the class chain** (`FUN_181373b60`: class info `+0x28` dispatcher,
   then base class `+0x60`→`+0x18`).
   - The dispatcher is `CEntityClassPulseSignature` (vtable 0x1817cbc38), and its handle function is
     `FUN_1803c4eb0`.
   - It finds the input with `FUN_1813b1000`, a case-insensitive symbol lookup.
   - It builds a `CPulseInputHost` on the stack (vtable 0x1817cbc20: slot 0 activator, slot 1
     caller) and converts the event variant to the entry's declared parameter type (`+0x18` type
     function, then `FUN_1815a8770`).
   - It calls the handler (`entry+0x48`). Return 0 = handled.
2. **The entity's own Pulse graph:** vtable `+0x88` = `FUN_180cdfd30` → `FUN_180f10640(entity+0x4a0, ...)`.
   This explains the `[Pulse] unhandled input` variant of the log.
3. **The entity's script scope:** calls the script function `Input<Name>` with table members
   `activator`, `caller`, `value`, `outputid`.

The input name is the binding's `::` suffix, and it matches case-blind (§1, D).

**Type conversion (example `point_servercommand.Command` `FUN_180cfc9b0`, D).** The handler accepts
variant types 0x1e (C string), 0x02 (symbol) and 0x4f (CUtlString) directly. Any other type is
printed to a 512-byte static buffer by the variant's to-string (`FUN_18014b380`). So numeric and
vector parameters reach string inputs as their text.

### 2.7 AddOutput — D

- `FUN_1813aa560(entity, string)` is the only AddOutput parser in the DLL.
  - It splits on **`>`** (strchr `0x3e`) into exactly six fields:
    `output>target>input>parameter>delay>times`.
  - delay goes through `V_StringToFloat32`, times through `V_StringToInt32`.
  - It builds a connection with **target type 7**, then adds it to **every** output the name lookup
    returns (`FUN_1813aca70`). New connections are prepended, so they fire **before** the existing
    ones.
  - Errors are logged: `AddOutput fired with bad string. Format: outputname>targetname>inputname>parameter>delay>max times to fire (-1 == infinite)`
    and `... unknown output name`.
- **No `:` form and no keyvalue form** (`AddOutput "targetname foo"`) exist in this parser. A
  Source 1 style `OnTrigger target:Input::0:-1` therefore logs the bad-string error.
- **It is a real I/O input.** The binding table `CBaseEntity_SharedAPI` (descriptor 0x181dabec0,
  3 entries at 0x181daaac0) has these entries:

  | entry | flags | I/O input? | handler |
  |---|---|---|---|
  | `CBaseEntity_SharedAPI::AddOutput` | `0x10100` | yes | 0x1803a9110 |
  | `CBaseEntity_SharedAPI::SetScale` | `0x10100` | yes | — |
  | `CBaseEntity_SharedAPI::IsMotionEnabled` | `0x10000` | no (byte `+0x3a` = 0, so the §1 filter drops it) | — |

  AddOutput and SetScale pass the §1 filter, so `AddOutput` and `SetScale` are inputs. The
  AddOutput handler passes the input's string parameter to `FUN_1813aa560`.
- Which classes attach `CBaseEntity_SharedAPI` was not traced. The name says CBaseEntity, so every
  entity (I).

### 2.8 Console — D

- `ent_fire <target> [action] [value0] ... [valueN]` (ConCommand registered at 0x1800dea00,
  flags `0x804000`; handler 0x180cc1160).
  - Action defaults to **`Use`**.
  - Every value word becomes one array element `arg0..argN` (strings).
  - When the action is the default `Use` and no value was given, one int 0 element is added.
  - It calls the entity system "fire by name" with the command issuer as activator and caller,
    delay 0.
- `ent_fire_delay`: the same, but the last word is the delay, parsed with **`V_atoi`** (whole
  seconds only).
- `ent_fire_output <target> <output> [values]` / `ent_fire_output_delay`: fire an output
  directly (S).
- A command exists to cancel all pending ent_fire events (S, string at 0x18195c3c0).
- **point_servercommand guard:** with more than one player slot, an `ent_fire` whose target word
  equals `point_servercommand` (case-blind) is dropped when `FUN_1816aef70()` (I: dedicated server)
  or the issuer is not `FUN_180fea100()` (I: listen-server host).
- `ent_messages` / `ent_messages_draw` print the listener lines from §2.3 and §2.4. S

---

## 3. Shared inputs and outputs (CBaseEntity / CBaseModelEntity) — D (names), I (behaviour unless noted)

Inputs (`CBaseEntity_API`, entries at 0x181e26xxx):
`Kill`, `KillHierarchy`, `KillConstrained`, `Use`, `TeamNum`, `SetTeam`, `SetParentAttachment`,
`SetParentAttachmentMaintainOffset`, `ClearParent`, `FollowEntity`, `SetDamageFilter`,
`EnableDamageForces`, `DisableDamageForces`, `DispatchResponse`, `AddContext`, `RemoveContext`,
`ClearContext`, `AddAttribute`, `RemoveAttribute`, `EnableAutoSleeping`, `DisableAutoSleeping`,
`DisableShadow`, `EnableShadow`, `FireUser1`–`FireUser4`, `ChangeSubclass`, `EnablePlatform`,
`DisablePlatform`, `PlatformFollowYaw`, `PlatformIgnoreYaw`. The same table also holds Pulse-only
methods (`Get*`, `SetAbsOrigin`, `SetParent`, `TeleportToPoint` …).

`CBaseModelEntity_API` inputs: `fademindist`, `fademaxdist`, `Alpha`, `Color`, `Skin`, `Ignite`,
`IgniteLifetime`, `IgniteNumHitboxFires`, `IgniteHitboxFireScale`, `Extinguish`, `SetBodyGroupValue`,
`SetMaterialGroup`, `SetModel`, `SetRenderAttribute*`, `ClearRenderAttribute`,
`DestructibleHitGroupDestroy`, …

`CBaseEntity_SharedAPI` adds the inputs `AddOutput` (`>` syntax, §2.7) and `SetScale`.

Flags `0x10100` pass the §1 filter. So the "methods" in the same tables are also accepted as I/O
inputs by their `::` suffix (for example `SetParent`, `SetAbsOrigin`, `GetName`) (D, filter). Whether
their handlers do anything useful with an I/O parameter was not read.

`RunScriptCode` and `CallScriptFunction` do not exist. `CCSPointScriptEntity_API::RunScriptInput`
exists for point_script.

Outputs: `OnUser1`–`OnUser4`, `OnKilled` (CBaseEntity); `OnIgnite`,
`OnDestructibleHitGroupDamageLevelChanged` (CBaseModelEntity).

Key fields (CBaseEntity datamap 0x180cd8650, D):

| key | member |
|---|---|
| `globalname` | m_iGlobalname |
| `vscripts` | m_iszPrivateVScripts |
| `nextthink` | m_nNextThinkTick |
| `effects` | m_fEffects |
| `ResponseContext` | m_iszResponseContext |
| `subclass_id` / `subclass_name` | m_nSubclassID |
| `max_health` | m_iMaxHealth |
| `health` | m_iHealth |
| `target` | m_target |
| `platform_type` | m_nPlatformType |
| `damagefilter` | m_iszDamageFilterName |
| `MoveType` | m_MoveType |
| `owner` / `caster` | m_hOwnerEntity |
| `TeamNum` | m_iInitialTeamNum |
| `teamnumber` | m_iTeamNum |
| `basevelocity` | m_vecBaseVelocity |
| `avelocity` | m_vecAngVelocity |
| `gravity` | m_flGravityScale |
| `friction` | m_flFriction |
| `ltime` | m_flLocalTime |
| `velocity` | m_vecVelocity |
| **`spawnflags`** | m_spawnflags (offset **0x360**, network var) |
| `disablelowviolence` | m_bDisableLowViolence |
| `LagCompensate` | m_bLagCompensate |

Keys with no member, handled in code: `angles`, `origin`, `model`, `ownername`, `disableshadows`,
`disablereceiveshadows`, `nodamageforces`, `angle`.

CBaseModelEntity (0x180b379f0) keys: `rendercolor`, `renderfx`, `rendermode`, `rendertocubemaps`,
`NoInterpolate`, `glowbackfacemult`, `fademindist`, `fademaxdist`, `fadescale`, `object_culling`,
`view_ofs`, `rendercolor32`, `renderamt`, `bodygroups`, `add_attribute`, and the
`destructible_part_initial_state_*` set.

---

## 4. Per class

Inputs and outputs come from the binding tables and output visitors (D), and keys from the datamaps
(D) unless marked. Inherited items are not repeated. "Behaviour" is D only where an address is given.

### Buttons

| class | keys | inputs | outputs |
|---|---|---|---|
| CBaseToggle (base) | `distance`, `height`, `master`, plus `wait`/`lip` (strings referenced in code; their members m_flWait/m_flLip show no key in the decompile, I) | — | — |
| func_button `CBaseButton` | `movedir`, `use_sound`, `locked_sound`, `unlocked_sound`, `override_anticipation_name`, `forcenpcexclude`, `displaytext`, `speed`, m_sGlowEntity (key not read) | `Lock`, `Unlock`, `Press`, `PressIn`, `PressOut`, `Enable`, `Disable` | `OnDamaged`, `OnPressed`, `OnUseLocked`, `OnIn`, `OnOut` |
| func_rot_button `CRotButton` | (CBaseButton) | (CBaseButton) | (CBaseButton) |
| momentary_rot_button `CMomentaryRotButton` | `StartDirection`, `returnspeed`, `StartPosition`, `solidbsp` | `SetPosition`, `SetPositionImmediately` (+ internal `_DisableUpdateTarget`/`_EnableUpdateTarget`) | `Position` (value output), `OnUnpressed`, `OnFullyClosed`, `OnFullyOpen`, `OnReachedPosition` |

**func_button (D).**

Members:

| offset | member |
|---|---|
| `+0x850` | toggle state: **1 = out (rest), 2 = moving in, 0 = in (pressed), 3 = moving out** |
| `+0x864` | position1 (out) |
| `+0x870` | position2 (in) |
| `+0x858` | wait |
| `+0x85c` | lip |
| `+0x924` | speed |
| `+0x920` | locked |
| `+0x921` | disabled |
| `+0x8dc` | stay-pushed, set at spawn when `wait` = −1 |
| `+0x8dd` | rotating (func_rot_button) |
| `+0x8c8` | `master` |
| `+0x900` | use sound |
| `+0x8e0` | lock-sound block |
| `+0x9c4` | glow / usable network flag |

Output offsets: OnDamaged `+0x930`, OnPressed `+0x948`, OnUseLocked `+0x960`, OnIn `+0x978`,
OnOut `+0x990`.

- **Defaults** (slot 271, 0x180d112f0): speed 0 → **40**, wait 0 → **1**, lip 0 → **4**.
  If the move distance is too small, or **spawnflag 1 (don't move)** is set, position2 = position1.
- **Spawn** (slot 9, 0x180d127b0):
  - Move type PUSH, state 1.
  - The travel distance is the brush extent along `movedir` (rotated into world, and into the
    parent's space if there is one) minus lip. position2 = position1 + dir·distance.
  - Spawnflags:

    | flag | effect |
    |---|---|
    | 2 | starts disabled (`+0x921`) |
    | 2048 | starts locked |
    | 1024 | use activates: sets the use callback 0x180ce4900 and the usable flag |
    | 256 | touch activates: sets the touch callback |
    | 4096 | sparks: think 0x180ce4450 |
    | 16384 | collision change `FUN_180cee640` |

  - The glow entity is resolved from its name.
- **ObjectCaps** (slot 26): the button is usable only when it is not disabled and has flag 1024.
- **Activate** (vtable `+0x880`, slot 272, 0x180ce3d60):
  1. Play the use sound.
  2. **If `master` is not triggered or the button is locked:** play the locked sound and stop.
  3. Otherwise: unlocked-sound path, move-done = reached-in, state 2. Move to position2, or for
     rotating buttons to the in-angles, at speed.
- **Reached in** (slot 274 0x180d16130 → `FUN_180d16420`), which checks master/lock again:
  1. State 0. Usable flag = toggle flag.
  2. **Not stay-pushed and not toggle (32):** return after `wait`. Otherwise re-arm touch if 256.
  3. Fire **`OnIn`**.
- **Return** (vtable `+0x898`, slot 275): state 3, move to position1 or out-angles.
- **Back home** (slot 276): fire **`OnOut`**, state 1, usable on, re-arm touch (256) and sparks
  (4096).
- **Use** (0x180ce4900, flag 1024): ignored while moving.
  - Locked: `FUN_180d06640` plays the locked sound and fires **`OnUseLocked`**, at most once per
    **0.5 s**.
  - State ≠ 0: fire **`OnPressed`**, then Activate.
  - State 0 with toggle (32): use sound, `OnPressed`, Return.
- **Touch** (slot 273, flag 256):
  - Players only, not while moving.
  - At state 0 only if not stay-pushed and toggle, which returns. Otherwise activate.
  - Master and lock are checked; failing plays the locked sound.
- **OnTakeDamage** (slot 252): **always fires `OnDamaged`** (activator = the stored activator).
  - With **flag 512 (damage activates)**, under the same state/toggle/lock rules as Use, it
    activates.
- **Inputs:**

  | input | rule |
  |---|---|
  | `Press` (0x180ccd9f0) | Ignored while moving. Locked → locked sound only (**no `OnUseLocked`**). State ≠ 0 → `OnPressed` + Activate. State 0 → use sound + `OnPressed` + Return, **without a toggle check**. |
  | `PressIn` (0x180ccdc40) | Ignored at state 0 or 2. Locked → sound. Otherwise `OnPressed` + Activate. |
  | `PressOut` (0x180ccde50) | Ignored at state 1 or 3. Locked → sound. Otherwise use sound + `OnPressed` + Return. |
  | `Lock` / `Unlock` / `Enable` / `Disable` | vtable `+0x8a8` / `+0x8b0` / `+0x8b8` / … |

  Unlock (slot 278) clears locked and resumes a button that was moving in.
- **Lock sounds** (`FUN_180d55fd0`): the locked or unlocked sound, rate-limited.
  - It returns at once when **spawnflag 4096** is set. That flag means "silent" on doors and
    "sparks" on buttons, so **a sparking button never plays lock sounds**.

### Doors and movers

| class | keys | inputs | outputs |
|---|---|---|---|
| func_door `CBaseDoor` | `movedir`, `noise1`, `noise2`, `startclosesound`, `closesound`, `chainstodoor`, `spawnpos` (FuncDoorSpawnPos_t), `forceclosed`, `loopmovesound`, `ignoredebris`, `CreateNavObstacle`, `speed`; m_flBlockDamage (key not read) | `Open`, `Close`, `Toggle`, `Lock`, `Unlock`, `SetSpeed`, `SetToggleState`, `SetNoNPCs` | `OnBlockedOpening`, `OnBlockedClosing`, `OnUnblockedOpening`, `OnUnblockedClosing`, `OnFullyClosed`, `OnFullyOpen`, `OnClose`, `OnOpen`, `OnLockedUse` |
| func_door_rotating `CRotDoor` | none of its own in the datamap | (CBaseDoor) | (CBaseDoor) |
| prop_door_rotating `CPropDoorRotating` : `CBasePropDoor` | base: `hardware`, `returndelay`, `speed`, `soundmoveoverride`, `soundopenoverride`, `soundcloseoverride`, `soundjiggleoverride`, `soundsetlockedoverride`, `soundsetunlockedoverride`, `soundlatchoverride`, `slavename`, `forceclosed`; own: `spawnpos`, `opendir`, `distance`, `ajarangles` (deprecated), `ajarangle`, `ajardoorshouldntalwaysopen` | `Open`, `OpenAwayFrom`, `OpenAwayFromActivator`, `Close`, `Toggle`, `Lock`, `Unlock`, `PlayerOpen`, `PlayerClose`, `SetNoNPCs` | CBaseDoor's set + `OnAjarOpen` |
| func_movelinear `CFuncMoveLinear` | `movedir`, `speed`, `StartSound`, `StopSound`, `BlockDamage`, `StartPosition`, `CreateNavObstacle`, `CreateMovableNavMesh`, `AllowMovableNavMeshDockingOnEntireEntity`, `authoredposition`, `movewithoutpushingblockers` | `Open`, `Close`, `SetPosition`, `SetSpeed`, `TeleportToTarget`, `ResetPosition`, `SetMoveDistanceFromStart`, `SetMoveDistanceFromEnd` | `OnFullyOpen`, `OnFullyClosed` |
| func_rotating `CFuncRotating` | `maxspeed`, `message` (running sound), `speed`, `movewithoutpushingblockers`, `fanfriction`, `Volume` | `SetSpeed`, `Start`, `Stop`, `Toggle`, `Reverse`, `StartForward`, `StartBackward`, `StopAtStartPos`, `SnapToStartPos`, `SetStartPos`, `EnableAccelDecel`, `DisableAccelDecel` | `OnStopped`, `OnStarted`, `OnReachedStart` |
| func_tracktrain `CFuncTrackTrain` | `wheels`, `height`, `startspeed`, `MoveSound`, `MovePingSound`, `StartSound`, `StopSound`, `MoveSoundMin/MaxPitch`, `MoveSoundMin/MaxTime`, `velocitytype`, `orientationtype`, `speed`, `ManualSpeedChanges`, `ManualAccelSpeed`, `ManualDecelSpeed`, `volume` | `Stop`, `StartForward`, `StartBackward`, `Toggle`, `Resume`, `Reverse`, `SetSpeed`, `SetSpeedDir`, `SetSpeedReal`, `SetMaxSpeed`, `SetSpeedDirAccel`, `MoveToPathNode`, `TeleportToPathNode`, `LockOrientation`, `UnlockOrientation` | `OnStart`, `OnNextPoint`, `OnArrivedAtDestinationNode` |
| path_track `CPathTrack` | `radius`, `altpath`, `orientationtype`, `speed` | `InPass`, `EnableAlternatePath`, `DisableAlternatePath`, `ToggleAlternatePath`, `EnablePath`, `DisablePath`, `TogglePath` | `OnPass` |

`func_train` `Toggle` (0x180fa4dd0, D) tests spawnflags bit 1 at `+0x360`. If it is clear, the train
starts. If it is set, the bit is cleared and the train stops.

**func_door state machine (D).**

Member offsets:

| offset | member |
|---|---|
| `+0x850` | toggle state: **0 = at top (open), 1 = at bottom (closed), 2 = going up, 3 = going down** |
| `+0x864` | m_vecPosition1 (closed) |
| `+0x870` | m_vecPosition2 (open) |
| `+0x858` | m_flWait (CBaseToggle) |
| `+0xa4c` | speed |
| `+0x91a` | m_bLocked |
| `+0x8a4` | m_hActivator |

Output offsets (visitor 0x180d57760): OnBlockedClosing `+0x950`, OnBlockedOpening `+0x968`,
OnUnblockedClosing `+0x980`, OnUnblockedOpening `+0x998`, OnFullyClosed `+0x9b0`, OnFullyOpen
`+0x9c8`, OnClose `+0x9e0`, OnOpen `+0x9f8`, OnLockedUse `+0xa10`.

| input | rule |
|---|---|
| `Open` (0x180d21680) | Ignored when state is 0 or 2, **or when locked**. Otherwise: play `FUN_180d55fd0(+0x8f8)`, store the activator, `DoorGoUp`. |
| `Close` (0x180d3e250) | Ignored when state is 1. **Not lock-checked.** Store the activator. Move sound unless spawnflag 4096 or already moving. State becomes 3, move-done is `DoorHitBottom` 0x180d41d60. Then `AngularMove` when the door rotates (vtable `+0x880`), otherwise `LinearMove(position1, speed)`. |
| `Toggle` (0x180d4eb90) | Does nothing when locked. State 1 → open path, state 0 → close path, moving → nothing. |
| `Lock` / `Unlock` (0x180d22460 / 0x180d224d0) | Set or clear `+0x91a`. |

**`DoorGoUp`** (0x180d416b0):

- Move sound unless spawnflag **4096 (silent)**, or already moving.
- State becomes 2, move-done is `DoorHitTop`.
- Linear doors: `LinearMove(position2, speed)`.
- Rotating doors: the direction is chosen from the activator's side unless spawnflag **16
  (one-way)** is set.

**`DoorHitTop`** (0x180d41f50):

- Arrive sound (`noise2`) unless silent. State becomes 0 and the activator is cleared.
- Without spawnflag **32 (toggle)**: schedule `DoorGoDown` (0x180d41540) after `wait`
  (`FUN_180d0e750`). With **`wait` = -1** the return time is set to "never", so the door stays open.
- With toggle: re-arm the touch function (0x180d42170) instead.
- Fires **`OnFullyClosed` when spawnflag 1 (starts open) is set, otherwise `OnFullyOpen`.** The
  starts-open door swaps its two positions, so reaching "top" means closed.
- **`DoorGoUp` fires `OnOpen`** (`+0x9f8`) after starting the move.
- **`DoorGoDown`** (0x180d41540) and **`Close`**: move sound unless silent, state 3, move to
  position1, fire **`OnClose`** (`+0x9e0`). With CreateNavObstacle, the nav obstacle (`+0xa40`)
  is enabled.
- **`DoorHitBottom`** (0x180d41d60):
  - Close sound (`closesound`, else `noise2`) unless silent. State 1, activator cleared, touch
    re-armed.
  - Fires **`OnFullyOpen` when spawnflag 1 is set, otherwise `OnFullyClosed`**.
  - Schedules think 0x180d3e450 (I: nav refresh).
- **`DoorTouch`** (0x180d42170):
  1. **`chainstodoor`** (`+0x948`): every CBaseDoor with that name in the **same toggle state**
     gets this Touch too. A re-entry guard is at `+0xa50`.
  2. Then only **players** and only with **spawnflag 1024 (touch opens)**:
     - `master` not triggered → locked sound;
     - locked → **`OnLockedUse`** (`+0xa10`) + locked sound;
     - otherwise store the activator and activate (`FUN_180d41250`); on success clear touch.
- **`Blocked`** (slot 155, 0x180d3c470, D):
  - **Damage:** with `BlockDamage` (`+0x924`) ≠ 0, the blocker takes that damage (type 1). For a
    VPHYSICS blocker that cannot take damage, while the door is not force-closed and `wait` ≥ 0,
    it is pushed physically instead (`FUN_180e78760`).
  - **Reversal:** unless **`forceclosed`** (`+0x918`), and only when **`wait` ≥ 0**, the door
    reverses: closing → `DoorGoUp`, otherwise → `DoorGoDown`.
  - **Grouped doors:** every other door with the **same targetname**, matching move state,
    positions and angles, is snapped to this door's position and reversed too.
  - **`OnBlockedOpening/Closing` and `OnUnblocked*` are never fired.** A byte scan of
    0x180c00000–0x180e00000 finds the address of those four outputs taken only in the destructor
    0x180d3a660 (S).

**func_door_rotating (`CRotDoor`, D).**

- **Axis** (`FUN_180ce28b0`, m_vecMoveAng `+0x87c`): spawnflag **64 → roll**, **128 → pitch**,
  otherwise **yaw**.
- **Spawn** (slot 9, 0x180d5c300):
  - spawnflag **2 (reverse direction)** negates the move axis;
  - angle1 = the current angles;
  - **angle2 = angle1 + axis · `distance`** (m_flMoveDistance `+0x854`);
  - spawnflag 1 (starts open) swaps angle1/angle2, negates the axis and sets the angles to angle1;
  - otherwise `spawnpos` 1 starts at angle2 with state 0.
- **Opening direction** (in `DoorGoUp`), only for **yaw** doors, with an activator and **without
  spawnflag 16 (one-way)**:
  1. Take the activator→nearest-door-point and activator→pivot vectors in XY.
  2. If the activator is within 5 units of the pivot line and lined up (dot > 0.99), the door's
     world centre mirrored through the pivot is used instead.
  3. If the 2D cross product is > 0, the door opens to **−angle2** (away from the activator).
     Otherwise it opens to +angle2.
- It then calls `AngularMove(target, speed)`.

**func_movelinear (D).**

- `Open` (0x180daca60): store the activator. If the local origin ≠ position2 (`+0x870`),
  `LinearMove(position2, speed +0x948)`.
- `Close` is symmetric to position1 (I).
- `SetPosition` (0x180dc5780): the parameter is parsed as a float `t` and the target is
  `position1 + (position2 − position1)·t`. **`t` is not clamped.** It moves only when the target is
  more than 0.001 units away.
- Outputs: OnFullyOpen `+0x918`, OnFullyClosed `+0x930`.

**func_rotating (D).**

Members: current speed `+0x8a4`, fanfriction `+0x8a8`, target `+0x8b4`, maxspeed `+0x8b8`,
reversed `+0x8c8`, accel/decel enabled `+0x8c9`, stop-at-start `+0x8f8`.

- **`Toggle`** (0x180d743f0): target speed 0 → `SetTargetSpeed(maxspeed)`, otherwise → 0.
- **`Start`**: clears stop-at-start and targets maxspeed.
- **`Reverse`**: stores the current angles, flips "reversed" and re-targets the current speed.
- **`SetSpeed`** (0x180dad170): the parameter is a **fraction** of maxspeed, |v| clamped to
  [0, 1]. A negative value means reversed.
- **`SetTargetSpeed`** (0x180dc5a20): `|speed|`, negated when reversed.
  - **Without accel/decel:** the speed is set at once.
  - **With accel/decel:**
    - a sign change → a "slow down then reverse" think;
    - higher → spin up;
    - lower → spin down.
- **Spin up** (0x180dcb9e0): each step adds **maxspeed · 0.2 · fanfriction** until the target is
  reached.
- **Step interval** (`FUN_180da5a80`): **0.1 s**, or **1/64 s** while stop-at-start is pending or
  byte `+0x2f0` is set.
- Outputs: OnStopped `+0x850`, OnStarted `+0x868`, OnReachedStart `+0x880`.

### Brushes and breakables

| class | keys | inputs | outputs |
|---|---|---|---|
| func_brush `CFuncBrush` | `StartDisabled`, `Solidity` (BrushSolidities_e), `solidbsp`, `excludednpc`, `invert_exclusion`, `ScriptedMovement` | `Enable`, `Disable`, `Toggle`, `SetExcluded`, `SetInvert`, `SetSolid`, `SetNonsolid` | — |
| func_wall_toggle `CFuncWallToggle` | — | `Toggle` | — |
| func_breakable `CBreakable` | `explosion`, `PressureDelay`, `minhealthdmg`, `physdamagescale`, `PerformanceMode`, `overrideBlockLOS`, and key-only `material`, `spawnobject`, `propdata`, `gamemass`, `masscenteroffset`, `massScale`, `buoyancyscale`, `fluiddragscale` | `physdamagescale`, `Break`, `SetHealth`, `AddHealth`, `RemoveHealth`, `SetMass`, `SetEnableBreaking`, `SetEnableCollisions` | `OnStartDeath`, `OnBreak`, `OnHealthChanged` |
| func_physbox `CPhysBox` | `Damagetype`, `damagetoenablemotion`, `forcetoenablemotion`, `hoverposeflags`, `hoverposeposition`, `hoverposeangles`, `preferredcarryangles`, `notsolid`, `touchoutputperentitydelay`, `enableuseoutput`, `collisionGroup`, `interactsAs`, `interactsWith`, `interactsExclude` | `Wake`, `Sleep`, `EnableMotion`, `DisableMotion`, `ForceDrop` | `OnDamaged`, `OnAwakened`, `OnMotionEnabled`, `OnPlayerUse`, `OnStartTouch` |

**func_breakable (D).** Material is `+0x898`: 0 glass, 6 computer, **7 unbreakable glass**. The
attacker is `+0x89c`.

- **`Break`** (0x180d6a720): **ignored for material 7**. Otherwise store the attacker and call
  Die (slot 271).
- **Touch** (slot 150, 0x180dcbe40). It acts only when:
  - spawnflag 1 (only break on trigger) is clear;
  - the toucher is a player;
  - the material is not 7;
  - the breakable has physics.

  Then:
  - **flag 2 (break on touch):** if the toucher's speed × **0.01** ≥ health, it damages itself by
    that amount (type 1). It also damages the toucher by **0.25×** that (type 4) with a push away.
  - **flag 4 (break on pressure):** if the toucher stands on it, it stores the attacker, clears
    touch and breaks after `PressureDelay` (`+0x8b0`).
- **Physics impact** (slot 79):
  - **flag 512:** any impact deals health + 1, an instant break;
  - **flag 1024:** no physics damage;
  - otherwise impact damage from the damage table (default `"props"`, scaled by
    `physdamagescale` `+0x8c0`).
  - Glass also wakes the body.
- **Die** (slot 271, 0x180d95a70):
  1. Break sound by material: `Breakable.Glass`, `.Crate`, `.Metal`, `.Flesh`, `.Concrete`,
     `.Ceiling`, `.Computer`.
  2. Game events `break_breakable` and `broken_breakable` (userid, entindex, material).
  3. Collision off, then **`OnBreak`** (`+0x8e0`, activator = attacker).
  4. Gibs and `spawnobject`.
  5. `SUB_Remove` shortly after.
- Output offsets (from the visitor's code): **OnStartDeath `+0x8c8`**, OnBreak `+0x8e0`,
  OnHealthChanged `+0x8f8`.
  - Slot 131 (0x180d98660, the death/killed handler) fires **`OnStartDeath`** with the damage's
    attacker, then continues into the base handler.
  - The `OnHealthChanged` emitter is the health setter path (`SetHealth`/`AddHealth`/
    `RemoveHealth` bindings at 0x180d6a8f0..); its value is not read here.

**func_physbox (D).**

- **Spawn** (slot 9, 0x180ede010):
  - flag **0x10000** reads `preferredcarryangles`;
  - takes damage unless flag 1 is set or health is 0, in which case flag 0x400 is added;
  - flag **0x4000** without a parent sets collision group 5 (debris);
  - `notsolid` makes it non-solid;
  - `physdamagescale` 0 becomes 1.
- **Physics init** (slot 71): starts **motion-disabled** with flag **0x8000**, or
  `damagetoenablemotion` > 0, or `forcetoenablemotion` > 0. Without flag **0x100000 (start
  asleep)** the body is woken.
- **First wake** (slot 74, flag 0x100000): **`OnAwakened`** (`+0x990`). It also sends a wake to the
  entities named by `target` (`FUN_180fc95d0`), then clears the flag.
- **Impact** (slot 79): with `forcetoenablemotion` (`+0x930`), when the other entity is a player
  (vtable `+0x558`), flag **0x800000** is clear, and mass·speed ≥ threshold → enable motion,
  clear both thresholds, **`OnMotionEnabled`** (`+0x9a8`).
- **Damage** (slot 255):
  - damage force ≥ the force threshold → enable motion + `OnMotionEnabled`;
  - with `damagetoenablemotion`, once health drops below it → the same, plus a re-applied impulse.
- **Use** (slot 147): **`OnPlayerUse`** (`+0x9c0`) only when `enableuseoutput`.
- **Touch** (slot 150): **`OnStartTouch`** (`+0x9d8`). With `touchoutputperentitydelay` > 0 each
  entity is rate-limited by a per-entity list.
- **`EnableMotion`** (0x180ea62f0): enable motion, clear thresholds, `OnMotionEnabled`.

### Triggers

**CBaseTrigger (base for all trigger_*):**

- Keys: `StartDisabled` (m_bDisabled, `+0x9b4`), `filtername` (m_iFilterName, `+0x9a8`),
  `useasyncqueries`. Key-only: `okifnomodel`, `radius`. (datamap 0x1803be1c0, D)
- Inputs: `Enable`, `Disable`, `Toggle`, `TouchTest`, `StartTouch`, `EndTouch`. Pulse-only:
  `FindEntitiesInTrigger`, `IsTouching`, `IsTouchingAny`.
- Outputs: `OnStartTouch`, `OnStartTouchAll`, `OnEndTouch`, `OnEndTouchAll`, `OnTouching`,
  `OnTouchingEachEntity`, `OnNotTouching`, `OnTouchingChanged`.
- **TouchTest** (0x1803ab350, D) runs only when enabled:
  - nobody touching (count `+0x990`) → `OnNotTouching`;
  - otherwise → `OnTouching`, then `OnTouchingEachEntity` once per touching entity (handle vector
    `+0x998`).

| class | keys | inputs | outputs |
|---|---|---|---|
| trigger_multiple `CTriggerMultiple` | `wait` (CBaseToggle m_flWait `+0x858`, read in Spawn, D; the key-name string is referenced in code) | — | `OnTrigger` (`+0x9c8`) |
| trigger_once `CTriggerOnce` | — | — | (OnTrigger, OnStartTouch) |
| trigger_push `CTriggerPush` | `pushdir` (m_angPushEntitySpace), `triggeronstarttouch`, `path_simple_push_dir`, `spline_push_type`, `speed` | `SetPushDirection`, `SetPushSpeed` | — |
| trigger_teleport `CTriggerTeleport` | `landmark`, `use_landmark_angles`, `mirror_player`, `check_if_dest_clear_for_player` (target from CBaseEntity `target`) | — | — |
| trigger_hurt `CTriggerHurt` | `damage`, `damagecap`, `damagetype`, `damagemodel`, `nodmgforce`, `damageforce`, `forgivedelay`, `thinkalways` | `SetDamage` | `OnHurt`, `OnHurtPlayer` |
| trigger_look `CTriggerLook` | `timeout`, `FOV2D`, `test_occlusion`, `test_visible_occlusion`, `FieldOfView`, `LookTime` | `FieldOfView`, `LookTime` | `OnTimeout`, `OnStartLook`, `OnEndLook` |
| trigger_gravity `CTriggerGravity` | (class exists, S; no datamap or bindings found) | — | — |
| func_push | **no class of that name in server.dll** (S) | | |

Other trigger bindings that exist: `CTriggerPhysics` (`SetGravityScale`, `SetLinearForce`, …),
`CTriggerImpact`, `CTriggerBuoyancy`, `CTriggerGameEvent`.

#### Trigger spawnflags: `PassesTriggerFilters` — D

`PassesTriggerFilters` is CBaseTrigger vtable slot 271 (`+0x878`) = **0x1803e5db0**. Subclasses
call it directly (`CTriggerMultiple` slot 271 0x180fdd3e0 is a thin wrapper).

**Spawn normalisation** (CBaseTrigger `Spawn` slot 9, 0x1803ec990, run when `FUN_1813aa820`
holds):

- flags & `0x810` → add `0x2`;
- flag `0x20` → add `0x1`;
- flag `0x200` → add `0x1`.

So "only ally NPCs" and "only NPCs in vehicles" imply NPCs, and both vehicle flags imply Clients.

**Filter test.** Bits are in `m_spawnflags` `+0x360`; the toucher is `e`.

1. **Base pass:** the toucher passes if any of these hold.

   | bit | FGD name | rule |
   |---|---|---|
   | `0x40` | Everything | always |
   | `0x1` | Clients | `e.m_fFlags` (`+0x388`) & `0x80` |
   | `0x2` | NPCs | byte `e+0x2f1` ∈ {1, 2}. This byte is not a schema field (between m_nPlatformType `+0x2f0` and m_MoveCollide `+0x2f2`). A byte scan finds only one direct store to it, in the **CBaseEntity constructor** (0x180cdcad0); any other write would have to be wider (I). So in CS2 this flag matches only entities that set that byte, and none do so directly |
   | `0x2000` | — | bit **38 of `m_nInteractsAs`** (collision property `+0x10` m_collisionAttribute `+0x08` = `+0x18`; field names from the schema at 0x181db5950). **Layer 38 is `csgo_chicken`.** server.dll registers the CS2 layers 0x1f–0x28 in `FUN_18093b180`: 31 csgo_team1, 32 csgo_team2, 33 csgo_grenadeclip, 34 csgo_droneclip, 35 csgo_moveable, 36 csgo_opaque, 37 csgo_monster, **38 csgo_chicken**, 39 csgo_thrown_grenade, 40 csgo_dropped_hostage. So this flag means **"chickens"** (D) |
   | `0x8` | Physics Objects | `e.m_nActualMoveType` (`+0x2f5`) == 5 (MOVETYPE_VPHYSICS) |
   | `0x400` | Physics debris | `e`'s **m_CollisionGroup** (collision property `+0x5e`) is 5 or 6. vphysics2.dll **build 20260924** registers the groups in `FUN_180296fa0`: 0 always, 1 never, 2 trigger, 3 ConditionallySolid, 4 Default, **5 debris, 6 interactive_debris**, 7 interactive, 8 Player, 9 breakable_glass, 10 vehicle, 11 player_movement, … (D) |

   Otherwise the test fails.
2. **`0x20` only clients in vehicles:** if `e` is a player (vtable `+0x558`), it must have
   m_fFlags `0x1000` and a vehicle (`FUN_180cfa4f0`), else fail.
3. **`0x200` only clients not in vehicles:** a player with m_fFlags `0x1000` fails.
4. **filtername:** if the filter handle `+0x9b0` resolves, the result is the filter's
   `PassesFilter(trigger, e)` (`FUN_180bbf960`). With no filter → pass.

- **Not tested anywhere in this function:** `0x4` (pushables), `0x10` (only player-ally NPCs, used
  only as "implies NPCs"), `0x80`, `0x100`, `0x800` (only as "implies NPCs") and `0x1000`
  (disallow bots).
- trigger_push gives `0x80` and `0x1000` its own meaning (below).

#### Trigger handlers — D

CBaseTrigger slot map used here: 9 `Spawn`, 151 `Touch`, 271 `PassesTriggerFilters`,
273 `StartTouch` (base 0x1803e55c0), 274 `EndTouch` (base 0x1803e5360). The base StartTouch is what
fires `OnStartTouch`/`OnStartTouchAll`; every subclass override calls it first.

**trigger_multiple** (`Spawn` 0x180fe5710):

- **Spawn:** base spawn and trigger init. The touch callback (`+0x2b0`) becomes `MultiTouch`
  0x180fd6120. **`wait` 0 is changed to 0.2.**
- **`MultiTouch`:** runs only if `PassesTriggerFilters`, then `ActivateMultiTrigger` 0x180fbe380.
- **`ActivateMultiTrigger`:**
  - Acts only when the next think time ≤ now, that is, it is not waiting.
  - Stores the toucher as activator (`+0x8a4`) and fires **`OnTrigger`** (`+0x9c8`: activator =
    toucher, caller = self).
  - **`wait` > 0:** think `MultiWaitOver` (0x180fd6160, which only clears the think) at
    now + `wait`. Touches during that time do nothing.
  - **`wait` ≤ 0 (−1):** collision is turned off (`FUN_180cee2e0`), the touch callback is cleared,
    and the trigger is **removed after 0.1 s** (think `SUB_Remove` 0x180d0bca0).
- `OnTrigger` fires from the touch callback, so it repeats every `wait` while something stays
  inside. `OnStartTouch` fires once per entity entering (base StartTouch).

**trigger_once** (`Spawn` 0x180fe5780): the same as trigger_multiple, but `wait` is forced to
**−1**. So it fires OnTrigger once, then removes itself after 0.1 s.

**trigger_push** (`StartTouch` 0x180fdc800, `Touch` 0x180fe8de0):

- **Push direction:** `pushdir` (m_angPushEntitySpace `+0x9d4`) rotated by the trigger's
  orientation (`FUN_180158e30`).
- When `+0x9e1` is set, the direction is bent along the simple path (`FUN_180fc22f0`;
  `path_simple_push_dir` / `spline_push_type`).
- Speed is `+0x9f8`.
- **The Touch callback acts only when all of these hold:**
  - the toucher has a collision object with solid flags;
  - its move type is not NONE and not PUSH (6);
  - it passes `PassesTriggerFilters`;
  - **it has no move-parent**;
  - `triggeronstarttouch` (`+0x9e0`) is 0.
- **Spawnflag `0x80` (once):**
  1. One impulse `dir·speed` through `ApplyAbsVelocityImpulse` (`FUN_1803c5cd0`: adds to
     m_vecAbsVelocity `+0x38c`, or to each physics body for VPHYSICS).
  2. Clears ground (`FUN_180e95a10`) when the push has an upward component.
  3. **Removes the trigger.**
- **MOVETYPE_VPHYSICS (5):** a physics force `dir · speed · 100 · frametime` is applied to body 0
  (vtable `+0x250`).
  - With spawnflag **`0x1000`**, it goes to every body, scaled by `mass/100` ("correctly account for
    object mass").
- **Other move types (except 6/7):** `ApplyAbsVelocityImpulse(dir·speed)` **every Touch call**.
  - If the push has an upward component and the toucher is on ground (m_fFlags & 1), it is lifted
    off ground and moved up **1 unit** first.
- **`triggeronstarttouch` set:** Touch does nothing. StartTouch applies one impulse `dir·speed`
  and lifts off ground if the push is upward.
- **No `alternateticksfix`:** the key is not in the datamap (`pushdir`, `triggeronstarttouch`,
  `path_simple_push_dir`, `spline_push_type`, `speed` only) and no code reads it.

**trigger_teleport** (`StartTouch` 0x180fdcd90, transform 0x180fc3e30):

- **Destination:** the first entity named `target` (m_target `+0x300`), searched with
  activator = caller = the toucher, so `!activator` works.
- **`check_if_dest_clear_for_player`** (`+0x9d2`), for players only:
  - it walks every entity with that name until `DAT_1821ba1c0` vtable `+0x208` (space clear) says
    yes;
  - if none is clear, there is **no teleport**.
- It then calls the base StartTouch, so `OnStartTouch` fires, computes the new transform and calls
  `Teleport(origin, angles, velocity or null)`.
- **Transform** (0x180fc3e30, D). It outputs origin, angles and velocity, and returns whether the
  velocity should be applied.
  - **No `landmark`** (`+0x9c8` empty):
    - origin = destination origin;
    - **angles = destination angles**;
    - **velocity = the toucher's velocity, expressed in its own frame, then rotated into the
      destination's frame**, so momentum keeps its direction relative to the facing.
    - Returns true.
  - **With `landmark`** (the first entity of that name, activator = caller = toucher):
    - offset = toucher origin − landmark origin;
    - origin = destination origin + offset.
    - **Without `use_landmark_angles`** (`+0x9d0`): the angles are the toucher's own and the
      velocity is zero. **Returns false, so the current velocity is kept.**
    - **With `use_landmark_angles`:** the offset is rotated by the landmark→destination rotation
      (destination quaternion × inverse of the landmark quaternion, `FUN_181476300/6030`). The
      angles are composed with the same rotation (`FUN_181475b60`). The velocity is rotated by it.
      Returns true.
  - Both landmark paths and the no-landmark path call `FUN_180e95a10(toucher, 0, 0)` (clear
    ground entity).
  - **`mirror_player`** (`+0x9d1`, players only):
    - plane normal **n** = the trigger's forward axis (from its angles); d = n·trigger origin;
    - the new origin p is replaced by p − 2(n·p − d)·n.
  - **Origin correction:** for touchers that are not move type 7/8 and have a physics body, the
    origin is pushed along the destination axis by the body's overlap depth (only when it is > 0).
- The velocity is passed to `Teleport` only when the transform returned true. Otherwise null, which
  keeps the current velocity.

**trigger_hurt** (`StartTouch` 0x180fdbc60, `EndTouch` 0x180fdafc0, think 0x180fce8c0,
`HurtAllTouchers` 0x180fce460, `HurtEntity` vtable `+0x8c0` = 0x180fce600).

Member offsets:

| offset | member |
|---|---|
| `+0x9c8` | original damage |
| `+0x9cc` | m_flDamage |
| `+0x9d0` | `damagecap` |
| `+0x9d4` | last damage time |
| `+0x9d8` | `forgivedelay` |
| `+0x9dc` | `damagetype` |
| `+0x9e0` | `damagemodel` |
| `+0x9e4` | `nodmgforce` |
| `+0x9e8` | `damageforce` |
| `+0x9f4` | `thinkalways` |

- **StartTouch:** base StartTouch, then start the hurt think now if none is running.
- **Think:** `HurtAllTouchers(0.5)`. If nobody was hurt, stop thinking. Otherwise think again in
  **0.5 s**, or next tick when `thinkalways`. The 0.5 factor stays the same in that case (D).
- **HurtAllTouchers:**
  - **`damagemodel` 1 (doubling):** if now > last + `forgivedelay`, reset damage to the original.
    Hurt with the **full** damage. After any hit, damage doubles, capped at `damagecap`.
  - **`damagemodel` 0:** hurt with `damage · 0.5`, so `damage` is a per-second rate at the 0.5 s
    cadence.
  - Each touching entity goes through `HurtEntity`.
- **HurtEntity:**
  - Requires `PassesTriggerFilters` and the victim's m_takedamage (`+0x2e0`) ≠ 0.
  - **damage ≥ 0:** `CTakeDamageInfo(inflictor = attacker = trigger, damage, damagetype)`. The hit
    position is the victim's nearest point to the trigger center.
  - **Force:**
    - none with flag 2 when `nodmgforce`;
    - `damageforce` when it is non-zero;
    - otherwise computed from the direction (`FUN_180fcd1d0`, scale 1).
  - **damage < 0:** **heals** (victim vtable `+0x3f0`, `TakeHealth(-damage, damagetype)`).
  - Then fires **`OnHurtPlayer` (`+0xa18`) for players, otherwise `OnHurt` (`+0xa00`)**. They are
    exclusive. Activator = victim, caller = trigger. The victim is recorded in this tick's hurt
    list (`+0xa30`).
- **EndTouch:** an entity leaving that was not hurt this tick takes one last
  `HurtEntity(damage·0.5)`. Then the base EndTouch runs.

### Point entities

| class | keys | inputs | outputs |
|---|---|---|---|
| point_teleport `CPointTeleport` | (target from CBaseEntity `target`; stored origin `+0x4a8`, angles `+0x4b4`; flags `+0x4c0`/`+0x4c1`) | `Teleport`, `TeleportEntity`, `TeleportToCurrentPos`, `TeleportEntityToCurrentPos` | — |
| point_servercommand `CPointServerCommand` | — | `Command` | — |
| point_clientcommand `CPointClientCommand` | — | `Command` | — |
| info_teleport_destination `CInfoTeleportDestination`, info_target `CInfoTarget` | none | — | — |

**info_teleport_destination (D).** Its vtable (0x181a03548) differs from CBaseEntity only in slot 4
(0x180fbc9e0) and slot 47 (0x180fe0b40), which are 52- and 33-byte class/schema accessors. It has
no keys, inputs, outputs or logic. It is a named transform that trigger_teleport and point_teleport
read (origin and angles).

**point_teleport** (`FUN_180ec46d0`, D):

- **Target:** `TeleportEntity` uses its string parameter as the target name. `Teleport` uses
  m_target (`+0x300`). The first match is found with activator/caller context (`FUN_180bfca30`), so
  `!activator` works.
- **Parented targets** are teleported only when `+0x4c0` is set, or the parent has flag `0x1000`
  at `+0x388`.
- **Players** get z + **0.03125**.
- Spawnflags bit 2 is tested (I: "into duck").
- `+0x4c1` set → teleport with origin only, no angles and no velocity.

**point_servercommand `Command`** (`FUN_180cfc9b0`, D):

- The parameter is turned into a string (§2.6), formatted `"%s\n"`, and sent through
  `FUN_180279600`. The engine then gets a server command (vtable `+0x168` of `DAT_1821ba010`).
- **There is no `sv_allow_point_servercommand`.** The string does not exist in this server.dll.
- **The CS2 rule is the workshop filter `FUN_180279600`:**
  - **When it applies:** some mounted addon VPK is not in the `OFFICIAL_ADDONS` search path
    (`FUN_180279d00`), and the command line lacks **`-disable_workshop_command_filtering`** (hash
    `0x5561c6d4`; the name was matched by hashing a guess).
  - **How it filters:** the command is split on `;` (`CCommandBuffer::SplitCommands`). Each part is
    trimmed of ` []\n\t\r` and cut at the first whitespace. The first word is looked up
    case-insensitively in the symbol table `0x181da35a8`.
  - **Allowlist:** that table is filled at start-up (`FUN_18027a330`) from
    **`scripts/workshop_cvar_whitelist.txt`** (KV3 array `whitelist_cvars`, GAME path; 577 entries in
    the shipped file, for example `bot_*`, `mp_*`, `sv_cheats`, `sv_gravity`, `noclip`, `god`,
    `give`, `ent_fire`, `exec`, `say`; **not** `changelevel`).
  - **Output:** allowed parts are joined back as `cmd;`. Rejected parts print one of
    `DISALLOWED WORKSHOP CONVAR: %s`, `DISALLOWED WORKSHOP COMMANDS: %s` or
    `WORKSHOP COMMAND: %s does not exist, ignoring`.
  - On official maps, or with that switch, the string goes through unchanged.
  - **The disassembly settles which buffer is sent** (0x180cfcb28–0x180cfcb79). When the filter
    returns true, the filtered buffer is passed to `ServerCommand`: only the allowed parts, each
    followed by `;`, and possibly empty. Otherwise the original `"cmd\n"` is passed (D).
- **`ent_fire` guard** (§2.8):
  - `FUN_1816aef70` is IsDedicatedServer: engine mode == 2, cached.
  - `FUN_180fea100` is `UTIL_GetListenServerHost`; its own warning string names it.

  So an `ent_fire point_servercommand …` from anyone but the listen-server host, or on a dedicated
  server, is dropped (D).

**point_clientcommand `Command`** (binding 0x180ccad70, D):

- Empty parameter → nothing.
- The player slot comes from the activator (`DAT_1821ba1c0` vtable `+0x308`).
- With no player activator: single-player (maxplayers 1) → slot 0. Multiplayer → slot 0 only when
  `FUN_180d4ef10()` returns true, otherwise dropped.
  - That function returns `DAT_1821a5e04`, which is written by `FUN_180d3d240`. It is set to 1 only
    when `maps/<map>_commentary` exists and commentary is enabled, so it is the **commentary-mode**
    flag (D).
  - So in multiplayer a non-player activator works only in commentary mode.
- It then sends `ClientCommand(slot, "%s\n", cmd)` (vtable `+0x170`).
- The server does **no** command filtering.
- **Client-side filtering** (engine2.dll **build 20261015**; server addresses above are in
  20261105):
  - **The flag is `FCVAR_SERVER_CAN_EXECUTE` = `0x1000000` (bit 24), not
    `FCVAR_CLIENTCMD_CAN_EXECUTE`.** The flag table in tier0 **build 20260923** (0x18039a2b8..)
    gives SERVER_CAN_EXECUTE = 0x1000000, SERVER_CANNOT_QUERY = 0x4000000 and
    CLIENTCMD_CAN_EXECUTE = 0x10000000 (bit 28).
  - **Handler:** the client's `CNETMsg_StringCmd` handler (0x180080480) reads the command text.
    When the client's "restrict server commands" byte (`+0x2c143c`) is set, it calls
    `CCommandBuffer::SetRequiredFlags(0x1000000)` around `AddText`. It does the same on the
    `[`-prefixed path through 0x1801c6ec0.
  - **How the required flag travels and is checked** (D):
    1. tier0 20260923 `CCommandBuffer::SetRequiredFlags` (0x18005bd60) stores the value at buffer
       `+0x8038`.
    2. `AddText` → 0x18005b140 copies it into each queued entry (`+0x20`).
    3. `DequeueNextCommand` (0x18005b9e0) exposes it with the current command (`+0x86d0`).
       **tier0 only carries it.**
    4. The **check is in engine2 20261015**: the command loop 0x1801c6490 passes it to the
       per-command executor 0x1801c6930.
  - **The rule:** a command runs only when it has **all** the required bits,
    `(flags & required) == required`.
  - **Convars and concommands differ only in the error message:**
    - convar → `Cannot set convar '%s', missing required FCVAR flag`;
    - concommand → `Cannot execute concommand '%s', missing required FCVAR flag`.
  - **Unknown names fail too.** A name that is not registered also fails with the concommand
    message once required flags are set.
  - **Aliases and pre-hooks are skipped.** With required flags ≠ 0, the alias table
    (`+0x3ec30`) and the pre-dispatch hook `FUN_1801bb6a0` are not consulted, so **aliases cannot
    be run by a server command**.
  - **When the byte is set** (0x18007a460, line ~319): only when the game directory matches the
    list at 0x18061b890 — `left4dead2`, `cs2`, **`csgo`**, `cstrike`, `dod`, `hl1mp`, `tf`,
    `hl2mp`, `dota`, `citadel`. **So in CS2 it is always on.**
  - **The rule:** a server-sent client command (point_clientcommand, `ClientCommand`) runs only
    commands and convars flagged FCVAR_SERVER_CAN_EXECUTE.
  - **Where `FCVAR_CLIENTCMD_CAN_EXECUTE` (0x10000000) applies instead:** the client-code path
    `IVEngineClient::ClientCmd` (0x1800758d0). It requires that flag when the call is not
    "unrestricted" and the engine's restrict flag (`+0x28`) is set. It does not affect server
    commands.

### Logic

| class | keys | inputs | outputs |
|---|---|---|---|
| logic_relay `CLogicRelay` | `StartDisabled`, `TriggerOnce`, `FastRetrigger`, `PassthroughCaller` | `Enable`, `EnableRefire` (internal), `Disable`, `Toggle`, `Trigger`, `CancelPending` | **`OnSpawn`**, `OnTrigger` |
| logic_auto `CLogicAuto` | (none in datamap decompile) | — | `OnMapSpawn`, `OnDemoMapSpawn`, `OnNewGame`, `OnLoadGame`, `OnMapTransition`, `OnBackgroundMap`, `OnMultiNewMap`, `OnMultiNewRound`, `OnVREnabled`, `OnVRNotEnabled` |
| logic_timer `CTimerEntity` | `StartDisabled`, `InitialDelay`, `RefireTime`, `UseRandomTime`, `PauseAfterFiring`, `LowerRandomBound`, `UpperRandomBound` | see below (14 bindings) | `OnTimer`, `OnTimerHigh`, `OnTimerLow` |
| logic_case `CLogicCase` | (`Case01..`, I) | `InValue`, `PickRandom`, `PickRandomShuffle`, `ResetShuffle` | `OnCase%02d` (one output name built per case), `OnDefault` |
| logic_compare `CLogicCompare` | (I) | `SetValue`, `SetValueCompare`, `SetCompareValue`, `Compare` | `OnEqualTo`, `OnNotEqualTo`, `OnGreaterThan`, `OnLessThan` |
| logic_branch `CLogicBranch` | (I) | `SetValue`, `SetValueTest`, `Toggle`, `ToggleTest`, `Test` | `OnTrue`, `OnFalse` |
| math_counter `CMathCounter` | `StartDisabled`, `startvalue`, m_flMin/m_flMax (keys not read; FGD `min`/`max`) | `Add`, `Divide`, `Multiply`, `SetValue`, `SetValueNoFire`, `Subtract`, `SetHitMax`, `SetHitMin`, `GetValue`, `Enable`, `Disable` | `OutValue`, `OnHitMin`, `OnHitMax`, `OnChangedFromMin`, `OnChangedFromMax`, `OnGetValue` |

**logic_relay `Trigger`** (0x180c605d0 / binding 0x180c40000, D). Members: m_bDisabled `+0x4d8`,
m_bWaitForRefire `+0x4d9`, m_bTriggerOnce `+0x4da`, m_bFastRetrigger `+0x4db`,
m_bPassthoughCaller `+0x4dc`.

- If not disabled and not waiting:
  - Fire `OnTrigger`, with activator = the input's activator and caller = self (or the incoming
    caller when `PassthroughCaller`).
  - `TriggerOnce` → remove self (`FUN_180c30c10`).
  - Otherwise, unless `FastRetrigger`: set waiting and post the `EnableRefire` input to self, with
    delay = **the largest delay among `OnTrigger`'s connections** (`FUN_180590580`) + **0.001 s**.
- While waiting, further Triggers are dropped.

**logic_timer `CTimerEntity` (D).** Inputs (14): `RefireTime`, `FireTimer`, `Enable`, `Disable`,
`Toggle`, `AddToTimer`, `ResetTimer`, `SubtractFromTimer`, `PauseTimer`, `UnpauseTimer`, plus
`UseRandomTime`, `PauseAfterFiring`, `LowerRandomBound`, `UpperRandomBound` as key setters.

Members: disabled `+0x4f0`, initial delay `+0x4f4`, refire `+0x4f8`, up/down state `+0x4fc`,
use-random `+0x500`, pause-after-firing `+0x504`, bounds `+0x508`/`+0x50c`, remaining `+0x510`,
paused `+0x514`.

- **Schedule** (`FUN_180e3d570`, from Enable and after each fire): only when enabled.
  - With UseRandomTime: refire = `RandomFloat(lower, upper)`, rolled on every schedule.
  - Next fire = now + refire + initial delay.
- **Fire** (`FUN_180e26510`, from `FireTimer` and the think 0x180e43b30): only when enabled.
  1. Initial delay is set to 0, so it applies only to the first period.
  2. **Spawnflag 1 (oscillator):** alternates `OnTimerHigh` (`+0x4c0`, when the state flag is set)
     and `OnTimerLow` (`+0x4d8`), flipping the flag. The flag starts false, so the first fire is
     `OnTimerLow`.
  3. **Otherwise:** `OnTimer` (`+0x4a8`).
  4. Activator = caller = the timer itself.
  5. Reschedule. With PauseAfterFiring, store the remaining time, set the think to never and mark
     paused.

**logic_case (D, `InValue` 0x180e11760).**

- The parameter is taken as a string.
- It is compared with **`V_stricmp_fast` (case-blind)** against the 32 case strings at
  `+0x4a8..` (`Case01..Case32`). Empty cases are skipped.
- First match `i` → `OnCase<i+1>` (output array `+0x5d0 + i·0x18`, activator = the input's
  activator).
- No match → `OnDefault` (`+0x8d0`) with the input string as its value.
- Comparison is textual, so `1` and `1.0` differ.
- **`PickRandom`** (0x180e12060):
  - Builds the list of case slots that have a value (`FUN_180e20d20`).
  - If there are none, logs `Firing PickRandom input on logic_case %s with no cases set up`.
  - Otherwise fires one at random (`RandomInt`) with activator = the input's activator,
    caller = self.
- **`PickRandomShuffle`** (0x180e123d0) draws without replacement from a deck at `+0x5a8`
  (count) / `+0x5b0` (bytes):
  - When the deck is empty it is rebuilt from the set cases, and the **last pick is moved out of
    reach**, so the same case never comes twice in a row across a refill.
  - The drawn case is removed from the deck.
  - **Caller = the input's caller if there is one, else self.**
- **`ResetShuffle`** (0x180e12770) refills the deck with every set case. It does not apply the
  no-repeat rule (D).

**logic_compare (D, `SetValueCompare` 0x180df6d30).**

- Value is `+0x4a8`, compare value `+0x4ac`. The parameter is parsed as a float.
- value == compare → `OnEqualTo` (`+0x4d0`).
- Otherwise `OnNotEqualTo` (`+0x4f0`), **then** `OnGreaterThan` (`+0x510`) if value > compare, else
  `OnLessThan` (`+0x4b0`).
- All carry the value. `SetValue` stores the value only; `Compare` runs the test (I).

**logic_branch (D, `FUN_180e452d0`, from `SetValueTest` 0x180df9cb0).**

- If the bool `+0x4a8` changes, every listening logic_branch_list gets the input
  `_OnLogicBranchChanged`.
- In test mode, fire `OnTrue` (`+0x4c8`) or `OnFalse` (`+0x4e0`) with the input's activator.
  Non-test setters (`SetValue`) pass a mode that skips the outputs.

**math_counter (D, `UpdateOutValue` 0x180e44e80; `Add` 0x180e0ac00 passes value + param).**

Members: min `+0x4a8`, max `+0x4ac`, hit-min `+0x4b0`, hit-max `+0x4b1`, disabled `+0x4b2`,
OutValue `+0x4b8` (current value `+0x4d0`).

- **Disabled:** the arithmetic inputs log `Math Counter %s ignoring ADD because it is disabled`
  and do nothing.
- **min = max = 0:** no clamping and no hit outputs.
- **Max check, first:**
  - new < max: if old == max, fire `OnChangedFromMax` (`+0x540`); clear hit-max.
  - new ≥ max: if not already hit-max, set it and fire `OnHitMax` (`+0x510`).
- **Min check, second:**
  - new > min: if old == min, fire `OnChangedFromMin` (`+0x528`); clear hit-min.
  - new ≤ min: if not already hit-min, set it and fire `OnHitMin` (`+0x4f8`).
- **Then:** clamp to [min, max] and fire `OutValue` with the clamped value (every update, changed
  or not).
- `OnGetValue` is at `+0x4d8`.

### Spawners, text, filters, sound

| class | keys | inputs | outputs |
|---|---|---|---|
| env_entity_maker `CEnvEntityMaker` | `EntityTemplate`, `PostSpawnDirection`, `PostSpawnDirectionVariance`, `PostSpawnSpeed`, `PostSpawnInheritAngles` | `ForceSpawn`, `ForceSpawnAtEntityOrigin` | `OnEntitySpawned`, `OnEntityFailedSpawn` |
| point_template `CPointTemplate` | `worldName`, `entityLumpName`, `entityFilterName`, `asynchronous`, `timeoutInterval`, `spawnGroupType`, `createClientOnlyEntities` | `ForceSpawn`, `ForceSpawnAtLocation`, `ForceSpawnReturnEntities`, `GetSpawnedEntities`, `DeleteCreatedSpawnGroups` | `OnEntitySpawned` |
| game_text `CGameText` | `message`, m_textParms (+ `color`, `color2`) | `Display`, `SetText` | — |
| env_hudhint `CEnvHudHint` | (none in datamap decompile) | `ShowHudHint`, `HideHudHint` | — |
| filter_* `CBaseFilter` | Negated (`+0x4a8`; key name I) | `TestActivator` | `OnPass` (`+0x4b0`), `OnFail` (`+0x4c8`) |
| filter_activator_name `CFilterName`, filter_activator_class `CFilterClass` | `filtername` / `filterclass` at `+0x4e0` (offset D, key names I) | — | — |
| filter_multi `CFilterMultiple` | filter type `+0x4e0`, up to **10** filter names `+0x4e8..` (handles `+0x538`) | `AddFilter`, `RemoveFilter` | — |
| ambient_generic `CAmbientGeneric` | `message`, `radius`, `SourceEntityName`, plus key-only `fadein`, `fadeout`, `fadeinsecs`, `fadeoutsecs` | `PlaySound`, `StopSound`, `ToggleSound`, `Pitch`, `Volume`, `FadeIn`, `FadeOut` | — |
| point_soundevent `CSoundEventEntity` | `startOnSpawn`, `toLocalPlayer`, `stopOnNew`, `saveAndRestore`, `entityIndexSelection`, `soundName`, `sourceEntityName`, `sourceEntityAttachment`, `clientCullRadius` | `SetSoundEventName`, `SetSourceEntity`, `StartSound`, `StartSoundOnSingleClient`, `PauseSound`, `UnPauseSound`, `StopSound` | `OnSoundFinished` |

**Filters (D).**

- **Negation:** `PassesFilter(caller, entity)` (`FUN_180bbf960`) = slot 238
  `PassesFilterImpl` XOR Negated. The damage variant (slot 124) uses slot 239, which resolves the
  damage info's attacker (`+0x3c`) and tests that.
- **`TestActivator`** (0x180b7eb30): tests the input's **activator** (caller = the input's caller)
  and fires `OnPass` or `OnFail` with that activator. The trigger filter (§4 Triggers) calls the
  same `PassesFilter(trigger, toucher)`.
- **filter_activator_name** (0x180bbffd0):
  - Name `!player`, compared case-blind → passes for any player (vtable `+0x558`).
  - Otherwise `NameMatches` (`FUN_1813ad200`): **wildcards** (`V_CompareNameWithWildcards`) and
    `!`-names, which resolve with no activator/caller.
- **filter_activator_class** (0x180bbfa30): `ClassMatches` with wildcards (`FUN_1813ac980`).
- **filter_multi:**
  - **Activate** (slot 13, 0x180b96560): resolves the 10 names. A non-filter target logs
    `filter_multi: Tried to add entity (%s) which is not a filter entity!` and is skipped.
  - **Test** (slot 238 0x180bbfda0; damage variant slot 239): empty slots are skipped, and each
    sub-filter applies its own Negated.
    - Type 0 (**AND**): fail on the first sub-filter that fails.
    - Type 1 (**OR**): pass on the first that passes.
  - filter_multi's own Negated then applies on top.

**env_entity_maker (D).**

- **`ForceSpawn`** (0x180d210e0):
  1. Find the point_template named `EntityTemplate` (`+0x4f0`). If it is missing, log
     `env_entity_maker %s failed to find template %s.`
  2. **Spawnflag 8** requires the room check `FUN_180d475e0` to pass. **Spawnflag 16** requires
     the view check `FUN_180d4ef90` to report that nobody is looking. Failing either fires
     **`OnEntityFailedSpawn`** (`+0x510`).
- **Room check** (`FUN_180d475e0`, D):
  1. If the entity that blocked the last attempt (`+0x4c4`) is still at the position recorded
     for it (`+0x4c8`), fail at once without tracing.
  2. Otherwise trace a **hull** from the maker's origin to itself, with mask `0xc3001` and the
     maker's collision group, ignoring the maker and its owner. The hull box is the template's
     bounds, cached by the spawn callback (mins `+0x4a8`, maxs `+0x4b4`).
  3. No hit → pass. A hit → record the blocker and its origin, then fail.
  - **Until the first successful spawn the cached box is zero**, so the check is a point test.
- **View check** (`FUN_180d4ef90`, D): it iterates the players. If for **any** player the dot
  product of the eye forward vector (vtable `+0x9d8`) with the normalised vector from the eye
  position (vtable `+0x5e8`) to the maker is > 0, it reports "looking".
  - That is a **front-half-space test**. There is no field-of-view cone and no line-of-sight
    trace, so a wall between the player and the maker does not count.
- **Spawn callback** (0x180d55290, D):
  1. Store the first spawned entity (`+0x4c0`/`+0x4c4`) and its origin (`+0x4c8`).
  2. On the first spawn, cache that entity's collision bounds relative to its origin as the
     template box (`+0x4a8`/`+0x4b4`).
  3. Fire **`OnEntitySpawned`** (`+0x4f8`), activator = caller = the maker.
  4. If `PostSpawnSpeed` (`+0x4e4`) ≠ 0, for each spawned entity that has a move type:
     - direction = forward of `PostSpawnDirection` (`+0x4d4`); with `PostSpawnInheritAngles`
       (`+0x4e8`) the maker's angles (its parent's, if parented) are added first;
     - add right, forward and up, each × `RandomFloat(-1, 1)` × `PostSpawnDirectionVariance`
       (`+0x4e0`);
     - normalise and × speed;
     - physics bodies get it as body velocity (vtable `+0x208`), others as the absolute velocity.
  3. Otherwise spawn at the maker's own origin and angles.
- **`ForceSpawnAtEntityOrigin`** (0x180d21cb0): the parameter names an entity, found with
  activator/caller context. Spawn at its origin and angles.
- **Spawn** (0x180d5c480) calls the template spawn with a callback 0x180d55290 (I: applies
  PostSpawn direction/speed and fires `OnEntitySpawned`). **Spawnflag 1 (AutoSpawn)** schedules
  the auto-spawn think 0x180d3d850.

**point_template and name fixup (D).**

- **Load:** `point_template` loads the **entity lump** `entityLumpName` from the map `worldName`
  (slot 7 0x18046bf70). It warns `point_template '%s' is missing its template entity lump names`
  if either is empty.
- **Spawn** (`FUN_180461810` → `FUN_180461a00`): through the spawn-group manager ("defaultSession",
  `DAT_1823ab5f8`, an engine interface), optionally asynchronous, with `entityFilterName` and the
  owner spawn-group type.
- **There is no Source 1 `&` suffix** that appends `&0001` to names. CS2 uses two **tokens**,
  replaced by `FUN_180c30c40` while the entity key values are created:

  | token | replaced with |
  |---|---|
  | **`[PR#]`** | the **parent** name: the owner spawn group's name (`FUN_1805921d0`) |
  | **`&0000`** | the **local** instance name: `"<group>_<n>"` with a global counter `DAT_181fc62b4` that rises per spawn, or just `<group>` with **point_template spawnflag 2** (`FUN_180461a00`) |

  - The tokens are searched case-blind (`V_stristr_fast`) and each is replaced once.
  - **Where:** in `targetname`, in every string key value that `FUN_180c10cd0` accepts, in each
    connection's **target** (`FUN_181395780`) and **override parameter** (`FUN_181395860`), and
    in string values of the connection param map (`FUN_180c13da0`).
  - When the targetname changed, the old value is kept as `_originalTargetName`.
  - The two fixup strings are stored on the spawned entity as attributes
    `_entname_fixup_parent` and `_entname_fixup_local` (`_entname_fixup_prefix` marks it).
- Names without a token are **not** changed, so a template entity without `&0000` keeps its plain
  name in every instance.

**game_text (D).**

- **`Display`** (0x180e21cf0):
  1. `master` (`+0x850`) must be triggered.
  2. **Spawnflag 1 (all players):** broadcast via `FUN_180fea430(textparms +0x868, message +0x860)`.
  3. Otherwise in single-player: player 1.
  4. In multiplayer: **only when the activator is a player**, sent to that player's controller
     (`FUN_180fea270`). A non-player activator shows nothing.
- **Spawn** (0x180e407f0): move type none. `color` and `color2` are parsed as Color into
  `+0x868`/`+0x86c`.

**env_hudhint (D).**

- **`ShowHudHint`** (0x180254d30) sends the hint text `+0x4a8` to the **activator's player**
  (`FUN_180cbcba0`). If the activator is not a player, **it goes to player 1** (`FUN_180b7ab50(0)`).
- **`HideHudHint`** sends an empty hint the same way.
- No spawnflag is read, so an FGD "all players" flag has no effect in this build.
- The message goes out as a user message (`FUN_180988580`).

---

## 5. Editor relevance

- **The Hammer UI uses none of this at run time.**
  - Output and input pick lists, key lists, types, defaults and spawnflag names all come from the FGD
    (`ENTITIES.md` §1).
  - Hammer.dll validates connections against FGD data only.
  - server.dll is the ground truth for what a connection **does**.
- **Use these rules for map-validation warnings and for the "Entity Report" / I/O checks:**
  1. **Target type decides the classname fallback.** A connection whose target matches no targetname
     works only when `ioTargetType` is 7. Hammer's element default is 2 and its runtime default is
     7 (§2.5).
  2. **Value override replaces the output's value** whenever the param field is non-empty. An empty
     param passes the output's own value (§2.3).
  3. **`!self` is the caller of the event**, not necessarily the entity that owns the output. With
     logic_relay `PassthroughCaller` it is the relay's own caller (§2.5, §4 logic_relay).
  4. **Unknown `!names` are not errors at compile time.** At run time they resolve through
     `__procedural_adopted_targetname_*` attributes or log `Invalid entity search name`.
  5. **`times_to_fire` 0 is effectively infinite** at run time (§2.2). The editor should write -1 for
     "always" and 1 for "only once".
  6. **Order:** connections on one output reach the queue in the order of the output's list, and
     equal fire times run FIFO.
     - The spawn loader reverses the lump order (§2.2). Whether the map compiler writes connections
       reversed to compensate is not known (Open).
     - AddOutput connections fire before map connections.
- **AddOutput in CS2 uses `>` separators** (§2.7). A browser-side AddOutput helper or checker should
  accept `output>target>input>param>delay>times`, not the Source 1 `:` form.
- **point_servercommand on workshop maps** only runs allowlisted commands (§4). That is a useful
  warning for a published-map check.
- **Case never matters at run time:** not for input and output names (case-insensitive symbol
  table, `::` suffix), and not for exact targetnames (the entity string table is case-insensitive,
  §2.5). A case-only mismatch between a connection's target and a targetname is not an error.
- **Trigger spawnflags:** Pushables (4), Disallow Bots (4096) and Only player-ally NPCs (16, beyond
  implying NPCs) have no effect in `PassesTriggerFilters` (§4 Triggers). A checker may flag them as
  inert on trigger_multiple/once/teleport/hurt.
- **`wait` 0 on trigger_multiple becomes 0.2 s**, and `wait` −1 makes it delete itself 0.1 s after
  the first OnTrigger.

## 6. Disagreements with the FGD and with Source 1 knowledge

- **AddOutput:** FGD and VDC describe `"OnX target:input:param:delay:times"` or
  `"keyvalue value"`. The CS2 input (binding `CBaseEntity_SharedAPI::AddOutput`) takes only `>`
  separators and exactly six fields, always uses target type 7, and has no keyvalue form (D).
- **func_door `Open` is refused while the door is locked.** Source 1 inputs ignored the lock.
  `Close` is still allowed while locked (D).
- **trigger_hurt:** `OnHurt` fires only for non-players and `OnHurtPlayer` only for players
  (exclusive). Negative damage heals (D).
- **trigger_push:** no `alternateticksfix` key. Non-physics touchers get a velocity **impulse every
  Touch call**, not a base velocity (D).
- **Trigger spawnflags 4, 16, 4096** are not tested by the filter (D).
- **math_counter:** `OnHitMax`/`OnHitMin` fire on reaching or passing the limit (≥ / ≤), once until
  the value leaves it again. With min = max = 0 there is no clamping (D).
- **Template name fixup:** there is no `&` suffix appending. Only the tokens `&0000` and `[PR#]`
  inside names are replaced (D).
- **func_door never fires `OnBlocked*`/`OnUnblocked*`** in this build (S, byte scan).
- **Button `Press` input** returns a pressed button even without the toggle flag. A sparking
  button (4096) plays no lock sounds (D).
- **env_hudhint ignores spawnflags**, and a non-player activator shows the hint to player 1 (D).
- **point_clientcommand:** the client filters server-sent commands by **FCVAR_SERVER_CAN_EXECUTE**
  (0x1000000). FCVAR_CLIENTCMD_CAN_EXECUTE (0x10000000) only governs client-code `ClientCmd`
  (engine2 20261015, D).
- **Trigger spawnflag 0x2000** tests interaction layer 38, `csgo_chicken` (D).
- **env_entity_maker spawnflag 16** is a half-space test with no line of sight (D).
- **`sv_allow_point_servercommand`** (CS:GO) does not exist. The workshop allowlist replaces it, with
  the bypass switch `-disable_workshop_command_filtering` (D).
- **logic_relay has an `OnSpawn` output** (member m_OnSpawn `+0x4a8`). Check whether csgo.fgd lists
  it (I).
- **func_push:** no such class (S).
- **`ent_fire_delay`** delay is parsed as an integer (D).
- **No `!speechtarget` or `!game_mode`.** The global resolver knows only the names in §2.5. Any
  FGD/VDC mention of other `!` names (other than adopted names) does not hold for it (D). The FGD
  does not mention `!pvsplayer`, `!parent` or `!owner`, but they exist (D).
- **`times_to_fire` default:** the KV3 loader defaults it to 0, which behaves as infinite (D).
  `DmeConnectionData` also has no explicit default (`ENTITIES.md` §4).

## 7. Open

Resolved in this pass and moved into the body:

| item | where it is now |
|---|---|
| binding key = `::` suffix | §1 |
| exact-targetname case | §2.5 |
| `PassesTriggerFilters` | §4 Triggers |
| trigger_multiple, once, push, teleport, hurt | §4 Triggers |
| func_door, movelinear, rotating Toggle | §4 Doors and movers |
| logic_timer, case, compare, branch; math_counter | §4 Logic |
| AddOutput as an I/O input | §2.7 |
| func_button, func_door_rotating, door Blocked/Touch | §4 Buttons, Doors and movers |
| func_breakable, func_physbox | §4 Brushes and breakables |
| filters, env_entity_maker, point_template name fixup, game_text, env_hudhint | §4 Spawners, text, filters |
| info_teleport_destination, point_server/clientcommand remaining paths | §4 Point entities |

Still open, each because server.dll cannot settle it:

- **Procedural-name hook `DAT_18218bff8` vtable `+0xa0`.** The pointer is the engine interface
  `GameConfigServerV001`, obtained in `CSource2Server::Connect` (0x180dd7d90). Its implementation
  is in another module, so the extra `!` names it answers are not in server.dll.
- **Map compiler order of connections in the entity lump** (§5 item 6). That is the resourcecompiler
  side. server.dll only shows that the spawn loader reverses whatever order it is given.
- **Command-line hash `0x16627b76`** in the `!player` fallback. The code compares only the hash;
  common switch names did not match it. Only a name list or tier0's command-line table would name it.
Nothing is left open that the DLLs in the project can settle.

The command-flag comparison is closed: tier0 20260923 carries the flag, and engine2 20261015
0x1801c6930 checks it, requiring all bits (§4 point_clientcommand).

Settled in the last pass and moved into the body:

| item | answer |
|---|---|
| env_entity_maker room check, view check, spawn callback | read, §4 Spawners |
| client-side server-command filter | FCVAR_SERVER_CAN_EXECUTE 0x1000000, from engine2 20261015 and tier0 20260923 |
| interaction layer 38 | csgo_chicken (server.dll) |
| collision groups 5/6 | debris / interactive_debris (vphysics2 20260924) |
