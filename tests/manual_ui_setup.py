# SPDX-FileCopyrightText: 2026 marc2825
# SPDX-License-Identifier: GPL-3.0-or-later

"""
Create a manual validation scene for Snaxis UI/operator tests.

Usage:
  blender --python tests/manual_ui_setup.py
"""

import os
import sys

import bmesh
import bpy

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import snaxis as smart_clipping  # noqa: E402


def ensure_addon_enabled():
    if not hasattr(bpy.types.Scene, "smartclip_target_scope"):
        try:
            smart_clipping.register()
        except ValueError:
            pass

    if smart_clipping.__name__ not in bpy.context.preferences.addons:
        try:
            bpy.ops.preferences.addon_enable(module=smart_clipping.__name__)
        except Exception:
            pass


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False, confirm=False)
    for mesh in list(bpy.data.meshes):
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    for coll in list(bpy.data.collections):
        if coll.users == 0:
            bpy.data.collections.remove(coll)


def add_cube(name, location):
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=location)
    obj = bpy.context.active_object
    obj.name = name
    return obj


def add_heavy_grid(name, location, x_verts=320, y_verts=320):
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location

    bm = bmesh.new()
    bmesh.ops.create_grid(
        bm,
        x_segments=max(1, x_verts - 1),
        y_segments=max(1, y_verts - 1),
        size=5.0,
    )
    bm.to_mesh(mesh)
    bm.free()
    return obj


def link_only_to_collection(obj, coll):
    if obj.name not in coll.objects:
        coll.objects.link(obj)
    for parent in list(obj.users_collection):
        if parent != coll:
            parent.objects.unlink(obj)


def main():
    ensure_addon_enabled()
    clear_scene()

    scene = bpy.context.scene
    scene.smartclip_enabled = True
    scene.smartclip_target_scope = "VISIBLE"

    prefs = bpy.context.preferences.addons.get(smart_clipping.__name__)
    if prefs:
        prefs = prefs.preferences
        prefs.max_vertex_budget = 50000
        prefs.snap_distance_px = 30

    # Active object (origin)
    active = add_cube("SC_Active", (0.0, 0.0, 0.0))

    # Near targets for regular snap / Axis Align validation
    add_cube("SC_Near_X",  (4.0,  0.0, 0.0))   # aligned on X axis
    add_cube("SC_Near_Y",  (0.0,  4.0, 0.0))   # aligned on Y axis
    add_cube("SC_Near_Z",  (0.0,  0.0, 4.0))   # aligned on Z axis
    add_cube("SC_Diag",    (4.0,  4.0, 0.0))   # diagonal — tests free snap

    # Far object for distance-sort / budget validation
    heavy = add_heavy_grid("SC_Heavy_100k", (25.0, 0.0, 0.0), x_verts=320, y_verts=320)

    # Collection scope targets
    col = bpy.data.collections.new("SC_Manual_Refs")
    scene.collection.children.link(col)
    c1 = add_cube("SC_COL_A", (-5.0, 0.0, 0.0))
    c2 = add_cube("SC_COL_B", (-5.0, 3.0, 2.0))
    link_only_to_collection(c1, col)
    link_only_to_collection(c2, col)
    scene.smartclip_target_collection = col

    bpy.ops.object.select_all(action="DESELECT")
    active.select_set(True)
    bpy.context.view_layer.objects.active = active

    print("\n=== Snaxis Manual Validation Scene ===")
    print("  SC_Active (origin) | SC_Near_X/Y/Z | SC_Diag | SC_COL_A/B | SC_Heavy_100k")
    print("  Scope=VISIBLE, budget=50000, snap_px=30  |  See docs/DEVELOPMENT.md")
    print("")
    print("[ Snap ]            Shift+F → move near SC_Near_* → snaps on (filled marker, cyan).")
    print("                    Hold Ctrl → moves freely. LMB/Enter = confirm, RMB/Esc = cancel.")
    print("                    Status bar lists the keys; the dashed ring is the snap distance.")
    print("[ Gradual Pull ]    Sidebar > Limits and Display > Snap Behavior = Gradual Pull → pulled")
    print("                    (hollow marker, magenta); hold Ctrl → snaps exactly.")
    print("[ Align Only ]      During the move press A: Off → X → Y → Z. With Z: z=4.0 (SC_Near_Z).")
    print("                    With Z on and a Y constraint, the corner note says Align Only is paused.")
    print("[ Snap To ]         During the move press S: Visible Objects → Collection → ...")
    print("                    Esc puts A/S changes back, LMB keeps them.")
    print("[ Constraint ]      During modal: X/Y/Z = axis lock, Shift+X/Y/Z = plane lock (toggle).")
    print("[ Limit ]           Sidebar shows 'Snap point limit reached' (SC_Heavy_100k is sampled);")
    print("                    the viewport corner says so during the move.")
    print("[ Collection ]      Snap To = Collection, SC_Manual_Refs → only SC_COL_A/B as targets.")
    print("[ Edit Mode ]       Tab → select verts → Shift+F → selected move, unselected snap.")
    print("[ Multi / Redo ]    Select several objects → Shift+F moves all; after LMB adjust Offset (F9).")
    print("[ Japanese ]        Preferences > Interface > Translation > 日本語: panel, status bar and")
    print("                    viewport labels switch to Japanese.")
    print(f"\n  Heavy: {heavy.name}, verts={len(heavy.data.vertices)}")
    print("================================================")


if __name__ == "__main__":
    main()
