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
not (`session doc+0x88` present and 0x18092d680() != 0) [D: the world's **map usage type** is not 0: 0x18092d680
looks world +0x2bb8 (the `mapUsageType` string attribute, bound by CMapWorld vf10 0x180925a50) up in table
0x1821df550 with V_stricmp_fast: standard 0, background 1 "UI Background", skybox 2 "3D Skybox", minigame 3,
sharedenvironment 4, unknown 0. So Run is off for those maps. Port: `config/map-usage-types.ts`, `WorldData.mapUsageType`
(lib/vmap/world.ts), BuildMapDialog; tests `map-usage-types.test.ts`, `build-console-commands.test.ts`]; Abort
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
`session doc+0x88 && 0x18092d680()` [D: map usage type != 0, see §1.1; BuildPostLoadCommands 0x1800e0570 returns
after the cubemap / shadow-tree commands], `minimap_create`, and with "Set camera position to match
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
  want to terminate mapbuilder?" [D: 0x1800de870 = QMessageBox::question(this, title **"Abort"**, text, buttons
  0x400 Ok, default 0x400000 Cancel): Cancel is not among the buttons, so the box has **one OK button** and any
  answer is Ok; if the process still runs, SetStatus("Aborted", QColor(7) = Qt::red background) and KillProcess
  0x1800dcb40 (stops the timer, drops the process; no LogEndBuild). Every SetStatus caller's colour [D 2026-12-24]: "Building …" 4 darkGray, "Compile
  skipped." 8 green (a status, not a log line; the log gets LogEndBuild), all "Failed …" 7 red; a good build leaves the last
  "Building …" there (0x1800df460). Build clears the log and writes "Start build: <date>"; both dates are Qt::ISODate. Port: `build-run.ts` ABORT_BOX /
  ABORTED_STATUS, `use-build-runner.ts` (was Yes / No and an "End build" line); test `build-console-commands.test.ts`]. The log is plain text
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
width 50) at `(int)(sqrt((1 - min)/(max - min)) * 1024)` (below min: sqrtf's NaN → 0x80000000 → bound to 0,
I_CLOSED_G21_FOG_HELPERS.md §6); max box (+0x60); "Scale:" + box (+0x38,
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
fourth float, PostProcessingEnabledChanged. [D] the Scale box text in 0x181325640 is the mapped value
(capstone: xmm8 = powf(slider · 0.0009765625 [0x1817c8908], 2.0 [0x181e51c70]) · (max − min) + min, then
`cvtss2sd xmm1, xmm8` into QString::number at 0x1813256c0), all in float; the FStops box (0x1813251d0) is
logf(that) / logf(2). Every QString::number of the widget passes 'g' with **precision 3** (r8b 0x67, r9d 3 at
0x1813246f6 / 0x181324797 ctor, 0x181324fa6 .. 0x18132509b SetAutoValues, 0x181325428 / 0x181325488
UpdateTonemapMode, 0x1813256a8, 0x181325251), so the min box reads "0.0313", not "0.03125". Port:
`tonemap-controls.ts` `qNumberG` + float `scaleFromSlider` / `fstopFromScale`, `TonemapControls.tsx` (was 6
digits); test `tonemap-controls.test.ts`.

[D 2026-12-24] The ctor connects the slider's **valueChanged(int)** (not sliderMoved) to both slider slots, and no slot
blocks the signal, so a `setValue` from code runs them too when the step changes. Typing in the Scale box therefore also
rewrites the FStops box (and 0x181325710 puts the typed text back into the Scale box at its end); typing in the FStops box
rewrites both boxes from the slider's step ("1.5" becomes "1.49"), and the settings, which read the Scale box, follow;
SetAutoValues shows the step's values on the tick that moves the slider and the exact ones on the next. Port:
`setSlider` / `editScale` / `editFstop` / `autoValues`. The logarithms are tier0's V_logf (`crtLogf`).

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
!0x180886560(doc). That is "the map has a scene light" [D 2026-12-23; was [I] "has baked lighting"]: it takes the
document's `AllViewsDirectLight` scene world (0x181442440 = CToolScene +0x18, created by 0x181442ff8 with list kind 1)
and the same world of every external map (0x180a26320 kind 8 → 0x1808862c0), and returns 1 when one of them answers
CSceneWorld vf 0x48 (scenesystem 0x180148e80: +0xac == 0 && +0xcc == 0, no object in either list) with 0. Only the light
helpers put objects there, one per instance path, while the node is visible and has a share (barn 0x1808063d0, rect
0x180808c80, omni 0x18080b5f0: direct, bounce or fog ≠ 0; light_environment 0x1807dace0: a direct one). Port:
`map-lights/unlit-map.ts`. For 3D views of an unlit map: the scale applies in render modes 3, 5, 6, 7, 8, 9 and not in 0, 1, 4.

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
  "Render unlit maps as fullbright" on and no scene light in the map (0x180886560) → min = max = 1. Else the
  document's params (0x180884700, not traced), else the last enabled (+0xdc) post_processing_volume
  around the camera (0x18017ac30): min (+0xc4, or 2^EV +0xbc), max (+0xc8, or 2^EV +0xc0), compensation
  2^(+0xd8), speed up / down (+0xcc / +0xd0), smoothing range (+0xd4). FGD keys (csgo/postprocessing.fgd):
  minexposure, maxexposure, exposurecompensation (stops), exposurespeedup, exposurespeeddown,
  exposuresmoothingrange, enableexposure, master.

So in CS2, Auto is 1.0 unless a post_processing_volume (or the untraced document params) widens the
range, and only in render modes 5 (Direct +), 7, 8, or a lit map.

### 2.6 Browser auto exposure and the scale's target

- `tonemap-auto.ts` ports CTonemapSystem (ctor defaults with CS2's 1 / 1, resolve, adapt, Reset);
  `tonemap-params.ts` ports 0x180177b60 (volumes memoized per document; key ↔ field from vf63 0x1801a02d0 and the
  first-master / volumes-round-the-camera list of FUN_18017ac30 [D], I_CLOSED_G21_FOG_HELPERS.md §7; the box test
  and +0x9c [D 2026-12-18, I_CLOSED_G23.md item 5]: each shown instance copy (FUN_180861040 mode 2) with M =
  FUN_1808a4550, p = Mᵀ·(cam − t) in float, against +0x14c; +0x9c = the entity's +0x370 (CBaseHelper vf43
  0x180820c00); FUN_180884700 returns 0 with CS2's FGD (only CToneMappingHelper, helper `tonemap`, answers its vf
  0x210, and no class lists that helper); the list order: §2.6.1). `tonemap-views.ts` holds each
  3D view's system for the popup's 250 ms timer, which now runs (TonemapControls, SetAutoValues
  0x181324f60; skipped for render mode 9).
- `components/TonemapExposure.tsx` (Viewport passes the view slot): the system updates every frame; every 250 ms the
  params are set.
- **The luminance pass** [D 2026-12-23] is in client.dll (CS2's render pipeline), not scenesystem. 0x1811ec180 adds
  "Histogram Update" (at 0x1811ec6e1) while the view has a CTonemapSystem (view vf 0x328), r_csgo_enable_tonemapping (1)
  and r_csgo_postprocess_enable (1) are set. It reads the finished scene colour, before the exposure, bloom and the post
  step; the recorder is 0x181215e80 with `materials/dev/histogram_cs.vmat` (histogram_cs.vfx, compute programs read as
  GLSL from the .vcs):
  - "Clear Histogram": 256 uint bins to 0. Constants (0x18 bytes): width, height, −8.0, 13.0, 0x3d9d89d9 (1 / 13), and
    the pixels per invocation (1; 3 on Intel, which covers the same pixels).
  - "Resolve + Build Luminance Histogram" (D_HISTOGRAM_MODE 0: r_csgo_merge_resolve_with_histogram 1 and
    r_csgo_no_shader_resolve 0) or "Build Luminance Histogram" (mode 1). Per pixel l = dot(mean of the MSAA samples,
    (0.2125, 0.7154, 0.0721)), without the exposure; bin = uint(saturate((log2(max(l, 0.005)) + 8) / 13) · 255).
  - "Average Luminance Histogram" (mode 2): exp2(float(Σ count[i] · i) / max(float(w · h), 1) · 0.00392156886 · 13 − 8).
    No percentile, no bin is left out.
  - "Average Luminance" (0x1811f7370) reads the 4 bytes back; CHistogramReadback vf 0x10 0x18120c060 hands them to
    CTonemapSystem vf 0x40 as they are.
  - Port: `luminance-histogram.ts` (Σ count[i] · i is the sum of the pixels' bins, added up on the GPU in 8 × 8 blocks of
    unsigned integers) and `view-meter.ts` (the view drawn once more in linear light, `materials/linear-view.ts`, with
    the outline, overlay and tool layers left out: SetupRenderLayers adds those after the pipeline, §2.7; the tool draws are
    skipped in `draw-runs.ts` by `beforePost`, 2026-12-24). Until then the port metered the
    display-encoded colour (≤ 1) of a 32 × 32 draw. Browser-only: an image that did not change is not metered again, and
    draws rest four times their own cost. With CS2's defaults (min = max) it never runs.
- **The scale goes on the view's lights**, not on three.js tone mapping: g_flToneMapScalarLinear
  multiplies lit colour, and in three.js only lit materials respond to lights, so tool lines, helpers
  and unlit overlays keep their colours. The light list is taken from the scene's top-level objects
  (map node groups skipped, one level into small groups such as the light rig), refreshed once a second
  and on a render-mode change; each frame only those lights are touched (intensity = base × scale; a
  base changed by its owner is picked up). The frame callback runs at priority 0.5, after the light
  rig's and before the view's render. For the CS2 draws the scale is
  the post step's: Hammer's resolve multiplies the whole resolved image, emissive and environment terms included, by
  g_flToneMapScalarLinear (PerView 0x120). The lit csgo_* pixel programs do not read it; black, cables, csgo_refract, the core
  generic / sky / solidcolor / spritecard / simple_water programs and the post programs do [D 2026-12-23] (`setToneMapScalar`; LIGHTS.md §6).
- PostProcessingEnabled is state + saved key only: in Hammer SetupRenderLayers (0x180174d82-0x180174dd4; render modes above 2 except 5) hands the map's
  post_processing_volume state to the view (attribute 0xdeff7e36) only while it is on, and 0x7202b8dc = !it switches the
  bloom chain off (LIGHTS.md §6) [D]. What a volume does to the picture: §2.8.
- Setters for the Options dialog session: `setTonemapMode`, `setTonemapScaleOverride`,
  `setPostProcessingEnabled` (tonemap-store.ts). Test: tonemap-auto.test.ts.

---

### 2.6.1 The order of the post-processing volumes [D, 20261112, 2026-12-23]

FUN_18017ac30 walks the global list DAT_18677ac80 (count DAT_18677ac78) and keeps the helpers of the view's document
(FUN_18081ffb0: the node's vf 0x4f8). The factory 0x18019fc10 appends, the destructor 0x18019fae0 takes one out and the
others keep their order. So the order is the order in which the helpers were last made:
- **Load** (0x18088c530): every node of the preorder walk FUN_180864a30 / FUN_180864f00 gets OnAddedToDocument (vf71
  0x18084ffc0), which drops its helpers (0x180869070) and makes them (vf 0x7d0 → CreateHelpers 0x1808991e0): node order.
- **Added later** (0x180887da0: the node, then its children): the end.
- **Another class** (vf268 0x1808966f0 → vf269 0x1808967a0): the end. A keyvalue edit makes helpers again only for a
  model variable (vf267 0x180898bb0), and post_processing_volume has none: the place stays.
- **Reparent** (SetParent 0x18084f8e0): no helper is made, the place stays.
- **Undo / redo** (0x18152bcb0): the group's entries are applied from last to first (Apply 0x18152bb50; a deleted node is
  added again through CMapDoc's delegate 0x1808924d0), then OnUndoApplied (0x1808561a0) is called on the state entries,
  last to first, and makes their helpers again: the end.

Port: `features/tonemap/volume-order.ts`, one order per open session, followed along the edit trail.
Several volumes that one undo step restores [D, ported 2026-12-24, `volume-record.ts`]: the group's record is kept in the order it was made
(RecordState 0x18152aba0, one entry per node and kind 0x18152b8c0; an added or removed root alone, 0x18152aed0, 0x18152ad00), a node recorded without
a change included when the edit's trail names it. Undo applies it from last to first, removed roots with their children first, then the state entries, and
hands the inverse to the redo history.

### 2.7 Tool layers and post-processing [D]

**Corrected 2026-12-24.** This section said that Hammer post-processes its tool geometry with the world ("no tool layer is added
after it"). That holds only for the client pipeline's own tool layers, which no tool draw uses. Hammer adds its layers later:
- `CRenderingPipelineCsgo::AddLayersToView` 0x1811dd410 (client 20261124) adds `Tools_Opaque`, `Tools_PreTranslucent`,
  `ToolsUtil Opaque`, `ToolsUtil Translucent` and `Tools_Translucent` among the forward layers, then runs the post chain (0x1811ec180:
  Bloom, PostProcessing, `After PostProcess -> Output`).
- SetupRenderLayers (hammer 20261112 0x180173d60) calls that pipeline and adds afterwards, all with sRGB write on (layer +0xa0 = 1,
  0x181444d80):
  - 0x181444fc0: Tools_Unlit_Opaque, _Wireframe, _Translucent, _PostTranslucent, _OpaqueNOZ, _TranslucentNOZ;
  - 0x181444970: Tools_Unlit_PreOverlay, _Overlay0..3;
  - 0x181444c20: Tools_ScreenSpace, Tools_ScreenSpace_Overlay; then the HUD and BackBufferBlit.
- Layer ids (ToolsRenderLayer_GetHash 0x1814453c0, table 0x182215eb0, checked by hash): 1 Tools_Opaque, 2 Tools_PreTranslucent,
  3 Tools_Translucent, 4..9 the first list in its order, 0xa..0xe the second, 0xf and 0x10 the third.
- A CToolRenderContext draw takes ctx+0xb8, else SetRenderLayer's (ctx+0xa0), else its state's layer (0x18141cf60). The states:
  0x181440ce0 (PushRenderMode) and 0x181440c40 (markers) give 4, 6, 8 or 9; 0x181440cb0 (modes 0x1c..0x1e) gives 7; the grid
  (0x180a9c2b0, analytic 0x181440c10) 4 or 6. So **every helper, gizmo, tool and grid draw comes after the post chain**.
- The tool shader (`tools_wireframe.vfx`: `materials/tools/vertex_color_solid.vmat` and its variants) linearises the vertex colour
  and writes it unchanged. So a tool colour shows as it is: no exposure (Tonemap Scale), curve or full-screen gamma.
- PET (0x1803f2010) and ModelDoc (0x180b4fd00) have the same order: pipeline, UnlitPostPass, then the same two layer lists.

Port: `web/src/features/materials/view-tonemapping.ts`. Map views render with three's `CustomToneMapping`: a tool material passes
unchanged; a material marked `worldPost` (stand-ins and plain looks of world content) takes the view encode (`view-encode.ts`' curve,
the full-screen gamma, SHADERS.md §7.8) with the exposure `ViewToneMapping` sets in `gl.toneMappingExposure` each frame (a uniform, so a
mode swap links no program).

### 2.8 What a post_processing_volume does in a map view [D, 2026-12-25]

hammer.dll 20261112, materialsystem2 and client 20261124. Every 3D view holds one CPostProcessingState (+0x1928, made in the
view's ctor 0x18016d3b0) and a stack of the volumes it is in (+0x1930, +0x1938).
- **Which volumes.** CreateViewRenderPipeline 0x180184810 calls 0x18017a8e0 each rendered frame of a view of type over 2, in every
  render mode. 0x18017ac30 gives two lists: the volumes the view is in (§2.6's: the first shown master, then the shown others
  whose box holds the camera) and all others of the document. A volume in the first goes through 0x180097500: new ones go on top of the
  stack and become the target over their own `fadetime` (+0xb8); one already there keeps its place; another resource on the top one shows
  at once. A volume of the second leaves the stack; if it was on top, the one under it becomes the target over the leaving one's
  fade time, or nothing does. So **the volume entered last shows alone**; volumes do not add up by priority. Nothing else writes the
  stack: a volume deleted while the view is in it keeps its look until it is back or the stack changes otherwise.
- **The fade** (materialsystem2 Update 0x18005c830, target 0x18005c180): all weights go linearly to 0, the target's to 1, starting at the
  last update. The state starts at time -1, so a view opened inside a volume has it at once.
- **When it shows.** SetupRenderLayers updates the state each frame (0x1801746cf) and hands it over (attribute 0xdeff7e36, 0x180174dd0)
  only in a 3D view, render mode over 2 and not 5, with Post Processing on. Else the default state. The option off also stops the
  bloom chain (0x7202b8dc, 0x180174df5). hammer.dll sets no other attribute the chain reads (0xbad93cb2, 0x09fa9a71, 0x525283e5 off).
- **The blend** (state 0x180058620): each block on its own over the entries that have it, divided by the weights' sum when that is over 1.
  Under 1: the curve takes the rest from the default curve (0x18005a3b0); bloom (0x18005b220) and local contrast (0x18005bd10) fade from 0;
  the vignette (0x18005b420) from radius 2 and a white tint; colour correction (0x18005cfa0, up to 8 volumes, 32³ RGBA8) from the
  uncorrected colour. The resource's bloom mode is not read, its three strengths are.
- **The chain** (client 0x1811ec180, post_process.vfx): exposure and 2^bias, bloom (bright pass, pyramid), local contrast against the
  blurred quarter-size scene, the curve, the sRGB encode, the screen bloom, colour correction, vignette, full-screen gamma. With
  g_nToolsVisMode not 0, 2, 3 or 4 there is no exposure, colour correction or vignette and the curve is the default one; the volume's bloom
  is added at 1, and local contrast stays. Convars at their defaults: r_csgo_postprocess_enable, r_csgo_render_post_bloom,
  r_csgo_render_post_local_contrast 1; r_csgo_render_post_bloom_strength -1.
- The chain runs without a volume too (strength 0): then it shows only the particles that draw in the bloom alone (PARTICLE_RENDER.md §22).
- Not read by the chain: the volume's fog scattering and local exposure blocks (blended at 0x18005be30, 0x18005bfc0; no shipped resource
  has fog). The view fade colour (default 0) has no writer in hammer.dll.
- Of CS2's 112 resources 72 have a curve, 72 colour correction, 63 bloom (~10 with a strength), 10 a vignette, 12 local contrast.

Port: `web/src/features/map-post/` (`view-volumes.ts` the stack, `post-mixer.ts` the fades, `post-state.ts` the blend, `lut-mix.ts`,
`view-post.ts` the passes) on `features/toolscene-post`'s shaders; the resource comes from thumbsrv's `GET /vpost`
(`lib/vpost/vpost-resource.ts`). A view waits with its volumes until a named resource is there (Hammer loads it on the spot); a missing one
is a null resource, the default look, as in 0x18017a8e0. Browser limits: the resolve of the linear target is WebGL's plain mean, where
the engine weighs the samples by the exposed colour (WebGL2 cannot read a target's samples), so a bright edge is a little harder;
the outline over the finished image tests one depth a pixel, where Hammer's stencil and outline layers keep scratchdepth with its samples
(hammer 0x180173d60: both scratch targets take the swap chain's sample count, and SelectionOutline a combo 0x251eecb0 of it, at most 2).
- **The blurred image in the local contrast** is read through DefaultSamplerState_0 [D 2026-12-25; was [I: clamped]]: materialsystem2's
  default draw state (0x180032ae0 fills its 32 sampler descs with 0x180008730(255, 0, 0, 0, 0.0, -1, 1)), which wraps on every axis,
  with the user's filter (SHADERS.md §7.7.1). post_process clamps the coordinate at the right and bottom only, so the first pixels
  at the left and top blend with the opposite edge. The port's texture repeats.
- A local contrast with a negative strength can take the colour below 0: post_process then takes the linear part of the sRGB encode
  (`t <= 0.0031308 ? t * 12.92 : ...`).
- **What draws in linear light.** The chain runs for a volume, for particles in the bloom only, for the Overdraw entry
  (TOOLS_VIS.md) and, since 2026-12-25, in every 3D view that shows particle sprites, trails or ropes: then every blend of the view
  (CS2 materials, decals, overlays, particles) is in the linear target. In every other view the canvas holds encoded colour:
  SrcAlpha / InvSrcAlpha and SrcAlpha / One of CS2 materials, decals and overlays blend encoded, the multiplying ones in linear
  light over an 8-bit copy (`materials/destination-blend.ts`).
- **Which particle renderers write what** (the port's programs). `spritecard-material.ts` (C_OP_RenderSprites, RenderTrails,
  RenderRopes) has no output encode: linear, in every view mode. The renderers that draw a CS2 material of the view's own pool
  (`model-materials.ts` `mapMaterials`: models, cables, projected decals, implicit surfaces, the points of RenderPoints and
  RenderLights) take the encode of `materials/program-main.ts`: encoded into the canvas, passed through in the linear target, so
  nothing is encoded twice. The light, sound and proxy renderers draw nothing. Only the first group asks for the target
  (`map-post/linear-particles.ts`): a count per open map and view, changed as a renderer gets its first particle or loses its
  last. [browser] The target stays 2 s after the last particle, so an effect that pulses does not make and drop it each time.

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
- **ShowEntityFarZ** (+0x103) starts **0** [D]: g_HammerSettings (0x1824c9470) lies in .data past its raw size
  (raw ends 0x1823c0600), so it is zero-filled; the constructor 0x180846f80 and the loader 0x180848e30 write
  nothing at +0x103 (stores in 0xf0..0x103 listed); of the nine `[reg+0x103]` byte stores in the dll only the
  setter 0x18084bc40 (called from ToggleShowEntityFarZ 0x180124740 alone) is on the settings; the others' functions
  hold no reference into g_HammerSettings, and no RIP-relative store covers 0x1824c9573. Port already 0
  (`config/hammer-settings.ts`, test `hammer-settings.test.ts`).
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
   end closes it [D] (2026-12-11, 20261112; was [I]): it decrements the nesting count +0x284 and, at 0, clears +0x288 and calls vf 0x38(0, 0, 0) on every type-5 batch, the inverse of 0x18140eba0 (which, when +0x284 is 0, stores the target +0x288 and its two extra arguments +0x298 / +0x290 and hands them to each type-5 batch's vf 0x38; nested calls only count up). PushRenderMode(0x1f); the helper model's bounds 0x181432780 re-centred on the transform's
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
else for entity kinds (+0x550 → +0xc) 4, 6..9, 0xd, 0xe the entity's origin in the cordon box
(0x180c38fe0(entity +0xa0, …)); else the base. **[D 2026-12-16]** (was [I: helper boxes = the entity's box]):
every entity helper class's vf 0x1e0 is 0x18009db60 (`xor al, al; ret`, RTTI scan of all 110 C*Helper vtables) but
CSweptPlayerHullHelper's 0x1802c1330 [D 2026-12-24]: 0x180c38f30 of the entity's +0x134 against the cordon, so a ladder
stays while either hull is inside. +0xc is the GD class type of the table
0x1821b97c0 ({type, name}: 1 baseclass, 2 struct, 3 overrideclass, 4 pointclass, 5 solidclass, 6 npcclass,
7 filterclass, 8 moveclass, 9 keyframeclass, 10 pathclass, 11 pathnodeclass, 12 cableclass, 13 navlinkclass,
14 choreoanchorclass, …). 0x180c38fe0 is not a box test: 0x180bf4fa0 builds the cordon's world→local 3x4
(AngleIMatrix 0x180bf4e20 of the cordon angles, translation −(R·origin)), 0x180bfde00 maps the entity origin, and
the test is mins ≤ p ≤ maxs per axis (comiss; a NaN passes), mins / maxs = scales · ∓0.5f (0x180bae590 /
0x180bae550). Ported 1:1 in float (`cordon-visibility.ts originInCordon`); the other entities take the base test
on their +0x134 (`helpers/selection-bounds.ts nodeBounds`). Test: cordon-visibility.test.ts.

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
- Cordon: that mode 0x1f draws nothing visible (FUN_18141cf60's flag) (the helpers' vf 0x1e0 tests: closed above). Narrowed
  2026-12-11: the flag lands at batch +0x114 (FUN_18143f990 copies the key to +0xd8..); CVertexListSceneObject::vf2
  0x18143c9a0 and its descriptor's vf14 0x18143da80 skip, when it is set, both the bounds pass 0x1814405b0 and
  g_pSceneSystem vf 0xe0(obj, +0x5e0, +0x5ec), so a pick batch never gets bounds. Closed
  2026-12-25 (scenesystem 20261124): an object has no entry in its world's cull list when it is made (vf 0x240 0x1800d5260 sets
  +0x20 = 0); only vf 0xe0 0x1800d5410 and vf 0xe8 0x1800d52f0 (infinite bounds) add one (0x1801497e0), and hammer calls neither
  for a pick batch (0x18143f990). A view's gather 0x1800f3b10 reaches objects only through such entries (entry +0x28), so no view
  draws it.
