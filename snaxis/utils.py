# SPDX-FileCopyrightText: 2026 marc2825
# SPDX-License-Identifier: GPL-3.0-or-later

import math

import numpy as np
from mathutils import Matrix, Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_location_3d

# Defaults when the preferences are unavailable.
DEFAULT_SNAP_DISTANCE_PX = 30
DEFAULT_VERTEX_BUDGET = 50_000
MAX_VERTEX_BUDGET = 500_000

# Snap Distance range (px at interface scale 1) and the factor per key / wheel step.
SNAP_DISTANCE_MIN_PX = 1
SNAP_DISTANCE_MAX_PX = 1000
SNAP_DISTANCE_STEP = 1.25

# Snap Search methods; both find the same candidates.
SEARCH_GRID = "GRID"
SEARCH_KDTREE = "KDTREE"
SEARCH_BACKENDS = (SEARCH_GRID, SEARCH_KDTREE)
DEFAULT_SEARCH_BACKEND = SEARCH_GRID

# Snap Behavior preference.
SNAP_EXACT = "EXACT"   # jump onto it; Ctrl held = no snapping
SNAP_PULL = "PULL"     # pull towards it; Ctrl held = exact
DEFAULT_SNAP_BEHAVIOR = SNAP_EXACT

# Snap state during a move (for drawing and labels).
STATE_NONE = "NONE"        # no snap point in reach
STATE_FREE = "FREE"        # Ctrl held: snapping off
STATE_PULLING = "PULLING"  # pulled towards a snap point (Gradual Pull)
STATE_SNAPPED = "SNAPPED"  # exactly on a snap point
# A constraint or lock keeps the point off the snap point; it sits as close as it can.
STATE_PROJECTED = "PROJECTED"

# Snap To (scene setting). The identifiers are saved in .blend files: do not rename.
SCOPE_ITEMS = [
    ("SELF", "Same Mesh",
     "Snap to other vertices of the meshes being edited (Edit Mode)"),
    ("SELECTED", "Selected Objects",
     "Snap to the other selected meshes. In Object Mode only the active object moves"),
    ("VISIBLE", "Visible Objects",
     "Snap to every visible mesh, nearest first, up to the snap point limit"),
    ("COLLECTION", "Collection",
     "Snap to the visible meshes in a collection and its child collections"),
]
SCOPE_ORDER = tuple(item[0] for item in SCOPE_ITEMS)
SCOPE_NAMES = {item[0]: item[1] for item in SCOPE_ITEMS}

_AXIS_INDEX = {"X": 0, "Y": 1, "Z": 2}


def object_center_world(obj) -> Vector:
    """World-space bounding box center of a mesh; the origin for other objects."""
    if obj.type == "MESH" and obj.bound_box:
        center_local = sum((Vector(c) for c in obj.bound_box), Vector()) / 8.0
        return obj.matrix_world @ center_local
    return obj.matrix_world.translation.copy()


def world_to_screen(region, rv3d, world_co) -> "Vector | None":
    """World point to region pixels, or None if the projection is unavailable."""
    screen = location_3d_to_region_2d(region, rv3d, world_co)
    return screen if screen is not None and all(map(math.isfinite, screen)) else None


def screen_to_world(region, rv3d, mouse_xy, depth_location) -> "Vector | None":
    """Region pixel coordinates to a world point at the depth of *depth_location*."""
    if region.width <= 0 or region.height <= 0:
        return None
    try:
        world = region_2d_to_location_3d(region, rv3d, mouse_xy, depth_location)
    except (ValueError, ZeroDivisionError):
        return None  # singular view or point at infinity
    return world if world is not None and all(map(math.isfinite, world)) else None


def pixel_world_size(region, rv3d, world_co) -> "float | None":
    """World length of one screen pixel at the depth of *world_co*; None if behind the view."""
    screen = world_to_screen(region, rv3d, world_co)
    if screen is None:
        return None
    a = screen_to_world(region, rv3d, screen, world_co)
    b = screen_to_world(region, rv3d, screen + Vector((1.0, 0.0)), world_co)
    if a is None or b is None:
        return None
    size = (b - a).length
    return size if math.isfinite(size) else None


def world_to_local_matrix(local_to_world: Matrix) -> Matrix:
    """Map a world delta to a local delta, ignoring collapsed (zero-scale) axes."""
    linear = np.asarray(local_to_world, dtype=np.float64)
    scales = np.linalg.norm(linear, axis=0)
    scales[scales == 0.0] = 1.0
    # Unit columns, so the rank test sees directions only; rcond = float32 eps
    # because Blender matrices carry float32 rounding.
    inverse = np.linalg.pinv(linear / scales, rcond=np.finfo(np.float32).eps)
    return Matrix(inverse / scales[:, None])


def _child_of_channels(matrix, rotation_mode, use_rotation, use_scale) -> Matrix:
    """Keep only the enabled rotation and scale channels of a Child Of matrix."""
    order = "XYZ" if rotation_mode in {"QUATERNION", "AXIS_ANGLE"} else rotation_mode
    rotation = matrix.to_euler(order)
    for i, enabled in enumerate(use_rotation):
        if not enabled:
            rotation[i] = 0.0
    scale = [matrix.col[i].length if enabled else 1.0 for i, enabled in enumerate(use_scale)]
    return rotation.to_matrix() @ Matrix.Diagonal(scale)


def _child_of_translation(obj, constraint) -> "Matrix | None":
    """How a world-space Child Of constraint changes a translation delta."""
    use_location = [getattr(constraint, f"use_location_{axis}") for axis in "xyz"]
    identity = Matrix.Identity(3)
    if not any(use_location):
        return identity
    if constraint.owner_space != "WORLD" or constraint.target_space != "WORLD":
        return None

    target = constraint.target
    parent = target.matrix_world.to_3x3()
    rotation_mode = target.rotation_mode
    if constraint.subtarget:
        bone = target.pose.bones.get(constraint.subtarget) if target.pose else None
        if bone is None:
            return None
        parent = parent @ bone.matrix.to_3x3()
        rotation_mode = bone.rotation_mode

    inverse = constraint.inverse_matrix.to_3x3()
    use_rotation = [getattr(constraint, f"use_rotation_{axis}") for axis in "xyz"]
    use_scale = [getattr(constraint, f"use_scale_{axis}") for axis in "xyz"]
    if not all(use_location + use_rotation + use_scale):
        parent = _child_of_channels(parent, rotation_mode, use_rotation, use_scale)
        inverse = _child_of_channels(inverse, obj.rotation_mode, use_rotation, use_scale)
    transform = parent @ inverse
    for i, enabled in enumerate(use_location):
        if not enabled:
            transform[i] = identity[i]
    # Partial Influence blends linearly between unconstrained and constrained.
    influence = constraint.influence
    return (1.0 - influence) * identity + influence * transform


def _triangle_parent_rotation(obj) -> "Matrix | None":
    """Orientation of a three-vertex parent, in the parent mesh's local space."""
    import bpy

    parent = obj.parent.evaluated_get(bpy.context.evaluated_depsgraph_get())
    if parent.type != "MESH":
        return None
    vertices = parent.data.vertices
    if max(obj.parent_vertices) >= len(vertices):
        return None
    a, b, c = (vertices[i].co for i in obj.parent_vertices)
    x = (b - a).normalized()
    z = x.cross(c - a).normalized()
    if not z.length_squared:
        return None
    return Matrix((x, z.cross(x), z)).transposed()


def _parent_translation(obj) -> "Matrix | None":
    """Map location deltas without using the child's own rotation or scale."""
    parent = obj.parent
    if parent is None:
        return Matrix.Identity(3)
    inverse = obj.matrix_parent_inverse.to_3x3()
    if obj.parent_type == "VERTEX":
        # One vertex supplies only a world-space origin.
        return inverse
    transform = parent.matrix_world.to_3x3()
    if obj.parent_type == "BONE":
        bone = parent.pose.bones.get(obj.parent_bone) if parent.pose else None
        if bone is not None:
            pose = bone.matrix_channel if bone.bone.use_relative_parent else bone.matrix
            transform = transform @ pose.to_3x3()
    elif obj.parent_type == "VERTEX_3":
        # Preserve Blender's evaluated orientation (including remapped vertex indices)
        # whenever the child's basis still contains all three directions.
        if obj.matrix_basis.to_3x3().determinant() != 0.0:
            return None
        rotation = _triangle_parent_rotation(obj)
        if rotation is None:
            return None
        transform = transform @ rotation
    elif obj.parent_type != "OBJECT":
        return None
    return transform @ inverse


def world_to_location_matrix(obj) -> Matrix:
    """Map a world delta to a delta of ``obj.location`` in its parent space."""

    constraints = [constraint for constraint in obj.constraints
                   if constraint.type == "CHILD_OF" and constraint.target is not None
                   and constraint.is_valid and not constraint.mute and constraint.influence > 0]
    if obj.parent is None and not constraints:
        return Matrix.Identity(3)
    local_to_world = _parent_translation(obj)
    if local_to_world is None:
        return obj.matrix_basis.to_3x3() @ world_to_local_matrix(obj.matrix_world.to_3x3())
    for constraint in constraints:
        transform = _child_of_translation(obj, constraint)
        if transform is None:
            # Other spaces or vertex-group targets: use the evaluated matrix.
            return obj.matrix_basis.to_3x3() @ world_to_local_matrix(obj.matrix_world.to_3x3())
        local_to_world = transform @ local_to_world
    return world_to_local_matrix(local_to_world)


def constraint_axes(mode: "str | None") -> frozenset:
    """Axes a constraint mode allows movement along.

    *mode*: None = free, "X" / "Y" / "Z" = one axis, "YZ" / "XZ" / "XY" = plane.
    """
    if not mode:
        return frozenset(_AXIS_INDEX)
    return frozenset(mode)


def apply_constraint(movement: Vector, mode: "str | None") -> Vector:
    """Copy of *movement* with the axes blocked by *mode* set to zero."""
    m = movement.copy()
    if not mode:
        return m
    allowed = constraint_axes(mode)
    for axis, idx in _AXIS_INDEX.items():
        if axis not in allowed:
            m[idx] = 0.0
    return m


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


# ----------------------------------------------------------------------
# Move logic without bpy state (testable)
# ----------------------------------------------------------------------

_ALIGN_CYCLE = ((), ("X",), ("Y",), ("Z",))


def next_align_axes(axes) -> tuple:
    """Align Only after pressing A: Off -> X -> Y -> Z -> Off; several axes -> Off."""
    current = tuple(sorted(axes))
    if current not in _ALIGN_CYCLE:
        return ()
    return _ALIGN_CYCLE[(_ALIGN_CYCLE.index(current) + 1) % len(_ALIGN_CYCLE)]


def scope_available(scope, is_edit, has_collection, has_other_selected) -> bool:
    """Whether Snap To *scope* can have targets in this move.

    Same Mesh: Edit Mode only.  Selected Objects in Object Mode: needs a selected
    mesh that does not move.
    """
    if scope == "SELF":
        return is_edit
    if scope == "SELECTED":
        return is_edit or has_other_selected
    if scope == "COLLECTION":
        return has_collection
    return scope in SCOPE_ORDER


def next_scope(current, is_edit, has_collection, has_other_selected) -> str:
    """Snap To after pressing S: the next available scope in SCOPE_ORDER."""
    start = SCOPE_ORDER.index(current) if current in SCOPE_ORDER else -1
    for step in range(1, len(SCOPE_ORDER) + 1):
        scope = SCOPE_ORDER[(start + step) % len(SCOPE_ORDER)]
        if scope_available(scope, is_edit, has_collection, has_other_selected):
            return scope
    return current


def snap_rule(behavior, ctrl_held) -> tuple:
    """``(search, exact)``: whether to snap at all, and whether to land exactly.

    Ctrl turns Snap Exactly off and makes Gradual Pull exact.
    """
    if behavior == SNAP_PULL:
        return True, bool(ctrl_held)
    return not ctrl_held, True


def step_snap_distance(px, steps) -> int:
    """Snap Distance after *steps* (+ up, - down) steps of SNAP_DISTANCE_STEP.

    Each step changes it by at least 1 px; the result stays in range.
    """
    value = int(px)
    for _ in range(abs(int(steps))):
        if steps > 0:
            value = max(value + 1, round(value * SNAP_DISTANCE_STEP))
        else:
            value = min(value - 1, round(value / SNAP_DISTANCE_STEP))
    return max(SNAP_DISTANCE_MIN_PX, min(SNAP_DISTANCE_MAX_PX, value))


def snap_distance_on_screen(px, ui_scale) -> float:
    """Snap Distance in screen px: the setting times the interface scale."""
    return float(px) * (ui_scale if ui_scale and ui_scale > 0.0 else 1.0)


def snap_distance_steps(event_type, value, alt=False, ctrl=False, shift=False,
                        oskey=False) -> int:
    """Snap Distance steps for an event during a move (0 = none).

    PageUp / PageDown, or Alt+Wheel (the plain wheel still zooms).
    """
    if value != "PRESS":
        return 0
    if event_type == "PAGE_UP":
        return 1
    if event_type == "PAGE_DOWN":
        return -1
    if alt and not (ctrl or shift or oskey):
        if event_type == "WHEELUPMOUSE":
            return 1
        if event_type == "WHEELDOWNMOUSE":
            return -1
    return 0


def pull_ratio(screen_dist, threshold_px, strength) -> float:
    """Share of the way to a snap point that Gradual Pull moves (0..strength)."""
    return clamp01(1.0 - screen_dist / max(1.0, threshold_px)) * strength
