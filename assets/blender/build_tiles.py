"""Doc 2 §6: Blender Python isometric map tiles + tileset metadata + sample ridge map generator.

Generates the 5 required tile types:
  - tile_flat_stone_1   (height=1, 0.25m)
  - tile_cliff_step_2   (height=2, 0.50m)
  - tile_stone_stairs_2 (height=2, 0.50m, stepped walkable top)
  - tile_shallow_water_0 (height=0, 0.00m basin rim)
  - tile_slate_roof_3   (height=3, 0.75m pitched dark slate)
Origin of every tile is at top walkable face center (0, 0, 0) per Doc 2 §2!
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HEIGHT_STEP_M = 0.25
TILE_SIZE_M = 1.0


def hex_to_rgba(hex_color: str):
    h = hex_color.lstrip("#")
    return (
        (int(h[0:2], 16) / 255.0) ** 2.2,
        (int(h[2:4], 16) / 255.0) ** 2.2,
        (int(h[4:6], 16) / 255.0) ** 2.2,
        1.0,
    )


def make_mat(name: str, hex_color: str, roughness: float = 0.85, metallic: float = 0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = hex_to_rgba(hex_color)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat


def add_box(name, loc, scale, mat, rot=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    obj.data.materials.append(mat)
    return obj


def build_tile(tile_spec: dict, exports_dir: Path, blend_dir: Path) -> dict:
    bpy.ops.wm.read_factory_settings(use_empty=True)

    tid = tile_spec["id"]
    terrain = tile_spec["terrain"]
    h_lvl = int(tile_spec["height"])
    # For height=0 (shallow water), use 0.25m foundation below z=0 so tile has solid volume
    body_h = max(HEIGHT_STEP_M, h_lvl * HEIGHT_STEP_M)

    mat_stone_top = make_mat("mat_stone_top", "#a39987", roughness=0.88)
    mat_stone_side = make_mat("mat_stone_side", "#6e6558", roughness=0.92)
    mat_cliff_side = make_mat("mat_cliff_side", "#5d5246", roughness=0.95)
    mat_grass = make_mat("mat_grass_accent", "#6b7352", roughness=0.90)
    mat_water = make_mat("mat_water", "#4c7273", roughness=0.18, metallic=0.1)
    mat_slate = make_mat("mat_slate_roof", "#454c59", roughness=0.65, metallic=0.15)
    mat_wood = make_mat("mat_timber", "#5c4632", roughness=0.82)

    parts = []
    if terrain == "flat_stone":
        parts.append(add_box("base", (0.0, 0.0, -body_h / 2.0 - 0.02), (0.98, 0.98, body_h - 0.04), mat_stone_side))
        # Flagstone pavers whose top surface sits cleanly at z=0.0
        for ix, sx in [(-0.245, 0.48), (0.245, 0.48)]:
            for iy, sy in [(-0.245, 0.48), (0.245, 0.48)]:
                parts.append(add_box(f"slab_{ix}_{iy}", (ix, iy, -0.02), (sx, sy, 0.04), mat_stone_top))

    elif terrain == "cliff_step":
        parts.append(add_box("cliff_body", (0.0, 0.0, -body_h / 2.0 - 0.03), (1.0, 1.0, body_h - 0.06), mat_cliff_side))
        parts.append(add_box("cliff_cap", (0.0, 0.0, -0.03), (0.98, 0.98, 0.06), mat_stone_top))
        parts.append(add_box("moss_1", (-0.28, -0.22, -0.002), (0.22, 0.18, 0.016), mat_grass))
        parts.append(add_box("moss_2", (0.24, 0.26, -0.002), (0.18, 0.16, 0.016), mat_grass))

    elif terrain == "stone_stairs":
        steps = 4
        step_d = TILE_SIZE_M / steps
        for i in range(steps):
            frac = (i + 1) / steps
            sh = body_h * frac
            cy = -0.5 + step_d * (i + 0.5)
            # Highest step top reaches z=0.0
            cz = -body_h + sh / 2.0
            parts.append(add_box(f"step_{i}", (0.0, cy, cz), (1.0, step_d - 0.005, sh), mat_stone_top))

    elif terrain == "shallow_water":
        # Basin rim reaches z=0.0, water surface slightly recessed at -0.04
        parts.append(add_box("basin_floor", (0.0, 0.0, -body_h + 0.05), (1.0, 1.0, 0.10), mat_stone_side))
        parts.append(add_box("water_surface", (0.0, 0.0, -0.05), (0.86, 0.86, 0.04), mat_water))
        parts.append(add_box("rim_n", (0.0, -0.46, -body_h / 2.0), (1.0, 0.08, body_h), mat_stone_top))
        parts.append(add_box("rim_s", (0.0, 0.46, -body_h / 2.0), (1.0, 0.08, body_h), mat_stone_top))
        parts.append(add_box("rim_w", (-0.46, 0.0, -body_h / 2.0), (0.08, 0.84, body_h), mat_stone_top))
        parts.append(add_box("rim_e", (0.46, 0.0, -body_h / 2.0), (0.08, 0.84, body_h), mat_stone_top))

    elif terrain == "slate_roof":
        wall_h = body_h - 0.16
        parts.append(add_box("wall", (0.0, 0.0, -body_h + wall_h / 2.0), (0.96, 0.96, wall_h), mat_stone_side))
        parts.append(add_box("timber_beam", (0.0, -0.46, -0.18), (0.98, 0.06, 0.06), mat_wood))
        # Walkable roof deck capped at z=-0.02 with raised shingles reaching z=0.0
        parts.append(add_box("roof_deck", (0.0, 0.0, -0.09), (1.0, 1.0, 0.14), mat_slate))
        for r in range(3):
            parts.append(add_box(f"shingle_{r}", (0.0, -0.3 + r * 0.3, -0.01), (0.98, 0.25, 0.02), mat_slate))

    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    obj = bpy.context.active_object
    obj.name = tid
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Guarantee exact footprint (1.0 x 1.0) and top_face_center origin at z=0.0
    bbox = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    w_x = max(v.x for v in bbox) - min(v.x for v in bbox)
    w_y = max(v.y for v in bbox) - min(v.y for v in bbox)
    h_z = max(v.z for v in bbox) - min(v.z for v in bbox)
    obj.scale = (
        TILE_SIZE_M / w_x if w_x > 0 else 1.0,
        TILE_SIZE_M / w_y if w_y > 0 else 1.0,
        body_h / h_z if h_z > 0 else 1.0,
    )
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    bbox2 = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    cx = (min(v.x for v in bbox2) + max(v.x for v in bbox2)) / 2.0
    cy = (min(v.y for v in bbox2) + max(v.y for v in bbox2)) / 2.0
    max_z = max(v.z for v in bbox2)
    for v in obj.data.vertices:
        v.co.x -= cx
        v.co.y -= cy
        v.co.z -= max_z
    obj.data.update()
    obj.location = (0.0, 0.0, 0.0)

    tri_count = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    exports_dir.mkdir(parents=True, exist_ok=True)
    blend_dir.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_dir / f"{tid}.blend"))
    glb_path = exports_dir / f"{tid}.glb"
    bpy.ops.export_scene.gltf(filepath=str(glb_path), export_format="GLB", export_yup=True)

    return {
        "tile": tid,
        "terrain": terrain,
        "height": h_lvl,
        "height_m": round(h_lvl * HEIGHT_STEP_M, 4),
        "move_cost": int(tile_spec["move_cost"]),
        "blocks_los": bool(tile_spec["blocks_los"]),
        "walkable": bool(tile_spec["walkable"]),
        "tri_count": tri_count,
        "glb": str(glb_path),
    }


def build_sample_map(tiles_meta: list[dict], maps_dir: Path, exports_dir: Path) -> dict:
    # 8x8 tactical ridge map ("Ashen Ridge Gate") showcasing elevation, stairs, chokepoint, water, and roof vantage
    # Codes: W=shallow_water(0), F=flat_stone(1), C=cliff_step(2), S=stone_stairs(2), R=slate_roof(3)
    layout = [
        ["W", "W", "F", "F", "F", "F", "C", "R"],
        ["W", "F", "F", "S", "C", "C", "C", "R"],
        ["F", "F", "F", "S", "C", "R", "C", "C"],
        ["F", "F", "C", "C", "C", "S", "F", "F"],
        ["F", "F", "S", "F", "F", "F", "F", "F"],
        ["W", "F", "F", "F", "S", "C", "C", "F"],
        ["W", "W", "F", "F", "F", "C", "R", "C"],
        ["W", "W", "F", "F", "F", "F", "C", "C"],
    ]
    code_to_meta = {
        "W": next(t for t in tiles_meta if t["terrain"] == "shallow_water"),
        "F": next(t for t in tiles_meta if t["terrain"] == "flat_stone"),
        "C": next(t for t in tiles_meta if t["terrain"] == "cliff_step"),
        "S": next(t for t in tiles_meta if t["terrain"] == "stone_stairs"),
        "R": next(t for t in tiles_meta if t["terrain"] == "slate_roof"),
    }

    grid = []
    for y, row in enumerate(layout):
        row_cells = []
        for x, code in enumerate(row):
            m = code_to_meta[code]
            row_cells.append(
                {
                    "x": x,
                    "y": y,
                    "tile": m["tile"],
                    "terrain": m["terrain"],
                    "height": m["height"],
                    "move_cost": m["move_cost"],
                    "blocks_los": m["blocks_los"],
                    "walkable": m["walkable"],
                }
            )
        grid.append(row_cells)

    map_data = {
        "map_id": "battle_ridge",
        "title": "Ashen Ridge Gate",
        "width": 8,
        "height": 8,
        "tile_size_m": TILE_SIZE_M,
        "height_step_m": HEIGHT_STEP_M,
        "grid": grid,
    }
    maps_dir.mkdir(parents=True, exist_ok=True)
    (maps_dir / "tileset.json").write_text(json.dumps(tiles_meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (maps_dir / "battle_ridge.json").write_text(json.dumps(map_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Also assemble a combined preview map .blend/.glb in Blender
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for row_cells in grid:
        for cell in row_cells:
            glb = exports_dir / f"{cell['tile']}.glb"
            bpy.ops.import_scene.gltf(filepath=str(glb))
            for obj in bpy.context.selected_objects:
                obj.location = (
                    float(cell["x"]) * TILE_SIZE_M,
                    float(cell["y"]) * TILE_SIZE_M,
                    float(cell["height"]) * HEIGHT_STEP_M,
                )
    map_glb = exports_dir / "map_battle_ridge_preview.glb"
    bpy.ops.export_scene.gltf(filepath=str(map_glb), export_format="GLB", export_yup=True)
    return map_data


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
    blend_dir = root / "assets" / "blender" / "generated"
    maps_dir = root / "assets" / "maps"

    tiles_meta = [build_tile(ts, exports_dir, blend_dir) for ts in spec["tiles"]]
    build_sample_map(tiles_meta, maps_dir, exports_dir)
    print("BUILD_TILES_JSON:" + json.dumps(tiles_meta, ensure_ascii=False))


if __name__ == "__main__":
    main()
