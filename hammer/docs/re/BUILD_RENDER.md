# Map build, in-editor baking, rendering, assets (hammer.dll 20261124)

Scope: the Build Map dialog and how it drives `resourcecompiler.exe`, the post-build game launch, the
in-editor lighting / cubemap / distance-field bakes, the viewport render path, and asset loading.
All addresses are hammer.dll build 20261124 (image base 0x180000000). Names live in
`tools/re/names/manual_build.json` (171 entries: 136 functions, 35 data labels).

Evidence tags: **[D]** read in a ReVa decompile or a full disassembly (`hdis.py` / capstone);
**[S]** from strings and xrefs only (PE tools); **[I]** inferred from call sites or neighbouring strings and not read line by line.

Earlier work: source2-compiler `docs/ADDRESSES.md` names the build widgets in hammer 20260924
(`HammerBuild_WorldWidget` 1800d6760, `HammerBuild_CommandLine` 1800dc470 and so on), and
`docs/COVERAGE.md` / `CONTAINERS.md` list the switches. In 20261112 everything has moved by about
-0x20 (1800d6760 -> 1800d6740, 1800dc470 -> 1800dc450). This document confirms those switches by
decompile and adds the process, log, post-build, launch and baking paths.

---

## 1. Build flow

```
HammerApp/BuildMap  CHammerApp::Cmd_BuildMap 0x180124b50
  -> CQBuildMapDialog::ShowSingleton 0x1800d9050          (g_pBuildMapDialog 0x18677b188, 0x150 bytes)
       ctor 0x1800d9110: builder widgets in a vector at +0xa0 (count at +0x98)
       every settings change -> OnSettingsChanged 0x1800dc320 -> UpdateCommandLine 0x1800dc450
       (the preview shown in "Command Line"; also the string Build launches)
  [Build]  CQBuildMapDialog::Build 0x1800dda10
       "Different map!" prompt when the dialog's session is not the active one
       lighting widget present -> CheckGpuRaytracingSupport 0x1800d7790
       PrepareBuild 0x1800de280
          the vmap must resolve under the CONTENT search path, else a message box
          saves the map; CheckRequiredEntities 0x1800ddf80 (offers the 'basic_entities' prefab)
          map check (HammerBuild_RunMapCheck 0x1800e32c0) when "Check map for problems" is ticked
          CreateTempMapDir 0x1800e1eb0; CopyInPreviousBuild 0x1800de930 (incremental, -fshallow)
          Baked Lighting ticked -> ReduceGpuMemory 0x1800dd600
       g_pProcessUtils->vf 0x68(cmdline, 0x11, 0) -> child process handle at +0x138
       QTimer +0x108 -> OnUpdateTimer 0x1800dccb0 (poll, log, exit code)
  exit 0 -> OnCompileSucceeded 0x1800df460
       game vpk in use -> "disconnect" (ToolService) and wait for the unmount (timer, +0x14c)
       CopyOutCompiledMap 0x1800df640 -> LoadMapInEngine 0x1800e15a0
  [Run ( Skip Build )] -> empty command line path -> "Compile skipped." -> LoadMapInEngine
```

### 1.1 The command line, exactly [D]

`CQBuildMapDialog::UpdateCommandLine` (0x1800dc450) assembles it (stored at dialog +0x118):

```
"<EXECUTABLE_PATH>\resourcecompiler.exe" -threads <g_pThreadPool->vf0x38()> -fshallow -maxtextureres 256 -quiet -html -unbufferedio -i "<vmap>"
  [ -noassert ]              unless IsDebuggerPresent()
  [-changelist "Hammer Auto-Checkout"]   when source-control auto-checkout is on (0x1814844d0)
  <builder switches, in widget order>      each widget's vf47 AppendCommandLine(CUtlString&) -> bool
  -- only when at least one builder returned true: --
  [ -noasync_shaders ]       Hammer was started with -noasync_shaders (MurmurHash2 0x15bd25d8)
  [ -retail ]                Hammer was started with -retail (0xa53cf949)
  [ -breakpad ]              crash reporting on (DAT_1824c97d6)
  -nop4 -outroot "<%TEMP%>\<dialog+0x128>"
```

If no builder returns true the whole line is purged, Build logs "Compile skipped." and goes straight to
LoadMapInEngine; that is the Run ( Skip Build ) path too. The temp outroot subpath is set in the ctor,
string `valve\hammermapbuild\game` [S]. Hammer checks its own command-line switches by
`CommandLine()->vf 0x20(MurmurHash2(lower("-name"), seed 0x31415926))`. I verified the hashes for
`-noasync_shaders`, `-retail`, `-vrad3largeblocksize` and `-steamaudio_gpu`.

### 1.2 Builder widgets and their switches [D]

Every builder is a `CQMapBuilderWidget` (CQStylizedGroupBox) with three virtuals:

- **vf46 `SetBuilderEnabled(bool checked, bool silent)`** sets the builder's main checkbox(es); with
  `silent` the box's signals are blocked, so no `stateChanged` fires. Shared impl 0x1800d7a50
  (Physics/Vis/LOD/GridNav/Nav, box +0x80); World 0x1800d6070 (Build world = checked, and the internal
  "Only base tile mesh geometry" box is always cleared); Baked Lighting 0x1800d70c0 (Generate
  Lightmaps); Steam Audio 0x1800e28a0 (Reverb, Paths **and** Custom Data together, Strict untouched);
  preset and Build Actions: no-op 0x180070df0. (Earlier "load settings" guess was wrong.)
- **vf47 `AppendCommandLine(CUtlString&) -> bool`** (table below; preset and actions 0x18009db60
  return false).
- **vf48 `SaveSettings()`** copies the controls into statics (0x1824c97b0..0x1824c97d8, all .bss and
  written only by these functions). UpdateCommandLine calls vf48 on every widget after building the
  line (loop at 0x1800dc85a), then sets a dirty flag (0x181481310 on 0x18677b2e0, +0x198 = 1). The ctors
  read the statics back, so settings survive closing the dialog but **not** a Hammer restart: a fresh
  process starts with every saved boolean false and preset 0. Nothing loads them from disk (Ghidra
  shows no other references).

`AppendCommandLine` runs over the dialog's widget vector (+0xa0) in this order [D] (ctor 0x1800d9110):
preset, World (+0x40), Baked Lighting (+0x50), Physics (+0x58), Vis (+0x60), LOD (+0x68), Grid Nav
(+0x70), Nav (+0x78), Steam Audio (+0x90), the Valve-only widget (+0x80, 0x1800d86a0, built only when
feature mask 4 and not a customer machine), Build Actions (+0x88). A builder exists only when
`HammerGameSettings_IsBuilderEnabled` 0x18097cb60 (byte gs+0x998+n) is set. The loader
(0x18097d4d3 in HammerGameSettings_LoadFromGameInfo) fills n = 0..9 from gameinfo
`ResourceCompiler/DefaultMapBuilders` keys `world phys vis lod gridnav nav bakedlighting sareverb sapaths
sacustomdata` (names at 0x1821dfdd0), defaulting to the code table 0x18177bcb8 = `1 1 1 0 0 0 0 0 0 0`.
CS2's gameinfo (installed game/csgo/gameinfo.gi, 2026-11-12) sets bakedlighting, nav, sareverb, sapaths,
sacustomdata to 1, so **CS2 has World, Baked
Lighting, Physics, Vis, Nav and Steam Audio; no LOD and no Grid Nav**. (The Steam Audio widget exists
when any of 7/8/9 is set. "Build cubemaps on load" needs builder 6; "Create minimap on load" needs feature
mask 0xc4 = Dota, Citadel or CounterStrike.)

| widget | AppendCommandLine | switches (decompiled) |
|---|---|---|
| CQWorldRendererBuilderWidget | 0x1800d6740 | not "Build world" -> nothing (false). " -entities" if Entities Only else " -world"; deformables feature (gamesettings flag 8) -> " -deformables forced" / " -deformables none"; Pre-Settle unticked -> " -nosettle"; " -tileMeshBaseGeometry"; " -debugvisgeo"; Surface Effects ticked: + Rebake -> " -rebake_surfacegraph"; Surface Effects unticked -> " -skipauxfiles" |
| CQBakedLightingBuilderWidget | 0x1800d7220 | unticked -> " -nolightmaps" and false. Ticked: " -bakelighting", " -lightmapMaxResolution <Resolution combo>", Quality index 0/1/2 -> " -lightmapVRadQuality 0/1/2", " -lightmapDeterministicCharts", Noise Removal **unticked** -> " -lightmapDisableFiltering", " -disableLightingCalculations", Compression combo index > 0 -> " -lightmapCompressionDisabled", " -vrad3LargeBlockSize" unless Plat_IsRunningOnCustomerMachine() and Hammer lacks -vrad3largeblocksize |
| CQPhysicsBuilderWidget | 0x1800d7ab0 | " -phys" (enabled and ticked) |
| CQVisBuilderWidget | 0x1800d7b30 | " -vis" |
| CQLodBuilderWidget | 0x1800d7b90 | " -lod" |
| CQGridNavBuilderWidget | 0x1800d7bf0 | " -gridnav" |
| CQNavBuilderWidget | 0x1800d7e60 | " -nav" (+ " -navdbg" with "Save debug stages to file") |
| CQSteamAudioBuilderWidget | 0x1800e2970 | " -sareverb -sareverb_threads N", " -sapaths -sareverb_threads N" (it reuses the reverb switch name), " -sacustomdata -sacustomdata_threads N", " -sabakestrictmode", " -steamaudio_gpu" when Hammer has -steamaudio_gpu. N is the Threads spin box (+0xc0) for all three |
| CQBuildActionsWidget | (vf48 0x1800d8640) | no switches; post-build options: Load in engine, Build cubemaps on load, Create minimap on load, Set camera position to match editor, Bring engine to front, Check map for problems, sparse shadow tree |
| CQMapBuildPresetWidget | (vf48 0x1800d5450) | no switches; Full / Fast / Final / Only Entities / Custom set the other widgets' boxes, exactly as in 1.2.1 |
| CQMapBuilderConsoleCommandsWidget, CQMapBuilderCmdLineWidget | — | free-text console commands run after load; read-only command-line preview |

"GPU Lightmap Baking" does not add a switch in this build. It only triggers the vrad3 probe
`vrad3.exe -script check_raytracing_support.vrad3 -vulkan -gpuraytracing` (the script holds
`gpu_init` and `exit 0`; Vrad3Script_* 0x1800d3c20..0x1800d43f0) when RenderHardwareConfig vf 0x120
reports no ray tracing.

### 1.2.1 Build presets (CQMapBuildPresetWidget) [D]

The ctor 0x1800d5070 makes one checkable QToolButton per row of `g_BuildPresetTable` 0x18227aef0
(`{text, tooltip, icon, int featureMask}`, 0x20 bytes per row) and puts them in one exclusive
QButtonGroup. A row whose mask fails `HammerGameSettings_IsFeatureEnabled` 0x18097d780 gets no button
(its slot +0x78+8*i stays null). The button whose index equals `g_iBuildMapPreset` 0x1824c97d8 starts
checked. `clicked()` goes to the slot `SelectedBuildPresetChanged` (qt_metacall 0x180073280, id 0) =
`ApplySelectedPreset` 0x1800d54b0, then `CQBuildMapDialog::OnSettingsChanged` 0x1800dc320.

| i | button text | tooltip | icon (`game:tools/images/hammer/`) | mask |
|---|---|---|---|---|
| 0 | Full\nCompile | Standard compile of all map components | build_preset_full.png | 0x1 |
| 1 | Fast\nCompile | Build World, Physics, and NAV, but no vis or lighting | build_preset_fast.png | 0x800 |
| 2 | Final\nCompile | Build everything, including 'final' quality Lighting | build_preset_final.png | 0x800 |
| 3 | Only\nEntities | Build Entities. Nothing else! | build_preset_onlyents.png | 0x1 |
| 4 | Custom\nSettings | (Custom) | build_preset_custom.png | 0x1 |

Feature-mask rule (0x18097d780; game id = gs+0x994, set from gameinfo `Hammer/GameFeatureSet` by
matching the names at 0x18177bc00: 0 Generic, 1 Generic Internal, 2 Dota, 3 HalfLife, 4 Left4Dead,
5 RPG, 6 Citadel, 7 CounterStrike, 8 Tf): bit 0 set -> true; id > 1 and bit (id+9) set -> false;
otherwise if `mask & 0x1ff` -> bit id; otherwise true. 0x800 is "not Dota", so CS2
(`"GameFeatureSet" "CounterStrike"` in game/csgo/gameinfo.gi) shows all five buttons.

The preset widget holds builder pointers that the dialog ctor fills (0x1800da004..0x1800da04a): +0xa0 World,
+0xa8 (dialog+0x48, never set, unused), +0xb0 Baked Lighting, +0xb8 Physics, +0xc0 Vis, +0xc8 LOD,
+0xd0 Grid Nav, +0xd8 Nav, +0xe0 Steam Audio, +0xe8 Build Actions. A missing builder is skipped.

`ApplySelectedPreset` scans the buttons in order and applies the first checked one (none checked -> 0).
Every builder toggle is `vf46(checked, silent=true)`; every per-control setter (0x1800d6250..0x1800d65f0,
0x1800d74d0, 0x1800d7610, 0x1800d83f0) blocks the control's signals too, so **applying a preset emits no
stateChanged** and the preset stays selected.

| control (owner) | Full 0 | Fast 1 | Final 2 | Only Entities 3 | Custom 4 |
|---|---|---|---|---|---|
| Build world (World vf46) | on | on | on | on | - |
| Only base tile mesh geometry (World, non-customer only) | off | off | off | off | - |
| Entities Only (World 0x1800d6250) | off | off | off | **on** | - |
| Build Deformables Geometry (0x1800d6390) | on | on | on | on | - |
| Pre-Settle physics objects (0x1800d64c0) | on | on | on | on | - |
| Build World Dynamic Surface Effects (0x1800d65f0) | on | **off** | on | **off** | - |
| Generate Lightmaps (Baked Lighting vf46) | on | **off** | on | **off** | - |
| Lighting Quality (0x1800d74d0, combo index) | 1 Standard | - | 2 Final | - | - |
| Lighting Resolution (0x1800d7610, findData) | 1024 | - | 2048 on a customer machine, 8192 otherwise | - | - |
| Build physics | on | on | on | off | - |
| Build vis | on | **off** | on | off | - |
| Build LOD | on | **off** | on | off | - |
| Build grid nav | on | on | on | off | - |
| Build nav | on | on | on | off | - |
| Steam Audio Reverb + Paths + Custom Data | on | **off** | on | off | - |
| Build cubemaps on load (Build Actions 0x1800d83f0) | on | off | on | off | - |
| "Settings" group (dialog+0x30) | collapse* | collapse* | collapse* | collapse* | expand |

\* `CQStylizedGroupBox::SetExpanded(false)` 0x1813082c0, skipped when dialog+0x110 is set
(`OnCollapseWidgetToggledByUser(bool)`, static metacall 0x180073fd0 id 0xd: the user opened or closed the
group by hand). Custom changes nothing and always expands the group.

Never touched by a preset: Rebake surface effects, Debug Vis Geometry, Compression, Noise Removal,
Disable lighting calculations, Deterministic Charting, Nav "Save debug stages", Steam Audio Strict Bake
Mode and Threads, Check map for problems, Load in engine, Create minimap, Set camera position, Bring
engine to front.

Initial values on first open in a process (statics are zero): preset 0 is applied by an inlined copy of
ApplySelectedPreset at the end of the dialog ctor (identical branches, from 0x1800da08b; it does not call
OnSettingsChanged, SetSession 0x1800db922 does). Controls a preset leaves alone come from the zeroed
statics or the ctor's literal: Rebake off, Noise Removal **on** (ctor always ticks it), Compression index
0 ("Enabled"), Steam Audio Strict off, Threads = `GetCPUInformation()+4` (u16) >> 1 clamped to 1..128,
Check map for problems off, **Load in engine after building off**, Bring engine to front off.

**Back to Custom.** The builders' own slots tick the Custom button (preset+0x98) with a plain
`setChecked(true)`. That does not emit `clicked()`, so nothing is re-applied:

| builder (qt_metacall) | controls that flip the preset to Custom |
|---|---|
| World 0x1800733b0 `SettingsChanged()` | Build world, Entities Only, Pre-Settle, Surface Effects, Rebake, tile mesh |
| Baked Lighting 0x1800734f0 (ids 0-2) | Generate Lightmaps, Resolution, Quality |
| Physics 0x180073620, Vis/LOD/GridNav/Nav 0x180073740 | the main checkbox |
| Steam Audio 0x180073de0 (id 0) | Reverb, Paths, Custom Data |

Compression, Noise Removal, Disable lighting calculations, Deterministic Charting, Debug Vis Geometry,
Deformables, Strict Bake Mode and Threads only signal the dialog (`MapBuilderSettingsChanged`, wired by
AddCheckBox 0x1800d4b80 / AddComboBox 0x1800d4d70) and leave the preset as it is. The World "Entities
Only" box has one more handler, the lambda 0x1800d59f0 (receiver: the preset widget): when it becomes
ticked, Nav gets `vf46(false, silent)` and OnSettingsChanged runs again.

### 1.2.2 OnSettingsChanged and the enabled-state rules [D]

`CQBuildMapDialog::OnSettingsChanged` 0x1800dc320 (static metacall id 3, the `MapBuilderSettingsChanged()`
slot) does, in this order:

1. **UpdateCommandLine** (reads the current checked *and* enabled states; then vf48 on every widget).
2. `e` = World "Entities Only" ticked. `setEnabled(!e)` on Baked Lighting, Physics, Vis and LOD;
   Grid Nav gets `vf46(!e, silent=false)` (this one changes its tick and emits); `setEnabled(!e)` on
   Steam Audio.
3. Build Actions `setEnabled(!(Valve-only widget's +0x80 ticked))`; the map-check result panel
   (dialog+0xf0) `setVisible(g_bCheckMapForProblems 0x1824c97d3)`.
4. UpdateConsoleCommandsPreview 0x1800dc8d0 ("Console Commands" box: pre-load lines, the map command,
   post-load lines, when loading in engine) and UpdateButtons 0x1800dc170.

Only Physics (0x1800d7ab0), Nav (0x1800d7e60) and Steam Audio (0x1800e2970, per checkbox) test
`isEnabled()`. World, Baked Lighting, Vis, LOD and Grid Nav test only `isChecked()`. Rules that follow
from the code, exactly as Hammer behaves:

- Entities Only does **not** remove " -vis", " -lod" or " -bakelighting ..." when those boxes are still
  ticked. It removes " -phys" and the Steam Audio switches (widgets disabled), Grid nav (unticked in
  step 2) and Nav (unticked by the lambda).
- Step 1 runs before step 2, so the line is computed with the *previous* enabled states. Clicking Full,
  Fast or Final while Only Entities (or a manual Entities Only) was active yields a line **without
  " -phys" and without the -sa\* switches**, both in the preview and in what Build launches (Build reads
  +0x118 as is at 0x1800ddde0 and passes it to vf 0x68 at 0x1800dde0c). The next settings change of
  any kind fixes it.
- CopyInPreviousBuild's "Previous build not found. Performing full build." path (0x1800ded3d) calls
  `vf46(true, silent=false)` on every widget except Baked Lighting and Steam Audio, clears Entities Only and
  runs OnSettingsChanged, so the launched line is rebuilt (same order rule) and the preset turns Custom.

CS2 specifics: the World deformables feature (mask 8 = HalfLife only) is off, so the World ctor
0x1800d5a50 hides "Build Deformables Geometry", "Build World Dynamic Surface Effects" and "Rebake ..."
(`setVisible(false)`), yet AppendCommandLine still reads them. With the presets that means Full/Final
add nothing for surface effects (ticked, Rebake off) while Fast and Only Entities add " -skipauxfiles".

Builder part of the line per preset for CS2 (World, Baked Lighting, Physics, Vis, Nav, Steam Audio;
no LOD / Grid Nav), starting from a fresh process, on a customer machine, without Hammer's
-vrad3largeblocksize / -steamaudio_gpu, `N` = Threads. A game that has LOD / Grid Nav gets " -lod" after
" -vis" and " -gridnav" before " -nav" where those presets tick them:

| preset | builder switches (CS2) |
|---|---|
| Full | ` -world -bakelighting -lightmapMaxResolution 1024 -lightmapVRadQuality 1 -phys -vis -nav -sareverb -sareverb_threads N -sapaths -sareverb_threads N -sacustomdata -sacustomdata_threads N` |
| Fast | ` -world -skipauxfiles -nolightmaps -phys -nav` |
| Final | ` -world -bakelighting -lightmapMaxResolution 2048 -lightmapVRadQuality 2 -phys -vis -nav -sareverb -sareverb_threads N -sapaths -sareverb_threads N -sacustomdata -sacustomdata_threads N` |
| Only Entities | ` -entities -skipauxfiles -nolightmaps` |

(Fast and Only Entities still get the `-nop4 -outroot` tail because World returned true. Switching from
Only Entities to another preset first gives the line without -phys and -sa\*, see above.)

### 1.3 Process, log and progress [D]

- **Child process, not in process.** `VProcessUtils002` (g_pProcessUtils 0x182737b88) vf 0x68
  `(cmdline, 0x11, nullptr)` returns an IProcess. The ResourceCompilerSystem001 interface is connected
  (0x182737c48) but the build does not use it. Flags below.
- **Polling.** OnUpdateTimer (0x1800dccb0) calls IProcess vf 0x40 (IsComplete) and vf 0x60 (stdout
  stream) -> vf 0x18 (read everything available into a CUtlString). The text goes into an accumulator at
  +0x140. Because resourcecompiler runs with `-html`, Hammer inserts with `QTextEdit::insertHtml` up to the
  last complete `<br/>` and keeps the tail for the next tick.
- **Status.** "Building %dh:%02dm:%02ds %s" with a five-frame spinner (table 0x181de4220, index +0x148
  mod 5). There is no percentage: progress is the log plus elapsed time.
- **Exit.** vf 0x70 returns the exit code. Non-zero gives "Failed - Exit Code %d"; zero calls
  OnCompileSucceeded. Abort asks "Are you sure you want to terminate mapbuilder?" [S].
- **GPU memory.** With Baked Lighting on, ReduceGpuMemory evicts Hammer's GPU resources
  (RenderDevice vf 0x520(2)) for up to 10 s until usage is under twice the budget. After the build
  (success or failure) RenderDevice vf 0x528(2) restores them (flag +0x14d). The compile's vrad3
  shares the GPU with the editor.

#### Process flags [D]

VProcessUtils002 is implemented in **tier0.dll**, not hammer.dll. Read PE-only from the install's
`game/bin/win64/tier0.dll` (file date 2026-11-12, the date of this hammer build; it is not archived in
tools/re/binaries): vtable 0x18032bdd0, vf 0x68 0x180158c30 = `StartProcess(cmd, flags, workDir)`,
which forwards to vf 0x58 0x180158f70: `new CWin32Process(cmd, flags)` (ctor 0x180157570 stores flags at
+0x18, 0x18015776a), `CreatePipes` 0x1801580d0, `Start` 0x180158610 (CreateProcessA via 0x180158380).

| bit | effect (tier0 code) |
|---|---|
| 0x001 | create the std pipes: stdin and stdout, stderr as the next three rows say (0x1801581ed) |
| 0x002 | keep a console; without it the creation flags get DETACHED_PROCESS (`~(flags*4) & 8`, 0x180158721) |
| 0x004 | separate stderr pipe; without 0x004 and 0x800, stderr is a duplicate of stdout's write end (0x1801582bf) |
| 0x010 | pipe buffer size 32 MiB (`(flags & 0x10) << 21` as CreatePipe nSize, 0x1801581f6) |
| 0x020 | inherit only the std handles (PROC_THREAD_ATTRIBUTE_HANDLE_LIST + EXTENDED_STARTUPINFO_PRESENT); without it bInheritHandles = TRUE for every inheritable handle |
| 0x040 / 0x080 | debugger launch: the command becomes `"%s %s -nominidumps"` with `-attachtodebugger` (0x40) or `-breakimmediately` (0x80) |
| 0x100 | kill-on-close job: created CREATE_SUSPENDED (plus CREATE_BREAKAWAY_FROM_JOB before Windows 8), AssignProcessToJobObject(kill job), ResumeThread ("Could not hand the child process off to the kill job") |
| 0x200 | CREATE_NO_WINDOW |
| 0x400 | DEBUG_ONLY_THIS_PROCESS |
| 0x800 | no stdout pipe |
| 0x1000 | no stderr pipe |

So the map build's **0x11** = stdin + stdout pipes with 32 MiB buffers, stderr merged into stdout,
DETACHED_PROCESS, all inheritable handles inherited, no kill job (resourcecompiler keeps running if
Hammer dies). Other callers in hammer.dll: the vrad3 ray-tracing probe 0x111 (adds the kill job; passes a
working directory), `p4 fstat -Op` (CAsyncP4FileInfo 0x18021ed50) 0x15 (separate stderr),
CDataModel::Unserialize 0x1805c3fec 0x11.

IProcess slots used by Hammer: 0x30 release, 0x38 terminate (KillProcess 0x1800dcb40 calls it when not
complete), 0x40 IsComplete, 0x60 stdout reader, 0x68 stderr reader (CAsyncP4OpBase::Poll 0x18021f700),
0x70 exit code. Reader slots: 0x08 bytes available, 0x10 read into a CUtlBuffer, 0x18 read into a
CUtlString.

### 1.4 Incremental build and copying the result [D]

- `-fshallow` plus CopyInPreviousBuild: the existing `<game>/maps/<map>.vpk`
  (GetGameVpkPath 0x1800e1ab0, from GAMEROOT) is copied to the temp outroot first, so resourcecompiler
  rebuilds only what its switches select. "Previous build not found. Performing full build." when there
  is none. A read-only vpk or a failed copy aborts the build.
- After success, the vpk may be mounted by the running game: filesystem vf 0x2d8 (file in use). Hammer
  sends `disconnect` (or `map_enable_portrait_worlds 0` for portrait-world maps) through
  `ToolService_001` vf 0xb8, which executes an engine console command, and waits on the timer
  ("Still waiting for VPK to be unmounted").
- CopyOutCompiledMap copies temp -> game dir (with p4 checkout through VP4003 vf 0x118 when enabled). It
  first calls ResourceSystem vf 0x70 twice (0x1800df640's first two calls): resourcesystem 0x18001b970 =
  CResourceSystem::FrameUpdate 0x18001ba40(budget 10,000,000, 0, 1), two whole resource frames before the copy [D].

### 1.5 Launch in game ("Load in engine after building") [D]

Hammer does not start a process here. The game is the same process: Hammer is a tool inside the engine
(`cs2.exe -tools`), and it reaches the engine through `ToolService_001` (vf 0xb8 = execute command)
and `EngineServiceMgr001` (vf 0x90 = engine window for "Bring engine to front").
LoadMapInEngine (0x1800e15a0) runs, in order:

1. pre-load commands (BuildPreLoadCommands 0x1800e0390; Dota's `dota_add_map_override`);
2. the map command, from BuildMapCommand 0x1800dfff0:
   - `map <mapname>` when the vmap is not in an addon (no CONTENTROOT-relative addon);
   - otherwise `<AddonMapCommand> <addon> <mapname>`, with the addon left out when
     `AddonMapCommandIsAddonImplied` is set. CS2's gameinfo has `"AddonMapCommand" "map_workshop"` and
     no IsAddonImplied, so a CS2 addon map launches with `map_workshop <addon> <map>`. The values come
     from HammerGameSettings_LoadFromGameInfo 0x18097cb70 (gameinfo `Hammer` block merged with
     `scripts/hammerinfo.txt`; +0x870 / +0x974);
   - `map_enable_portrait_worlds 1 ; ` first for portrait-world maps;
3. post-load commands queued on the session (+0x228) for after the load: `buildcubemaps`,
   `buildsparseshadowtree`, `minimap_create`, then the Console Commands box split on `;`
   (BuildPostLoadCommands 0x1800e0570).

`-insecure` and `-tools` are not added by Hammer. They belong to how the tools process was started.
The post-load queue (+0x228/+0x230) is sent later by `CHammerEditorSession::Think`, see 1.6.

Who calls it, and the usage-type rules [D 2026-12-16]:
- **ShouldLoadInEngine 0x1800e14f0**: true when the world's map usage type (0x18092d680) is 1 (background) or 3
  (minigame); otherwise the "Load in engine after building" box (Build Actions +0x88). It gates the Console Commands
  preview (0x1800dc8d0), Build's empty-line path ("Compile skipped." → LoadMapInEngine(1)) and CopyOutCompiledMap.
- **Run ( Skip Build )** is moc slot 6 of qt_static_metacall 0x180073fd0 = `LoadMapInEngine(false)`: no "Compile
  skipped." and no ShouldLoadInEngine test.
- **BuildMapCommand(postBuild, out)**: nothing without the map path (+0x120); usage 1 / 3 set `out` to
  `map_enable_portrait_worlds 1`; any usage ≠ 0 stops there unless postBuild and both "Load in engine" and "Build
  cubemaps on load" (+0x90) are ticked; then ` ; ` (when out is not empty) and the map command.
- **BuildPostLoadCommands(postBuild)**: buildcubemaps / buildsparseshadowtree only with postBuild; usage ≠ 0 returns
  after them. LoadMapInEngine sends the map command only when it is not empty, and queues the post-load commands
  only then.
Port: `features/build-map/build-console-commands.ts` (`shouldLoadInEngine`, `buildMapCommand`, `postLoadCommands`,
`consolePreview`), `build-run.ts`, `hooks/use-build-runner.ts` (I_CLOSED_G22_CORE.md §6).

### 1.6 LoadMapInEngine / ReloadMapInEngine session commands [D]

`HammerEditorSession/LoadMapInEngine` and `/ReloadMapInEngine` are registered in 0x18012df80
(0x180132511 / 0x180132549) through 0x180151570, which stores `{pmf 0x1801496c0, bool}` in the command's
+0x180 execute slot: LoadMapInEngine binds `false`, ReloadMapInEngine `true`. 0x1801496c0 is a single
`jmp` to `CHammerEditorSession::LoadMapInEngine(bool bReload)` 0x180149110. (bindings.json / the merged
names call 0x1801496c0 `Cmd_ReorientCameraToWorld_etc`; ReorientCameraToWorld is 0x18014c7f0.)

1. `g_pSource2EngineToServer` (Source2EngineToServer001, 0x182737e40) null -> message
   "Can't load map in engine because the server is not available." (level 4), return false.
2. `name` = GetEngineMapName 0x180148d10: the vmap path relative to `CONTENT` (filesystem vf 0x210), or
   the string of the first node in the document's +0x88 list that passes 0x180972180; extension
   stripped, slashes `\`, lowercased, and everything up to and including the first `maps\` removed.
3. `"maps\" + name + ".vpk"` resolved in path ID `GAME` (filesystem vf 0x148) must exist (vf 0xa8),
   else "Cannot load map %s, the compiled map does not exist." and return false. Nothing is compiled.
4. Only when `bReload` is false: if IsMapLoadedInEngine 0x180149050 (session state +0x240 == 2 and the
   engine's current map, ToolService vf 0xc0 with slashes fixed, equals `name` case-insensitively) ->
   return true and send nothing. **This check is the only difference between Load and Reload.**
5. `ToolService vf 0x108()` (the engine-side tools game interface; the same object the entity picker
   traces with vf 0x18, and that CVpkFileSyncCallbacks 0x1801644c0 calls vf 0x80 on after filesystem
   vf 0x2d0 when a vpk is in use) -> `vf 0x48(name, 0)`.
   This is a direct interface call with the bare map name. No console command, no `map` /
   `map_workshop` prefix, no pre-load commands, no portrait-worlds prefix.
6. SetEngineMapState(1) 0x180149370 ("loading"): invalidates every view (+0x498 -> 0x1814204f0),
   notifies the session listeners (+0xb8, +0xb0).

Then `CHammerEditorSession::Think` 0x180149490 (every frame, every session, from AppRunFrame):

- engine map (ToolService vf 0xc0) empty -> state 0, unless state is 1;
- engine map == session map, state != 2, ToolService vf 0x208 (game world) non-null and vf 0x200 true ->
  state 2, then every string in the session queue +0x228/+0x230 goes to ToolService vf 0xb8 (console
  command) in queue order and the queue is cleared. This is where the Build dialog's post-load commands
  (`buildcubemaps`, `buildsparseshadowtree`, `minimap_create`, Console Commands box) are sent;
- engine map is another map -> state 3, unless state is 1;
- state 2 reached with app +0x2c1 and 0x1824c948a set -> `gameui_activate` (in SetEngineMapState);
- while state is 1 every view is invalidated each frame.

The engine-side meaning of `vf 0x48(name, 0)` (how the game unloads and reloads, what the 0 is) is in
engine2.dll, which is not part of this study (see 6, Not resolved).

**Hot reload.** A compiled map reaches the game only by copying the vpk over (after `disconnect`
unmounts it) and issuing the map command again. There is no in-place patching of a running map.
Live editing in game goes through the separate tools-mode entity sync (not covered here).

---

## 2. In-editor baking (what runs inside hammer.dll)

| feature | where | runs in | evidence |
|---|---|---|---|
| Preview lighting bake (BakeAllLighting / BakeLightingOnSelection) | CHammerEditorSession::Cmd_BakeAllLighting_etc 0x180144a40 -> HammerBake_BakePreviewLighting 0x180143e70 | **in process, GPU**: Vrad3_001 (g_pVrad3 0x182737df0, the vrad3 library) vf 0x60 returns a builder; geometry is added (vf 8) from a dedicated 0x1ac0-byte CMapView, built against a SceneSystem world "Preview Lighting Build World"; needs RenderDevice vf 0x620 (ray tracing), "Must run with -gpuraytracing to bake preview lighting." | [D] |
| Baked shadow slot assignment | same function, "Compute Baked Shadow Slots" -> CComputeBakedShadowAssignment::IncrementalUpdate 0x180a3db00 | in process, CPU | [D] |
| Cubemaps / distance fields | HammerBake_BakeCubemapsAndDistanceFields 0x1800aa9c0 -> Step_CreatingDistanceField 0x1800a8040, Step_CompilingCubeMaps 0x1800ac3c0 | capture on the GPU in process (CMapViewMgr::RenderCubemapToTexture 0x180183a70, `buildcubemaps_scratch.vtex`); distance field on the CPU with **Embree** (DistanceField_BuildEmbree 0x180c85290, EmbreeScene_Init 0x180d6d2d0, 7x7 stratified hemisphere rays per cell 0x180c859c0); then the results are **compiled by a child resourcecompiler** (HammerBake_CompileResource(s)Sync 0x1807d4150 / 0x1807d43c0: `resourcecompiler -nop4 -vulkan -i <files> [-retail]`, run and wait through VProcessUtils vf 0x78, with `DISABLE_VK_LAYER_VALVE_steam_fossilize_1`) | [D] |
| Vertex lighting KD tree | Step_BuildingVertexLightingKDTree 0x1808a9360 | in process + resourcecompiler (it calls 0x1807d43c0) | [D] (call) |
| Bake output | HammerBake_WriteBakeResourcesPackage 0x1808a7440 | writes a CPackedStore vpk of bake resources next to the vmap (p4 add/edit) | [D] |
| Cleanup | CHammerEditorSession::CleanupUnusedBakeResources 0x1801458d0 | after every bake: unreferenced `cubemaptexture` (env_cubemap*, env_combined_light_probe_volume) and `lightprobetexture` (env_light_probe_volume*, func_combined_light_probe_volume) files | [D] |
| Rtx viewport modes (Path Tracing / Preview Lighting / Visualization) | CQHammerPaneContainer::Cmd_Rtx_Path_Tracing_etc 0x1801ec3a0, CRtxSampledRenderer::Render 0x1807d0930 | in process, GPU ray tracing every frame (progressive samples), rebuilding the RT world when dirty ("Ray trace world build failed; skipping rendering") | [D] |
| Bake helpers in the viewport | CBakeResourceHelper (vf2 0x1807d4d07 feeds `is_selected_in_hammer`, `show_lpv_sample_grid`, `box_mins/maxs`), CBakeSkyLightHelper, CBakeAmbientOcclusionHelper | in process (CBaseHelper renderables) | [D] / RTTI |
| Steam Audio | `steamaudiobaking.cpp` + session commands, SteamAudio001 (g_pSteamAudio 0x182737d18) | no in-editor bake: "Bake Data" only opens the Build Map dialog; in process are probe placement, OBJ export, scene preview and loading the baked data back from the vpk (2.1); the bake itself is resourcecompiler's `-sareverb/-sapaths/-sacustomdata` | [D] |
| Vertex AO painting | CToolPainting::Cmd_BakeAmbientOcclusion 0x180351f00 | in process | binding |

Tuning convars (ConVarInit_* in manual_build.json): `hammer_bake_light_bake_cubemaps`,
`..._bake_light_probe_volumes`, `..._bake_vertex_lighting`, `..._samples_per_triangle_min/max/error`,
`..._sample_smoothing`, `..._triangle_batch_size`, `..._debug_path_trace_scene_info_from_build`,
`hammer_test_bake_preview_lighting`, `hammer_test_turn_on_gpu_preview_lighting`,
`hammer_test_turn_on_gpu_raytracing`. A TestScriptMgr hook fires `Hammer_Baked_Preview_Lighting` after
each bake.

So the only part of the shipped lighting that comes from the editor is what the compile's
`-bakelighting` (vrad3 inside resourcecompiler) produces. Hammer's preview bake gives the same kind of
data (lightmaps / probes / cubemaps) for the editor, through the same vrad3 code, from inside the process.

### 2.1 Steam Audio in the editor [D]

Every command first checks `HammerGameSettings_IsSteamAudioEnabled` 0x18097c8c0 (gs+0x9c6, gameinfo
`Hammer/SteamAudioEnabled`, "1" in CS2) and most need g_pSteamAudio and an open map (+0x138).

| command | address | inputs | invokes | output |
|---|---|---|---|---|
| SteamAudioBakeData | 0x18014ed30 | - | `CQBuildMapDialog::ShowSingleton` | opens the Build Map dialog; the bake is the compile's Steam Audio switches (1.2) |
| SteamAudioGenerateProbes | 0x18014eac0 -> 0x1802bf950 | the selected entity, which must be a `CSteamAudioProbeGenerationVolume` (vf 0x770 IsA); its box (0x180b07450) and two spacing/height values (0x180a81150, 0x180b073c0); the world geometry | SteamAudio_BuildSceneDesc 0x1802bf820; needs more than 2 triangles; SteamAudio001 vf 0x70(desc, 0, 0) -> scene; scene vf 0x30(box, {params}, outPositions, outValues, 0, ctx 0x1802bfd80); optional clears 0x180b0c300 / 0x180b0c8f0 by volume flags 0x180b073a0 / 0x180b073b0; scene released with SteamAudio001 vf 0x90 | one probe entity per point (class from world+0x58, created at steamaudiobaking.cpp line 299), placed with vf 0x88(position), key hash value set with 0x180b0d5e0, inserted under the volume; undo "Generate probes" |
| SteamAudioGenerateSingleProbe | 0x18014eb10 | the active view: 2D views (+0x84 < 3) the point under the view centre (0x180170f00), 3D views vf 0x58; then plus 8 x the camera vector from 0x1814223b0 | entity create (line 0x144, the code at 0x18014eb5f) | one probe entity; key hash 0x429d7af6; undo "Create probe" |
| SteamAudioCreateProbeGenerationVolume | 0x18014ed70 | world bounds (0x1802c0360) | entity create (line 0xc2) | volume centred on the bounds with the bounds' size (key 0x181e2bc30); undo "Create probe generation volume" |
| SteamAudioCreateProbeExclusionVolume | 0x18014ef50 | - | entity create (line 0xdc) | exclusion volume; undo "Create probe exclusion volume" |
| SteamAudioExportSceneAsOBJ | 0x18014e860 | map base name -> path prompt 0x1802bfd90; world geometry | SteamAudio_BuildSceneDesc; SteamAudio001 vf 0x68() -> writer; writer vf 0x28(desc, utf8 path); release vf 0x90 | an OBJ file at the chosen path |
| SteamAudioPreviewScene | 0x18014c880 | toggles a Hammer setting (0x180847ab0 / 0x18084bf20) | on: SteamAudio_BuildSceneDesc, SteamAudio001 vf 0x68 -> vf 0x18(desc, out arrays) and vf 0x1d8 per material; off: removes the `CSteamAudioData` preview nodes | in-editor preview nodes only, nothing on disk |
| SteamAudioVisualizeImportedProbes | 0x18014dd00 | the loaded vmap's file name with the extension replaced by `.vpk` ("No map from disk loaded in Hammer" otherwise) | QProgressDialog "Loading baked Steam Audio data..."; SteamAudio001 vf 0x188 -> loader vf 0x10(path); `CSteamAudioProbeDataSource` + `BufferedImpulseResponse_t` (vf 0x178 twice); "Creating reverb probes..." | `CSteamAudioImportedProbeBoxNode` nodes showing the baked probes; reads only |

So the editor writes probes and volumes into the vmap (as entities, undoable) and can export or preview
the acoustic scene; the reverb / pathing / custom data are computed only by resourcecompiler from the
`-sareverb -sapaths -sacustomdata` switches and land in the compiled map vpk, which VisualizeImportedProbes
reads back. How SteamAudio001 resolves the `.vpk` path it is given (vmap folder vs. game search path) is
inside the SteamAudio system, not hammer.dll.

---

## 3. Rendering integration

### 3.1 Objects

- **Scene graph.** Hammer statically links the toolscene library (`src\tools\toolscene\*.cpp`):
  `CToolScene` (vtable 0x181a41210), `CToolSceneNode`/`Group`, `CToolSceneGrid` (+ `CToolSceneGridObject`
  / `CToolGridObjectDesc`, `materials/tools/grid.vmat`), `CToolSceneModel(Instance)`, `CToolSceneLight`,
  `CToolSceneSky`, `CToolSceneText`, `CToolSceneMaterialPreview` (IToolsResourceListener),
  `CToolScenePointCloud`, `CLightingControlRig` (`toolscenelightrigs.vdata`). The factory comes from
  `ToolSceneNodeFactory_001` (g_pToolSceneNodeFactory 0x182737b98).
- **Map nodes -> scene objects.** Map nodes own `IToolSceneObjectContainer`s: `CMeshSceneObjectContainer`,
  `CModelInstanceSceneObjectContainer`, `CLightSceneObjectContainer`, `CSimpleSceneObjectContainer`,
  `CGridSceneObject`, `CGrassTileSceneObjectContainer`. Helpers (`CBaseHelper` + `IToolRenderCallbacks`,
  about 90 classes: CModelHelper, CLightHelper, CCubemapHelper, gizmo helpers ...) draw immediate-mode
  geometry through `CToolRenderContext` (Push/PopRenderMode, Push/PopTransform at 0x18141e5b0..0x18141ea20
  [S]) into `CVertexListSceneObject` / `CTextSceneObject` with the tool materials in
  `ToolMaterials_GetTable` 0x18143dd30 (wireframe_vertex_color, fill_vertex_color, selection_overlay,
  handle_*, grid).
- **Change-driven updates.** Edits mark `CRenderableBinding`s dirty. Before a frame,
  `CToolScene::UpdateDirtySceneObjects` (0x181444740) runs a `CParallelProcessor<CRenderableBinding*,
  CMemberFuncJobItemProcessor<..., CRenderableUpdater>>` job named "UpdateDirtySceneObjects"
  (worker 0x181443ef0 hands out batches with an atomic cursor) over only the dirty bindings. Procedural
  regeneration uses `IProceduralUpdateJob`s (CMapSmartPropUpdateJob, CStaticOverlayInstanceUpdateJob,
  CTerrainWorldHeightUpdateJob, CMapCableRaytraceEnvironmentUpdateJob).
- **Render layers.** `CToolScene::CreateSceneLayers` 0x181442fc0 makes the SceneSystem layer groups
  "%s SceneWorld AllViews / AllViewsDirectLight / AllViewsIndirectLight / AllViewsParticles". The tools
  passes are named layers hashed with MurmurHash2 (ToolsRenderLayer_GetHash 0x1814453b0):
  Tools_Unlit_Wireframe/Translucent/PostTranslucent/OpaqueNOZ/TranslucentNOZ/PreOverlay/Overlay0-3,
  Tools_ScreenSpace(_Overlay).

### 3.2 Per-frame viewport path [D]

The frame is driven by Hammer's own tool frame, not by Qt paint events. Order as read in the decompiles:

```
CBaseEditorApp::ToolRunFrame 0x181484900 -> CHammerApp::AppRunFrame 0x180127050
  1 fps counter (+0x29c..+0x2a8, recomputed every 1000 ms)
  2 main window frame 0x1801d63d0
  3 CHammerEditorSession::Think 0x180149490 for every open session   (engine map state, post-load queue; 1.6)
  4 active session, only if the main window is active (0x1814941a0) or the session is forced (+0x2b0):
      0x1808788d0(document)
      CHammerEditorSession::FrameUpdate 0x180137d10
        a CBindableCamera::Think (view+0x500) for every view; view+0xd7 -> view+0x60 vf 0x30
        b CMapDoc::FrameUpdate 0x180883e60(time, "a 3D view is being navigated", 1)
            (document jobs, "Async Simulate Particles")
        c CMapViewMgr::UpdateBakedShadowAssignment 0x1801834b0 (incremental CComputeBakedShadowAssignment)
        d 0x180148360 (session UI refresh)
        e audio listener helper +0x248 when setting 0x180847850 is on (fed the active camera)
        f active tool vf 0xe8 (OnFrame)
        g +0x1b0 set -> 0x180148530
      CMapViewMgr::PaintViews 0x180183720(viewMgr, flag 0x18273899c)
        a view "needs paint" when visible (+0xd8), non-zero size, and (its tool scene is dirty 0x181442450,
        or +0x512, or +0xa0 is set). Without the flag: the focus view (+0x38) first if it needs paint, then
        every other view with +0xa0 set. Otherwise (flag set, or no focus view needing paint): every visible
        sized view that is 3D (+0x84 > 2) or needs paint, stopping after a view with +0xd6 set. (Between
        the two, a pending one-shot view +0x30 is painted once when 0x18016ef40 allows, flag +0x28.)
        => 3D views repaint every frame, 2D views only when dirty.
        CMapViewMgr::PaintView 0x180183990 (re-entrancy guard app+0x2b8), per view:
          CMapViewMgr::RenderView 0x180184810   (formerly named CreateViewRenderPipeline; it runs on every paint)
             1 SceneSystem vf 0xd0 WaitForRenderingToComplete
             2 "HammerViewportFont%i" (Courier New) recreated when the viewport font size changed
             3 view prep: 0x1814437e0 (tool scene), 0x18017a8e0 when +0x84 > 2, 0x180a9c590 when +0x4f8
             4 tool-scene dirty update 0x1814424f0 -> 0x1814448c0 -> CToolScene::UpdateDirtySceneObjects
             5 SceneSystem vf 0xa0 BeginRenderingViews(g_pRenderDevice, 1)
             6 SceneSystem vf 0xa8 AddView("hammer %llx", key from vf 0x2f8, ...) = main SceneView;
               vf 0x280(OpaqueFade && DitheredLOD from gameinfo); 3D views copy the camera block;
               layer groups added with view vf 0x80, chosen by view type +0x84 and render mode +0x88
               (document tool-scene groups 0x181442430 for modes {3,5,6,7,9}, 0x181442440 for {4,6,7} and
               mode 9 with +0x90 == 2, 0x181442410 for an idle 3D view with +0xc9; the view's own group
               0x181442420(view+0x4b0); the game world (ToolService vf 0x208) for type 4, else the view
               world's group; the document's lighting worlds doc+0x6b8 (0x180a26310))
             7 optional (0x18677ac68+0x58): doc+0x70 vf 0x238(view, -1.0)
             8 SceneSystem vf 0xa8 AddView("Hammer Screen Space View %p")
             9 CMapView::SetupRenderLayers 0x180173d60 (Hammer's layers, below)
            10 readback only: "readbackcolor" target + "MSAA Resolve"; view vf 0x160(output)
            11 ToolService vf 0x1d8; SceneSystem vf 0xc8 FinishRenderingViews(FLT_MAX) (scenesystem's own
               UpdateDirtyObjects runs in here); SceneSystem vf 0xd0 Wait; ToolService vf 0x1e0
               (inside stall scope "Creating Ray Trace Pipelines", 5000 ms)
            12 EventRenderingFinished_t{view} through the document's event dispatcher 0x180185880
               (call at 0x180185162, skipped while the dispatcher is suspended, +0x50 > 0)
          RenderDevice vf 0x80 present(view swap chain); view+0xb4 = Plat_MSTime(); 0x181442460(view+0x4b0);
          RenderDevice vf 0x640 when view+0xd5 (then cleared)
  5 deferred prefab saves (+0x250)
  6 0x18089c270

CMapView::SetupRenderLayers 0x180173d60 (11 KB): the engine's world pipeline plus Hammer's layers
    SelectionStencil / PrefabSelectionStencil / ActiveInstanceStencil / HighlightStencil (stencil
    writes), SelectionOutline (materials/tools/selection_outline.vmat, selection_stencil_copy.vmat),
    Copy*StencilTo{Red,Green,Blue,Alpha}, Selection/Prefab/ActiveInstance/Highlight OverlayLayer,
    Wireframe Opaque/Translucent/Decal/Reflective, FullBright / HighContrast, TraceRays,
    GpuCullToolsSelection, DebugRender, BackBufferBlit -> outputcolor
Other RenderView callers: CMapViewMgr::RenderViewToTexture 0x1801846b0 (readback + RenderDevice vf 0x250
    copy), RenderCubemapToTexture 0x180183a70 (call at 0x180183e9c).
Rtx modes: CRtxSampledRenderer (IProceduralLayerRenderer) replaces the lit pass with GPU path tracing
picking: CMapView::PickObjectsAtPoint 0x18016f600 / PickObjectAtPoint 0x18016fc20 (render-id
    neighbourhood query), GetViewProperty 0x18016e4f0 ('tagvis', 'viewport')
```

SceneSystem slot names are from `scenesystem_20261112.dll`, CSceneSystem vtable 0x1805f17b0 (the offset-0
one): 0xa0 0x1800e9cb0 ("Begin has already been called without an intervening render"), 0xa8 0x1800eae80
(allocates a "SceneView"), 0xc8 0x1800fc550 ("FinishRenderingViews has been called without a call to
begin!!!", then "UpdateDirtyObjects"), 0xd0 0x1800fd8a0 ("WaitForRenderingToComplete"), 0x2f8 0x1800fe6f0
(CRC64 of its argument: the view key). So per view the order is: wait for the previous frame, Hammer's
tool-scene dirty bindings, begin, build the views and layers (main view, screen-space view, Hammer
layers), finish (scenesystem's dirty objects, then the render), wait, event, present. The order of the
passes *inside* FinishRenderingViews is scenesystem's (the layer order SetupRenderLayers registers).

The preview widgets (`CQToolSceneWidget`, `toolscene/qtoolscenewidget.cpp`) use `CToolScene::RenderToScratchTargets`
0x18145ad70 (scratchColor/scratchDepth through SceneUtils vf 0xd0) and show "%.2f FPS (%.2fms%s)",
`toolscenevismodes.txt` / `gpupreviewlightingvismodes.txt` (Tools Vis modes) and Render Options
(wireframe, grid, skybox, shadows, light rig).

The map itself is drawn by the **engine's** renderer: SceneSystem_002, WorldRendererMgr001,
MaterialSystem2, RenderDevice003 (Vulkan/DX). Hammer adds the editor layers and the tool scene objects.
Editing mesh geometry turns into render meshes in hammer's mesh code (see docs/re/MESH.md), uploaded as
CRenderMesh / SceneSystem objects. Static overlays use `materials/tools/static_overlay_*.vmat`.

### 3.3 The grid [D]

Read in build 20261112 (the Ghidra project) and mapped to 20261124 by byte match; the addresses
below are 20261124. The shader was read back from `core/shaders_vulkan_dir.vpk`
(`tools_grid_vulkan_50_{vs,ps}.vcs`, SPIR-V → GLSL with VRF's SpirvCross reflection).

**Who draws it.** Every CMapView owns a `CGridSceneObject` (view+0x4f8; created by
`CGridSceneObjectDescriptor` 0x180a9a7e0 into scene layer "HammerGrid"). `CMapView::UpdateGridDesc`
0x180171b90 fills a 0xa0-byte descriptor (defaults: `GridDesc_Init` 0x180a9a940) and passes it to
`CGridSceneObject::SetDesc` 0x180a9c2a0. ShowGrid2D (settings+0x96) and ShowGrid3D (+0x104), both on
by default, set the object's hidden flag (0x180177320).

**Analytic or lines.** `CGridSceneObject::Update` 0x180a9c590 uses the analytic shader when gameinfo
`Hammer/UseAnalyticGrid` (default 1) and the convar `hammer_analytic_grid` (0x180055a40, default 1) are
both set and the descriptor's 2D flag (+0x6c) is clear. 2D views set that flag, so **3D views use the
analytic shader and 2D views use lines**. `hammer_analytic_grid_transparent` (0x180055ae0, default 1)
selects the translucent material (D_TRANSLUCENT).

**Colours.** SetViewType calls `CMapView::UpdateGridColors` 0x180178780 with the WhiteOnBlack flag.
It copies the active colour table (settings+0x120, defaults from `HammerSettings_SetDefaultColors`
0x180847d50) into the view. Each entry whose `ScaleGrid*` flag is set goes through
`Color_ScaleByIntensity` 0x18016b450: `f = whiteOnBlack ? I : 100 − I`, clamped to 0..100, then
`rgb = min(255, trunc(c·f/100))`. I is GridIntensity: 2D (+0x8c) or 3D (+0xe4), both default 30.

| view field | table entry | default (WhiteOnBlack) | scaling | result at I = 30 |
|---|---|---|---|---|
| +0x68 | Grid | (255,255,255) | ScaleGrid on, I | (76,76,76) |
| +0x6c | GridFractional | (200,200,200) | ScaleGrid on, I | (60,60,60) |
| +0x70 | Grid1024 | (100,50,5) | ScaleGrid1024 off | (100,50,5) |
| +0x74 | Grid10 | (255,255,255) | ScaleGrid10 on, trunc(1.5·I) | (114,114,114) |
| +0x78 | GridDot | (255,255,255) | ScaleGridDot on, I + 20 | (127,127,127) |
| +0x7c | Grid0 | (0,100,100) | ScaleGrid0 off | (0,100,100) |

With WhiteOnBlack off (black on white) the defaults change: Background (255,255,255), Grid
(50,50,50), GridFractional (128,128,128), GridDot and Grid10 (40,40,40), Grid1024 (200,100,10). With
the default work plane (session+0xd80 set), the descriptor uses: +0x68 for whole-unit lines, +0x6c for
fractional lines, +0x7c for the origin lines, +0x74 for the 64-unit and GridHighSpec lines, and +0x70
for the 1024-unit lines.

**View options** (`CHammerSettings` loader 0x180848e20, "2D Views" / "3D Views"):

| option | offset | default |
|---|---|---|
| WhiteOnBlack | +0x7e | 1 |
| GridHigh1024 | +0x7f | 1 |
| GridHigh10 (the GridHighSpec·grid highlight) | +0x80 | 1 |
| HideSmallGrid | +0x81 | 1 |
| Gridhigh64 | +0x85 | 0 |
| GridHighSpec | +0x90 | 8 |
| SelectionOverlayAlpha_2 | +0xfc | 0.18 |
| DrawMeshEdges | +0x105 | 0 |

`Hammer/GridDisplayExtent` (read at 0x18097d600) defaults to tier0's `g_flConfigMaxCoord`, 16384.
CS2's gameinfo does not set it.

**2D views (lines).**
- Spacing: g starts at the grid size and doubles while `pixelsPerUnit·g < 2`.
- Whole-unit lines are drawn only when `pixelsPerUnit·g ≥ 4` or HideSmallGrid is off.
- Extents (`CMapView::GetGridExtents2D` 0x1801717f0): the four view corners are snapped to the grid
  (`floor(p/g + 0.5)·g`). The integer extents are `floor(min) − max(1, (int)g)` and
  `floor(max) + max(1, (int)g)`, clamped to ±GridDisplayExtent.
- `CGridSceneObject::UpdateVertices` 0x180a9ae50 walks x = min..max in steps of g, first the lines of
  constant u, then those of constant v. Each line takes the first colour that applies:
  1. x = 0: origin colour;
  2. GridHigh1024 and `|fmod(x, 1024)| < 0.001`: 1024 colour;
  3. Gridhigh64 and fmod 64: 64 colour;
  4. GridHighSpec: spec = GridHighSpec·g > 0 and fmod spec: spec colour;
  5. `floor(x) ≠ x`: fractional colour (always on in 2D);
  6. otherwise the whole-unit colour, if whole-unit lines are drawn.
- The plane sits 0.95 of the camera depth range away, behind the scene.

**3D views (analytic).**
- One quad (6 vertices of a unit square) is spread over ±GridDisplayExtent on the work plane (origin
  and axes at session+0xda8 / +0xdb4 / +0xdc0).
- There are no fractional lines. The highlight flags keep `GridDesc_Init`'s values (64 and 1024 on,
  spec off), whatever the 2D options say.
- `CGridSceneObject::Draw` 0x180a9b770 sets the shader constants:
  - g_vGridAxis0/1/2 (axes and origin) and g_vGridMin/Max;
  - `g_fGridSpacing = max(1, g)` without fractional lines, and `g_fInvGridSpacing`;
  - g_vSmallGridColor (times the whole-unit flag), g_vFractionalGridColor, g_v64InchHighlightColor,
    g_v1024InchHighlightColor and g_vOriginColor;
  - `g_n64InchMask = 0x3f` and `g_n1024InchMask = 0x3ff` (0x7fffffff when off);
  - D_SHOW_FRACTIONAL_GRID.
- The pixel shader takes 3×3 samples per pixel at NDC offsets (−0.25, 0, 0.25) × invViewportSize.
  For each sample:
  1. the ray through the sample hits the grid plane;
  2. `g = (dot(axis0, hit), dot(axis1, hit)) · invSpacing`;
  3. coverage per axis is `1 − saturate(|g − round(g)| / (fwidth(gridCoords) · 0.7 · invSpacing))`,
     and the axis with the larger coverage wins;
  4. the colour is the small colour, or `mix(small, 64-colour, 1 − saturate((fwidth − 12)/12))` when
     `(int(line) & mask64) == 0`. The 1024 colour wins when `& mask1024 == 0`, the origin colour at
     0, and the fractional colour off whole units (fractional variant only).
- The output is the mean colour, with its alpha multiplied by the mean coverage. **There is no
  distance fade**: far lines thin out only through coverage.

Port: `web/src/lib/grid/*` (descriptor, colours, lines), `web/src/config/hammer-colors.ts`
(tables), `web/src/features/viewport/grid-shader.ts` (shader), `AnalyticGrid.tsx`, `LineGrid.tsx`.

### 3.4 Map meshes [D unless marked]

- **Faces** are drawn by the engine with the face materials (§3.1). Corner texture coordinates are
  stored per face-vertex ("texcoord:0"). On the installed template map they satisfy
  `u = (dot(p_world, U)/su + U.w)/texWidth`, up to a whole-tile shift per face. This was checked on
  all 112 faces of 15 meshes of template_defuse.vmap; a corner's face-vertex row is its half-edge's.
- New faces use world alignment and `GetDefaultTextureScale` 0x18097c310, which returns gameinfo
  `DefaultTextureScale` (loader default 0.25; **CS2 sets 0.125**). A 512-texel texture therefore
  repeats every 64 units.
  The browser's vmap writer (`web/src/lib/vmap/polygon-mesh-writer.ts`) writes textureScale 0.125,
  world-aligned axes with no offset, and the corner UVs (the stored ones, or this default mapping).
- **Edges** (`CMapMeshBase::RenderTools` 0x1808eda70, tools pass 5):
  - 2D views draw every edge in `CMapNode::Get2DWireColor` 0x180865590: (220,220,220), or
    SelectionWireframe (80,200,255) when selected (node+0x1f0), or (100,100,100) when the node is
    not selectable (+0x371 clear).
  - 3D views draw no edges unless byte 5 of the view's 'viewport' property is set (CMapView+0xd1 =
    DrawMeshEdges, default off); then they are black at alpha 0x30. The other 3D branches depend on
    render flags (+0x3908) and node flags (+0x380). +0x3908 is never set [D 2026-12-11: a scan of every
    instruction in hammer.dll finds no store to [reg+0x3908]; its only accesses are RenderTools' reads at
    0x1808edc10 / 0x1808edd1b / 0x1808ede97 and three `lea`s whose pointer is only tested (0x1808ededa, 0x1808edef6)].
    +0x380 is not constructor-only (correction): CMapNode::vf199 0x180854ba0 stores it and recurses into the
    children (slot 199) and the +0x188 list (slot 17); CObjectSelectionSet vf94 0x180936de2 / vf82 0x1809381a0 pass
    the set's +0xcc (ctor 0x180932db0: 0) to its members, CMapTileMesh::vf199 0x1809fc8d0 forwards it. RenderTools
    tests bit 4 (0x1808edb44) and bit 2 (0x1808edd31), and neither is ever set: every caller of vf199 but Dota's tile
    instance set passes 0, 1 or the set's own 0 / 1 (COLLISION_SUBDIV_UV.md §2.6)
- **Selection (3D):** only the selection outline pass (docs/re/ENTITIES.md "Selected objects").
  No tint: every reader of SelectionOverlay (settings+0x150) and SelectionOverlayAlpha_2 (+0xfc) is
  outside CMapMesh: the face tool and face set (selected faces in face mode), static overlays,
  CMapTile / CMapNavLink / CMapChoreoAnchor vf2, the helper box draw 0x1807d20b0, and the
  CMapMeshLocator factory registration 0x180b28e70. The SelectionOverlayLayer shader only passes vertex
  colours through, so it cannot tint a scene object by itself.
  **Corrected (2026-12-01, TOOLBAR.md Appendix B §5):** the tint comes from COverlayRenderable
  (vf2 0x18089009a): a full-viewport rectangle of SelectionOverlay at round(0.18·255) = 46 alpha drawn
  into SelectionOverlayLayer, stencil-tested (ref 5, EQUAL) against the depth-tested SelectionStencil,
  while DrawSelectionOverlay (+0xe8) is on. So selected scene objects are tinted.
- **Components:** docs/re/SELECTION.md §6.

---

## 4. Asset loading

- **Through the engine resource system.** ResourceSystem013 (g_pResourceSystem 0x182737c50) +
  ResourceHandleUtils001 (refcounted handles, +0x20 count, vf 0x10 release).
  - Models: `Tools_LoadModelBlocking` 0x180070fc0 accepts `.vmdl`/`.vmdl_c` only (else
    `models/dev/error.vmdl`), opens a resource manifest "LoadCompiledMeshes" (vf 0xb0), finds or registers
    by name (vf 0x278) and waits (vf 200). Hammer loads **compiled** `vmdl_c`.
  - Materials: `MaterialFindOrBlockingLoad` 0x1809eac40: a type check ('vmat'), then the blocking load
    vf 0x140. Tool and editor materials are the `materials/tools/*.vmat` set, compiled to `vmat_c`.
  - Textures: `vtex_c`, through materials. `CToolTextureCache` (IAssetFileListener) keys entries by path under
    an FNV-1a hash (h ^ h << 17, + h >> 21) and removes the entry of every changed asset (its vf 0x30 name) when
    the asset system reports files (vf0 0x181449f10 → 0x181449a60) [D].
- **Hot reload of assets.** `IAssetFileListener` / `IToolsResourceListener` (CToolSceneMaterialPreview,
  the resource picker combos) are notified when the AssetSystem001 / asset browser recompiles a source file.
  The resource system then reloads the `_c` and the scene objects follow through their handles.
  CMapViewMgr is also an `IShaderReloadListener`.
- **Map loading.** `HammerMapLoader001` (0x182737db0) and `Step_LoadingMap` paths. Prefabs load the same
  way (Step_LoadingPrefab 0x18099a1f0).
- **Asset sources Hammer reads directly:** vmap (DMX), FGD, gameinfo Hammer section, hammerinfo.txt,
  toolscenelightrigs.vdata, hammer_key_bindings.txt, tile sets. Everything drawn comes from compiled
  `_c` resources in the game's search paths or vpks.

---

## 5. Threading and per-frame cost

| what | when | how | evidence |
|---|---|---|---|
| Dirty scene object rebuild | per frame, only dirty bindings | CParallelProcessor job "UpdateDirtySceneObjects" on g_pThreadPool | [D] |
| Procedural regeneration (smart props, overlays, terrain height, cables) | on change | IProceduralUpdateJob subclasses, CThreadedJob (tier0) | RTTI |
| Mesh / geometry ops | on change | ParallelForSharedCode callers (0x18057a3e0, 0x180c09ba9, 0x180d2e5c2, 0x180d38350 ...) | imports |
| Map compile | on demand | child process resourcecompiler.exe (-threads = thread pool size) | [D] |
| Bake sub-compiles | on demand | child process resourcecompiler, run and wait (blocks the UI with a QProgressDialog) | [D] |
| Preview lighting / Rtx | on demand / per frame in Rtx modes | GPU ray tracing in process (vrad3 library); progress dialog with processEvents | [D] |
| Distance fields | on demand | Embree (CPU) | [D] |
| Build log polling | QTimer tick | stdout pipe read, HTML insert | [D] |

Stall monitoring: `ToolsStallMonitorInternal_BeginScope("CleanupUnusedBakeResources", 5000)` and similar
scopes wrap long operations.

---

## 6. Address tables

### Build dialog
| address | name | what | evidence |
|---|---|---|---|
| 0x180124b50 | CHammerApp::Cmd_BuildMap | opens the dialog | D |
| 0x1800d9050 | CQBuildMapDialog::ShowSingleton | singleton, binds session | D |
| 0x1800d9110 | CQBuildMapDialog::CQBuildMapDialog | ctor, widget vector order, inline preset apply | D |
| 0x1800dc450 | CQBuildMapDialog::UpdateCommandLine | the command line, then vf48 on all widgets | D |
| 0x1800dc320 | CQBuildMapDialog::OnSettingsChanged | UpdateCommandLine first, then enabled states | D |
| 0x1800dc8d0 / 0x1800dc170 | CQBuildMapDialog::UpdateConsoleCommandsPreview / UpdateButtons | previews, buttons | D |
| 0x1800dcb40 | CQBuildMapDialog::KillProcess | terminate and release IProcess | D |
| 0x180073fd0 | CQBuildMapDialog::qt_static_metacall | slot ids | D |
| 0x1800d5070 | CQMapBuildPresetWidget::CQMapBuildPresetWidget | preset buttons | D |
| 0x1800d54b0 | CQMapBuildPresetWidget::ApplySelectedPreset | preset -> builder states (1.2.1) | D |
| 0x1800d5450 | CQMapBuildPresetWidget::SaveSettings | vf48, g_iBuildMapPreset | D |
| 0x180073280 | CQMapBuildPresetWidget::qt_metacall | SelectedBuildPresetChanged | D |
| 0x1800d59f0 | CQMapBuildPresetWidget::OnEntitiesOnlyChanged | Entities Only -> Nav off | D |
| 0x18227aef0 / 0x1824c97d8 | g_BuildPresetTable / g_iBuildMapPreset | preset rows / selected index | D |
| 0x1800d6070 / 0x1800d70c0 / 0x1800d7a50 / 0x1800e28a0 | CQ*BuilderWidget::SetBuilderEnabled | vf46 | D |
| 0x1800d6250 / 0x1800d6390 / 0x1800d64c0 / 0x1800d65f0 | World Set/Check* | preset setters | D |
| 0x1800d74d0 / 0x1800d7610 | CQBakedLightingBuilderWidget::SetQualityIndex / SetMaxResolution | preset setters | D |
| 0x1800d83f0 | CQBuildActionsWidget::SetBuildCubemapsOnLoad | preset setter | D |
| 0x1800d5a50 / 0x1800d6a60 / 0x1800d7c50 / 0x1800e2290 / 0x1800d7fe0 | builder ctors | control offsets and defaults | D |
| 0x1800733b0 / 0x1800734f0 / 0x180073620 / 0x180073740 / 0x180073de0 | builder qt_metacall | flip preset to Custom | D |
| 0x1800d4b80 / 0x1800d4d70 | CQMapBuilderWidget::AddCheckBox / AddComboBox | wired to MapBuilderSettingsChanged | D |
| 0x1813082c0 | CQStylizedGroupBox::SetExpanded | Settings group collapse | D |
| 0x18097d780 / 0x18097cb60 / 0x18097c8c0 | HammerGameSettings_IsFeatureEnabled / IsBuilderEnabled / IsSteamAudioEnabled | gameinfo gates | D |
| 0x1800dda10 | CQBuildMapDialog::Build | starts the child process | D |
| 0x1800dccb0 | CQBuildMapDialog::OnUpdateTimer | poll, log, exit code | D |
| 0x1800de280 | CQBuildMapDialog::PrepareBuild | checks, temp dir, incremental | D |
| 0x1800de930 | CQBuildMapDialog::CopyInPreviousBuild | previous vpk to temp | D |
| 0x1800df460 | CQBuildMapDialog::OnCompileSucceeded | unmount via disconnect | D |
| 0x1800df640 | CQBuildMapDialog::CopyOutCompiledMap | temp to game, then load | D |
| 0x1800dd600 | CQBuildMapDialog::ReduceGpuMemory | evicts editor GPU memory | D |
| 0x1800dd3d0 | CQBuildMapDialog::LogEndBuild | end banner | D |
| 0x1800e15a0 | CQBuildMapDialog::LoadMapInEngine | pre, map, post commands | D |
| 0x1800dfff0 | CQBuildMapDialog::BuildMapCommand | map / map_workshop line | D |
| 0x1800e0570 | CQBuildMapDialog::BuildPostLoadCommands | buildcubemaps etc. | D |
| 0x1800d7790 | CQBakedLightingBuilderWidget::CheckGpuRaytracingSupport | vrad3 probe | D |
| 0x1800d6740 .. 0x1800e2970 | CQ*BuilderWidget::AppendCommandLine | switches (table 1.2) | D |
| 0x18097cb70 | HammerGameSettings_LoadFromGameInfo | gameinfo Hammer block | D |

### Session load in engine
| address | name | what | evidence |
|---|---|---|---|
| 0x1801496c0 | CHammerEditorSession::Cmd_LoadMapInEngine | jmp; Load (false) / Reload (true) | D |
| 0x180149110 | CHammerEditorSession::LoadMapInEngine | checks, engine vf 0x48(name, 0) | D |
| 0x180148d10 | CHammerEditorSession::GetEngineMapName | map name rule | D |
| 0x180149050 | CHammerEditorSession::IsMapLoadedInEngine | skip check (Load only) | D |
| 0x180149370 | CHammerEditorSession::SetEngineMapState | +0x240 state 0..3 | D |
| 0x180149490 | CHammerEditorSession::Think | state 2 -> post-load queue via vf 0xb8 | D |
| 0x180151570 | CBindTargetDescriptor_SetExecuteWithBool | binds the bool | D |
| 0x18021ed50 / 0x18021f700 | CAsyncP4FileInfo ctor / CAsyncP4OpBase::Poll | flags 0x15, stderr pipe | D |
| tier0 0x18032bdd0, 0x180158c30, 0x180158f70, 0x1801580d0, 0x180158610 | VProcessUtils vtable / StartProcess / CreatePipes / Start | flag bits (1.3) | D |

### Baking
| address | name | what | evidence |
|---|---|---|---|
| 0x180144a40 | CHammerEditorSession::Cmd_BakeAllLighting_etc | bake entry (mode, selection) | D |
| 0x180143e70 | HammerBake_BakePreviewLighting | Vrad3 builder in process | D |
| 0x1800aa9c0 | HammerBake_BakeCubemapsAndDistanceFields | cubemap / distance field step | D |
| 0x1807d4150 / 0x1807d43c0 | HammerBake_CompileResource(s)Sync | resourcecompiler child, waits | D |
| 0x1808a7440 | HammerBake_WriteBakeResourcesPackage | packed store next to vmap | D |
| 0x1801458d0 | CHammerEditorSession::CleanupUnusedBakeResources | unreferenced bake files | D |
| 0x180c85290 / 0x180c859c0 / 0x180d6d2d0 | DistanceField_* / EmbreeScene_Init | Embree CPU tracing | D |
| 0x18014ed30 | CHammerEditorSession::Cmd_SteamAudioBakeData | opens the Build Map dialog | D |
| 0x18014eac0 -> 0x1802bf950 | Cmd_SteamAudioGenerateProbes / SteamAudio_GenerateProbesInVolume | probe entities in a volume | D |
| 0x1802bf820 | SteamAudio_BuildSceneDesc | acoustic scene description | D |
| 0x18014eb10 / 0x18014ed70 / 0x18014ef50 | single probe / generation volume / exclusion volume | entity creation | D |
| 0x18014e860 / 0x18014c880 / 0x18014dd00 | export OBJ / preview scene / visualize imported probes | 2.1 | D |

### Rendering and assets
| address | name | what | evidence |
|---|---|---|---|
| 0x180127050 | CHammerApp::AppRunFrame | frame order (3.2) | D |
| 0x180137d10 | CHammerEditorSession::FrameUpdate | cameras, document, tool | D |
| 0x180883e60 | CMapDoc::FrameUpdate | document per-frame | D |
| 0x1801834b0 | CMapViewMgr::UpdateBakedShadowAssignment | incremental shadow slots | D |
| 0x180183720 | CMapViewMgr::PaintViews | which views paint | D |
| 0x180183990 | CMapViewMgr::PaintView | RenderView + present | D |
| 0x180184810 | CMapViewMgr::RenderView (was CreateViewRenderPipeline) | per-paint view render | D |
| 0x1801846b0 | CMapViewMgr::RenderViewToTexture | readback copy | D |
| 0x180185880 | EventRenderingFinished_Dispatch | post-render event | D |
| 0x1814424f0 / 0x1814448c0 | tool-scene dirty update wrappers | before BeginRenderingViews | D / I |
| 0x180173d60 | CMapView::SetupRenderLayers | selection stencil/outline/overlays | D |
| 0x180183a70 | CMapViewMgr::RenderCubemapToTexture | in-editor cubemap capture (calls RenderView) | I |
| 0x18016f600 / 0x18016fc20 | CMapView::PickObject(s)AtPoint | picking | D |
| 0x1807d0930 | CRtxSampledRenderer::Render | GPU path-trace viewport | D |
| 0x181444740 | CToolScene::UpdateDirtySceneObjects | parallel dirty update | D |
| 0x181442fc0 | CToolScene::CreateSceneLayers | layer groups | D |
| 0x18145ad70 | CToolScene::RenderToScratchTargets | preview widget render | D |
| 0x18143dd30 | ToolMaterials_GetTable | tool material list | D |
| 0x1814453b0 | ToolsRenderLayer_GetHash | Tools_* layer hashes | D |
| 0x180070fc0 | Tools_LoadModelBlocking | vmdl_c load | D |
| 0x1809eac40 | MaterialFindOrBlockingLoad | vmat_c load | D |
| 0x181449f00 | CToolTextureCache::OnAssetFilesChanged | invalidation | I |
| 0x180171b90 | CMapView::UpdateGridDesc | grid descriptor per view (3.3) | D |
| 0x1801717f0 | CMapView::GetGridExtents2D | 2D grid extents | D |
| 0x180178780 | CMapView::UpdateGridColors | view grid colours | D |
| 0x18016b450 | Color_ScaleByIntensity | GridIntensity scale | D |
| 0x180a9a940 | GridDesc_Init | descriptor defaults | D |
| 0x180a9a7e0 | CGridSceneObjectDescriptor::CreateObject | layer "HammerGrid" | D |
| 0x180a9ae50 | CGridSceneObject::UpdateVertices | 2D line colours | D |
| 0x180a9b770 | CGridSceneObject::Draw | tools_grid constants | D |
| 0x180a9c2a0 | CGridSceneObject::SetDesc | material and descriptor | D |
| 0x180a9c590 | CGridSceneObject::Update | analytic switch | D |
| 0x180055a40 / 0x180055ae0 | hammer_analytic_grid(_transparent) | convars, default 1 | D |
| 0x180847d50 | HammerSettings_SetDefaultColors | colour table | D |
| 0x180848440 | CHammerSettings::LoadColors | Custom2DColors, ScaleGrid* | D |
| 0x180865590 | CMapNode::Get2DWireColor | 2D mesh wire colour | D |
| 0x1808eda70 | CMapMeshBase::RenderTools | mesh edges | D |
| 0x18097c310 | GetDefaultTextureScale | gameinfo DefaultTextureScale | D |

### Interfaces (connect table g_HammerAppSystemInterfaces 0x181a3bb60)
`{name, void** global}` pairs. The ones this area uses: VProcessUtils002 0x182737b88,
VFileSystem017 0x182737c18, ResourceSystem013 0x182737c50, ResourceHandleUtils001 0x182737c58,
ResourceCompilerSystem001 0x182737c48, RenderDevice003 0x182737ce0, RenderDeviceMgr001 0x182737c10,
RenderHardwareConfig002 0x182737cf0, SceneSystem_002 0x182737d30, SceneUtils_001 0x182737d40,
WorldRendererMgr001 0x182737d70, Vrad3_001 0x182737df0, ToolService_001 0x182737e90,
EngineServiceMgr001 0x182737e60, RenderService_001 0x182737ea8, VP4003 0x182737c88,
ToolSceneNodeFactory_001 0x182737b98, SteamAudio001 0x182737d18, VisBuilder_001 0x182737db8,
PhysicsBuilderMgr001 0x182737dc0, NavSystem001 0x182737de0, HammerMapLoader001 0x182737db0,
AssetSystem001 0x182737c28, VMaterialSystem2_001 0x182737c68, MeshSystem001 0x182737d20,
Source2EngineToServer001 0x182737e40 (only tested for null by LoadMapInEngine). The table
also lists the whole engine (Source2Client/Server/Host, NetworkService ...): Hammer runs inside the game
process.

### Not resolved

Closed in this pass: the preset mapping (1.2.1, 1.2.2), ReloadMapInEngine (1.6), the IProcess flags
(1.3, from tier0), the Steam Audio editor path (2.1), the frame order (3.2). What is left lies outside
hammer.dll, so this binary cannot settle it:

- **What the engine does for `ToolService vf 0x108()->vf 0x48(name, 0)`** (unload, reload, meaning of the
  second argument) and for ToolService vf 0xb8 / 0xc0 / 0x200 / 0x208. ToolService_001 is implemented in
  engine2.dll, which is not archived for this build (the install's engine2.dll is dated 2026-11-24, a
  different build). Hammer's side, the order and the strings are settled.
- **The pass order inside SceneSystem's FinishRenderingViews** and which tool-scene accessor
  (0x181442410 / 0x181442420 / 0x181442430 / 0x181442440) returns which "AllViews*" layer group: that is
  scenesystem / toolscene state set up at CreateSceneLayers time, not hammer control flow. Hammer's
  registration order (SetupRenderLayers) and the per-view call order are [D].
- **How SteamAudio001 resolves the `.vpk` path** VisualizeImportedProbes passes, and what its scene,
  probe-generation and OBJ-writer objects compute. SteamAudio001 lives in another module.
- The tier0 flag table was read from the installed tier0.dll 20261112, now archived as
  `tools/re/binaries/tier0_20261112.dll` and tracked (with its SHA-256) in `tools/re/builds.json`.
  engine2.dll is tracked from build 20261124, so the engine side of the load call can be read on that build.

Name note: 0x180184810 is `CMapViewMgr::RenderView` in every manual file (resolved in
`manual_00_resolved.json`).

---

## 7. Browser port notes

What the reading says about the split.

1. **Valve already puts compiling outside the editor.** The map build is a child `resourcecompiler.exe`
   with a plain command line, stdout as HTML and an exit code. The bake sub-steps also shell out to
   resourcecompiler. That boundary carries over to the browser unchanged: the browser builds the same
   command line (table 1.2, byte for byte, including the `-fshallow -maxtextureres 256 -quiet -html
   -unbufferedio` prefix and the `-nop4 -outroot` tail), and a server runs it, or source2-compiler's
   `s2c compile-map`, which already takes Hammer's command line. The log streams back over a socket and
   is rendered as HTML split on `<br/>` like OnUpdateTimer. The status line (elapsed time and spinner) and
   "Failed - Exit Code %d" give parity with no progress protocol.
2. **The heavy editor-side bakes are GPU ray tracing (vrad3 in process), Embree (CPU) and more
   resourcecompiler runs.** All three belong on the server. A browser has no hardware ray tracing in
   WebGPU, no Embree, and could not run vrad3 for parity anyway. Preview lighting becomes a server
   job: send the vmap (or a delta), the server runs the same bake (vrad3 or s2c's GPU port), returns the
   bake resources package (the CPackedStore Hammer writes beside the vmap) and the client streams the
   resulting textures in. The Rtx viewport modes (progressive path tracing per frame) are better done as
   server-rendered frames streamed as video, or left out of the first parity pass. They need RT hardware,
   and Hammer itself refuses them without `-gpuraytracing`.
3. **Launching the game is a console command, not a process.** In the browser Hammer, "Load in engine"
   becomes: hand the compiled vpk to the browser game client (ze browser's map bake pipeline) and send the
   same command string (`map_workshop <addon> <map>`, then `buildcubemaps`, the minimap, the user's console
   commands) to whatever runs the game. Keep BuildMapCommand's exact string rules (portrait worlds,
   IsAddonImplied) so a real tools-mode CS2 can be the target too.
4. **Incremental builds are file copies.** Keep the `-fshallow` semantics on the server: keep the last
   `<map>.vpk` per map, copy it into the job's outroot, run, copy out. The "VPK in use -> disconnect ->
   wait" handshake only applies when a game has the vpk mounted. The server can just version the vpk
   instead.

### Proposed split

| client (browser: WebGPU first, WebGL2 fallback, WASM) | server |
|---|---|
| vmap document model, undo, selection, tools, helpers, gizmos (deterministic CPU code, as WASM) | resourcecompiler-equivalent map compile (world, vis, phys, nav, bakedlighting, Steam Audio) from the dialog's command line |
| CToolScene-like scene graph with dirty bindings, rebuilt per frame (UpdateDirtySceneObjects semantics; a Worker pool replaces CParallelProcessor) | preview lighting bake (vrad3 / s2c GPU bake), cubemap capture + distance field (Embree), the vertex lighting KD tree, bake resource packaging, CleanupUnusedBakeResources rules |
| viewport render: unlit/lit raster of compiled meshes, tool layers (Tools_Unlit_* order), selection stencil -> outline -> overlay passes as in SetupRenderLayers, grid (grid.vmat analytic grid), immediate-mode helper geometry (CToolRenderContext equivalent) | asset transcoding: vmdl_c -> glTF/meshopt, vtex_c -> KTX2 (BC7/BC6H where supported, ASTC/ETC2 or WebP fallback), vmat_c -> material JSON; one compile per source change, content-addressed |
| picking (render-id buffer readback like PickObjectsAtPoint's neighbourhood query) | source-asset recompiles (asset browser hot reload) and change notifications to clients (IAssetFileListener equivalent over a socket) |
| texture cache keyed by path hash (CToolTextureCache), streaming and LOD of transcoded assets | Rtx / path-traced previews as streamed frames (optional) |
| build dialog UI, command-line preview, log view (HTML), post-build command list | game launch target (a browser game client or tools-mode CS2) |

Why this keeps 1:1 behaviour:
- **What gets compiled and how is set entirely by the command line string** (UpdateCommandLine). If
  the client reproduces it exactly and the server's compiler is resourcecompiler or byte-compatible s2c,
  the output matches. The editor never post-processes compile output; it only copies the vpk.
- **What Hammer shows comes from compiled `_c` resources** through the engine resource system
  (Tools_LoadModelBlocking rejects anything but vmdl/vmdl_c; materials are found as compiled vmat).
  Transcoding `_c` -> web formats on the server keeps the same source of truth as Hammer. ze browser
  already does this offline (lasers-bake: vpk -> glb with meshopt, PNG/WebP and raw BC6H/BC7 lightmap
  blocks, three.js WebGL2 renderer, Rust -> WASM for CS2's TraceShape, the rubikon physics port), so the
  browser Hammer can share its transcoders, its lightmap/cubemap decoders and its renderer's material
  model. Hammer differs in needing this on demand per asset instead of per map.
- **Per-frame work in Hammer is small and incremental** (only dirty bindings are re-uploaded; procedural
  jobs run on change). That fits a browser main thread with workers. Heavy work (compiles, bakes, Embree,
  ray tracing, resource compiles) is already on demand and modal in Hammer (progress dialogs, child
  processes), so a server round trip keeps the same UX.
- **GPU memory pressure is handled by the server.** Hammer evicts its own GPU memory before a lighting
  compile (ReduceGpuMemory). With the compile on the server the client keeps its resources, a harmless
  difference with no visible behaviour.

What has to stay client-side for parity, in the client's language: the exact switch rules per widget
(including the inverted ones: Noise Removal unticked -> `-lightmapDisableFiltering`, Pre-Settle unticked ->
`-nosettle`, Surface Effects unticked -> `-skipauxfiles`, Baked Lighting unticked -> `-nolightmaps`), the
"nothing selected -> skip compile -> just load" path, the required-entities and content-directory checks
before a build, and BuildMapCommand's string rules. For a byte-identical line the client must also model
the dialog's state machine, not just the boxes: the preset table (1.2.1, silent sets, Custom on user
edits), the enabled-state rules and the "UpdateCommandLine runs before the enables change" order
(1.2.2, which drops -phys / -sa\* right after leaving Only Entities), the hidden-but-active World boxes
in CS2, the "no previous vpk -> full build" rewrite in CopyInPreviousBuild, and the per-process (not
persisted) statics with their zero defaults. "Reload map in engine" is the engine call of 1.6 with the bare
map name, not the dialog's `map_workshop` string.
