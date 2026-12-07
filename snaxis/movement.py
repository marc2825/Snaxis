# SPDX-FileCopyrightText: 2026 marc2825
# SPDX-License-Identifier: GPL-3.0-or-later

"""Translate the current selection and restore its original coordinates."""

import traceback

import bmesh
from mathutils import Vector

from .utils import apply_constraint, world_to_local_matrix, world_to_location_matrix


# More selected vertices than this raise EditMoveTooLarge.
_MAX_EDIT_MOVE_VERTICES = 500_000
# Most faces + vertices whose normals are updated locally (also at most 1/8 of the
# mesh); past that the whole mesh's normals are updated.
_MAX_LOCAL_NORMAL_ITEMS = 4096


class EditMoveTooLarge(Exception):
    """The Edit Mode selection exceeds the size of an undo snapshot."""


class _ObjectMover:
    """Translates one object; `location` lives in its parent space."""

    __slots__ = ("obj", "init_loc", "to_loc", "lock")

    def __init__(self, obj):
        self.obj = obj
        self.init_loc = obj.location.copy()
        self.to_loc = world_to_location_matrix(obj)
        self.lock = tuple(obj.lock_location)

    def apply(self, delta_world: Vector):
        delta = self.to_loc @ delta_world
        for i, locked in enumerate(self.lock):
            if locked:
                delta[i] = 0.0
        self.obj.location = self.init_loc + delta

    def restore(self):
        self.obj.location = self.init_loc


def _normal_region(bm, initial_coords):
    """Faces and vertices whose normals the move affects; None if too many to cache."""
    limit = min(_MAX_LOCAL_NORMAL_ITEMS, max(32, (len(bm.faces) + len(bm.verts)) // 8))
    if len(initial_coords) > limit:
        return None

    faces = set()
    vertices = set()
    for vertex, _ in initial_coords.values():
        vertices.add(vertex)
        for face in vertex.link_faces:
            faces.add(face)
            if len(faces) + len(vertices) > limit:
                return None
    for face in faces:
        for vertex in face.verts:
            vertices.add(vertex)
            if len(faces) + len(vertices) > limit:
                return None
    return faces, vertices


class _EditMover:
    """Translates the selected vertices of one mesh in Edit Mode."""

    __slots__ = ("obj", "mesh", "bm", "init_cos", "to_local", "to_world", "_normal_region")

    def __init__(self, obj, bm, init_cos):
        self.obj = obj
        self.mesh = obj.data
        self.bm = bm
        self.init_cos = init_cos  # {original vertex index: (live vertex, local co)}
        self._normal_region = _normal_region(bm, init_cos)
        self.to_world = obj.matrix_world.to_3x3()
        self.to_local = world_to_local_matrix(self.to_world)

    def _update_normals(self):
        if self._normal_region is not None:
            faces, vertices = self._normal_region
            try:
                for face in faces:
                    face.normal_update()
                for vertex in vertices:
                    vertex.normal_update()
                    if not vertex.normal.length_squared:
                        # Blender's full update supplies fallback normals for
                        # loose vertices and degenerate geometry.
                        break
                else:
                    return
            except ReferenceError:
                self._normal_region = None
        self.bm.normal_update()

    def _write(self, delta_local: Vector, restoring=False):
        if not self.bm.is_valid or self.obj.data != self.mesh:
            raise ReferenceError("The mesh being moved is no longer in Edit Mode")
        for vert, orig in self.init_cos.values():
            if vert.is_valid:
                vert.co = orig + delta_local
            elif not restoring:
                raise ReferenceError("A selected vertex was removed during the move")
        self._update_normals()
        bmesh.update_edit_mesh(self.mesh, loop_triangles=True, destructive=False)

    def apply(self, delta_world: Vector) -> Vector:
        delta_local = self.to_local @ delta_world
        self._write(delta_local)
        return self.to_world @ delta_local

    def restore(self):
        self._write(Vector((0.0, 0.0, 0.0)), restoring=True)


def _edit_mode_objects(context):
    """Meshes in Edit Mode, active first, one per mesh datablock."""
    candidates = list(getattr(context, "objects_in_mode_unique_data", None) or [])
    active = context.active_object
    if active is not None and active.mode == "EDIT" and active.type == "MESH":
        candidates.insert(0, active)
    seen = set()
    result = []
    for obj in candidates:
        if obj.type != "MESH" or obj.mode != "EDIT":
            continue
        key = obj.data.as_pointer()
        if key not in seen:
            seen.add(key)
            result.append(obj)
    return result


def has_moving_ancestor(obj, moving_ptrs) -> bool:
    parent = obj.parent
    while parent is not None:
        if parent.as_pointer() in moving_ptrs:
            return True
        parent = parent.parent
    return False


def gather_movers(context, scope=None):
    """Return ``(pivot_world, movers)`` for the current selection.

    Object Mode: the selected editable objects, or the active one if none;
    children of a moving parent move with it. With Snap To = Selected Objects
    only the active object moves, as the other selected ones are the targets.
    Pivot: the active object's origin if it moves, else the median origin.
    *scope* overrides the scene's Snap To (a redo passes the move's own).

    Edit Mode: the selected vertices of all meshes in Edit Mode; the pivot is
    their median. ``movers`` is empty when nothing would move.
    pivot_objects() gives the pivot after the movers moved.
    """
    # matrix_world can be stale (after undo, or a script changing transforms);
    # the parent-space conversion relies on it.
    context.view_layer.update()
    active = context.active_object

    if context.mode == "EDIT_MESH":
        movers = []
        world_sum = Vector((0.0, 0.0, 0.0))
        count = 0
        objects = _edit_mode_objects(context)
        if sum(obj.data.total_vert_sel for obj in objects) > _MAX_EDIT_MOVE_VERTICES:
            raise EditMoveTooLarge
        for obj in objects:
            bm = bmesh.from_edit_mesh(obj.data)
            # Index i matches mesh.vertices once the edit mesh is flushed.
            sel = {}
            for i, vert in enumerate(bm.verts):
                if vert.select:
                    if count + len(sel) >= _MAX_EDIT_MOVE_VERTICES:
                        raise EditMoveTooLarge
                    sel[i] = vert, vert.co.copy()
            if not sel:
                continue
            mw = obj.matrix_world
            for _, co in sel.values():
                world_sum += mw @ co
            count += len(sel)
            movers.append(_EditMover(obj, bm, sel))
        pivot = world_sum / count if count else Vector((0.0, 0.0, 0.0))
        return pivot, movers

    selected = list(context.selected_editable_objects)
    if not scope:
        scope = getattr(context.scene, "snaxis_target_scope", None)
    snaps_to_selection = scope == "SELECTED"
    active_editable = active is not None and active in list(context.editable_objects)
    if active_editable and (snaps_to_selection or not selected):
        selected = [active]
    elif snaps_to_selection:
        selected = []
    moving_ptrs = {obj.as_pointer() for obj in selected}
    roots = [obj for obj in selected if not has_moving_ancestor(obj, moving_ptrs)]
    movers = [_ObjectMover(obj) for obj in roots]
    if not movers:
        return Vector((0.0, 0.0, 0.0)), movers

    active_moves = active is not None and (
        active.as_pointer() in moving_ptrs or has_moving_ancestor(active, moving_ptrs)
    )
    if active_moves:
        pivot = active.matrix_world.translation.copy()
    else:
        pivot = sum((m.obj.matrix_world.translation for m in movers), Vector()) / len(movers)
    return pivot, movers


def pivot_objects(context, movers) -> list:
    """Objects whose evaluated origins give the pivot in Object Mode, else [].

    The active object if it moves (itself or via a moving parent), else all
    movers (median origin), as in gather_movers().
    """
    if context.mode == "EDIT_MESH" or not movers:
        return []
    active = context.active_object
    moving = {m.obj.as_pointer() for m in movers}
    if active is not None and (active.as_pointer() in moving
                               or has_moving_ancestor(active, moving)):
        return [active]
    return [m.obj for m in movers]


def restore_movers(movers, attempted=None):
    """Restore the first *attempted* movers (default: all) in reverse, past any failure."""
    count = len(movers) if attempted is None else attempted
    for index in range(count - 1, -1, -1):
        try:
            movers[index].restore()
        except Exception:
            traceback.print_exc()


def constrained_drag(start, end, pivot, rv3d, mode):
    """World delta along an axis or plane, from the mouse rays at *start* and *end*.

    Subtracting the solution at *start* keeps the grab offset. Divisors are
    clamped at a sine of 0.2 so a nearly edge-on view cannot turn a few pixels
    into a huge move.
    """
    if mode is None:
        return end - start

    inverse_view = rv3d.view_matrix.inverted_safe()
    direction = inverse_view.col[2].xyz.normalized()
    eye = inverse_view.translation if rv3d.is_perspective else None
    axis_drag = len(mode) == 1
    index = next(i for i, axis in enumerate("XYZ") if (axis in mode) == axis_drag)

    def solve(point):
        ray = direction if eye is None else (point - eye).normalized()
        offset = point - pivot
        component = ray[index]
        if axis_drag:
            # Closest point on the world axis to this mouse ray.
            length = (offset[index] - component * ray.dot(offset))
            length /= max(1.0 - component * component, 0.04)
            delta = Vector((0.0, 0.0, 0.0))
            delta[index] = length
            return delta
        # Intersect the ray with the constraint plane through the pivot.
        amount = offset[index] * component / max(component * component, 0.04)
        return apply_constraint(offset - ray * amount, mode)

    return solve(end) - solve(start)
