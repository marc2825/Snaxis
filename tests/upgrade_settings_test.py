# SPDX-FileCopyrightText: 2026 marc2825
# SPDX-License-Identifier: GPL-3.0-or-later

"""Check the documented switch from 2.3.1 to 3.x.

Run with disposable BLENDER_USER_RESOURCES, BLENDER_USER_SCRIPTS,
BLENDER_USER_CONFIG and, for extensions, BLENDER_USER_EXTENSIONS.

  blender --background --factory-startup --python-exit-code 1 \
    --python tests/upgrade_settings_test.py -- --phase before OLD.zip NEW.zip
  blender --background --python-exit-code 1 \
    --python tests/upgrade_settings_test.py -- --phase after OLD.zip NEW.zip

Use the same user folders for both phases. Pass --format extension with two
extension ZIPs to test an update in the same local extension repository.
"""

import argparse
import os
import re
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extension_install_test import (  # noqa: E402
    CUSTOM_PREFS,
    EXTENSION,
    MOVE,
    expected_custom,
    install as install_extension,
    prefs_values,
    user_item,
)

LEGACY_2 = "smart_clipping"
LEGACY_3 = "snaxis"
SCENE_FILE = "before-snaxis-3.blend"


def check(condition, name, detail=""):
    if not condition:
        raise AssertionError(f"{name} {detail}".rstrip())
    print(f"[PASS] {name} {detail}".rstrip(), flush=True)


def install_legacy(zip_path):
    return bpy.ops.preferences.addon_install(filepath=str(zip_path))


def phase_before(args, blend):
    if args.format == "legacy":
        old_module = LEGACY_2
        install_legacy(args.old_zip)
        bpy.ops.preferences.addon_enable(module=old_module)
    else:
        old_module = EXTENSION
        install_extension(str(args.old_zip))
    check(old_module in bpy.context.preferences.addons, "old_addon_enabled")
    module = sys.modules[old_module]
    prefs = bpy.context.preferences.addons[old_module].preferences
    for name, value in CUSTOM_PREFS.items():
        setattr(prefs, name, value)
    check(prefs_values(prefs) == expected_custom(), "old_preferences_changed")
    keyconfigs = bpy.context.window_manager.keyconfigs
    keyconfigs.update()
    _km, kmi = module.keymap.user_item()
    kmi.type = "J"
    kmi.shift = False
    kmi.active = False
    keyconfigs.update()
    _km, kmi = module.keymap.user_item()
    check(kmi.type == "J" and not kmi.active, "old_shortcut_changed")
    bpy.ops.wm.save_userpref()

    scene = bpy.context.scene
    target = bpy.data.collections.new("Snaxis 2 snap target")
    scene.collection.children.link(target)
    scene.smartclip_enabled = False
    scene.smartclip_target_scope = "COLLECTION"
    scene.smartclip_target_collection = target
    scene.smartclip_align_x = True
    check(bpy.ops.wm.save_as_mainfile(filepath=str(blend)) == {"FINISHED"}, "old_scene_saved")

    if args.format == "legacy":
        old_file = Path(module.__file__)
        bpy.ops.preferences.addon_disable(module=old_module)
        check(install_legacy(args.new_zip) == {"FINISHED"}, "new_zip_installed")
        check(old_file.is_file(), "old_legacy_files_are_separate")
        bpy.ops.preferences.addon_enable(module=LEGACY_3)
    else:
        check(install_extension(str(args.new_zip)) == {"FINISHED"}, "new_zip_installed")
    bpy.ops.wm.save_userpref()


def phase_after(args, blend):
    module_name = LEGACY_3 if args.format == "legacy" else EXTENSION
    check(module_name in bpy.context.preferences.addons, "new_addon_enabled_after_restart")
    check(LEGACY_2 not in bpy.context.preferences.addons, "old_legacy_addon_disabled")
    module = sys.modules[module_name]
    expected_version = re.search(r"-v(\d+\.\d+\.\d+)(?:-extension)?\.zip$",
                                 args.new_zip.name).group(1)
    if args.format == "legacy":
        version = ".".join(map(str, module.bl_info["version"]))
    else:
        manifest = Path(module.__file__).with_name("blender_manifest.toml").read_text(encoding="utf-8")
        version = re.search(r'^version = "([^"]+)"', manifest, re.M).group(1)
    check(version == expected_version, "new_version_loaded", version)

    prefs = bpy.context.preferences.addons[module_name].preferences
    if args.format == "legacy":
        check(not any(prefs.is_property_set(name) for name in CUSTOM_PREFS), "new_legacy_preferences_default")
    else:
        check(prefs_values(prefs) == expected_custom(), "extension_preferences_preserved")
    _km, kmi = user_item()
    check(kmi is not None and (kmi.idname, kmi.type, kmi.shift, kmi.active)
          == (MOVE, "F", True, True), "new_shortcut_default")
    check("smartclip_enabled" not in bpy.types.Scene.bl_rna.properties, "old_scene_property_unregistered")

    check(bpy.ops.wm.open_mainfile(filepath=str(blend)) == {"FINISHED"}, "old_scene_opened")
    scene = bpy.context.scene
    check("Snaxis 2 snap target" in scene.collection.children, "old_collection_present")
    check(scene.snaxis_enabled and scene.snaxis_target_scope == "VISIBLE"
          and scene.snaxis_target_collection is None and not scene.snaxis_align_x,
          "new_scene_settings_default")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--phase", choices=("before", "after"), required=True)
    parser.add_argument("--format", choices=("legacy", "extension"), default="legacy")
    parser.add_argument("old_zip", type=Path)
    parser.add_argument("new_zip", type=Path)
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parser.parse_args(argv)
    args.old_zip = args.old_zip.resolve()
    args.new_zip = args.new_zip.resolve()

    variables = ["BLENDER_USER_RESOURCES", "BLENDER_USER_CONFIG", "BLENDER_USER_SCRIPTS"]
    if args.format == "extension":
        variables.append("BLENDER_USER_EXTENSIONS")
    if not all(os.environ.get(name) for name in variables):
        parser.error("set the Blender user folders to disposable directories")

    blend = Path(os.environ["BLENDER_USER_RESOURCES"]) / SCENE_FILE
    (phase_before if args.phase == "before" else phase_after)(args, blend)
    print(f"[upgrade:test] {args.format} {args.phase} passed", flush=True)


if __name__ == "__main__":
    main()
