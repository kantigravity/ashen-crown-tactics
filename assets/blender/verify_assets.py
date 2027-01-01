"""Doc 2 §8: Automated Blender Asset Verification + 4-Direction Isometric Preview Renderer.

Validates every exported .glb character and tile against project.yaml:
  - Dimensions within ±2% of spec
  - Origin at foot sole center (character) / top face center (tile)
  - Poly budget (<= 8000 character, <= 2000 tile)
  - Material integrity & `mat_faction` separation on characters
  - Naming convention regex
  - Renders 4-direction isometric previews (45deg yaw, 35.264deg pitch) + assembled map preview!
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Vector

CHAR_RE = re.compile(r"^chr_[a-z0-9]+_[a-z0-9]+$")
TILE_RE = re.compile(r"^tile_[a-z0-9_]+_[0-9]+$")


def setup_iso_render_scene(center: Vector, ortho_scale: float, yaw_deg: float, res_x: int = 512, res_y: int = 512):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.image_settings.file_format = "PNG"

    # Neutral light-gray world background
    if not scene.world:
        scene.world = bpy.data.worlds.new("IsoWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.76, 0.76, 0.74, 1.0)
        bg.inputs[1].default_value = 0.7

    # Key + fill sun lights
    light_data = bpy.data.lights.new(name="IsoSun", type="SUN")
    light_data.energy = 2.6
    light_obj = bpy.data.objects.new(name="IsoSun", object_data=light_data)
    scene.collection.objects.link(light_obj)
    light_obj.rotation_euler = Euler((math.radians(52), math.radians(18), math.radians(35)), "XYZ")

    # Orthographic isometric camera: 35.264 deg pitch down from horizontal => 54.736 deg from -Z
    cam_data = bpy.data.cameras.new(name="IsoCam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = ortho_scale
    cam_obj = bpy.data.objects.new(name="IsoCam", object_data=cam_data)
    scene.collection.objects.link(cam_obj)

    yaw = math.radians(yaw_deg)
    pitch = math.radians(35.264)
    dist = 15.0
    dx = math.sin(yaw) * math.cos(pitch) * dist
    dy = -math.cos(yaw) * math.cos(pitch) * dist
    dz = math.sin(pitch) * dist
    cam_obj.location = center + Vector((dx, dy, dz))
    direction = (center - cam_obj.location).normalized()
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_obj


def inspect_glb(glb_path: Path, kind: str, target_h: float, poly_budget: int) -> dict:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))

    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    errors = []
    stem = glb_path.stem

    if kind == "character" and not CHAR_RE.match(stem):
        errors.append(f"NAMING_VIOLATION:{stem}")
    if kind == "tile" and not TILE_RE.match(stem):
        errors.append(f"NAMING_VIOLATION:{stem}")

    if not meshes:
        return {"id": stem, "kind": kind, "passed": False, "errors": ["NO_MESH_FOUND"]}

    all_pts = []
    tri_count = 0
    materials = set()
    for obj in meshes:
        tri_count += sum(len(p.vertices) - 2 for p in obj.data.polygons)
        for m in obj.data.materials:
            if m:
                materials.add(m.name)
        for c in obj.bound_box:
            all_pts.append(obj.matrix_world @ Vector(c))

    min_x, max_x = min(v.x for v in all_pts), max(v.x for v in all_pts)
    min_y, max_y = min(v.y for v in all_pts), max(v.y for v in all_pts)
    min_z, max_z = min(v.z for v in all_pts), max(v.z for v in all_pts)
    dim_x, dim_y, dim_z = max_x - min_x, max_y - min_y, max_z - min_z

    if tri_count > poly_budget:
        errors.append(f"POLY_BUDGET_EXCEEDED:{tri_count}>{poly_budget}")
    if not materials:
        errors.append("MISSING_MATERIALS")

    if kind == "character":
        lo, hi = target_h * 0.98, target_h * 1.02
        if not (lo <= dim_z <= hi):
            errors.append(f"HEIGHT_OUT_OF_TOLERANCE:{dim_z:.4f}m not in [{lo:.4f},{hi:.4f}]")
        if abs(min_z) > 0.025:
            errors.append(f"ORIGIN_Z_DRIFT:{min_z:.4f}m (expected foot sole at 0.0)")
        if not any(m.startswith("mat_faction") for m in materials):
            errors.append("MISSING_FACTION_MATERIAL")
    elif kind == "tile":
        if not (0.98 <= dim_x <= 1.02 and 0.98 <= dim_y <= 1.02):
            errors.append(f"TILE_FOOTPRINT_OUT_OF_TOLERANCE:{dim_x:.3f}x{dim_y:.3f}")
        if abs(max_z) > 0.025:
            errors.append(f"TILE_ORIGIN_TOP_DRIFT:{max_z:.4f}m (expected top face at 0.0)")

    return {
        "id": stem,
        "kind": kind,
        "passed": len(errors) == 0,
        "dimensions_m": [round(dim_x, 4), round(dim_y, 4), round(dim_z, 4)],
        "min_z": round(min_z, 4),
        "max_z": round(max_z, 4),
        "tri_count": tri_count,
        "poly_budget": poly_budget,
        "materials": sorted(materials),
        "errors": errors,
    }


def render_4dir_character(glb_path: Path, reports_dir: Path) -> list[str]:
    out_paths = []
    for label, yaw in [("front_iso_45", 45.0), ("right_iso_135", 135.0), ("back_iso_225", 225.0), ("left_iso_315", 315.0)]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(glb_path))
        setup_iso_render_scene(center=Vector((0.0, 0.0, 0.85)), ortho_scale=2.25, yaw_deg=yaw, res_x=384, res_y=384)
        out_p = reports_dir / f"{glb_path.stem}_{label}.png"
        bpy.context.scene.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        out_paths.append(str(out_p))
    return out_paths


def render_map_preview(map_glb: Path, reports_dir: Path) -> str:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(map_glb))
    # Also place chr_vanguard_01 on the ridge to prove scale consistency!
    vanguard_glb = map_glb.parent / "chr_vanguard_01.glb"
    if vanguard_glb.is_file():
        bpy.ops.import_scene.gltf(filepath=str(vanguard_glb))
        for obj in bpy.context.selected_objects:
            obj.location = (5.0, 2.0, 0.75)
    setup_iso_render_scene(center=Vector((3.5, 3.5, 0.45)), ortho_scale=11.5, yaw_deg=45.0, res_x=768, res_y=576)
    out_p = reports_dir / "map_battle_ridge_iso_preview.png"
    bpy.context.scene.render.filepath = str(out_p)
    bpy.ops.render.render(write_still=True)
    return str(out_p)


def main():
    args = sys.argv[sys.argv.index("--") + 1 :]
    spec_path = Path(args[0])
    try:
        import yaml  # type: ignore

        spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    except ImportError:
        spec = json.loads(args[1])

    root = spec_path.resolve().parents[2]
    exports_dir = root / "assets" / "exports"
    reports_dir = root / "assets" / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    proj = spec["project"]
    char_h = float(proj["character_height_m"])
    char_budget = int(proj["poly_budget_character"])
    tile_budget = int(proj["poly_budget_tile"])

    checks = []
    for ch in spec["characters"]:
        checks.append(inspect_glb(exports_dir / f"{ch['id']}.glb", "character", char_h, char_budget))
    for tl in spec["tiles"]:
        checks.append(inspect_glb(exports_dir / f"{tl['id']}.glb", "tile", float(tl["height"]) * 0.25, tile_budget))

    previews = render_4dir_character(exports_dir / "chr_vanguard_01.glb", reports_dir)
    map_preview = render_map_preview(exports_dir / "map_battle_ridge_preview.glb", reports_dir)

    all_passed = all(c["passed"] for c in checks)
    report = {
        "passed": all_passed,
        "checked_count": len(checks),
        "passed_count": sum(1 for c in checks if c["passed"]),
        "assets": checks,
        "character_4dir_previews": previews,
        "map_iso_preview": map_preview,
    }
    out_json = reports_dir / "asset_validation_report.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("VERIFY_ASSETS_JSON:" + json.dumps({"passed": all_passed, "checked": len(checks), "report": str(out_json)}))
    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
