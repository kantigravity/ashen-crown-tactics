"""Doc 2 §4-C & §5: Blender Python automated part-assembled low-poly character builder.

Usage:
  blender --background --python assets/blender/build_asset.py -- assets/specs/project.yaml
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def hex_to_rgba(hex_color: str) -> tuple[float, float, float, float]:
    h = hex_color.lstrip("#")
    r = int(h[0:2], 16) / 255.0
    g = int(h[2:4], 16) / 255.0
    b = int(h[4:6], 16) / 255.0
    # sRGB to linear approximation
    return (r ** 2.2, g ** 2.2, b ** 2.2, 1.0)


def make_material(name: str, hex_color: str, roughness: float = 0.72, metallic: float = 0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = hex_to_rgba(hex_color)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat


def add_box(name: str, loc, scale, mat, rot=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    obj.data.materials.append(mat)
    return obj


def add_cyl(name: str, loc, radius, depth, mat, rot=(0.0, 0.0, 0.0), verts=10):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    return obj


def add_cone(name: str, loc, r1, r2, depth, mat, rot=(0.0, 0.0, 0.0), verts=10):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    return obj


def add_sphere(name: str, loc, radius, mat, scale=(1.0, 1.0, 1.0), segs=12, rings=8):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, radius=radius, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    return obj


def build_character(char_spec: dict, exports_dir: Path, blend_dir: Path) -> dict:
    bpy.ops.wm.read_factory_settings(use_empty=True)

    cid = char_spec["id"]
    role = char_spec["role"]
    target_h = float(char_spec.get("target_height_m", 1.70))
    pal = char_spec["palette"]

    # Separated materials (Doc 2 §2 & §5.2: never bake faction color into texture)
    mat_skin = make_material("mat_skin", pal["skin"], roughness=0.68, metallic=0.0)
    mat_hair = make_material("mat_hair", pal["hair"], roughness=0.78, metallic=0.0)
    mat_cloth = make_material("mat_cloth", pal["cloth"], roughness=0.85, metallic=0.0)
    mat_metal = make_material("mat_metal", pal["metal"], roughness=0.38, metallic=0.75)
    mat_faction = make_material("mat_faction", pal["faction"], roughness=0.75, metallic=0.05)

    parts = []
    # Orientation convention: Front = -Y, Up = +Z, Character Left = +X, Character Right = -X

    # Boots & legs (feet bottom at z=0.0)
    for side_x, tag in [(-0.12, "R"), (0.12, "L")]:
        parts.append(add_box(f"boot_{tag}", (side_x, -0.02, 0.08), (0.13, 0.22, 0.16), mat_cloth))
        leg_mat = mat_metal if role == "vanguard" else mat_cloth
        parts.append(add_cyl(f"shin_{tag}", (side_x, 0.0, 0.34), 0.068, 0.38, leg_mat))
        parts.append(add_cyl(f"thigh_{tag}", (side_x, 0.0, 0.68), 0.082, 0.36, mat_cloth))

    # Pelvis & torso
    parts.append(add_box("pelvis", (0.0, 0.0, 0.88), (0.34, 0.21, 0.16), mat_cloth))
    torso_mat = mat_metal if role == "vanguard" else mat_cloth
    parts.append(add_box("torso", (0.0, 0.0, 1.15), (0.39, 0.24, 0.42), torso_mat))
    # Faction tabard (front & back cloth strip — clearly swappable mat_faction)
    parts.append(add_box("tabard_front", (0.0, -0.128, 0.86), (0.18, 0.025, 0.44), mat_faction))
    parts.append(add_box("tabard_back", (0.0, 0.128, 0.86), (0.18, 0.025, 0.44), mat_faction))
    # Belt
    parts.append(add_box("belt", (0.0, 0.0, 0.94), (0.40, 0.25, 0.06), mat_metal))

    # Shoulders & arms (slightly away from torso, facing -Y)
    for side_x, tag in [(-0.27, "R"), (0.27, "L")]:
        sh_mat = mat_metal if role in ("vanguard", "cleric") else mat_cloth
        parts.append(add_sphere(f"shoulder_{tag}", (side_x, 0.0, 1.32), 0.10, sh_mat, scale=(1.1, 1.0, 0.9)))
        parts.append(add_cyl(f"uarm_{tag}", (side_x * 1.10, -0.01, 1.14), 0.056, 0.28, mat_cloth, rot=(0.0, side_x * 0.45, 0.0)))
        parts.append(add_cyl(f"farm_{tag}", (side_x * 1.18, -0.04, 0.90), 0.050, 0.26, mat_metal if role == "vanguard" else mat_cloth))
        parts.append(add_sphere(f"hand_{tag}", (side_x * 1.20, -0.06, 0.76), 0.048, mat_skin))

    # Neck, head, nose indicator (facing -Y) & hair
    parts.append(add_cyl("neck", (0.0, 0.0, 1.40), 0.058, 0.10, mat_skin))
    parts.append(add_sphere("head", (0.0, -0.01, 1.54), 0.125, mat_skin, scale=(0.92, 1.0, 1.12)))
    # Distinct forward-facing visor/nose ridge on -Y side for crisp orientation readability
    parts.append(add_box("face_ridge", (0.0, -0.132, 1.54), (0.032, 0.035, 0.055), mat_skin))
    parts.append(add_sphere("hair_cap", (0.0, 0.015, 1.59), 0.132, mat_hair, scale=(0.98, 1.05, 0.85)))

    # Role-specific silhouette parts (asymmetric, readable at small isometric size!)
    if role == "vanguard":
        # Asymmetric crimson shoulder cape draped over left shoulder (+X) & back (+Y)
        parts.append(add_box("cape_shoulder", (0.06, 0.09, 1.32), (0.44, 0.14, 0.10), mat_faction, rot=(0.25, 0.0, 0.0)))
        parts.append(add_box("cape_back", (0.08, 0.17, 0.92), (0.40, 0.04, 0.74), mat_faction, rot=(0.08, 0.0, 0.0)))
        # Kite shield on Left arm (+X)
        parts.append(add_box("shield_body", (0.37, -0.11, 0.92), (0.045, 0.34, 0.50), mat_faction, rot=(0.0, 0.0, 0.28)))
        parts.append(add_box("shield_rim", (0.385, -0.115, 0.92), (0.025, 0.10, 0.52), mat_metal, rot=(0.0, 0.0, 0.28)))
        parts.append(add_box("shield_cross", (0.385, -0.115, 0.96), (0.025, 0.35, 0.08), mat_metal, rot=(0.0, 0.0, 0.28)))
        # Broadblade held cleanly downward in Right hand (-X) with zero gap
        parts.append(add_cyl("sword_grip", (-0.32, -0.06, 0.76), 0.022, 0.16, mat_cloth))
        parts.append(add_box("sword_guard", (-0.32, -0.06, 0.67), (0.16, 0.036, 0.034), mat_metal))
        parts.append(add_box("sword_blade", (-0.32, -0.06, 0.37), (0.056, 0.020, 0.58), mat_metal))

    elif role == "ranger":
        # Hood & asymmetric faction scarf tail
        parts.append(add_cone("ranger_hood", (0.0, 0.02, 1.62), 0.16, 0.04, 0.22, mat_cloth))
        parts.append(add_box("scarf_collar", (0.0, -0.01, 1.38), (0.30, 0.24, 0.08), mat_faction))
        parts.append(add_box("scarf_tail", (0.14, 0.14, 1.08), (0.12, 0.03, 0.55), mat_faction, rot=(0.15, 0.0, 0.0)))
        # Quiver on Right hip/back (-X, +Y)
        parts.append(add_cyl("quiver", (-0.18, 0.15, 1.08), 0.055, 0.44, mat_cloth, rot=(0.15, -0.35, 0.0)))
        # Recurve longbow in Left hand (+X)
        parts.append(add_cyl("bow_upper", (0.34, -0.15, 1.08), 0.018, 0.62, mat_hair, rot=(-0.22, 0.0, 0.0)))
        parts.append(add_cyl("bow_lower", (0.34, -0.15, 0.54), 0.018, 0.62, mat_hair, rot=(0.22, 0.0, 0.0)))
        parts.append(add_cyl("bow_string", (0.34, -0.06, 0.81), 0.005, 1.12, mat_metal))

    elif role == "arcanist":
        # Pointed wizard cowl/hat (distinct silhouette!) + long robe skirt
        parts.append(add_cone("robe_skirt", (0.0, 0.0, 0.46), 0.30, 0.18, 0.82, mat_cloth))
        parts.append(add_cone("hat_brim", (0.0, 0.0, 1.62), 0.26, 0.14, 0.06, mat_faction))
        parts.append(add_cone("hat_spire", (0.0, 0.03, 1.82), 0.14, 0.02, 0.36, mat_faction, rot=(0.18, 0.0, 0.0)))
        # Runed oak staff in Right hand (-X)
        parts.append(add_cyl("staff_shaft", (-0.34, -0.09, 0.90), 0.022, 1.65, mat_hair))
        parts.append(add_sphere("staff_orb", (-0.34, -0.09, 1.72), 0.072, mat_metal))

    elif role == "cleric":
        # Mantle & miter hood + censer mace + hip tome
        parts.append(add_cone("cleric_robe", (0.0, 0.0, 0.45), 0.27, 0.17, 0.80, mat_cloth))
        parts.append(add_box("mantle", (0.0, 0.0, 1.32), (0.48, 0.30, 0.12), mat_faction))
        parts.append(add_box("tome_hip", (0.24, -0.04, 0.86), (0.07, 0.18, 0.22), mat_faction))
        parts.append(add_cyl("mace_shaft", (-0.33, -0.10, 0.72), 0.018, 0.65, mat_metal, rot=(0.2, 0.0, 0.0)))
        parts.append(add_sphere("mace_head", (-0.33, -0.18, 0.42), 0.075, mat_metal))

    # Join all parts into single named character mesh preserving all material slots
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    char_obj = bpy.context.active_object
    char_obj.name = cid

    # Apply transforms, normalize scale to exact target_height_m, and put origin at foot sole center (0,0,0)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bbox = [char_obj.matrix_world @ Vector(corner) for corner in char_obj.bound_box]
    min_z = min(v.z for v in bbox)
    max_z = max(v.z for v in bbox)
    raw_h = max_z - min_z
    scale_factor = target_h / raw_h if raw_h > 0 else 1.0
    char_obj.scale = (scale_factor, scale_factor, scale_factor)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    # Recompute bbox and translate so X center=0, Y center=0 (feet), min_Z=0 (foot sole center)
    bbox2 = [char_obj.matrix_world @ Vector(corner) for corner in char_obj.bound_box]
    min_z2 = min(v.z for v in bbox2)
    cx = (min(v.x for v in bbox2) + max(v.x for v in bbox2)) / 2.0
    cy = (min(v.y for v in bbox2) + max(v.y for v in bbox2)) / 2.0
    # Shift vertices so object origin stays at world (0,0,0) = foot sole center
    for v in char_obj.data.vertices:
        v.co.x -= cx
        v.co.y -= cy
        v.co.z -= min_z2
    char_obj.data.update()
    char_obj.location = (0.0, 0.0, 0.0)

    # Recalculate normals & ensure within poly budget (8000 tris)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    tri_count = sum(len(p.vertices) - 2 for p in char_obj.data.polygons)
    if tri_count > 8000:
        mod = char_obj.modifiers.new("BudgetDecimate", "DECIMATE")
        mod.ratio = 7200.0 / tri_count
        bpy.ops.object.modifier_apply(modifier=mod.name)
        tri_count = sum(len(p.vertices) - 2 for p in char_obj.data.polygons)

    exports_dir.mkdir(parents=True, exist_ok=True)
    blend_dir.mkdir(parents=True, exist_ok=True)

    blend_path = blend_dir / f"{cid}.blend"
    glb_path = exports_dir / f"{cid}.glb"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format="GLB",
        use_selection=False,
        export_yup=True,
    )

    final_bbox = [char_obj.matrix_world @ Vector(corner) for corner in char_obj.bound_box]
    return {
        "id": cid,
        "role": role,
        "height_m": round(max(v.z for v in final_bbox) - min(v.z for v in final_bbox), 4),
        "min_z": round(min(v.z for v in final_bbox), 4),
        "tri_count": tri_count,
        "materials": [m.name for m in char_obj.data.materials if m],
        "glb": str(glb_path),
    }


def main():
    args = sys.argv[sys.argv.index("--") + 1 :]
    spec_path = Path(args[0])
    # Parse simple YAML via json-compatible loader or PyYAML (fallback parser if bpy python lacks PyYAML)
    try:
        import yaml  # type: ignore

        spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    except ImportError:
        spec = json.loads(args[1])

    root = spec_path.resolve().parents[2]
    exports_dir = root / "assets" / "exports"
    blend_dir = root / "assets" / "blender" / "generated"

    results = []
    for char_spec in spec["characters"]:
        results.append(build_character(char_spec, exports_dir, blend_dir))

    print("BUILD_ASSETS_JSON:" + json.dumps(results, ensure_ascii=False))


if __name__ == "__main__":
    main()
