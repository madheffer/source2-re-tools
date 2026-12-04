# Build Map dialog, Tonemap Scale popup, view distance extras, cordon extras (hammer.dll 20261112)

Fills the gaps that docs/re/TOOLBAR.md Appendix C left open: the Build Map dialog as Hammer builds it,
the "Tonemap Scale" popup and how the map views use its scale, ViewDistanceNext/Prev and
MouseWheelControlsFarPlane, ShowEntityFarZ, and the cordon helper model, its second draw pass and the
oriented overlap test. Addresses are build **20261112** (Ghidra/ReVa :8081). BUILD_RENDER.md
(build 20261124 addresses; most functions sit at the same address in 20261112) covers the build flow,
presets and process handling; this file adds the widget layout and corrects it where the decompile
differs.

Tags: [D] read in the decompile, [I] inferred, [browser] a browser-only behaviour.

---

## 1. Build Map dialog (CQBuildMapDialog)

### 1.1 Layout: ctor 0x1800d9110 [D]

```
QHBoxLayout (dialog)
├─ QVBoxLayout (left)
│   ├─ CQMapBuildPresetWidget 0x1800d5070                      (+0x38)
│   ├─ "Settings" CQStylizedGroupBox 0x1813078d0(title, 0, IsFeatureEnabled(0x800), dialog, 7)  (+0x30)
│   │     SIG_ContentsExpanded / SIG_ContentsExpandedByUser → dialog slots
│   │   ├─ World 0x1800d5a50 (+0x40)
│   │   ├─ Baked Lighting 0x1800d6a60 (+0x50)        if IsBuilderEnabled(6)
│   │   ├─ Physics (inline, "Build physics")         if builder 1
│   │   ├─ Vis ("Build vis") / LOD ("Build LOD") / Grid Nav ("Build grid nav")   builders 2 / 3 / 4
│   │   ├─ Nav 0x1800d7c50 (+0x78)                   if builder 5
│   │   ├─ Steam Audio 0x1800e2290 (+0x90)           if builder 7, 8 or 9
│   │   └─ "Command Line" CQMapBuilderCmdLineWidget  (+0xb0): word-wrapped selectable QLabel,
│   │         collapsed (SetExpanded 0x1813082d0(0))
│   │   then the Settings group's SetExpanded(0)
│   ├─ Valve-only widget 0x1800d86a0 (+0x80)       feature mask 4 and not a customer machine
│   ├─ CQBuildActionsWidget 0x1800d7fe0 (+0x88)
│   ├─ "Console Commands" CQMapBuilderConsoleCommandsWidget (+0xb8): QLabel, collapsed
│   ├─ CreateButtons 0x1800dbd??: HBox "Build" (+0xc0, slot Build()), "Run ( Skip Build )" (+0xc8,
│   │     RunWithoutBuild()), "Abort" (+0xd0, Abort()), "Close" (+0xd8, close()); all autoDefault
│   │     off, Build default
│   └─ stretch 1
└─ QVBoxLayout (right, stretch 1)
    ├─ map-check panel 0x1800e2cb0 (+0xf0), setVisible(g_bCheckMapForProblems 0x1824c97d3)
    ├─ log 0x1800dbd70: CQAutoScrollingTextEdit (+0xe0), min 400 x 400, font "Courier" 8 pt fixed
    │     pitch, palette Base = black, Text / BrightText = white, read-only, rich text, no wrap mode 1
    └─ status QLabel (+0xe8): auto-fill, "QLabel { padding-left: 5px; }", background Qt::darkGray
window title "Build Map"; QTimer +0x108 1000 ms → OnUpdateTimer; UpdateButtons inline; size =
sizeHint with width × 1.5
```

Builder widgets (all `CQMapBuilderWidget` on CQStylizedGroupBox 0x1813071b0, layout margins 0,
spacing 0, no title) [D]:

- **World** 0x1800d5a50: "Build world" (static b0) → MapBuilderSettingsChanged + SettingsChanged;
  AddCheckBox 0x1800d4b80 "Entities Only" (default 0, + lambda 0x1800d59f0); "Pre-Settle physics
  objects" (c6); "Build World Dynamic Surface Effects" (c7); "Rebake All Surface Effects From Scratch (
  recommended )" (c8, `QCheckBox { padding-left: 16px; }`); not on a customer machine: "Only base tile
  mesh geometry" (b1) and "Debug Vis Geometry" (b2); "Build Deformables Geometry" (b7). Without
  feature 8 (HalfLife) Deformables, Surface Effects and Rebake are setVisible(false). Fixed height =
  sizeHint. Enables: sub-boxes = "Build world"; Rebake = Build world && Surface Effects.
- **Baked Lighting** 0x1800d6a60: "Generate Lightmaps" (b5); an HBox with AddComboBox 0x1800d4d70
  "Resolution" (items 8192, 4096, 2048, 1024, 512 with their value as data; findData(static bc)),
  spacing 5, "Quality" (table 0x18227aed0: Fast / Standard / Final; index static b8), "Compression"
  (0x18227aec0: Enabled / Disabled); "Noise Removal" (always ticked); "Disable lighting calculations
  (debug texel density / chart allocation)"; "Deterministic Charting Computations (slow)". All of
  them enabled = Generate Lightmaps. AddComboBox = QLabel + QComboBox in an HBox (alignment 0x11).
- **Nav** 0x1800d7c50: "Build nav" (cd), slot NavBuilderEnabledChanged; "Save debug stages to file".
- **Steam Audio** 0x1800e2290: QGridLayout: (0,0) "Bake Reverb" (default 1, static ce), (0,1) "Bake
  Paths" (1, cf), (0,2) HBox "Threads" + QSpinBox 1..128 = GetCPUInformation()+4 >> 1, (0,3) row-span 2
  QPushButton "Settings" (slot 0x81de3be0, a Steam Audio settings dialog, not traced); (1,0) "Bake
  Custom Data" (0, d0), (1,1) "Strict Bake Mode" (0, d1).
- **Build Actions** 0x1800d7fe0: "Check map for problems" (d3), "Load in engine after building" (d4,
  lambda 0x1800d8690 → 0x1800d8530), "Build cubemaps on load" (builder 6; unticked), "Create minimap on
  load" (feature 0xc4; unticked; slot CreateMinimapChanged), "Set camera position to match editor",
  "Bring engine to front" (d5). +0xb0 (the sparse-shadow-tree box BuildPostLoadCommands reads) is
  never created in this build. 0x1800d8530 (mode +0x78 == 0): minimap enabled = Load in engine
  checked; cubemaps enabled = Load in engine enabled && checked.
- **Preset row** 0x1800d5070: min width 400, QToolButton per table row, text under icon (style 3),
  icon size 24 x 24 (0x181de5b70), checkable, exclusive QButtonGroup, stretch after.
- **Map check panel** 0x1800e2cb0: "Map Check" group; notice (0x181308910, level 6) "Check for problems
  enabled. Map will be checked for problems at the start of the build."; HBox "Checking map:", a
  QProgressBar 0..100, "Check Now" (no focus, pressed → 0x1800e3a20), "View Issues" (no focus,
  disabled, pressed → 0x1800e3a80).

UpdateButtons 0x1800dc170 [D]: Build enabled = no process (+0x138 == 0); Run enabled = no process and
not (`session doc+0x88` present and 0x18092d680() != 0) [I: meaning of that test not traced]; Abort
enabled = a process runs; default button Build when idle, Close when running.

### 1.2 Controls vs the switches [D]

Rechecked 0x1800d6740 (World), 0x1800d7220 (Baked), 0x1800e2970 (Steam Audio), 0x1800d7e60 (Nav).
**Correction to BUILD_RENDER.md 1.2:** the Baked Lighting option order is `-lightmapDeterministicCharts`
(+0xb8), `-lightmapDisableFiltering` (Noise Removal +0xc0 unticked), `-disableLightingCalculations`
(+0xc8), `-lightmapCompressionDisabled`, `-vrad3LargeBlockSize`. Steam Audio builds its part in a local
string and returns `length > 0`. Nav appends " -nav" then " -navdbg".

### 1.3 UpdateCommandLine 0x1800dc450 [D]

`"\"%s\" -threads %i"` (EXECUTABLE_PATH resourcecompiler.exe, thread pool vf 0x38) +
`" -fshallow -maxtextureres 256 -quiet -html -unbufferedio -i \""` + vmap (+0x120) + `"\""`;
`" -noassert "` unless IsDebuggerPresent; `-changelist "Hammer Auto-Checkout"` with auto-checkout; the
widgets' vf47 in vector order; then, only if one returned true: ` -noasync_shaders `, ` -retail `,
` -breakpad `, ` -nop4 -outroot ` + `"` + ComposeFileName(temp, +0x128 "valve\hammermapbuild\game") +
`"`; otherwise CUtlString::Purge. The label of "Command Line" gets the text, every widget's vf48 runs,
then 0x181481320(g_pHammerApp).

### 1.4 Ordering of user edits [D/I]

AddCheckBox / AddComboBox connect the control to the dialog's MapBuilderSettingsChanged before the
widget's own slot, so a user edit runs OnSettingsChanged first (line from the old enables, then the
enables), then the widget slot (ticks Custom) [D for the connect order in the ctors; I that Qt's
in-order slot calls apply]. Entities Only's lambda then turns Nav off silently and runs
OnSettingsChanged again.

### 1.5 Console Commands preview 0x1800dc8d0, post-load commands 0x1800e0570 [D]

Shown when there is no Valve-only widget tick and ShouldLoadInEngine: pre-load lines (Dota), the map
command (BuildMapCommand(1)), then each post-load command on its own line. Post-load: `buildcubemaps`
(Load in engine && cubemaps), `buildsparseshadowtree` (+0xb0, absent), an early return when
`session doc+0x88 && 0x18092d680()` [I], `minimap_create`, and with "Set camera position to match
editor" the string of 0x18013f150 split on ";": `setpos %g %g %g; setang %g %g %g` (camera of the
active view if 3D, else the first 3D view with a non-zero viewport; roll 0). There is no free-text
console-command box in this build (BUILD_RENDER.md's "Console Commands box" is this preview).

### 1.6 Ported (browser) — `web/src/features/build-map/`

| file | what |
|---|---|
| build-map-state.ts | controls as data, CS2 builder set, per-process statics (survive closing, not a reload), enables |
| build-presets.ts | g_BuildPresetTable, ApplySelectedPreset for CS2 |
| build-command-line.ts | vf47s and UpdateCommandLine |
| build-settings-changed.ts | OnSettingsChanged ordering, Custom flips, Entities Only lambda |
| build-console-commands.ts | preview, map command, post-load commands, `%g` |
| build-run.ts | Build without a compile server, Run ( Skip Build ), the launch report |
| build-server.ts, hooks/use-build-runner.ts | the server compile, log stream, status timer, Abort (1.7) |
| components/BuildMapDialog.tsx and siblings | the dialog (BuilderBox, BuildPresetRow, BuildSettingsPanel, BuildActionsBox, MapCheckPanel) |
| open-build-map-dialog.tsx | singleton, opened by HammerApp/BuildMap (`features/sessions/file-commands.ts` buildMap) |

Tests: `build-command-line.test.ts` (preset lines equal BUILD_RENDER.md's CS2 table, the stale line
after Only Entities, purge, option order, statics, preview).

The browser is treated as a customer machine with no debugger, no -retail / -noasync_shaders /
-steamaudio_gpu / -vrad3largeblocksize, no source control. The line's machine parts are placeholders
the server must substitute: exe `resourcecompiler.exe`, vmap = the session name, temp `%TEMP%`,
`-threads` = navigator.hardwareConcurrency [browser].

### 1.7 Compile backend [browser]

`web/server/src/services/map-build.mjs` + `api/routes/build.mjs` run the dialog's line through
source2-compiler's `s2c compile-map` (its CONTAINERS.md: it takes Hammer's resourcecompiler line).
- **Off unless configured.** `HAMMER_S2C` (config.mjs) = s2c.exe, `Source2.Compiler.Cli.dll` (run through
  `dotnet`), or a `.js` / `.mjs` (run through Node; the tests use a fake one). `HAMMER_BUILD_DIR` = the
  workspaces (default `<data dir>/builds`). `GET /api/build` → `{ available }`; unset → the dialog keeps
  its "Compiling is not available … (HAMMER_S2C)" report (build-run.ts).
- **POST /api/build?name=** with the session's .vmap bytes (sessionBytes) and the header `x-build-line`:
  signed in, write header, write rate limit, one build per account (409). Workspace
  `<buildDir>/<user>/content/csgo_addons/hammer/maps/<map>.vmap`, outroot `<buildDir>/<user>/game` (kept
  between builds, as -fshallow keeps the previous package). Args = the line without its executable, the
  `-i` / `-outroot` values replaced; every other token must be a switch (`-name`) or a short plain
  value; spawned without a shell, stdout and stderr merged (like flags 0x11). The response streams the
  log and ends with `\u0000exit <code>`; closing the request (Abort) kills the child.
- **Dialog** (`hooks/use-build-runner.ts`, `build-server.ts`): status "Building %dh:%02dm:%02ds %s" every
  1000 ms with the spinner table 0x181de4200 `|` `||` `|||` `||||` `|||||` (OnUpdateTimer 0x1800dccb0) [D];
  LogEndBuild 0x1800dd3d0 "\nEnd build: <date>, elapsed time %dh:%02dm:%02ds.%03dms" [D]; exit != 0 →
  "Failed - Exit Code %d"; exit 0 with Load in engine → the launch report. Abort asks "Are you sure you
  want to terminate mapbuilder?" (Yes / No; the box title is not traced [I]). The log is plain text
  (s2c does not write Hammer's `-html` markup).
- Run ( Skip Build ) and a successful build's LoadMapInEngine report "Launching the game is not
  available in the browser editor" with the commands Hammer would send.
- Tests: `web/server/test/build.test.mjs` (off without HAMMER_S2C, args, streaming + exit code, Abort,
  refused tokens), all with a fake compiler. No real compile was run.
- Not done: CopyInPreviousBuild's rewrite, the VPK-in-use handshake, putting the package where a game
  could load it, the content-path check, the map check itself, the Valve-only widget.

### 1.8 Pre-build checks, map check, Steam Audio "Settings" [D]

- **CheckRequiredEntities 0x1800ddf80**: the groups come from 0x18014a2f0 → game settings 0x18097c3a0,
  which reads gameinfo `Hammer` keys `RequiredGameEntities` (+0x980) and `Required3dSkyboxEntities`
  (+0x988), default "(None)"; each group lists alternative classes, missing when the document has none
  (0x180886740). The prompt (0x18089c2c0, Yes / No) reads "
The following required entities are
  missing:" + "
'a' or 'b'" per group (+ the 'basic_entities' prefab hint for Dota only) + "
If the
  map is built without these entities it will not function correctly in game.
Continue with build
  anyway?". **CS2's gameinfo sets neither key**, so the check never prompts in CS2; nothing to port.
- **Check Now 0x1800e3a20**: HammerBuild_RunMapCheck on the dialog's document; with issues, the Check
  For Problems window (0x18677bbc0) is shown and raised. The map check (15 CMapCheckIssue_* rules:
  BoundingBoxes, Duplicates, EmptyEntities, FixedStrings, InvalidMaterial, InvalidParent,
  MissingReference, MissingTarget, MovableNavMesh, NavLinks, NonPathNodePathClass, PlayerStart,
  UnusedKeyValues, InvalidOutput, ProxyCycle) and its window are a separate system, not reversed in this
  pass at first; it is now ported in docs/re/MAP_CHECK.md / features/map-check (Check Now runs it with
  "visible parts only" and shows the window when issues were found; View Issues opens the window; the
  pre-build check logs "Checking map for problems" / "Done." / the summary).
- **Steam Audio "Settings"**: slot `ShowMapProperties()` (metacall 0x180073de0 id 1): sets the
  properties window's (main window +0x5f8) tab widget to its map-properties tab, then show / raise. Not a
  dialog of its own: the worldspawn's Steam Audio keys. The browser runs
  HammerApp/ShowMapPropertiesPopup when that command is registered, else logs that the Map Properties
  window is not ported (BuildMapDialog.tsx).
  The Map Properties window itself (refresh 0x1801f7b30: title "Map Properties" or "Prefab Properties:
  <file>", a properties page on the world entity (+0x78, 0x1801dc220), two more pages bound to it (+0x80,
  +0x88), Map Variables (+0xa8)) is being ported by another session (features/entities/world-entity.ts,
  RelaysPage.tsx, the store's editWorld); this work does not duplicate it.

---

## 2. Tonemap Scale popup

### 2.1 CQHammerGlobalTonemapSetting ctor 0x1801c9960 [D]

QFrame(parent, flags 9 = Qt::Popup), frame style 0x12 (Panel | Plain), line width 1; VBox; QGroupBox
"Tonemapping Scale" with a VBox holding CQTonemappingControlsWidget 0x181324230(group, mode =
GetTonemapMode 0x180847b50 (+0xf0), postProcessing = 0x180848060 (+0xf8), min 0.03125, max 32.0),
fixed width 800. Connections: TonemapModeChanged / TonemapScaleOverrideChanged /
TonemapFStopOverrideChanged → UpdateToneMapSettings; PostProcessingEnabledChanged →
SetPostProcessingEnabled; QTimer 250 ms → TimerReadAutoTonemapValue.

Slots (metacall 0x180078550) [D]:
- 1 UpdateToneMapSettings: mode = controls.GetMode 0x181324d20 (None 0 / Auto 1 / Override 2).
  0 → SetTonemapMode 0x18084c140(0), emit TonemapSettingChanged(0, 0); 1 → (1, 0); 2 →
  SetTonemapMode(2), SetTonemapScaleOverride 0x18084c150(Scale box, 1.0 if it does not parse:
  0x181324d60), emit (2, Scale box or 0.0: 0x181324cc0).
- 2 TimerReadAutoTonemapValue: active session → active view (0x180182440); if its render mode != 9
  and it has a CToneMappingHelper (+0x4a0): controls.SetAutoValues 0x181324f60(helper vf8, vf0x10,
  vf0x18).
- 3 SetPostProcessingEnabled → 0x18084ba40 (+0xf8).

### 2.2 CQTonemappingControlsWidget 0x181324230 [D]

HBox: radios "None" (+0x68), "Auto" (+0x70), "Override" (+0x78) in a QButtonGroup; min box (+0x58,
`QString::number(min,'g')`, 46 px, disabled, right-aligned); QSlider (+0x30, 0..1024, stretch 1, min
width 50) at `(int)(sqrt((1 - min)/(max - min)) * 1024)`; max box (+0x60); "Scale:" + box (+0x38,
"0.0"); "FStops:" + box (+0x40, "0.0"); "Enable Postprocessing" checkbox (+0x80). Mode 1: Auto
checked, slider/boxes disabled. Mode 2: Override, enabled. Otherwise None, disabled, Scale "1.0",
FStops "0.0". The saved override is not passed in: the Scale box starts at "0.0" [D].

Slots (metacall 0x18134bbf0): 5 SetAutoValues(value, min, max) 0x181324f60 (only while visible: min/max
boxes; Auto: Scale = value, FStops = log2(value), slider from value; None/Override: slider pinned to 0
or 1024 when the value is outside min..max); 6 0x181325640 slider → scale `(v/1024)^2 (max-min) + min`,
Scale box; 7 0x181325710 Scale text → slider; 8 0x1813252c0 FStops text → `2^stops` → slider; 9
0x1813251d0 slider → FStops box; 10 0x181325380 UpdateTonemapMode (radio clicked: Override enables
and fills both boxes from the slider; None disables, FStops "0.0", Scale "1.0"; Auto disables and
resets unparsable boxes). Signals 0..4: ModeChanged, ScaleOverrideChanged, FStopOverrideChanged, a
fourth float, PostProcessingEnabledChanged. [I] the Scale box text in 0x181325640 / 0x181325380 is the
mapped value (the decompile shows the raw pow result in the format call, register confusion).

### 2.3 Button and label [D]

View bar ctor 0x1801c6760: only if app config KV `tonemapping` != 0 (default 1). Label 0x1801c9820:
OFF / AUTO / `QString::number(value, 'g')`.

### 2.4 Effect: CMapView::SetupRenderLayers 0x180173d60 (block at 0x180174668) [D]

```
scale = 1
if helper (+0x4a0):
  helper.vf0x20({-1,-1,1,-1,-1,100} filled by 0x180177b60); helper.vf0(doc+0xac4)
  scale = helper.vf8()                               // 2D views keep this
  if view type > 2:
    alt = helper.vf0x30(); m = render mode (+0x88)
    if m < 3 || m == 5:  ok = type == 4 || bit(0x2e8, m)
    elif FUN_18016e5f0(view): ok = type == 4 || bit(0x2e8, m)
    else: ok = true
    scale = !ok ? alt : (+0x17c4 > 0 ? +0x17c4 : mode == 1 ? scale : mode == 2 ? override : alt)
renderContext->vf 0xd8(&scale)
```
FUN_18016e5f0 [D] = render mode not 7/8, "Render unlit maps as fullbright" (+0x17, default 1) and
!0x180886560(doc) [I: the map has baked lighting]. So for 3D views of an unlit map (the browser's
case): the scale applies in render modes 3, 5, 6, 7, 8, 9 and not in 0, 1, 4.

### 2.5 Ported — `web/src/features/tonemap/`

tonemap-controls.ts (math, label, viewTonemapScale), tonemap-store.ts (saved TonemapMode,
TonemapScaleOverride, PostProcessingEnabled, label), components/TonemapButton.tsx (view-bar button,
200 ms reopen guard; [browser] clamped inside the window), TonemapPopup.tsx (kept mounted, slots),
TonemapControls.tsx (the widget), TonemapExposure.tsx (the view effect). Toolbar.tsx renders the
button; Viewport.tsx mounts TonemapExposure in 3D views. Test: tonemap-controls.test.ts.

**The view's helper (+0x4a0) is scenesystem's CTonemapSystem** (vtable 0x1805f9d08 in
scenesystem_20261124; the hammer RTTI name CToneMappingHelper belongs to the `tonemap` entity helper,
factory 0x1807e0b04, a different class) [D]:
- vf0 Update(time) = 0x18018d2a0 (resolve min/max) + 0x18018d440 (adapt); vf8 = +0x10 (current
  scalar); vf0x10 = +0x88 (min exposure); vf0x18 = +0x8c (max); vf0x20 SetParams (6 floats at +0x70,
  null = {-1,-1,1,-1,-1,100}); vf0x28 Reset(v) (v <= 0 → (min+max)/2); **vf0x30 = constant 1.0**
  (0x18018d230), so Off's scale is 1.0.
- ctor 0x18018d0b0: everything -1 / 1 / 100, the ring and the scalars 1, measured luminance 1; defaults
  +0x58 min 0.25, +0x5c max 8, +0x60 compensation 1, +0x64 rate up 1, +0x68 rate down 2, +0x6c step
  limit 100; min / max then from gameinfo `Engine2/RenderingPipeline` `Tonemapping_DefaultAutoExposureMin`
  / `Max`. **CS2's gameinfo.gi sets both to 1.0** ("Defaults for maps without a env_tonemap_controller").
- 0x18018d2a0 (resolve): min = convar `mat_tonemap_force_min` if >= 0, else params +0x70, else +0x58,
  else -1; max likewise (+0x74 / +0x5c), raised to min; `mat_tonemap_uncap_exposure`-style switch forces
  0..100; compensation / rate up / rate down / step limit (+0x90..+0x9c) from params +0x78..+0x84, else
  +0x60..+0x6c, else -1.
- vf0x40 0x18018d0a0 SetMeasuredLuminance: atomic exchange of +0x4c (the renderer writes it).
- 0x18018d440 (adapt, per frame with the time): target = 0.18 / +0x4c; a 10-sample ring; once full, the
  triangle-weighted mean (weights |i-5|·0.2); clamped to min..max; × compensation when > 0. Rate = up
  rate, or the down rate when the target is below the current; rate 0 → jump. Else step = min(rate,
  |Δlog2|/2) when |Δlog2| < the step limit, else the rate; current = 2^(log2 current ± step·dt), not
  past the target. `mat_fullbright` 1 or a forced scale → Reset. Output +0x10 = current (blended with a
  fade +0x14 when one runs).
- **Params per view, CMapView 0x180177b60** [D]: 2D → -1 / -1. 3D: render mode not in {0,1,2,5,7,8},
  "Render unlit maps as fullbright" on and no baked lighting (0x180886560) → min = max = 1. Else the
  document's params (0x180884700, not traced), else the last enabled (+0xdc) post_processing_volume
  around the camera (0x18017ac30): min (+0xc4, or 2^EV +0xbc), max (+0xc8, or 2^EV +0xc0), compensation
  2^(+0xd8), speed up / down (+0xcc / +0xd0), smoothing range (+0xd4). FGD keys (csgo/postprocessing.fgd):
  minexposure, maxexposure, exposurecompensation (stops), exposurespeedup, exposurespeeddown,
  exposuresmoothingrange, enableexposure, master.

So in CS2, Auto is 1.0 unless a post_processing_volume (or the untraced document params) widens the
range, and only in render modes 5 (Direct +), 7, 8, or a lit map.

### 2.6 Browser auto exposure and the scale's target

- `tonemap-auto.ts` ports CTonemapSystem (ctor defaults with CS2's 1 / 1, resolve, adapt, Reset);
  `tonemap-params.ts` ports 0x180177b60 (volumes memoized per document; [I] key ↔ field by name, a
  volume counts when the camera is in its box or it is a master volume). `tonemap-views.ts` holds each
  3D view's system for the popup's 250 ms timer, which now runs (TonemapControls, SetAutoValues
  0x181324f60; skipped for render mode 9).
- `components/TonemapExposure.tsx` (Viewport passes the view slot): the system updates every frame;
  every 250 ms the params are set, and only in Auto with min < max the scene is drawn unscaled into a
  32 × 32 half-float target and read back; the mean luminance (0.2125 / 0.7154 / 0.0721) is the
  measured value [I: Hammer's luminance pass, a renderer-side histogram (`mat_tonemap_*` percent /
  log-luminance convars in scenesystem), was not reversed]. With CS2's defaults no readback ever runs.
- **The luminance pass is in client.dll** (CS2's render pipeline), not scenesystem: 0x181215e80 records
  "Clear Histogram" (buffer clear), "Build Luminance Histogram" or, with MSAA, "Resolve + Build Luminance
  Histogram" (a compute dispatch over the scene colour), then "Average Luminance Histogram" (a compute
  pass reducing the histogram to the average luminance, constant 0x3d9d89d9 ≈ 0.0769 among its
  parameters; an Intel (0x8086) path uses another variant); "Average Luminance" (0x1811f7370) is the
  consumer that hands the value to CTonemapSystem vf0x40 [I: the readback link]. The bin layout, the
  log-luminance range and the percent-of-bright-pixels rules live in the compute shaders (compiled
  .vcs in the shader VPKs) and the mat_tonemap_force_* convars; they were not decompiled, so the
  browser keeps its mean-of-a-32×32-target stand-in. Porting it needs those shaders' source (VRF can
  list the programs) and the histogram constants.
- **The scale goes on the view's lights**, not on three.js tone mapping: g_flToneMapScalarLinear
  multiplies lit colour, and in three.js only lit materials respond to lights, so tool lines, helpers
  and unlit overlays keep their colours. The light list is taken from the scene's top-level objects
  (map node groups skipped, one level into small groups such as the light rig), refreshed once a second
  and on a render-mode change; each frame only those lights are touched (intensity = base × scale; a
  base changed by its owner is picked up). The frame callback runs at priority 0.5, after the light
  rig's and before the view's render. [I] emissive and environment terms are not scaled.
- PostProcessingEnabled is state + saved key only: in Hammer it gates the map's post_processing_volume
  pass (filmic curve, bloom, colour correction) in lit views [I]; the browser's map views have no
  post-processing pass (features/toolscene-post is PET's, not used by the map views).
- Setters for the Options dialog session: `setTonemapMode`, `setTonemapScaleOverride`,
  `setPostProcessingEnabled` (tonemap-store.ts). Test: tonemap-auto.test.ts.

---

### 2.7 Tool layers and post-processing [D]

Hammer post-processes its tool geometry together with the world. Read in client.dll 20261124 and the core shaders 2026-12-05:
- `CRenderingPipelineCsgo::AddLayersToView` 0x1811dd410 adds the tool layers among the forward layers. The layers are `Tools_Opaque`, `Tools_PreTranslucent`, `ToolsUtil Opaque` (required flag 1), `ToolsUtil Translucent` and `Tools_Translucent`. Every one of them takes `intermediate_color_rt` / `intermediate_depth_rt` as its colour / depth target (layer +0x60 / +0xa8 = the function's [rbp+0x10] / [rbp+0x18], the targets created at 0x1811dd6d9 / 0x1811dd64f), exactly as the forward layers do.
- The pipeline 0x1811ec180 then runs its post chain on that target: `Histogram Update`, `IntermediateOutputColorResolved`, Bloom, `PostProcessing`, then `After PostProcess -> Output`. No tool layer is added after it.
- The render context's materials (`materials/tools/vertex_color_solid.vmat`, `vertex_color_translucent.vmat`, `wireframe_vertex_color(_translucent).vmat`) use `tools_wireframe.vfx`:
  - its vertex program linearises the vertex colour (sRGB → linear) and multiplies it by the instance tint (also linearised);
  - its pixel program writes that colour unchanged, with no exposure or tonemap compensation.
- So an overlay's displayed colour is the view's post step applied to its linear colour. That is the same encode as the world's CS2 draws: in lit views the default filmic curve with `g_flToneMapScalarLinear` (LIGHTS.md §6), so the Tonemap Scale brightens overlays too.
- Port: `web/src/features/materials/view-tonemapping.ts`.
  - Map views render with three's `CustomToneMapping`, whose chunk is the view encode (`view-encode.ts`' curve and constants).
  - `ViewToneMapping` (mounted by `Scene.tsx`) sets `gl.toneMappingExposure` each frame: the tone scalar in a forward view, or −1 for the plain sRGB encode the other views use (a uniform, so a mode swap links no program).
  - Before this, every three.js material in a view went through R3F's default ACES curve (pure green showed as (107, 214, 59)).
  - The non-lit views' post step is the open question `view-encode.ts` already marks; overlays follow whatever the world gets.

## 3. View distance extras

- **MouseWheelControlsFarPlane** (+0xb0, loader key "MouseWheelControlsFarPlane", default 0, saved)
  [D]. Exposed in Options › 3D Views as "Alt+Mouse wheel adjusts backplane distance"
  (View3DOptionsEditableData_t bMouseWheelControlsFarPlane, attribute table 0x1803dc080, offset 0x2c)
  [D]. Default bindings Alt+MWheelUp / Alt+MWheelDn → ViewDistanceNext / Prev.
  Ported: `features/viewport/commands/view-distance-commands.ts` reads the saved key and exports
  `setMouseWheelControlsFarPlane` for the Options dialog (ported by another session).
- **Options pages** (RTTI `CAttr_*@GetAttributeTable_Impl@<Page>OptionsEditableData_t`) [D]: General
  (table 0x1803d6f90: iUndoLevels, flVertexSnapRadius, nViewportFontSize, bSaveChangesOnBuildMap,
  bRenderFullyUnlitAsFullbright, bShowToolChangeNotificationIcons,
  bShowSelectionModeChangeNotificationIcons, bViewFocusStealing, bPauseGameOnActivate,
  bReportMapCompileCrashes, bMoveSelectedEnabled, bPreviewMotionExtraction,
  m_bForceStaticPropsForModelDrags, PointEntity / SolidEntity / PathEntity) and 3D Views (table
  0x1803dc080: Reverse Y, Pan Speed, Rotation scale, Forward speed max (world units/sec), Time to max
  speed (ms), Field of View (degrees), Resolution Gate, Backplane distance, Nearplane distance, Default
  light_environment draw distance, Alt+Mouse wheel adjusts backplane distance, Zoom sensitivity using
  mouse move / mousewheel, Default distance of camera from point it is set to center view on, Grid
  Intensity, Alpha of selection mask (0..1), Outline selected objects, Use depth for selection outline,
  Unlit SSAO Radius / Power Scale, Enable Post Processing). The toolbar toggles (Show Helpers, texture
  locks, lasso options, Select Backfacing, ShowGrass, DrawSelectionOverlay / DrawInstanceOverlay) are on
  no Options page. Other pages: 2D Views, Colors, Textures, Tools, Import/Export.
- **ShowEntityFarZ** (+0x103; not loaded by 0x180848e30, so 0 [I]); ToggleShowEntityFarZ 0x180124740.
  Its button ("Show fog entity far Z", toggle_show_entity_far_z.png) is in table 0x18227f430, which has
  **no reader** in 20261112 (no xref; the view bar's tables are elsewhere): no toolbar or menu exposes
  it, only the command. CMapView 0x18016dcc0 [D]: far = BackPlane; with the option,
  FindEntityByClass 0x1808862e0(world, "gradient_fog"), else "fog", whose `farz` (GetFloat default -1)
  is > -1 → far = farz. 0x1808862e0 matches the name (V_stricmp) against the game data's **global
  groups** (+0xa8 / +0xb0; LoadFGDFile 0x1806ad470 adds one per `global( name )`, with its class list at
  +0x108 / +0x110), then returns the first CMapEntity whose GD class (+0x550) is in the group [D,
  2026-12-04]. CS2's core/base.fgd has `global( fog )` on env_fog_controller and no gradient_fog group, so in
  CS2 the option uses env_fog_controller's `farz`. FOV =
  clamp(settings +0xc8, 5, 170) when the view's own is 0.
  Ported: TOGGLE_SETTINGS row (config/hammer-settings.ts), command in view-distance-commands.ts,
  `features/viewport/view-far-plane.ts` (memoized per document), ViewController uses it. Test:
  view-far-plane.test.ts.

---

## 4. Cordon extras

### 4.1 CMapCordon::vf2 0x180aa7300 [D]

1. Skip when the doc's cordons are hidden and the node is not selected.
2. Helper model (+0x3c8): 0x180983ae0(model, node transform) then 0x1814379f0(model, ctx, params).
3. Local transform (vf 0xa0); PushRenderMode 0x18141e850(0xb); colour FF0000FF / FFFF00FF selected;
   DrawBox 0x181413630(±scales/2, width 3.0); pops.
4. 0x18140eba0(ctx, node+8, 0, 0): **not a label** — it sets the render context's pick target
   (+0x288, nesting count +0x284) on its pick batches (type 5, their vf 0x38) [D]; 0x18141ca40 at the
   end closes it [I]. PushRenderMode(0x1f); the helper model's bounds 0x181432780 re-centred on the transform's
   translation → DrawSolidBox 0x181418eb0 (12 triangles from 0x18141d370 in ctx colour, batched with
   `mode == 0x1f` as a flag); set the local transform again; DrawBox(±scales/2, width 8.0); pops.

Render-mode table 0x181a3e234 {mode, flags}: 0xb → 0, 0x1f → 0x10 (3 → 1, 4 → 0x11, the 2D variant).
The pick target is set just before pass 4, so pass 4 is drawn for picking [D for the order; I that
mode 0x1f draws nothing visible]. There is no name label.

Ported (`features/cordons/components/CordonBox.tsx`): the helper model through EditorModel (no
selection box), the width-3 box turned by the cordon's angles, and on the pick layer the solid box and
the width-8 line (`userData.pickLine`; ViewController's object click now accepts such lines).

### 4.2 Overlap test 0x180c38f30 = !0x180c37560 [D]

0x180c37560(originA, anglesA, minsA, maxsA, originB, anglesB, minsB, maxsB, tolerance, out): each
box → AngleMatrix 3x4 (0x180bf4e20 / 0x180bf5070) with the box centre moved into the translation and
half extents (maxs-mins)/2, then 0x180c36980(matA, matB, halfA, halfB, tolerance, outAxis): a
separating-axis test, 3 + 3 face axes, then 9 edge cross axes, each skipped when |cos| >= 0.999; a pair
is separated when `rA + rB < |T·L| + tolerance` (float bits compared as uint, positive values). The
base vf 0x420 passes tolerance 0: touching boxes overlap. Ported: `features/cordons/cordon-overlap.ts`
(node world bounds vs the cordon OBB), used by cordon-visibility.ts. Test: cordon-overlap.test.ts.

vf 0x420 overrides (slot 132, read from the 20261112 PE): CMapEntity / CMapPath / CMapPathNode share
**CMapEntity::vf132 0x180895370** [D]: true if any helper (+0x180 list) hits through helper vf 0x1e0;
else for entity kinds (+0x550 → +0xc) 4, 6..9, 0xd, 0xe the oriented local box on the entity transform
(0x180c38fe0(entity +0xa0, …)); else the base. Ported: an entity with angles is tested as its box turned
by its angles (`obbObbOverlap`) [I: helper boxes = the entity's box].

Vtables by RTTI (`tools/re/rtti_vtable.py` on hammer_20261112.dll, slot 0x420) [D]: CMapEntity
0x18175bd00, CMapPath 0x18175d200, CMapCable 0x181796d20, CMapChoreoAnchor 0x181805a90, CMapNavLink
0x181801290, CManifestInstance 0x1818044a8 → all **0x180895370** (they are entity subclasses: the
"seven classes" of DOCUMENT.md are this one override); CMapInstance 0x18177cf50, CMapPrefab
0x18177e800, CMapNode 0x18175b2c8 → the base 0x180852720. (docs/data/map_nodes.json's vtable column is
off for some classes: its "slot 132" entries for cable / choreo / instance decompile as slot 134.)
Cables, choreo anchors and nav links are entities in the browser too, so they take the entity path.

**Instances**: CMapInstance itself keeps the base, but CMapCordon::Intersects tests a node that is drawn
through instances (HasInstanceTransforms 0x18085e960) once per instance transform (0x180861040) and
keeps it when any placement overlaps. The browser draws closed instances' content as copies
(features/instances): `cordonedOutCopies` tests each copy (the source node at one transform) and hides a
source's copies only when none overlaps (Scene.tsx; `copySource` added to instance-copies.ts).

---

## 5. Still open

- Build: what 0x18092d680 tests (Run enabled / minimap early return); the map check rules and the
  Check For Problems window; the document params 0x180884700; the content-path check.
- Tonemap: Hammer's luminance pass (the renderer's histogram feeding CTonemapSystem +0x4c); who sets
  CMapView +0x17c4; what reads PostProcessingEnabled at render time.
- Cordon: that mode 0x1f draws nothing visible (FUN_18141cf60's flag); the helpers' own vf 0x1e0 tests.
