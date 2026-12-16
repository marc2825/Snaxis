# Development

This guide is for working on the add-on itself. For installing and using it, see the [README](../README.md).

## Layout

| Path | Contents |
|---|---|
| `snaxis/ops.py` | The modal move operator, including input, snapping, and the status bar |
| `snaxis/movement.py` | Selection, coordinate conversion, cursor tracking, and movement rollback |
| `snaxis/snap_points.py` | Scope, dependency filtering, and collection of evaluated mesh points under the limit |
| `snaxis/detector.py` | Candidate lookup with the default screen grid or the experimental 3D KD-tree |
| `snaxis/drawing.py` | Viewport overlay: guide lines, markers, labels, the snap distance ring, the mode lines |
| `snaxis/hud.py` | The words shown during a move (labels, mode lines, status bar), kept apart from drawing so they can be tested |
| `snaxis/i18n.py` | Japanese translation of the interface |
| `snaxis/keymap.py` | The add-on's own keymap item (`Shift+F` in the 3D View keymap) |
| `snaxis/prefs.py`, `utils.py` | Preferences, shared helpers, and the move's decisions (the A / S cycles, what Ctrl does) as plain functions |
| `snaxis/__init__.py` | `bl_info`, panels, menu entries, scene properties, registration |
| `snaxis/blender_manifest.toml` | The extension manifest (Blender 4.2+); goes into the extension ZIP only |
| `tests/` | Headless tests, the UI test, and a scene for manual checks |
| `scripts/` | Version check and release packaging (plain Python 3, no Blender needed) |

## Tests

### Headless

Covers snap point collection, candidate search with both backends (they must return identical candidate lists), the operator's `execute` without a window, the move's decisions and words, and the translation (see [Translation](#translation)). CI runs it on every pull request.

```sh
blender --background --factory-startup --python-exit-code 1 --python tests/headless_test_runner.py
blender --background --factory-startup --python-exit-code 1 --python tests/headless_test_runner.py -- --case stress_100k
```

Case names are the keys of `CASES` in the runner. It exits with status 1 if any case fails; a case that cannot run in that Blender (the translations when it cannot switch to Japanese) is counted as skipped, not passed.

`--module NAME` runs the cases against the add-on Blender already has enabled under that name instead of the source folder; CI uses it for the installed extension (see [Extension](#extension)).

The headless tests also check zero-scale children with bone, relative bone and vertex parents, shape key locks and targets, and the actual center of a 102,400-vertex selection. After the first over-budget mesh, non-edit meshes with more than nine vertices use Blender's evaluated bounds directly. Only finite corners and origins are kept, even if no individual vertex is usable. Edit meshes still filter their vertices before computing bounds.

The Child Of test measures Blender's evaluated world translation along each location axis. Blender 4.0.2, 4.2.23, 5.2.4, and 5.3.1 agree with Snaxis on reachable deltas with reflected target and inverse matrices, shear in the inverse, partial channels, all rotation modes, and influences 0, 0.5, and 1. [#54](https://github.com/marc2825/Snaxis/issues/54)

Pass `--python-exit-code 1` to every Blender that runs a test script (CI does): without it, an exception the script does not catch, such as the add-on failing to register, ends Blender with exit code 0 and the run looks green.

### UI

The modal operator can only be exercised in a real window. `tests/ui_operator_test.py` feeds Blender simulated input (`Shift+F`, mouse moves, constraint keys, `Ctrl`, `A`, `S`, clicks, `Esc`) and checks parented objects, navigating mid-move, constraints, the redo offset, multi-object moves, exact snapping, snap points the move cannot reach (a constraint, Lock Location or Limit Location: "Projected", with Undo / Redo / cancel), `Ctrl`, right click cancelling, the `A` / `S` switches (put back on cancel, one undo step when confirmed without moving, the snap points of a Snap To reused when `S` comes back to it), the snap distance (the interface scale, `PageUp` / `PageDown` and `Alt` + wheel without zooming, the wheel alone still zooming, put back on cancel and kept on confirm; the last needs the add-on's preferences, so it is skipped when the test runs from the source folder), that the default key reaches the add-on (no keymap of Blender's that the 3D View consults first uses it) and falls through when the scene setting is off, the status bar, and Edit Mode. It keeps the sidebar open with the panels in the Item tab, so drawing errors in them fail the run.

```sh
blender --factory-startup --enable-event-simulate --python-exit-code 1 --python tests/ui_operator_test.py
```

- It needs a display, and real mouse and keyboard input is ignored while it runs.
- Set `SNAXIS_UI_SCREENSHOT_DIR` to a folder to save screenshots of the overlays.
- Set `SNAXIS_UI_BACKEND=KDTREE` to run the checks with the KD-tree search instead of the default grid.
- Set `SNAXIS_UI_LANGUAGE=ja_JP` to run them with the interface in Japanese.
- Set `SNAXIS_UI_MODULE=bl_ext.user_default.snaxis` (and the user folders the extension is installed in, without `--factory-startup`) to test the installed extension instead of the source folder.
- Set `SNAXIS_UI_SCALE=2` to run them at a larger interface scale (as on HiDPI displays), and `SNAXIS_UI_THEME=light` to use Blender's light theme; look at the screenshots for these.
- Some virtual X11 displays report `Ctrl` as released right after a simulated press. The `Ctrl` check then prints `[SKIP]` with the events the move received, instead of failing ([#26](https://github.com/marc2825/Snaxis/issues/26)).

### On a virtual display

`.github/workflows/ui-tests.yml` runs the same test on a virtual display (Xvfb, software OpenGL, `SNAXIS_UI_STEP=0.8`). It runs before every release (see [Releasing](#releasing)) and can be started by hand (Actions > UI Tests, with JSON lists of Blender versions and snap search backends). With `installed`, it builds the extension ZIP, installs it as [Extension](#extension) describes, and runs the test against it. It does not run on pull requests, where a GUI job on software OpenGL would slow every change down. Each run's summary page lists the result and every failed or skipped check. Screenshots taken there come out black even when the checks pass.

### Manual

How snapping feels is still worth checking by hand after UI changes. `tests/manual_ui_setup.py` builds a scene with targets along each axis, a grid that exceeds the vertex budget, and a collection for Manual Collection scope, then prints what to try.

```sh
blender --python tests/manual_ui_setup.py
```

`tests/record_teaser.py` records the README demo (`assets/teaser.gif`) from the current UI with simulated input, so it can be made again when the UI changes; its docstring has the `ffmpeg` command that turns the frames into the GIF.

### Translation

`snaxis/i18n.py` holds the Japanese messages, keyed by the English text used in the code. Blender looks names, tooltips and enum items up there by itself; text the add-on builds (viewport labels, format strings, reports) goes through `i18n.iface` / `tip` / `rpt`.

Registered messages apply to all of Blender, so a word Blender already translates (Snap To, Collection, Confirm, Axis, Off, ...) is not registered: the add-on uses Blender's own translation. The headless case `translations` checks that no message gives one of Blender's a different translation, that format placeholders match, and that every name and tooltip the add-on registers comes out in Japanese. When you add or change a label, add its message there. A long Japanese label is cut off in the sidebar's label column, so check new labels at the default sidebar width.

### Release ZIPs

`tests/install_zip_test.py` installs the legacy ZIP the way a user would and checks that it enables, carries the license text and no manifest, registers its one keymap item (`Shift+F` in the 3D View keymap), keeps a key changed in the user keymap through switching off and on, disables cleanly, and can be removed. It refuses to run unless the user folders point somewhere disposable:

```sh
python scripts/package_addon.py --output-dir /tmp/dist
BLENDER_USER_RESOURCES=/tmp/bl BLENDER_USER_SCRIPTS=/tmp/bl/scripts BLENDER_USER_CONFIG=/tmp/bl/config \
  blender --background --factory-startup --python-exit-code 1 --python tests/install_zip_test.py -- /tmp/dist/snaxis-vX.Y.Z.zip
```

`tests/upgrade_settings_test.py` checks the switch from 2.3.1 to 3.x. With the legacy ZIP, it disables the old `smart_clipping` module and enables the separate `snaxis` installation with its default preferences. With `--format extension`, it updates in the same repository and checks that add-on preferences carry over. Both runs reopen a 2.3.1 `.blend` after a restart and verify that the new scene settings and shortcut start at their defaults. CI downloads the relevant 2.3.1 ZIP and verifies its checksum.

```sh
BLENDER_USER_RESOURCES=/tmp/bl BLENDER_USER_SCRIPTS=/tmp/bl/scripts BLENDER_USER_CONFIG=/tmp/bl/config \
  blender --background --factory-startup --python-exit-code 1 --python tests/upgrade_settings_test.py -- \
    --phase before snaxis-v2.3.1.zip /tmp/dist/snaxis-vX.Y.Z.zip
(same variables) blender --background --python-exit-code 1 --python tests/upgrade_settings_test.py -- \
    --phase after snaxis-v2.3.1.zip /tmp/dist/snaxis-vX.Y.Z.zip
```

For the extension, also set `BLENDER_USER_EXTENSIONS` to a disposable folder and run both commands with `--format extension` and the two `-extension.zip` files.

`scripts/package_addon.py` builds both ZIPs from the same files, with an explicit list of what goes in: the files of `snaxis/` that git tracks and whose suffix is in `SOURCE_SUFFIXES` (`.py`), plus `LICENSE`, and `snaxis/blender_manifest.toml` in the extension only.

| ZIP | Layout | For |
|---|---|---|
| `snaxis-vX.Y.Z.zip` | An explicit `snaxis/` directory entry, with the sources and `LICENSE` inside | Blender 4.0+ as a legacy add-on (4.2+ installs it as one too) |
| `snaxis-vX.Y.Z-extension.zip` | The sources, `LICENSE` and `blender_manifest.toml` at the root, as `blender --command extension build` lays them out | Blender 4.2+ and extensions.blender.org |

Blender uses the legacy ZIP's directory entry to replace the previous installation and remove its Python cache. Untracked files (caches, local notes, settings) never go in, and a tracked file of another kind (another `.toml` included) stops the build until the lists cover it. The manifest must have the version of `bl_info`. Each ZIP gets a `.sha256`. `tests/package_test.py` (plain Python, no Blender) checks the lists, the exact contents and layout of both ZIPs, that the sources, `LICENSE` and manifest are the repository's, the SPDX lines, the fixed metadata, that two builds are byte-identical, the checksums, and the manifest rules a build does not check (version, license, a tagline of up to 64 characters without end punctuation or "Blender", no empty values, no permissions):

```sh
python tests/package_test.py
```

### Extension

Blender's own tools check the manifest and the ZIP (Blender 4.2+):

```sh
blender --command extension validate snaxis
blender --command extension validate dist/snaxis-vX.Y.Z-extension.zip
```

`tests/extension_install_test.py` installs the extension ZIP with the operator Install from Disk uses, into the User Default repository, in two Blender sessions with the same disposable user folders:

- `install` (with `--factory-startup`): it registers under `bl_ext.user_default.snaxis` (operator, panels, scene properties, its keymap item in the 3D View keymap, translations, preferences) with no top-level module; every preference and the key are changed and saved.
- `reload` (without `--factory-startup`): the extension is enabled again at start-up with the saved preferences and key; then off (nothing left registered) and on, uninstalled, and installed again on its default preferences; the key is set back to `Shift+F` and saved.

```sh
export BLENDER_USER_RESOURCES=/tmp/bl BLENDER_USER_SCRIPTS=/tmp/bl/scripts \
       BLENDER_USER_CONFIG=/tmp/bl/config BLENDER_USER_EXTENSIONS=/tmp/bl/extensions
blender --background --factory-startup --python-exit-code 1 --python tests/extension_install_test.py -- \
  --phase install dist/snaxis-vX.Y.Z-extension.zip
blender --background --python-exit-code 1 --python tests/extension_install_test.py -- \
  --phase reload dist/snaxis-vX.Y.Z-extension.zip
blender --background --python-exit-code 1 --python tests/headless_test_runner.py -- \
  --module bl_ext.user_default.snaxis
```

The last line runs every headless case against the installed extension.

### Benchmark

`tests/benchmark_snap.py` runs every search backend on the same synthetic point clouds (10k to 500k points, uniform and crowded, different scene scales) and reports index build time, query time (median, p95), the cost of the first query after a view change, memory, the share of candidates missed against a brute-force ground truth, and whether the backends return identical lists. It prints a Markdown table at the end and does not pass or fail. `--sizes` picks the point counts, and `--impl` points it at another copy of the package, for example a release exported with `git archive vX.Y.Z snaxis` (the folder is `smart_clipping` in 2.3.0 and earlier), to compare.

```sh
blender --background --factory-startup --python-exit-code 1 --python tests/benchmark_snap.py -- --quick
```

#### Grid vs. KD-tree

Measured for [#19](https://github.com/marc2825/Snaxis/issues/19) with Blender 5.3.0 on Windows 11 (Intel Core Ultra 9 285K), default options: 200 timed queries, 12 view changes, and 40 queries with full candidate lists per case. The clouds fill a 10-unit cube ("crowded": 95% of the points in a blob with σ = 0.05) and are seen in perspective from about 23 units away at 1600 × 900 px; Snap Threshold is 30 px. Times in milliseconds.

| Cloud | Points | Index build, grid / KD-tree | Mouse move, grid (median / p95) | Mouse move, KD-tree (median / p95) | First move after a view change, grid / KD-tree (median) |
|---|---|---|---|---|---|
| uniform | 10,000 | 0.9 / 24 | 0.07 / 0.09 | 0.49 / 0.62 | 0.57 / 0.44 |
| uniform | 50,000 | 3.6 / 138 | 0.15 / 0.23 | 2.1 / 2.7 | 3.0 / 2.1 |
| uniform | 100,000 | 7.4 / 257 | 0.24 / 0.33 | 4.4 / 6.8 | 6.8 / 4.3 |
| uniform | 500,000 | 53 / 1,242 | 1.2 / 1.7 | 32 / 39 | 52 / 44 |
| crowded | 10,000 | 2.4 / 25 | 0.82 / 1.0 | 5.9 / 8.3 | 1.1 / 5.8 |
| crowded | 50,000 | 2.1 / 133 | 4.5 / 6.3 | 71 / 83 | 6.3 / 68 |
| crowded | 100,000 | 5.0 / 248 | 9.8 / 13 | 468 / 537 | 14 / 464 |
| crowded | 500,000 | 34 / 1,366 | 61 / 77 | 11,054 / 12,206 | 90 / 11,028 |

| Points | Memory kept by the index, grid / KD-tree (MB) | Peak Python allocation while building, grid / KD-tree (MB) |
|---|---|---|
| 10,000 | 0.3 / 0.3 | 0.9 / 2.3 |
| 50,000 | 1.5 / 1.7 | 4.4 / 11.3 |
| 100,000 | 3.1 / 3.4 | 8.9 / 15.2 |
| 500,000 | 15.3 / 17.2 | 44.4 / 29.1 |

- Accuracy: both returned every ground-truth candidate (miss rate 0) and the ground-truth best as the first result in every query, and their full candidate lists were identical, also at scene scales 0.001 and 1000.
- Starting a move next to a 1M-vertex mesh: 34 ms (grid) vs. 167 ms (KD-tree) with Max Vertex Budget 50,000, and 57 ms vs. 2,486 ms with a budget of 1,000,000.
- The grid is faster everywhere except the first mouse move after a view change in uniform clouds, where the KD-tree takes 15–37% less time. Once the cone of sight is narrowed down, the KD-tree's cost is the number of points around the cursor: `mathutils.kdtree` returns and sorts one Python tuple per point found, while the grid works on numpy arrays. Crowded scenes are the worst case.

#### Large meshes

`tests/benchmark_build.py` measures collecting the snap points, which happens when a move starts and when `S` switches Snap To, on grids with a Subdivision Surface modifier (so the points come from the evaluated mesh): the time, the growth of the resident memory over what the scene already used (Linux), and what was kept. It runs one scenario per Blender and skips a scenario that would need more than half of the available memory. `.github/workflows/benchmark.yml` runs a set of scenarios on a GitHub-hosted runner and puts the table in the run's summary.

```sh
blender --background --factory-startup --python-exit-code 1 --python tests/benchmark_build.py -- \
  --verts 4000000 --objects 1 --budget 50000
```

These measurements from before 3.0.1 use a GitHub-hosted runner (Linux, 4 vCPUs, 16 GB). The memory column is the growth of the resident set during the collection, over what the scene already used ("scene"). [#30](https://github.com/marc2825/Snaxis/issues/30)

| Evaluated vertices | Objects | Snap Point Limit | Start of a move, 4.0.2 / 5.2.4 (s) | Memory growth, 4.0.2 / 5.2.4 (MiB) | Scene, 5.2.4 (MiB) |
|---|---|---|---|---|---|
| 1,000,000 | 1 | 50,000 | 0.05 / 0.07 | 34 / 35 | 466 |
| 1,000,000 | 1 | 1,000,000 | 0.17 / 0.13 | 89 / 92 | 450 |
| 4,000,000 | 1 | 50,000 | 0.18 / 0.21 | 107 / 109 | 784 |
| 4,000,000 | 1 | 1,000,000 | 0.32 / 0.30 | 158 / 171 | 783 |
| 4,000,000 | 8 | 50,000 | 0.16 / 0.21 | 26 / 26 | 770 |
| 4,000,000 | 8 | 1,000,000 | 0.23 / 0.26 | 77 / 81 | 770 |
| 9,000,000 | 1 | 50,000 | 0.40 / 0.47 | 239 / 233 | 1,369 |
| 9,000,000 | 1 | 1,000,000 | 0.55 / 0.56 | 290 / 283 | 1,372 |
| 16,000,000 | 1 | 50,000 | 0.69 / 0.83 | 427 / 432 | 2,175 |

- Time and memory grow about linearly with the vertices read: about 0.05 s and 27 MiB per million vertices of one mesh. Reading the evaluated coordinates is most of it; the limit adds a little (the points kept).
- Split over eight meshes the peak is lower, since each mesh's arrays are freed before the next is read.
- Switching Snap To with `S` costs the same as the start (within a few percent).

In 3.0.1 the collector reads Blender's evaluated mesh directly and caps individual bulk reads at one million vertices. A larger mesh contributes bounds and a bounded sample of at most 50,000 vertices. Each of the at most four scope snapshots holds up to 500,000 points. Only the active scope retains search indexes. See [Snap point limit](details.en.md#snap-point-limit).

The 3.0.1 comparison used Blender 5.3.0 on Windows with 248,004 evaluated vertices over four subdivided meshes. Peak growth is the increase in the process's peak working set after opening Visible, Selected Objects, Collection, and Same Mesh. Lookup is the mean of 100 warm queries in Visible scope. The first column for each measurement is 3.0.0.

| Search and budget | Visible build (ms) | Lookup (ms) | Peak growth (MiB) |
|---|---:|---:|---:|
| Screen grid, 50,000 | 19.6 → 18.9 | 0.075 → 0.073 | 20 → 14 |
| KD-tree, 200,000 | 99.7 → 98.3 | 0.362 → 0.384 | 55 → 44 |

A separate test lowered the bulk-read threshold to 100,000 vertices to exercise the bounded sampler on one mesh with 251,001 evaluated vertices. Its first build kept 50,000 points in 51 ms with 11 MiB of peak growth. The tests also verify deterministic samples and that oversized edit meshes bypass the bulk read. The 16-million-vertex fixture was not rerun locally for 3.0.1.

On Blender 5.3.1 for Windows, a mesh with 1,203,409 evaluated vertices and a 1,000-point budget took 35 ms to collect on the first build and 28 ms on a rebuild. Checking the budget with fewer sparse reads brought those medians to 8 ms and 2 ms over three runs and kept all 1,000 points. [#55](https://github.com/marc2825/Snaxis/issues/55)

An orthographic prototype tested bounding boxes against the viewport planes for 5,000 offscreen cubes and one large floor with an offscreen center. It recognized the floor as inside the view and increased the median time spent checking visibility from 24 ms to 131 ms over five runs. Collection still sorts with the center-point check to keep viewport prioritization fast in scenes with many objects. [#55](https://github.com/marc2825/Snaxis/issues/55)

#### Edit Mode normals

For 3.0.2, the same 16,900-vertex grid ran on Windows with Blender 5.3.0 using two threads and one Blender process at a time. The values are median time per mover update across three batches of 15 moves. They include Blender's Edit Mode triangulation update and exclude viewport redraw. The partial update caches a bounded neighborhood at the start of the move. Dense or degenerate regions can use Blender's full normal update.

| Selected vertices | 3.0.1 (ms) | 3.0.2 (ms) |
|---:|---:|---:|
| 1 | 0.716 | 0.100 |
| 128 | 0.749 | 0.174 |
| 4,225 | 1.233 | 1.214 |

## CI

| Workflow | Runs on | What it does |
|---|---|---|
| `blender-ci.yml` | Pushes to `main`, pull requests | Version, ZIP, syntax, headless, legacy install and 2.3.1 transition checks on Blender 4.0.2, 4.2.23 and 5.2.4. Extension validation, installation, headless tests and the 2.3.1 update check on 4.2.23, 5.2.4 and 5.3.0 |
| `codeql.yml` | Pushes, pull requests, monthly | CodeQL scan of the Python code |
| `release-addon.yml` | `v*.*.*` tags, manual runs | UI tests as a gate (the source folder, and the installed extension), then packages both ZIPs, installs the legacy ZIP into Blender 4.0.2, validates and installs the extension into 4.2.23, and publishes a release (see below) |
| `ui-tests.yml` | Manual, and called by `release-addon.yml` | UI test on a virtual display, on the source folder or the installed extension |
| `benchmark.yml` | Manual | Snap point collection on large evaluated meshes (see [Large meshes](#large-meshes)) |

Dependabot proposes GitHub Actions updates monthly.

The workflows get Blender through `.github/scripts/fetch-blender.sh`. Each run checks the archive against its Blender checksum. All external Actions use commit SHA pins. The release job has write access to publish the ZIPs.

`scripts/package_addon.py` writes files in a fixed order with fixed timestamps, so the same sources always produce the same ZIPs and checksums.

## Tested environments

What was checked for the latest release, and what was not. Update it with each release.

**3.0.4** (2026-12-13)

On Windows with Blender 5.3.1, the source and installed extension each passed 84 headless tests. The installed extension passed all 140 UI checks in Japanese with the grid and all 140 in English with the KD-tree. All 48 packaging checks passed. Both ZIP formats passed installation and upgrade tests from 2.3.1, including a restart. macOS was not tested.

With X symmetry enabled in Edit Mode, a simulated `G` move mirrored the selected vertex's displacement on the opposite side. With `Shift+F`, the unselected counterpart stayed in place. See the [Mesh Symmetry proposal](ROADMAP.md#mesh-symmetry-in-edit-mode) for the cases to consider.

**3.0.2** (2026-12-06)

- On Windows with Blender 5.3.0, the headless tests cover exact-fit and exceeded point budgets, stationary transform-only references in Edit Mode, and geometry dependencies through parenting, a constraint, a driver, a modifier, and Geometry Nodes. The normal tests compare face and vertex normals and tessellation on a nonplanar concave n-gon with Blender's translation and the full BMesh update.
- The Blender translate operator and Snaxis were compared with four [transform options](details.en.md#blender-transform-options). Auto Merge left one vertex with Blender and two with Snaxis. Affect Only Parents kept the child at X=2 with Blender and moved it to X=3 with Snaxis. Affect Only Origins left the mesh vertex at world X=2 with Blender and moved it to X=3 with Snaxis. With linear proportional editing, the neighboring vertex moved by 0.667 units with Blender and stayed in place with Snaxis.
- macOS was not tested.

**3.0.1** (2026-12-05)

On Windows with Blender 5.3.0, the source passed 69 headless checks and 114 UI checks. One source UI check needs installed add-on preferences. The packing test passed all 48 checks and ran in a temporary checkout. macOS was not tested.

- The 3.0.0 reproducer kept a flat face normal after moving a vertex of a concave n-gon out of its plane. It also included five targets that followed a move through constraints, a driver, a mirror object, or Geometry Nodes. The headless cases compare normals and triangulation to Blender's translate operator, exercise Mirror and the active shape key, and verify dependent targets are excluded. Fault injection in Object and Edit Mode checks rollback after the second mover writes and a restore throws. The tests cover repeating a move in its original context and rejecting one recorded in another mode.
- Orthographic and perspective fixtures cover axis and plane tracking with an oblique or face-on view, plus bounded motion close to a degenerate view. The UI tests check continuity on navigation, snapping under constraints, same-scene guides, Local View isolation, Quad View projection, and cleanup on window close. They also inject failures in draw and modal handler installation. Closing a move drops its indexed snapshots and restoring settings uses the originating scene.
- GPU blend and depth are restored even if setup fails. Blender's `blf` API exposes setters for the shared font size and color. The labels set those values again before drawing each label. The 2.x transition cases continue to check the documented identifier change and defaults. Automatic legacy migration would conflict with the extension review policy, so the guides give the manual replacements.

**3.0.0** (2026-12-04)

On Windows with Blender 5.3.0, the source and both installed packages passed all 61 headless checks. The installed extension passed all 103 UI checks in Japanese. The 49 packaging checks passed. Both 2.3.1 transition tests passed, including preservation of add-on preferences when updating the extension in the same repository.

**2.3.1** (2026-12-04)

On Windows with Blender 5.3.0, all 61 headless checks passed from the source folder and both installed packages. The installed extension passed all 103 UI checks with Japanese selected. Both ZIPs passed the 49 packaging checks. Legacy upgrades from 2.1.0 and 2.3.0 removed the old cache and retained preferences across a restart. The extension upgrade from 2.3.0 retained preferences and a customized shortcut.

**2.3.0** (2026-11-28): the Blender Extensions review (own keymap item on Shift+F, no copy check, no legacy handling)

| Where | Blender | What | Result |
|---|---|---|---|
| Windows 11, real display (Intel Core i7-12700F, 16 GB) | 5.3.0 | Keymap precedence in a real window: an item in the add-on's 3D View keymap fires on a free key (J, Shift+F) and not on Shift+G (Blender's mode keymaps take it) | As expected |
| Same | 5.3.0 | UI test from the source folder; against the installed extension (Japanese) | 102 / 102 + 1 skipped (keeping the snap distance on confirm needs installed preferences); 103 / 103 |
| Same | 5.3.0 | Headless tests; legacy ZIP install test; settings upgrade from 2.1.0 across a restart; extension install and restart phases, headless tests against it | 55 / 55; 13 / 13; 3 / 3 and 5 / 5; 17 / 17, 24 / 24, 55 / 55 |
| GitHub Actions, Linux | 4.0.2, 4.2.23, 5.2.4 | Headless tests from the source folder, ZIP contents (49 checks), legacy ZIP install test, settings upgrade from 2.1.0 | All pass, nothing skipped |
| GitHub Actions, Linux | 4.2.23, 5.2.4, 5.3.0 | Extension: validate and build, install and restart phases, headless tests against the installed extension | All pass, nothing skipped |
| GitHub Actions, Linux, Xvfb | 4.2.23, 5.2.4, 5.3.0 | UI test against the installed extension, with the grid and the KD-tree | 103 / 103 each, nothing skipped |
| GitHub Actions, Linux, Xvfb | 4.0.2, 5.2.4 | UI test from the source folder, the grid and the KD-tree (release gate, dry run) | 102 / 102 each, 1 skipped as above |

The UI test checks behavior and that the panels draw without errors; on the virtual display the screenshots come out black, so what the overlay looks like was checked on the real display only (screenshots in `assets/listing/`, Blender 5.3.0).

Not checked:

- macOS, and Linux on a real display (only the virtual display in CI)
- the extension installed from extensions.blender.org itself (only from the ZIP, as Install from Disk does), and updating it there
- a real HiDPI monitor (interface scale 2 stands in for it), several windows, Quad View, pen tablets
- how snapping feels to a person (`tests/manual_ui_setup.py` builds a scene for that)

## Distribution

From 2.1.0 the same sources ship in two ZIPs on GitHub Releases ([#38](https://github.com/marc2825/Snaxis/issues/38)). The legacy add-on uses `bl_info` and installs as `snaxis` on Blender 4.0+. The extension uses `blender_manifest.toml` and installs as `bl_ext.<repository>.snaxis` on Blender 4.2+. The extension ZIP is also the one uploaded to [Blender Extensions](https://extensions.blender.org/add-ons/snaxis/). The listing text and update steps are in [EXTENSIONS.md](EXTENSIONS.md).

The add-on was called Smart Clipping up to 2.1.0. The visible name became Snaxis and the extension ID became `snaxis` in 2.1.1. Starting with 3.0.0, the legacy module is `snaxis`, the operator is `view3d.snaxis_move`, and the scene and panel IDs start with `snaxis_` and `SNAXIS_PT_` respectively. See the [upgrade guide](details.en.md#updating-from-2x) for the 2.x transition.

What differs between the two at run time:

- **Module name**: the code uses `__package__` (preferences, translations) and never a literal module name.
- **`bl_info`**: kept for the legacy add-on; Blender ignores it in an extension and uses the manifest.
- **Updating**: Blender's extension manager unloads an extension's modules when it updates one. The legacy add-on asks users to restart Blender after installing over an older version; the add-on does not reload modules or touch `sys` itself (2.3.0 removed that, as the platform asks).
- **Both enabled**: they register the same operators, panels, Scene properties and keymap item, so users turn one off before enabling the other (the guide says so). The add-on registers normally and does not look for another copy (2.3.0 removed that check, as the platform's review asked).
- **Preferences** are stored per module. Both 3.x formats read the same scene properties from a `.blend` file. Check the shortcut in Preferences after switching formats.

### What the add-on may register

The Blender Extensions review (2.2.0) set these limits; keep to them when changing registration:

- **Keymaps**: only the add-on's own item, added to the add-on keyconfig on register and removed on unregister, in the keymap of the editor it works in (`"3D View"`, `space_type="VIEW_3D"`). No items in window-level or mode keymaps, no changes to Blender's or the user's keymap items (reading the user keymap to show the key in the preferences is fine; the user changes it there or in Preferences > Keymap).
- **No other copy checks**: register normally.
- **No handling of older versions**: no load handlers, timers or property migrations for earlier versions, no reloading of modules or changes to `sys.modules`.

`tests/headless_test_runner.py` (`keymap_own_item_only`) checks that register and unregister add and remove only the add-on's item and leave every other keymap item as it was.

### License and publishing conditions

The whole repository is GPL-3.0-or-later from 2.0.3 ([#20](https://github.com/marc2825/Snaxis/issues/20)). Releases up to 2.0.2 were published under MIT and stay so. Every Python file starts with `SPDX-FileCopyrightText` and `SPDX-License-Identifier: GPL-3.0-or-later`; add the same two lines to new files.

| Channel | License | Conditions |
|---|---|---|
| GitHub Releases (both ZIPs) | GPL-3.0-or-later; 2.0.2 and earlier MIT | Each ZIP carries the license text (`snaxis/LICENSE`, or `LICENSE` in the extension), and its sources keep their SPDX lines (`tests/package_test.py`, `tests/install_zip_test.py`). For Blender's own position on add-ons and the GPL, see its [license page](https://www.blender.org/about/license/) and [FAQ](https://www.blender.org/support/faq/). |
| [Blender Extensions](https://extensions.blender.org/) (from 2.1.0) | GPL-3.0-or-later, declared as `license = ["SPDX:GPL-3.0-or-later"]` | From the [terms of service](https://extensions.blender.org/terms-of-service/): add-ons must be wholly compliant with GPL v3 or later (1.1); images, SVG files, fonts and other assets bundled in the extension must be CC0 (1.2); copyright holders of bundled code are credited in the manifest (1.3); "Blender" is not part of the name (2.1), and no Blender logo appears in icons, thumbnails or previews (2.2); the code is reviewable Python only (3.5, 3.6); the extension is self-contained and loads no remote code (5.1). The [manifest](https://docs.blender.org/manual/en/latest/advanced/extensions/getting_started.html) needs `blender_version_min` of at least 4.2.0 and a tagline of up to 64 characters without end punctuation; see also [Licenses](https://docs.blender.org/manual/en/latest/advanced/extensions/licenses.html). |

The release ZIPs hold no images or fonts. `assets/` (logo, demo) is part of the repository under its license, and would have to be CC0 before any of it goes into an extension package.

## Versions

`bl_info["version"]` in `snaxis/__init__.py` is the single source of truth, and the project follows Semantic Versioning.

`python scripts/versioning.py` checks that these agree with it:

- `version` in `snaxis/blender_manifest.toml`
- the newest released entry in `CHANGELOG.md`
- `version` and `date-released` in `CITATION.cff`
- the version badge in `README.md` and `README.ja.md`
- the example add-on version in `.github/ISSUE_TEMPLATE/bug_report.yml`

The badges are static (`img.shields.io/badge/...`): the ones that ask the GitHub API are often too slow for GitHub's image proxy and show up broken.

## Releasing

1. Bump `bl_info["version"]` and `version` in `snaxis/blender_manifest.toml`, move the changes under a new `## [X.Y.Z] - YYYY-MM-DD` heading in `CHANGELOG.md`, and update `CITATION.cff`, the README version badges and the bug report template's example version. Run `python scripts/versioning.py`.
2. Merge to `main` with CI passing.
3. Optionally preview the package: `gh workflow run release-addon.yml -f version=X.Y.Z` runs the UI tests and builds both ZIPs, their checksums, and the release notes as a workflow artifact without publishing anything.
4. Tag the release commit (subject `release: X.Y.Z`; it is the release once tagged, so do not mark it "not tagged yet") and push the tag: `git tag vX.Y.Z && git push origin vX.Y.Z`. The UI tests run first, on Blender 4.0.2 and 5.2.4 with both snap search backends, and against the installed extension on 4.2.23 and 5.2.4; the release is published only when they pass. If one fails for a reason that is not the add-on's (the virtual display), re-run the failed jobs.
5. Install the published ZIPs in Blender once to confirm they load.
6. Upload the published extension ZIP to extensions.blender.org as a new version ([steps](EXTENSIONS.md#updating-the-listing-the-owner)).

The changelog section becomes the body of the GitHub release, so keep it short and written for users. The release workflow fails if the tag does not match `bl_info`; otherwise it attaches `snaxis-vX.Y.Z.zip`, `snaxis-vX.Y.Z-extension.zip` and a `.sha256` for each.

`python scripts/package_addon.py` builds the same ZIPs locally in `dist/` (`--format legacy` or `extension` for one of them).
