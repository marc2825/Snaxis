<!-- File: README.md -->
<p>
  <img src="assets/logo.svg" alt="Snaxis" height="96" align="middle">
  &nbsp;
  <a href="https://github.com/marc2825/Snaxis/releases/latest"><img src="https://img.shields.io/badge/version-3.0.4-blue" alt="Version 3.0.4" align="middle"></a>
  <a href="https://www.blender.org/"><img src="https://img.shields.io/badge/Blender-4.0%2B-orange?logo=blender&amp;logoColor=white" alt="Blender 4.0+" align="middle"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--or--later-green" alt="License: GPL-3.0-or-later" align="middle"></a>
</p>

<p>
  <a href="https://extensions.blender.org/add-ons/snaxis/"><img src="https://img.shields.io/badge/Blender%20Extensions-Get%20Snaxis-E87D0D?style=for-the-badge&amp;logo=blender&amp;logoColor=white&amp;labelColor=265787" alt="Get Snaxis on Blender Extensions"></a>
</p>

<p>
  <a href="README.ja.md"><img src="https://img.shields.io/badge/README-%E6%97%A5%E6%9C%AC%E8%AA%9E-1f6feb?style=for-the-badge&amp;labelColor=0d419d" alt="日本語のREADME"></a>
  <a href="README.md"><img src="https://img.shields.io/badge/README-%E2%9C%93%20English-2ea44f?style=for-the-badge&amp;labelColor=1a7f37" alt="README in English (this page)"></a>
</p>

**Snaxis (formerly Smart Clipping) is a Blender add-on that provides smart guides for intuitive vertex snapping and per-axis alignment.** Inspired by [Smart Guides](https://support.microsoft.com/en-us/office/guides-for-arranging-things-on-a-slide-33854dfa-e0d1-43ff-8971-667b19512de3) in PowerPoint, it shows dynamic guide lines to nearby vertices while moving, making it easy to snap or align along individual axes.

![In Edit Mode a vertex is moved and snapped onto a vertex of another object, then slid along the X axis, lining its X coordinate up with nearby vertices and with vertices of its own mesh (top: perspective view, bottom: front view)](assets/teaser.gif)

The `tests/` folder includes the [demo scene](tests/teaser.blend) and seven guided tests in [English](tests/Snaxis-Manual-3.0.4.en.blend) and [Japanese](tests/Snaxis-Manual-3.0.4.ja.blend), saved in Blender 5.3.

## Key features

- **Snap to vertices**: when the moving element comes close to a nearby vertex, a guide line appears and it snaps to the exact position.
- **Align a single axis**: match the nearest coordinate among candidate vertices on just one axis (X, Y or Z).
- **Works with axis and plane constraints**: as with Blender's own move, you can snap while constrained to an axis or a plane.
- **Flexible targets**: works in both Object Mode and Edit Mode, and you can choose what to snap to (the same mesh / selected objects / everything visible / a collection). The interface is also available in Japanese.

## Installation and usage

### Blender 4.2 or later (recommended)

Snaxis is available on [Blender Extensions](https://extensions.blender.org/add-ons/snaxis/), the official extensions platform.

1. Open **Preferences → Get Extensions** in Blender. Allow online access if Blender asks for it.
2. Search for **Snaxis** and click **Install**.

### Blender 4.0 / 4.1, or installing from a ZIP

1. Download the ZIP for your Blender from [Releases](https://github.com/marc2825/Snaxis/releases/latest) (no need to unzip it):
   - Blender 4.2 or later: `snaxis-vX.Y.Z-extension.zip` (an extension)
   - Blender 4.0 / 4.1: `snaxis-vX.Y.Z.zip` (a legacy add-on)
2. Choose the ZIP under **Preferences → Add-ons → Install from Disk** (**Install** on 4.1 and older) and enable it.

### Usage

Select an object or vertices, press `Shift+F` and move the mouse. Left click confirms, right click cancels.

> **[Switching from a ZIP to Blender Extensions?](docs/details.en.md#extension-or-legacy-add-on)** Disable the copy you installed from the ZIP first, then set your add-on preferences again and check your shortcut.

> **[Updating from 2.x?](docs/details.en.md#updating-from-2x)** Disable any separate 2.x copy before enabling 3.x. Recheck your shortcut and Snaxis settings in existing `.blend` files.

## Keys during a move

| Key | Action |
|---|---|
| Left click / `Enter` | Confirm |
| Right click / `Esc` | Cancel |
| `Ctrl` (hold) | Temporarily disable snapping (Snap Exactly mode) / Snap exactly (Gradual Pull mode) |
| `X` `Y` `Z` (with `Shift`: plane) | Constrain to an axis or a plane |
| `A` | Cycle through **Align Only** options (Off → X → Y → Z) |
| `S` | Cycle through available **Snap To** targets |
| `PageUp` / `PageDown` (or `Alt` + wheel) | Make the snap distance (the dashed ring) larger / smaller |

The status bar also shows these keys during a move.

## Snap settings

Open the sidebar (`N`) → **Tool** → **Snaxis**. (Expand **'Limits and Display'** for the last two settings.)

| Setting | Default | What it does |
|---|---|---|
| Snap To (`S`) | Visible Objects | Choose a snap target from { Same Mesh \| Selected Objects \| Visible Objects \| Collection }. |
| Align Only (`A`) | Off | Align to the nearest candidate coordinate on one axis { X \| Y \| Z }. **(This is closest to how PowerPoint’s [Smart Guides](https://support.microsoft.com/en-us/office/guides-for-arranging-things-on-a-slide-33854dfa-e0d1-43ff-8971-667b19512de3) work.)** |
| Snap Distance | 30 px | Snapping starts when the **2D screen distance** from the moving point to a candidate snap position is within this radius (the dashed ring). |
| Snap Behavior | Snap Exactly | Snap immediately or use Gradual Pull for a stronger pull as you get closer. |
| Snap Point Limit | 50,000 | Limit how many candidate points Snaxis collects when a move starts, including points outside the ring. |

See the [guide](docs/details.en.md) for all settings and viewport indicators.

## Behavior and notes

- **Shortcut**: `Shift+F` in the 3D Viewport, a key Blender leaves free there. You can change or turn off the key in the add-on preferences. (Up to 2.2.0 it was `Shift+G`, in place of Select Grouped / Select Similar.)
- **Reference point**: what snaps is the active object's origin in Object Mode, and the average position of the selected vertices in Edit Mode.
- **Extension and legacy add-on**: turn one off before enabling the other. When switching formats, set your add-on preferences in the new copy and check your shortcut. See [Extension or legacy add-on](docs/details.en.md#extension-or-legacy-add-on).
- **Upgrading from v1.x**: right click now cancels, and snapping onto vertices automatically is the default. The gradual pull of v1.x is available as **Snap Behavior → Gradual Pull**. If you are upgrading from v1.1.x or earlier, remove the old version (module `src`) first.

## Links

- [Guide](docs/details.en.md) ([日本語](docs/details.md)) / [Changelog](CHANGELOG.md) / [Developer guide](docs/DEVELOPMENT.md)
- Ask questions in [Discussions](https://github.com/marc2825/Snaxis/discussions) and report bugs in [Issues](https://github.com/marc2825/Snaxis/issues) ([Support](SUPPORT.md)). Please report vulnerabilities privately, following [SECURITY.md](SECURITY.md).
- Ideas and requests for improvements are very welcome, in [Discussions](https://github.com/marc2825/Snaxis/discussions) or [Issues](https://github.com/marc2825/Snaxis/issues).

## License

[GPL-3.0-or-later](LICENSE) Copyright (c) 2026 marc2825

Note: versions up to v2.0.2 (before the official distribution) were distributed under the MIT License.

## Updates

- **December 16, 2026:** Snaxis passed review and is now available on [Blender Extensions](https://extensions.blender.org/add-ons/snaxis/)! On Blender 4.2 or later, you can install it from **Preferences → Get Extensions**.
- **November 25, 2026:** Renamed from Smart Clipping to Snaxis (2.1.1). Links to the old repository still work.
- **November 22, 2026:** Featured on [MODELING HAPPY](https://modelinghappy.com/archives/71644) as Smart Clipping! We are now preparing for the official distribution.
