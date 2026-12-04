<!-- File: README.md -->
<p>
  <img src="assets/logo.svg" alt="Snaxis" height="96" align="middle">
  &nbsp;
  <a href="https://github.com/marc2825/Snaxis/releases/latest"><img src="https://img.shields.io/badge/version-2.3.1-blue" alt="Version 2.3.1" align="middle"></a>
  <a href="https://www.blender.org/"><img src="https://img.shields.io/badge/Blender-4.0%2B-orange?logo=blender&amp;logoColor=white" alt="Blender 4.0+" align="middle"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--or--later-green" alt="License: GPL-3.0-or-later" align="middle"></a>
</p>

<p>
  <a href="README.ja.md"><img src="https://img.shields.io/badge/README-%E6%97%A5%E6%9C%AC%E8%AA%9E-1f6feb?style=for-the-badge&amp;labelColor=0d419d" alt="日本語のREADME"></a>
  <a href="README.md"><img src="https://img.shields.io/badge/README-%E2%9C%93%20English-2ea44f?style=for-the-badge&amp;labelColor=1a7f37" alt="README in English (this page)"></a>
</p>

**Snaxis (formerly Smart Clipping) is a Blender add-on that shows guide lines to nearby vertices while you move, so that you can snap to them intuitively.** It works like [Smart Guides](https://support.microsoft.com/en-us/office/guides-for-arranging-things-on-a-slide-33854dfa-e0d1-43ff-8971-667b19512de3) in PowerPoint, letting you quickly line up objects and vertices with the vertices of other shapes.

![In Edit Mode a vertex is moved and snapped onto a vertex of another object, then slid along the X axis, lining its X coordinate up with nearby vertices and with vertices of its own mesh (top: perspective view, bottom: front view)](assets/teaser.gif)

## Key features

- **Snap to vertices**: when the moving element comes close to a nearby vertex, a guide line appears and it snaps to the exact position.
- **Align a single axis**: line up only the X, Y or Z coordinate with nearby vertices.
- **Works with axis and plane constraints**: as with Blender's own move, you can snap while constrained to an axis or a plane.
- **Flexible targets**: works in both Object Mode and Edit Mode, and you can choose what to snap to (the same mesh / selected objects / everything visible / a collection). The interface is also available in Japanese.

## Installation and usage

1. Download the ZIP for your Blender from [Releases](https://github.com/marc2825/Snaxis/releases/latest) (no need to unzip it):
   - Blender 4.2 or later: `snaxis-vX.Y.Z-extension.zip` (an extension)
   - Blender 4.0 / 4.1: `snaxis-vX.Y.Z.zip` (a legacy add-on)
2. Choose the ZIP under **Preferences → Add-ons → Install from Disk** (**Install** on 4.1 and older) and enable it.
3. Select an object or vertices, press `Shift+F` and move the mouse. Left click confirms, right click cancels.

## Keys during a move

| Key | Action |
|---|---|
| Left click / `Enter` | Confirm |
| Right click / `Esc` | Cancel |
| `Ctrl` (hold) | Turn snapping off temporarily |
| `X` `Y` `Z` (with `Shift`: plane) | Constrain to an axis or a plane |
| `A` | Switch the axis to align (off → X → Y → Z) |
| `S` | Switch what to snap to |
| `PageUp` / `PageDown` (or `Alt` + wheel) | Make the snap distance (the dashed ring) larger / smaller |

While a move runs, the status bar also shows these keys. Settings are in the sidebar (`N`) > **Tool** tab > **Snaxis**. See the [guide](docs/details.en.md) for what the viewport shows and every setting.

## Behavior and notes

- **Shortcut**: `Shift+F` in the 3D Viewport, a key Blender leaves free there. You can change or turn off the key in the add-on preferences. Up to 2.2.0 it was `Shift+G`, in place of Select Grouped / Select Similar.
- **Reference point**: what snaps is the active object's origin in Object Mode, and the median of the selected vertices in Edit Mode.
- **Extension and legacy add-on**: turn one off before enabling the other; both on at once register the same tool twice. Settings in the add-on preferences and a changed shortcut do not carry over between them. See [Extension or legacy add-on](docs/details.en.md#extension-or-legacy-add-on) for switching.
- **Renamed from Smart Clipping**: from 2.1.1 the add-on is called Snaxis, and its ZIPs are `snaxis-…`. It is the same add-on: installing the new legacy ZIP over Smart Clipping keeps your settings. The extension's id changed from `smart_clipping` (2.1.0) to `snaxis`, so remove a 2.1.0 extension before installing this one.
- **Upgrading from v1.x**: right click now cancels, and snapping onto vertices automatically is the default. The gradual pull of v1.x is available as **Snap Behavior → Gradual Pull**. If you are upgrading from v1.1.x or earlier, remove the old version (module `src`) first.

## Links

- [Guide](docs/details.en.md) ([日本語](docs/details.md)) / [Changelog](CHANGELOG.md) / [Developer guide](docs/DEVELOPMENT.md)
- Ask questions in [Discussions](https://github.com/marc2825/Snaxis/discussions) and report bugs in [Issues](https://github.com/marc2825/Snaxis/issues) ([Support](SUPPORT.md)). Please report vulnerabilities privately, following [SECURITY.md](SECURITY.md).
- Ideas and requests for improvements are very welcome, in [Discussions](https://github.com/marc2825/Snaxis/discussions) or [Issues](https://github.com/marc2825/Snaxis/issues).

## License

[GPL-3.0-or-later](LICENSE) Copyright (c) 2026 marc2825

Note: versions up to v2.0.2 (before the official distribution) were distributed under the MIT License.

## Updates

- **November 25, 2026:** Renamed from Smart Clipping to Snaxis (2.1.1). Links to the old repository still work.
- **November 22, 2026:** Featured on [MODELING HAPPY](https://modelinghappy.com/archives/71644) as Smart Clipping! We are now preparing for the official distribution.
