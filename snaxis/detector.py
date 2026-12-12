# SPDX-FileCopyrightText: 2026 marc2825
# SPDX-License-Identifier: GPL-3.0-or-later

"""Find snap candidates near the moving point.

Snap points are collected once per move (snap_points.py).
Two search methods return the same candidates:

- GRID (default): screen grid of the projected points, rebuilt when the view changes.
- KDTREE (experimental): 3D KD-tree built at move start; a query searches only the
  cone of sight through the snap circle.
"""

import math
from dataclasses import dataclass
from typing import List

import numpy as np
from mathutils import Vector, kdtree

from .prefs import get_addon_prefs
from .snap_points import BuildResult, collect_snap_points
from .utils import (
    DEFAULT_SEARCH_BACKEND,
    DEFAULT_SNAP_DISTANCE_PX,
    DEFAULT_VERTEX_BUDGET,
    MAX_VERTEX_BUDGET,
    SEARCH_BACKENDS,
    SEARCH_KDTREE,
    world_to_screen,
)

# Candidates up to this many pixels beyond the minimum screen distance tie.
SCREEN_TIE_PX = 2.0
# Max candidates returned.
MAX_RESULTS = 16
# Axis Align: max distinct values checked per axis and direction.
MAX_AXIS_VALUES = 8
# Skip axes that point into the screen (|view . axis| above this).
VIEW_PARALLEL_LIMIT = 0.98
# Clamp for grid cell coordinates, so int64 cell keys cannot overflow.
_CELL_LIMIT = 2 ** 30
# KD-tree: query radius padding for float32 rounding.
_KD_RADIUS_REL_PAD = 1e-5
_KD_COORD_REL_PAD = 1e-6
# KD-tree: points inserted per batch.
_KD_INSERT_CHUNK = 65_536
# KD-tree: max range queries per search.
_KD_MAX_SPHERES = 64
# KD-tree: views with a worse condition number are searched without narrowing.
_KD_MAX_CONDITION = 1e10


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class SnapCandidate:
    """A snap target found by find_candidates / find_axis_candidates.

    type: POINT / BOUNDS (snap onto a point) or ALIGN_X / _Y / _Z (Axis Align).
    Results are sorted by screen distance; near ties go to the one nearer in 3D.
    """
    type: str
    location: Vector     # where to snap (world)
    reference_co: Vector # moving point; for ALIGN_*, the snap point aligned to
    screen_dist: float   # px from the moving point
    target_name: str = ""


def _check_backend(backend) -> str:
    if backend not in SEARCH_BACKENDS:
        raise ValueError(f"unknown search backend {backend!r}; expected one of {SEARCH_BACKENDS}")
    return backend


def _backend_from_prefs(prefs) -> str:
    backend = getattr(prefs, "search_backend", None) if prefs else None
    return backend if backend in SEARCH_BACKENDS else DEFAULT_SEARCH_BACKEND


def build_from_points(coords, names=None, exclude=(),
                      backend=DEFAULT_SEARCH_BACKEND) -> BuildResult:
    """Make a BuildResult from raw world coordinates (tools and tests).

    *names*: object name per point; None = all ``"Points"``.
    """
    _check_backend(backend)
    coords = np.asarray(coords, dtype=np.float64).reshape(-1, 3)
    if names is None:
        obj_names = ["Points"]
        obj_index = np.zeros(len(coords), dtype=np.int32)
    else:
        unique = {}
        obj_index = np.array([unique.setdefault(n, len(unique)) for n in names], dtype=np.int32)
        obj_names = list(unique)
    return BuildResult(
        coords=coords,
        obj_index=obj_index,
        is_bounds=np.zeros(len(coords), dtype=bool),
        obj_names=obj_names,
        source_vertex_count=len(coords),
        exclude_indices=set(exclude),
        backend=backend,
    )


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def build_spatial_tree(context, active_obj=None, moving_verts=None,
                       exclude_objects=None, view=None) -> BuildResult:
    """Collect the snap points for one move.

    *moving_verts*: Edit Mode, ``{object: vertex indices}`` that move (left out).
    None = Object Mode: *exclude_objects* (default ``[active_obj]``) and objects
    that depend on them are left out.
    *view*: optional ``(region, rv3d)``; objects in view are taken first.
    """
    prefs = get_addon_prefs(context)
    budget = prefs.max_vertex_budget if prefs else DEFAULT_VERTEX_BUDGET
    budget = max(0, min(budget, MAX_VERTEX_BUDGET))
    result = collect_snap_points(context, active_obj, moving_verts, exclude_objects, view,
                                 budget, _backend_from_prefs(prefs))
    prepare_search(result)
    return result


def prepare_search(build: BuildResult) -> None:
    """Build the KD-tree now, if used (otherwise the first query would)."""
    if build is not None and build.backend == SEARCH_KDTREE and build.point_count:
        _kdtree_index(build)


def release_search(build: BuildResult) -> None:
    """Free the search indexes; the points are kept."""
    build._cache.clear()


# ---------------------------------------------------------------------------
# Query helpers
# ---------------------------------------------------------------------------

def _exclude_mask(build):
    if not build.exclude_indices:
        return None
    mask = build._cache.get("exclude")
    if mask is None or len(mask) != build.point_count:
        mask = np.zeros(build.point_count, dtype=bool)
        idx = [i for i in build.exclude_indices if 0 <= i < build.point_count]
        mask[idx] = True
        build._cache["exclude"] = mask
    return mask


def _perspective(rv3d) -> np.ndarray:
    return np.array(rv3d.perspective_matrix, dtype=np.float64)


def _project(coords, pm, width, height):
    """Project *coords* (N, 3) to region pixels with perspective matrix *pm*.

    Returns ``(ok, sx, sy)``: rows in front of the view, and their pixels.
    Element-wise math only, so both backends get bit-identical values.
    """
    x, y, z = coords[:, 0], coords[:, 1], coords[:, 2]
    with np.errstate(invalid="ignore", over="ignore"):
        w = x * pm[3, 0] + y * pm[3, 1] + z * pm[3, 2] + pm[3, 3]
        ok = np.flatnonzero(np.isfinite(w) & (w > 0.0) & np.isfinite(coords).all(axis=1))
        x, y, z, w = x[ok], y[ok], z[ok], w[ok]
        hx = x * pm[0, 0] + y * pm[0, 1] + z * pm[0, 2] + pm[0, 3]
        hy = x * pm[1, 0] + y * pm[1, 1] + z * pm[1, 2] + pm[1, 3]
        sx = width / 2.0 * (1.0 + hx / w)
        sy = height / 2.0 * (1.0 + hy / w)
    finite = np.isfinite(sx) & np.isfinite(sy)
    if not finite.all():
        ok, sx, sy = ok[finite], sx[finite], sy[finite]
    return ok, sx, sy


def _distances(coords, co) -> np.ndarray:
    """Distance from *co* to each row of *coords*."""
    with np.errstate(invalid="ignore", over="ignore"):
        d = coords - co
        return np.sqrt(d[:, 0] * d[:, 0] + d[:, 1] * d[:, 1] + d[:, 2] * d[:, 2])


def _screen_index(build, region, rv3d, cell_px):
    """Project all points and sort them into screen cells (cached per view)."""
    pm = _perspective(rv3d)
    key = (pm.tobytes(), int(region.width), int(region.height), float(cell_px))
    cached = build._cache.get("screen")
    if cached is not None:
        if cached[0] == key:
            return cached[1]
        del build._cache["screen"], cached

    front, sx, sy = _project(build.coords, pm, float(region.width), float(region.height))
    cx = np.clip(np.floor(sx / cell_px), -_CELL_LIMIT, _CELL_LIMIT).astype(np.int64)
    cy = np.clip(np.floor(sy / cell_px), -_CELL_LIMIT, _CELL_LIMIT).astype(np.int64)
    keys = (cx + _CELL_LIMIT) * (2 * _CELL_LIMIT + 1) + (cy + _CELL_LIMIT)
    order = np.argsort(keys, kind="stable")
    index = {
        "keys": keys[order],
        "points": front[order],
        "sx": sx[order],
        "sy": sy[order],
        "cell": float(cell_px),
    }
    build._cache["screen"] = (key, index)
    return index


def _cell_key(cx, cy):
    return (cx + _CELL_LIMIT) * (2 * _CELL_LIMIT + 1) + (cy + _CELL_LIMIT)


def _cell_coord(pixel, cell_px):
    return math.floor(max(-_CELL_LIMIT, min(_CELL_LIMIT, pixel / cell_px)))


def _rank(screen_dist, tie_break, last=None):
    """Candidate order, best first (see SnapCandidate).

    *last* breaks remaining ties, so the gathering order does not matter.
    """
    if not len(screen_dist):
        return np.empty(0, dtype=np.intp)
    tied = screen_dist <= screen_dist.min() + SCREEN_TIE_PX
    primary = np.where(tied, 0.0, screen_dist)
    keys = (tie_break, primary)
    return np.lexsort(keys if last is None else (last,) + keys)


def _grid_hits(build, region, rv3d, mouse_xy, thr):
    """Points within *thr* px of *mouse_xy* on screen, via the screen grid."""
    index = _screen_index(build, region, rv3d, max(thr, 1.0))
    keys = index["keys"]
    if len(keys) == 0:
        return None
    mx, my = float(mouse_xy[0]), float(mouse_xy[1])
    cell = index["cell"]
    cx0, cx1 = _cell_coord(mx - thr, cell), _cell_coord(mx + thr, cell)
    cy0, cy1 = _cell_coord(my - thr, cell), _cell_coord(my + thr, cell)
    slices = []
    for cx in range(cx0, cx1 + 1):
        lo = np.searchsorted(keys, _cell_key(cx, cy0), side="left")
        hi = np.searchsorted(keys, _cell_key(cx, cy1), side="right")
        if hi > lo:
            slices.append(np.arange(lo, hi))
    if not slices:
        return None
    sel = np.concatenate(slices)
    d_screen = np.hypot(index["sx"][sel] - mx, index["sy"][sel] - my)
    keep = d_screen <= thr
    return index["points"][sel][keep], d_screen[keep]


def _kdtree_index(build):
    """KD-tree of the finite points (cached)."""
    cached = build._cache.get("kdtree")
    if cached is not None and cached["count"] == build.point_count:
        return cached
    coords = build.coords
    finite = np.flatnonzero(np.isfinite(coords).all(axis=1))
    tree = None
    if finite.size:
        tree = kdtree.KDTree(len(finite))
        insert = tree.insert
        for start in range(0, len(finite), _KD_INSERT_CHUNK):
            part = finite[start:start + _KD_INSERT_CHUNK]
            for i, co in zip(part.tolist(), coords[part].tolist()):
                insert(co, i)
        tree.balance()
    pts = coords if len(finite) == len(coords) else coords[finite]
    cached = {
        "count": build.point_count,
        "tree": tree,
        "finite": finite,
        "extent": float(np.abs(pts).max()) if len(finite) else 0.0,
        # bounding box: row 0 min, row 1 max
        "box": np.array([pts.min(axis=0), pts.max(axis=0)]) if len(finite) else np.zeros((2, 3)),
    }
    build._cache["kdtree"] = cached
    return cached


def _sight_cone(pm, width, height, mouse_xy, thr):
    """The cone of points that can project within *thr* px of *mouse_xy*.

    Returns ``(depth_row, c0, d, spread0, spread1)``, or None if nothing can project.
    A point p at depth ``s = depth_row . (p, 1)`` must lie within
    ``spread0 + spread1 * s`` of ``c0 + d * s``.
    Raises LinAlgError for a near-singular view matrix.
    """
    xn = 2.0 * float(mouse_xy[0]) / width - 1.0
    yn = 2.0 * float(mouse_xy[1]) / height - 1.0
    tx, ty = 2.0 * thr / width, 2.0 * thr / height
    perspective = np.abs(pm[3, :3]).max() > 0.0
    rows = [0, 1, 3] if perspective else [0, 1, 2]
    with np.errstate(divide="ignore", invalid="ignore"):
        condition = np.linalg.cond(pm[rows, :3])
    if not condition <= _KD_MAX_CONDITION:
        raise np.linalg.LinAlgError("view matrix too close to singular")
    if perspective:
        # x_ndc * w = row0 . (p, 1), y likewise, w = row3 . (p, 1)
        qi = np.linalg.inv(pm[rows, :3])
        c0 = qi @ -pm[rows, 3]
        d = qi @ np.array((xn, yn, 1.0))
        spread0 = 0.0
        spread1 = math.hypot(np.linalg.norm(qi[:, 0]) * tx, np.linalg.norm(qi[:, 1]) * ty)
        return pm[3], c0, d, spread0, spread1
    w = pm[3, 3]                       # orthographic: w is constant
    if not w > 0.0:
        return None
    qi = np.linalg.inv(pm[rows, :3])
    c0 = qi @ np.array((xn * w - pm[0, 3], yn * w - pm[1, 3], -pm[2, 3]))
    d = qi[:, 2].copy()
    spread0 = math.hypot(np.linalg.norm(qi[:, 0]) * tx * w, np.linalg.norm(qi[:, 1]) * ty * w)
    return pm[2], c0, d, spread0, 0.0


def _depth_bounds(lo, hi, d_len, spread0, spread1):
    """Split the depth range [lo, hi] into at most _KD_MAX_SPHERES pieces.

    Each piece is about as long as the cone is wide there, so its sphere stays small.
    """
    if spread1 > 0.0:                  # perspective: the cone widens with depth
        growth = math.log1p(2.0 * spread1 / d_len)
        if not growth > 0.0:
            return np.array((lo, hi))
        first = hi * math.exp(-(_KD_MAX_SPHERES - 1) * growth)
        if first > 0.0 and lo < first:
            return np.concatenate(([lo], np.geomspace(first, hi, _KD_MAX_SPHERES)))
        if lo > 0.0:
            pieces = max(1, math.ceil(math.log(hi / lo) / growth))
            return np.geomspace(lo, hi, pieces + 1)
        return np.array((lo, hi))
    pieces = min(_KD_MAX_SPHERES, max(1, math.ceil(d_len * (hi - lo) / (2.0 * spread0))))
    return np.linspace(lo, hi, pieces + 1)


def _kdtree_range(build, current_co, query_radius, region, rv3d, mouse_xy, thr):
    """Indices of the points that may be candidates (a superset).

    Covers the cone of sight (_sight_cone) within the search depth with spheres and
    queries the KD-tree for each.  The caller applies the exact tests.
    """
    index = _kdtree_index(build)
    finite = index["finite"]
    if len(finite) == 0:
        return finite
    cur = np.array([float(c) for c in current_co], dtype=np.float64)
    radius = math.inf if query_radius is None else float(query_radius)
    pm = _perspective(rv3d)
    try:
        cone = _sight_cone(pm, float(region.width), float(region.height), mouse_xy,
                           max(thr, 0.5) * (1.0 + 1e-6))
    except np.linalg.LinAlgError:
        return finite                  # degenerate view: no narrowing
    if cone is None:
        return finite[:0]
    depth_row, c0, d, spread0, spread1 = cone
    d_len = float(np.linalg.norm(d))
    if not (np.isfinite(c0).all() and math.isfinite(d_len) and d_len > 0.0
            and math.isfinite(spread0 + spread1)):
        return finite

    # Depth range: inside the bounding box and the search ball, in front of the view.
    corners = np.array([[x, y, z] for x in index["box"][:, 0]
                        for y in index["box"][:, 1] for z in index["box"][:, 2]])
    box_depth = corners @ depth_row[:3] + depth_row[3]
    lo, hi = float(box_depth.min()), float(box_depth.max())
    if not math.isinf(radius):
        mid = float(cur @ depth_row[:3] + depth_row[3])
        reach = radius * float(np.linalg.norm(depth_row[:3]))
        lo, hi = max(lo, mid - reach), min(hi, mid + reach)
    pad = 1e-6 * (abs(lo) + abs(hi)) + 1e-12
    lo, hi = lo - pad, hi + pad
    if spread1 > 0.0:
        lo = max(lo, 0.0)
    if not (math.isfinite(lo) and math.isfinite(hi)):
        return finite
    if hi < lo:
        return finite[:0]

    bounds = _depth_bounds(lo, hi, d_len, spread0, spread1)
    a, b = bounds[:-1], bounds[1:]
    centers = c0 + np.outer((a + b) / 2.0, d)
    radii = d_len * (b - a) / 2.0 + spread0 + spread1 * np.maximum(np.abs(a), np.abs(b))
    if not math.isinf(radius):
        near = np.linalg.norm(centers - cur, axis=1) <= radii + radius * (1.0 + 1e-6)
        centers, radii = centers[near], radii[near]
    radii = (radii * (1.0 + _KD_RADIUS_REL_PAD)
             + _KD_COORD_REL_PAD * (index["extent"] + np.abs(centers).max(axis=1, initial=0.0)))
    if not np.all(radii < 1e30):       # beyond float32 range: no narrowing
        return finite
    find_range = index["tree"].find_range
    found = []
    for center, r in zip(centers.tolist(), radii.tolist()):
        hits = find_range(center, r)
        if hits:
            found.append(np.fromiter((hit[1] for hit in hits), dtype=np.intp, count=len(hits)))
    if not found:
        return finite[:0]
    return np.unique(np.concatenate(found))


def _kdtree_hits(build, current_co, region, rv3d, mouse_xy, thr, query_radius):
    """Points within *thr* px of *mouse_xy*, pre-filtered by the KD-tree."""
    idx = _kdtree_range(build, current_co, query_radius, region, rv3d, mouse_xy, thr)
    if len(idx) == 0:
        return None
    ok, sx, sy = _project(build.coords[idx], _perspective(rv3d),
                          float(region.width), float(region.height))
    d_screen = np.hypot(sx - float(mouse_xy[0]), sy - float(mouse_xy[1]))
    keep = d_screen <= thr
    return idx[ok][keep], d_screen[keep]


# ---------------------------------------------------------------------------
# Query
# ---------------------------------------------------------------------------

def _valid_query(current_co, region, mouse_xy, threshold):
    return (math.isfinite(threshold) and threshold >= 0.0
            and region.width > 0 and region.height > 0
            and all(map(math.isfinite, current_co))
            and all(map(math.isfinite, mouse_xy)))


def find_candidates(
    build_result: BuildResult,
    current_co: Vector,
    region,
    rv3d,
    mouse_xy,
    snap_distance_px: int = DEFAULT_SNAP_DISTANCE_PX,
    query_radius: "float | None" = None,
    max_results: int = MAX_RESULTS,
    backend: "str | None" = None,
) -> List[SnapCandidate]:
    """Snap candidates around *current_co*, best first.

    A candidate is in front of the view, within *snap_distance_px* of *mouse_xy* on
    screen, within *query_radius* (None = any) of *current_co*, and not excluded.
    *backend* overrides ``build_result.backend`` (same result, different speed).
    """
    if build_result is None or build_result.point_count == 0:
        return []
    thr = float(snap_distance_px)
    if not _valid_query(current_co, region, mouse_xy, thr):
        return []
    if query_radius is not None and not query_radius >= 0.0:
        return []
    backend = _check_backend(backend or build_result.backend)
    if backend == SEARCH_KDTREE:
        hits = _kdtree_hits(build_result, current_co, region, rv3d, mouse_xy, thr, query_radius)
    else:
        hits = _grid_hits(build_result, region, rv3d, mouse_xy, thr)
    if hits is None:
        return []
    pts, d_screen = hits

    exclude = _exclude_mask(build_result)
    if exclude is not None and len(pts):
        ok = ~exclude[pts]
        pts, d_screen = pts[ok], d_screen[ok]
    if len(pts) == 0:
        return []
    cur = np.array(current_co, dtype=np.float64)
    d_world = _distances(build_result.coords[pts], cur)
    if query_radius is not None:
        ok = d_world <= query_radius
        pts, d_screen, d_world = pts[ok], d_screen[ok], d_world[ok]
        if len(pts) == 0:
            return []

    order = _rank(d_screen, d_world, pts)[:max_results]
    names = build_result.obj_names
    result = []
    for k in order:
        i = int(pts[k])
        result.append(SnapCandidate(
            type="BOUNDS" if build_result.is_bounds[i] else "POINT",
            location=Vector(build_result.coords[i]),
            reference_co=current_co.copy(),
            screen_dist=float(d_screen[k]),
            target_name=names[build_result.obj_index[i]],
        ))
    return result


# ---------------------------------------------------------------------------
# Axis Align query
# ---------------------------------------------------------------------------

_AXES = {"X": (0, "ALIGN_X"), "Y": (1, "ALIGN_Y"), "Z": (2, "ALIGN_Z")}


def _view_direction(rv3d) -> "Vector | None":
    view_matrix = getattr(rv3d, "view_matrix", None)
    if view_matrix is None:
        return None
    direction = Vector(view_matrix[2][:3])
    if direction.length < 1e-9:
        return None
    return direction.normalized()


def _axis_sorted(build, axis_idx):
    cached = build._cache.get(("axis", axis_idx))
    if cached is None:
        values = build.coords[:, axis_idx]
        order = np.argsort(values, kind="stable")
        order = order[np.isfinite(build.coords[order]).all(axis=1)]
        cached = (values[order], order)
        build._cache[("axis", axis_idx)] = cached
    return cached


def find_axis_candidates(
    build_result: BuildResult,
    current_co: Vector,
    region,
    rv3d,
    mouse_xy,
    snap_distance_px: int = DEFAULT_SNAP_DISTANCE_PX,
    axis_flags: set = frozenset(),
    max_values: int = MAX_AXIS_VALUES,
) -> List[SnapCandidate]:
    """Axis Align candidates, best first.

    A candidate is *current_co* with one axis set to a snap point's value, within
    *snap_distance_px* of *mouse_xy* on screen.  Values are walked outward from the
    current one until one is out of reach.  ``reference_co`` is the nearest snap point
    with that value.  Axes pointing into the screen are skipped.
    """
    if build_result is None or build_result.point_count == 0 or not axis_flags:
        return []

    thr = float(snap_distance_px)
    if not _valid_query(current_co, region, mouse_xy, thr):
        return []
    mx, my = mouse_xy
    exclude = _exclude_mask(build_result)
    view_dir = _view_direction(rv3d)
    coords = build_result.coords
    cur = np.array(current_co, dtype=np.float64)
    found = []  # (screen_dist, axis_dist, candidate)

    for flag in sorted(axis_flags):
        cfg = _AXES.get(flag)
        if not cfg:
            continue
        axis_idx, snap_type = cfg
        if view_dir is not None and abs(view_dir[axis_idx]) > VIEW_PARALLEL_LIMIT:
            continue
        values, order = _axis_sorted(build_result, axis_idx)
        target = float(current_co[axis_idx])
        start = int(np.searchsorted(values, target, side="left"))

        for step in (-1, 1):
            pos = start - 1 if step < 0 else start
            examined = 0
            while 0 <= pos < len(values) and examined < max_values:
                value = values[pos]
                lo = int(np.searchsorted(values, value, side="left"))
                hi = int(np.searchsorted(values, value, side="right"))
                pos = lo - 1 if step < 0 else hi
                members = order[lo:hi]
                if exclude is not None:
                    members = members[~exclude[members]]
                    if len(members) == 0:
                        continue
                examined += 1
                align = current_co.copy()
                align[axis_idx] = float(value)
                screen = world_to_screen(region, rv3d, align)
                if screen is None:
                    break
                d = math.hypot(screen.x - mx, screen.y - my)
                if d > thr:
                    break
                ref = members[np.argmin(np.linalg.norm(coords[members] - cur, axis=1))]
                found.append((d, abs(float(value) - target), SnapCandidate(
                    type=snap_type,
                    location=align,
                    reference_co=Vector(coords[ref]),
                    screen_dist=d,
                    target_name=build_result.obj_names[build_result.obj_index[ref]],
                )))

    if not found:
        return []
    d_screen = np.array([f[0] for f in found])
    d_axis = np.array([f[1] for f in found])
    return [found[k][2] for k in _rank(d_screen, d_axis)]
