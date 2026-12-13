# Snaxis roadmap

## Mesh Symmetry in Edit Mode

**Under consideration.** No release is scheduled.

In 3.0.4, moving one side of a symmetric mesh with `Shift+F` leaves its unselected counterpart in place. Selecting both sides translates them in the same direction. For now, use Blender's `G` with [Mesh Symmetry](details.en.md#blender-transform-options) enabled.

Explore whether Snaxis can follow Blender's X, Y and Z symmetry settings while snapping. Compare each case with Blender's standard move on the same mesh.

- Move one vertex of a mirrored pair, then select both. Check single axes, combined axes and vertices on the symmetry plane.
- Check how mirrored vertices affect the selection center. Exclude vertices that move with the selection from snap targets.
- Check hidden vertices, locked shape keys and multiple meshes in Edit Mode.
- Verify both sides after confirming, cancelling, undoing and redoing a move.
