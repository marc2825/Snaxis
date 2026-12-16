# Snaxis roadmap

These are open questions and proposals for Snaxis after 3.0.4. No target versions or dates have been set. The [user guide](details.en.md) describes what works today.

## Release and test coverage

- **Blender Extensions** ([#38](https://github.com/marc2825/Snaxis/issues/38)). Snaxis is now [listed](https://extensions.blender.org/add-ons/snaxis/). Test installation through Get Extensions, then check the shortcut and preferences after restarting Blender. When the next version is [added to the listing](EXTENSIONS.md#updating-the-listing-the-owner), check that updating keeps both.
- **Intermittent Blender 5.2.4 crash** ([#52](https://github.com/marc2825/Snaxis/issues/52)). Repeat the `following_targets` test with and without snap point collection. Reduce the scene to a minimal case that still reproduces the crash on entering Edit Mode. Keep the dependency checks and report any process failure. If it reproduces without Snaxis, share the example with Blender's maintainers.
- **Listing metadata**. Extend the [version checks](DEVELOPMENT.md#versions) to flag mismatches between the package documented for Blender Extensions and its published ZIP. Compare the guide's version and tagline with the ZIP's manifest and check that the download and checksum links name the same release.

## Mesh Symmetry in Edit Mode

In 3.0.4, moving one side of a symmetric mesh with `Shift+F` leaves its unselected counterpart in place. Selecting both sides translates them in the same direction. For now, use Blender's `G` with [Mesh Symmetry](details.en.md#blender-transform-options) enabled.

Explore whether Snaxis can follow Blender's X, Y and Z symmetry settings while snapping. Compare each case with Blender's standard move on the same mesh.

- Move one vertex of a mirrored pair, then select both. Check single axes, combined axes and vertices on the symmetry plane.
- Check how mirrored vertices affect the selection center. Exclude vertices that move with the selection from snap targets.
- Check hidden vertices, locked shape keys and multiple meshes in Edit Mode.
- Verify both sides after confirming, cancelling, undoing and redoing a move.

## Other transform options

- **Proportional Editing**. Compare falloff and connected geometry with Blender's `G`. Check that vertices affected by the falloff cannot become snap targets and that cancelling restores them all.
- **Auto Merge**. Explore merging coincident vertices only on confirmation. Test the merge distance, vertex selection and topology after cancel, undo and redo.
- **Affect Only Parents and Affect Only Origins**. Compare parent and child positions and mesh vertex positions with Blender's `G`. Check that cancelling restores both the transforms and the geometry.
- **Zero-scale children**. Follow up on the remaining limitations after [#57](https://github.com/marc2825/Snaxis/issues/57). Compare Snaxis with `G` for Child Of constraints in non-world spaces, vertex group targets and three-vertex parents whose modifiers change vertex indices. Check the measured displacement and the Snapped or Projected label.

## Controls and viewport

The following ideas come from [#22](https://github.com/marc2825/Snaxis/issues/22).

- **Numeric input during a move**. Try entering a signed distance along a constrained axis before confirming. Check scene units, interaction with snapping, numpad navigation and the final Offset shown in Adjust Last Operation.
- **Moving objects and snap targets**. Make it clear before a move that the Selected Objects setting moves only the selected active object. Explore separate controls for what moves and what supplies targets. Switching targets with `S` should keep the original moving selection through redo.
- **Label placement**. Keep the target and distance labels readable near each other, the sidebar and viewport edges. Check English and Japanese at multiple interface scales on real displays, including macOS and Linux.
