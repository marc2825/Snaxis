# SPDX-FileCopyrightText: 2026 marc2825
# SPDX-License-Identifier: GPL-3.0-or-later

"""Collect the snap points (world-space mesh vertices) for one move."""

from dataclasses import dataclass, field
from itertools import chain
from typing import List

import bmesh
import bpy
import numpy as np
from mathutils import Vector

from .utils import DEFAULT_SEARCH_BACKEND, object_center_world, world_to_screen

# Stand-ins for an over-budget object: 8 bounding-box corners + origin.
PROXY_POINTS = 9
# Fixed seed so sampling is repeatable.
_SAMPLE_SEED = 0x5C11
# Larger meshes are sampled (at most _MAX_SPARSE_SAMPLE points), not read whole.
_MAX_BULK_VERTICES = 1_000_000
_MAX_SPARSE_SAMPLE = 50_000

# ID types followed when looking for objects that depend on the moving geometry.
_DEPENDENCY_IDS = {"OBJECT", "MESH", "CURVE", "ARMATURE", "LATTICE", "COLLECTION",
                   "NODETREE", "KEY"}
_GEOMETRY_CONSTRAINTS = {"SHRINKWRAP", "GEOMETRY_ATTRIBUTE", "FOLLOW_PATH", "CLAMP_TO", "SPLINE_IK"}
_VERTEX_PARENT_TYPES = {"VERTEX", "VERTEX_3"}
_GEOMETRY_DRIVER_PROPERTIES = {"active_shape_key", "bound_box", "data", "dimensions"}
# Modifier object inputs that use only the object's transform, not its geometry.
_TRANSFORM_ONLY_MODIFIER_INPUTS = {
    "ARRAY": {"offset_object"},
    "CAST": {"object"},
    "DISPLACE": {"texture_coords_object"},
    "HOOK": {"object"},
    "MIRROR": {"mirror_object"},
    "SCREW": {"object"},
    "SIMPLE_DEFORM": {"origin"},
    "UV_WARP": {"object_from", "object_to"},
    "WARP": {"object_from", "object_to", "texture_coords_object"},
    "WAVE": {"start_position_object", "texture_coords_object"},
}


@dataclass
class _PointMeta:
    """Per-point metadata (convenience view of a BuildResult)."""
    obj_name: str
    point_type: str  # 'POINT' or 'BOUNDS'


def _empty_coords():
    return np.zeros((0, 3), dtype=np.float64)


@dataclass
class BuildResult:
    """Snap points produced by *build_spatial_tree* / *build_from_points*."""
    coords: np.ndarray = field(default_factory=_empty_coords)       # (N, 3) world
    obj_index: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.int32))
    is_bounds: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=bool))
    obj_names: List[str] = field(default_factory=list)
    # Real vertices collected (stand-ins not counted)
    source_vertex_count: int = 0
    limit_exceeded: bool = False
    # Objects reduced to stand-ins
    bounds_objects: List[str] = field(default_factory=list)
    # Objects sampled (plus stand-ins)
    partial_objects: List[str] = field(default_factory=list)
    # Objects left out by a limit
    skipped_objects: List[str] = field(default_factory=list)
    # Point indices never returned as candidates
    exclude_indices: set = field(default_factory=set)
    # One of utils.SEARCH_BACKENDS
    backend: str = DEFAULT_SEARCH_BACKEND
    # A mesh over _MAX_BULK_VERTICES was sampled or skipped
    large_mesh_limit: bool = False
    _cache: dict = field(default_factory=dict, repr=False)

    @property
    def point_count(self) -> int:
        return len(self.coords)

    @property
    def points(self) -> List[Vector]:
        return [Vector(c) for c in self.coords]

    @property
    def point_meta(self) -> List[_PointMeta]:
        return [_PointMeta(obj_name=self.obj_names[o], point_type="BOUNDS" if b else "POINT")
                for o, b in zip(self.obj_index.tolist(), self.is_bounds.tolist())]


def _edited_meshes(context, active_obj):
    """Meshes in Edit Mode (active first), or ``[]`` outside Edit Mode."""
    if active_obj is None or active_obj.mode != "EDIT":
        return []
    found = [active_obj] if active_obj.type == "MESH" else []
    for obj in getattr(context, "objects_in_mode", None) or ():
        if obj.type == "MESH" and obj.mode == "EDIT" and obj not in found:
            found.append(obj)
    return found


def _collect_scope_objects(context, active_obj):
    """Mesh objects in the current Snap To scope (moving geometry is removed later)."""
    scene = context.scene
    scope = scene.snaxis_target_scope

    if scope == "SELF":
        return _edited_meshes(context, active_obj)

    if scope == "SELECTED":
        found = [obj for obj in context.selected_objects if obj.type == "MESH"]
        for obj in _edited_meshes(context, active_obj):
            if obj not in found:
                found.append(obj)
        return found

    if scope == "COLLECTION":
        coll = scene.snaxis_target_collection
        if coll:
            space = context.space_data
            viewport = space if isinstance(space, bpy.types.SpaceView3D) else None
            # all_objects includes child collections; hidden objects are skipped.
            return [obj for obj in coll.all_objects
                    if obj.type == "MESH" and obj.visible_get(
                        view_layer=context.view_layer, viewport=viewport)]
        return []

    # VISIBLE (default)
    return [obj for obj in context.visible_objects if obj.type == "MESH"]


def _sync_edit_meshes(objects):
    """Flush Edit Mode changes so ``mesh.vertices`` is current.

    Returns the meshes over _MAX_BULK_VERTICES, which are not flushed.
    """
    seen, oversized = set(), set()
    for obj in objects:
        if obj.type != "MESH" or obj.mode != "EDIT" or obj.data in seen:
            continue
        mesh = obj.data
        seen.add(mesh)
        if len(bmesh.from_edit_mesh(mesh).verts) > _MAX_BULK_VERTICES:
            oversized.add(mesh)
        else:
            obj.update_from_editmode()
    return oversized


def _local_coords(mesh) -> np.ndarray:
    """Object-space vertex coordinates of *mesh* as an (N, 3) float32 array."""
    if mesh.is_editmode and mesh.shape_keys is not None:
        # Flushing a non-Basis key still leaves mesh.vertices at the Basis positions.
        verts = bmesh.from_edit_mesh(mesh).verts
        return np.fromiter((v.co[:] for v in verts), dtype=(np.float32, 3), count=len(verts))
    count = len(mesh.vertices)
    buf = np.empty(count * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", buf)
    return buf.reshape(count, 3)


def _to_world(local, matrix) -> np.ndarray:
    m = np.array(matrix, dtype=np.float64)
    return local.astype(np.float64) @ m[:3, :3].T + m[:3, 3]


def _sample_large_mesh(mesh, rng, fit_limit):
    """One random vertex per index interval, without reading the whole mesh."""
    vertices = mesh.vertices
    size = min(len(vertices), _MAX_SPARSE_SAMPLE)
    edges = np.arange(size + 1, dtype=np.int64) * len(vertices) // size
    indices = edges[:-1] + rng.integers(0, np.diff(edges))

    def read(selected):
        sample = np.empty((len(selected), 3), dtype=np.float32)
        for row, index in enumerate(selected):
            sample[row] = vertices[int(index)].co
        return sample[np.isfinite(sample).all(axis=1)]

    # One finite point over the available slots proves the original sample
    # overflows. Keep the full sample when that test is inconclusive.
    probe_size = fit_limit + 1
    if probe_size <= size // 2:
        picks = (2 * np.arange(probe_size) + 1) * size // (2 * probe_size)
        sample = read(indices[picks])
        if len(sample) == probe_size:
            return sample
    return read(indices)


def _proxy_coords(source, local=None) -> np.ndarray:
    """Bounding-box corners and origin in world space (box of *local* if given)."""
    if local is None:
        corners = np.array(source.bound_box, dtype=np.float64)
    else:
        low, high = local.min(axis=0), local.max(axis=0)
        corners = np.array([(x, y, z) for x in (low[0], high[0])
                            for y in (low[1], high[1]) for z in (low[2], high[2])])
    matrix = source.matrix_world
    return np.vstack([_to_world(corners, matrix), matrix.translation])


def _may_have_points(obj) -> bool:
    """False only for a mesh that surely has no vertices (cheap check)."""
    mesh = getattr(obj, "data", None)
    if mesh is None or len(obj.modifiers):
        return True
    return len(getattr(mesh, "vertices", ())) > 0


def _in_view(obj, view) -> bool:
    region, rv3d = view
    screen = world_to_screen(region, rv3d, object_center_world(obj))
    if screen is None:
        return False
    return -0.25 * region.width <= screen.x <= 1.25 * region.width and \
        -0.25 * region.height <= screen.y <= 1.25 * region.height


def _object_mode_dependencies(users, roots):
    visited = set(roots)
    pending = list(visited)
    while pending:
        for user in users.get(pending.pop(), ()):
            if user not in visited:
                visited.add(user)
                pending.append(user)
    return visited


def _transform_depends_on(obj, source, source_moves):
    """Whether *source* can move *obj*'s origin or axes.

    *source_moves*: the source's transform changes, not only its geometry.
    """
    if obj.parent == source and (source_moves or obj.parent_type in _VERTEX_PARENT_TYPES):
        return True
    for constraint in obj.constraints:
        if getattr(constraint, "target", None) == source and (
                source_moves or constraint.type in _GEOMETRY_CONSTRAINTS
                or getattr(constraint, "subtarget", "")):
            return True
        if (constraint.space_object == source and (source_moves or constraint.space_subtarget)):
            return True

    animation = obj.animation_data
    if animation is not None:
        for curve in animation.drivers:
            for variable in curve.driver.variables:
                for target in variable.targets:
                    if target.id != source:
                        continue
                    if source_moves:
                        return True
                    if variable.type == "SINGLE_PROP":
                        prop = target.data_path.split(".", 1)[0].split("[", 1)[0]
                        if (not isinstance(source, bpy.types.Object)
                                or prop in _GEOMETRY_DRIVER_PROPERTIES):
                            return True
    return False


def _modifier_depends_on(obj, source, source_moves):
    for modifier in obj.modifiers:
        transform_inputs = _TRANSFORM_ONLY_MODIFIER_INPUTS.get(modifier.type, ())
        for prop in modifier.bl_rna.properties:
            if (prop.type == "POINTER" and prop.fixed_type.identifier == "Object"
                    and (source_moves or prop.identifier not in transform_inputs)
                    and getattr(modifier, prop.identifier) == source):
                return True
        if modifier.type == "NODES" and _node_modifier_uses_object(modifier, source):
            return True
    return False


def _node_modifier_uses_object(modifier, source):
    if modifier.node_group is None:
        return False
    # Blender 5.2 moved node modifier inputs from ID properties to RNA.
    properties = getattr(modifier, "properties", None)
    if properties is None:
        return any(isinstance(value, bpy.types.Object) and value == source
                   for _key, value in modifier.items())
    for socket in modifier.node_group.interface.items_tree:
        if isinstance(socket, bpy.types.NodeTreeInterfaceSocketObject) and socket.in_out == "INPUT":
            value = getattr(properties.inputs, socket.identifier, None)
            if getattr(value, "value", None) == source:
                return True
    return False


def _edit_mode_dependencies(users, edited_data):
    # Objects sharing an edited mesh stay targets, but their changed geometry can
    # affect other objects.
    edit_objects = {obj for mesh in edited_data for obj in users.get(mesh, ())
                    if isinstance(obj, bpy.types.Object) and obj.data == mesh}
    geometry = edited_data | edit_objects
    transforms = set()
    pending = [(source, False) for source in geometry]
    while pending:
        source, source_moves = pending.pop()
        for user in users.get(source, ()):
            geometry_changes = True  # data, collections and node groups pass it on
            transform_changes = False
            if isinstance(user, bpy.types.Object):
                transform_changes = _transform_depends_on(user, source, source_moves)
                if isinstance(source, bpy.types.Object):
                    geometry_changes = _modifier_depends_on(user, source, source_moves)
                    # Other references to a moving object: assume the transform changes.
                    if source_moves and not geometry_changes:
                        transform_changes = True
            if geometry_changes and user not in geometry:
                geometry.add(user)
                pending.append((user, False))
            if transform_changes and user not in transforms:
                transforms.add(user)
                pending.append((user, True))
    return transforms | (geometry - edit_objects)


def _moving_dependencies(roots, edited_data):
    if not roots and not edited_data:
        return set()
    users = bpy.data.user_map(key_types=_DEPENDENCY_IDS, value_types=_DEPENDENCY_IDS)
    if edited_data:
        return _edit_mode_dependencies(users, edited_data)
    return _object_mode_dependencies(users, roots)


def collect_snap_points(context, active_obj, moving_verts, exclude_objects, view,
                        budget, backend) -> BuildResult:
    """Collect the snap points for one move (see detector.build_spatial_tree).

    Objects in view come first, then the nearest, until *budget* points.  The first
    object that does not fit is sampled; later ones get only PROXY_POINTS stand-ins.
    """
    active_obj = active_obj or context.active_object

    candidates = _collect_scope_objects(context, active_obj)
    if not candidates:
        return BuildResult(backend=backend)
    moving_by_data = {}
    if moving_verts is None:
        movers = exclude_objects if exclude_objects is not None else [active_obj]
        roots = {obj for obj in movers if obj is not None}
        edited_data = set()
    else:
        roots = set(moving_verts)
        edited_data = {obj.data for obj in roots}
        for obj, idx in moving_verts.items():
            key = obj.data.as_pointer()
            moving_by_data.setdefault(key, set()).update(idx)
    skip = _moving_dependencies(roots, edited_data)
    candidates = [obj for obj in candidates if obj not in skip]
    if not candidates:
        return BuildResult(backend=backend)

    oversized_edits = _sync_edit_meshes(chain(roots, candidates))
    depsgraph = context.evaluated_depsgraph_get()

    # Objects in view first, then nearest first.
    anchor = object_center_world(active_obj) if active_obj else object_center_world(candidates[0])

    def order_key(obj):
        hidden = 0 if view is None or _in_view(obj, view) else 1
        return hidden, (object_center_world(obj) - anchor).length_squared

    candidates.sort(key=order_key)

    chunks, chunk_obj, chunk_bounds = [], [], []
    obj_names: List[str] = []
    remaining = budget
    total_verts = 0
    over_budget = False
    large_mesh_limit = False
    bounds_objects, partial_objects, skipped_objects = [], [], []
    rng = np.random.default_rng(_SAMPLE_SEED)

    def add(coords, bounds):
        chunks.append(coords)
        chunk_obj.append(np.full(len(coords), len(obj_names) - 1, dtype=np.int32))
        chunk_bounds.append(np.full(len(coords), bounds, dtype=bool))

    for pos, obj in enumerate(candidates):
        moving = moving_by_data.get(obj.data.as_pointer())
        edited = obj.mode == "EDIT"
        use_edit_mesh = edited or moving is not None
        if remaining <= 0 and not use_edit_mesh:
            # Budget used up: skip the object (the limit counts unless it is empty).
            if _may_have_points(obj):
                over_budget = True
                skipped_objects.append(obj.name)
            continue
        if use_edit_mesh:
            # Edit mesh: indices match the moving vertices
            source = obj
        else:
            source = obj.evaluated_get(depsgraph)
        # Evaluated .data: no second mesh from to_mesh().
        mesh = source.data
        if mesh is None:
            continue
        count = len(mesh.vertices)
        large = count > _MAX_BULK_VERTICES
        if mesh in oversized_edits or (large and use_edit_mesh):
            # Skipped, not stand-ins: the bounds could include moving or hidden vertices.
            large_mesh_limit = True
            skipped_objects.append(obj.name)
            continue
        filtered = False
        # Once the first object overflows, larger targets only contribute bounds.
        # Keep filtering edit meshes and reading tiny meshes that may still fit.
        use_bounds = large or (over_budget and not use_edit_mesh and count > PROXY_POINTS)
        if use_bounds:
            large_mesh_limit |= large
            proxy = _proxy_coords(source)
            proxy = proxy[np.isfinite(proxy).all(axis=1)]
            local = None
            if not over_budget:
                local = _sample_large_mesh(mesh, rng, max(0, remaining - len(proxy)))
            count = 0 if local is None else len(local)
        else:
            local = _local_coords(mesh)
            keep = np.isfinite(local).all(axis=1)
            if edited:
                hidden = np.empty(count, dtype=bool)
                mesh.vertices.foreach_get("hide", hidden)
                keep &= ~hidden
            if moving:
                indices = np.fromiter(moving, dtype=np.intp, count=len(moving))
                keep[indices[(indices >= 0) & (indices < count)]] = False
            filtered = not keep.all()
            if filtered:
                local = local[keep]
                count = len(local)
            if not count:
                continue
        obj_names.append(obj.name)

        if not use_bounds and count <= remaining and (not over_budget or count <= PROXY_POINTS):
            add(_to_world(local, source.matrix_world), False)
            remaining -= count
            total_verts += count
            continue

        if not use_bounds:
            proxy = _proxy_coords(source, local if use_edit_mesh or filtered else None)
            proxy = proxy[np.isfinite(proxy).all(axis=1)]
        # For a large mesh, count is already its (bounded) sample size.
        needed = count + len(proxy) if large else count
        first_overflow = not over_budget and needed > remaining
        over_budget |= first_overflow
        if len(proxy) > remaining:
            obj_names.pop()
            skipped_objects.append(obj.name)
            continue
        if len(proxy):
            add(proxy, True)
            remaining -= len(proxy)
        sample = count if not over_budget else 0
        if first_overflow:
            # Sample this object, keeping up to a tenth of the budget for later stand-ins.
            later = len(candidates) - pos - 1
            reserve = min(PROXY_POINTS * later, budget // 10, remaining)
            sample = min(count, remaining - reserve)
        if sample:
            subset = local
            if sample < count:
                pick = np.sort(rng.choice(count, size=sample, replace=False))
                subset = local[pick]
            add(_to_world(subset, source.matrix_world), False)
            remaining -= sample
            total_verts += sample
            partial_objects.append(obj.name)
        elif len(proxy):
            bounds_objects.append(obj.name)
        else:
            obj_names.pop()
            skipped_objects.append(obj.name)

    if not chunks:
        return BuildResult(limit_exceeded=over_budget, skipped_objects=skipped_objects,
                           backend=backend, large_mesh_limit=large_mesh_limit)
    return BuildResult(
        coords=np.concatenate(chunks),
        obj_index=np.concatenate(chunk_obj),
        is_bounds=np.concatenate(chunk_bounds),
        obj_names=obj_names,
        source_vertex_count=total_verts,
        limit_exceeded=over_budget,
        bounds_objects=bounds_objects,
        partial_objects=partial_objects,
        skipped_objects=skipped_objects,
        backend=backend,
        large_mesh_limit=large_mesh_limit,
    )
