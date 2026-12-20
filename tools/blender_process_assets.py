#!/usr/bin/env python3
"""Headless Blender 4.2 AAA Mobile asset pipeline for Servier Tunnel Survival (v0.3.0).

Run via:
  blender --background --python-exit-code 1 --python tools/blender_process_assets.py

Builds:
1. Starter tunnel/rail/prop kit (`game/assets_generated/starter/`).
2. Unified 2km x 2km sculpted terrain GLB (`game/assets_generated/terrain/servier_2km_terrain.glb`).
3. ALL 26 unique user-uploaded 3D assets (`game/assets_generated/custom/`):
   - Mobile decimation (cuts 200k-1M raw tris down to 2k-15k crisp tris!)
   - Splits 4 compound pair assets cleanly via 2-cluster centroid split
   - Hooks diffuse/normal/roughness/metallic/emissive PNGs directly into Principled BSDF
   - Binds PBR presets to untextured OBJs
   - Auto-rigs real Kabir (`kabir.glb`) with smooth top-2 blended skeleton weights
4. Crisp wood/PBR placeholder stand-ins (`game/assets_generated/placeholders/`) for missing checklist items.
5. Pack 02 evergreen trees, rocks & horizon mountains (`game/assets/02_trees_rocks_mountains/`).
"""

from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Vector

ROOT = Path(__file__).resolve().parent.parent
TEX_DIR = ROOT / "game" / "assets_generated" / "textures"
STARTER_DIR = ROOT / "game" / "assets_generated" / "starter"
CUSTOM_DIR = ROOT / "game" / "assets_generated" / "custom"
PH_DIR = ROOT / "game" / "assets_generated" / "placeholders"
TERRAIN_DIR = ROOT / "game" / "assets_generated" / "terrain"
CUSTOM_RAW_DIR = Path(os.environ.get("CUSTOM_RAW_DIR", "/tmp/custom_raw_assets"))

MAT_CACHE: dict[str, bpy.types.Material] = {}


def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MAT_CACHE.clear()


def ensure_pbr_material(name: str, preset_stem: str, metallic: float = 0.05, rough_bias: float = 1.0, uv_scale: float = 1.0, tint=None, emission_rgb=None, emission_strength: float = 0.0) -> bpy.types.Material:
    key = f"{name}:{preset_stem}:{metallic}:{uv_scale}:{tint}:{emission_strength}"
    if key in MAT_CACHE:
        return MAT_CACHE[key]

    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metallic
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if emission_rgb and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (*emission_rgb, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    a_p = TEX_DIR / f"{preset_stem}_albedo.png"
    n_p = TEX_DIR / f"{preset_stem}_normal.png"
    r_p = TEX_DIR / f"{preset_stem}_roughness.png"

    tex_coord = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
    links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])

    if a_p.exists():
        img_a = bpy.data.images.load(str(a_p), check_existing=True)
        tex_a = nodes.new("ShaderNodeTexImage")
        tex_a.image = img_a
        links.new(mapping.outputs["Vector"], tex_a.inputs["Vector"])
        if tint is not None:
            mix = nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            rgba_in = [s for s in mix.inputs if s.type == "RGBA"]
            rgba_out = [s for s in mix.outputs if s.type == "RGBA"]
            rgba_in[1].default_value = (*tint, 1.0)
            links.new(tex_a.outputs["Color"], rgba_in[0])
            links.new(rgba_out[0], bsdf.inputs["Base Color"])
        else:
            links.new(tex_a.outputs["Color"], bsdf.inputs["Base Color"])
    elif tint is not None:
        bsdf.inputs["Base Color"].default_value = (*tint, 1.0)

    if r_p.exists():
        img_r = bpy.data.images.load(str(r_p), check_existing=True)
        img_r.colorspace_settings.name = "Non-Color"
        tex_r = nodes.new("ShaderNodeTexImage")
        tex_r.image = img_r
        links.new(mapping.outputs["Vector"], tex_r.inputs["Vector"])
        if rough_bias != 1.0:
            mul = nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY"
            mul.use_clamp = True
            mul.inputs[1].default_value = rough_bias
            links.new(tex_r.outputs["Color"], mul.inputs[0])
            links.new(mul.outputs["Value"], bsdf.inputs["Roughness"])
        else:
            links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = 0.72

    if n_p.exists():
        img_n = bpy.data.images.load(str(n_p), check_existing=True)
        img_n.colorspace_settings.name = "Non-Color"
        tex_n = nodes.new("ShaderNodeTexImage")
        tex_n.image = img_n
        nmap = nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 1.0
        links.new(mapping.outputs["Vector"], tex_n.inputs["Vector"])
        links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
        links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    MAT_CACHE[key] = mat
    return mat


def solid_pbr_mat(name: str, rgba: tuple[float, float, float, float], metallic: float = 0.0, roughness: float = 0.65, emission=None, em_str: float = 0.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission and em_str > 0.0:
        bsdf.inputs["Emission Color"].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = em_str
    return mat


def make_image_pbr_mat(name: str, folder: Path, emission_strength: float = 3.5) -> bpy.types.Material | None:
    diff = folder / "texture_diffuse.png"
    if not diff.exists():
        return None
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    img_d = bpy.data.images.load(str(diff), check_existing=True)
    td = nodes.new("ShaderNodeTexImage")
    td.image = img_d
    links.new(td.outputs["Color"], bsdf.inputs["Base Color"])

    norm_p = folder / "texture_normal.png"
    if norm_p.exists():
        img_n = bpy.data.images.load(str(norm_p), check_existing=True)
        img_n.colorspace_settings.name = "Non-Color"
        tn = nodes.new("ShaderNodeTexImage")
        tn.image = img_n
        nm = nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 0.9
        links.new(tn.outputs["Color"], nm.inputs["Color"])
        links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    rough_p = folder / "texture_roughness.png"
    if rough_p.exists():
        img_r = bpy.data.images.load(str(rough_p), check_existing=True)
        img_r.colorspace_settings.name = "Non-Color"
        tr = nodes.new("ShaderNodeTexImage")
        tr.image = img_r
        links.new(tr.outputs["Color"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = 0.72

    met_p = folder / "texture_metallic.png"
    if met_p.exists():
        img_m = bpy.data.images.load(str(met_p), check_existing=True)
        img_m.colorspace_settings.name = "Non-Color"
        tm = nodes.new("ShaderNodeTexImage")
        tm.image = img_m
        links.new(tm.outputs["Color"], bsdf.inputs["Metallic"])

    em_p = folder / "texture_emissive.png"
    if em_p.exists():
        img_e = bpy.data.images.load(str(em_p), check_existing=True)
        te = nodes.new("ShaderNodeTexImage")
        te.image = img_e
        links.new(te.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    return mat


def decimate_obj(ob: bpy.types.Object, target_faces: int) -> None:
    if ob.type != "MESH" or target_faces <= 0:
        return
    cur = len(ob.data.polygons)
    if cur <= target_faces:
        return
    ratio = max(0.015, min(0.95, float(target_faces) / float(cur)))
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    mod = ob.modifiers.new(name="MobileDecim", type="DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = ratio
    mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    print(f"  [Decim] {ob.name}: {cur} -> {len(ob.data.polygons)} faces (ratio={ratio:.3f})")


def ensure_uv_and_normals(obj: bpy.types.Object, smooth: bool = False, smart_uv: bool = True) -> None:
    if obj.type != "MESH" or len(obj.data.polygons) == 0:
        return
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    if smart_uv and not obj.data.uv_layers:
        bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")
    for p in obj.data.polygons:
        p.use_smooth = smooth


def export_glb_selection(objs: list[bpy.types.Object], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
        for child in o.children_recursive:
            child.select_set(True)
    if objs:
        bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(
        filepath=str(out_path),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_yup=True,
        export_image_format="AUTO",
    )
    print(f"[Blender] Exported {out_path.relative_to(ROOT)} ({out_path.stat().st_size:,} B)")


def _add_box(name: str, loc: tuple[float, float, float], size: tuple[float, float, float], mat: bpy.types.Material, rot=(0.0, 0.0, 0.0)) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(scale=True)
    ob.data.materials.append(mat)
    ensure_uv_and_normals(ob, smooth=False)
    return ob


def _add_cyl(name: str, loc: tuple[float, float, float], r: float, depth: float, mat: bpy.types.Material, rot=(0.0, 0.0, 0.0), verts: int = 12) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.data.materials.append(mat)
    ensure_uv_and_normals(ob, smooth=False)
    return ob


def _add_cone(name: str, loc: tuple[float, float, float], r1: float, r2: float, depth: float, mat: bpy.types.Material, rot=(0.0, 0.0, 0.0), verts: int = 6) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=depth, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.data.materials.append(mat)
    ensure_uv_and_normals(ob, smooth=False)
    return ob


def _bounds(objs: list[bpy.types.Object]) -> tuple[Vector, Vector]:
    xs, ys, zs = [], [], []
    for o in objs:
        for c in o.bound_box:
            wc = o.matrix_world @ Vector(c)
            xs.append(wc.x)
            ys.append(wc.y)
            zs.append(wc.z)
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))


def _normalize_to_origin(objs: list[bpy.types.Object], target_dim: float, axis: str = "h", rot_deg=(0.0, 0.0, 0.0), sink: float = 0.0) -> tuple[Vector, Vector]:
    if rot_deg != (0.0, 0.0, 0.0):
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
            o.rotation_euler = Euler((math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])), "XYZ")
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    bmin, bmax = _bounds(objs)
    sz = bmax - bmin
    if axis == "h":
        ref = max(1e-4, sz.z)
    elif axis == "max_xy":
        ref = max(1e-4, max(sz.x, sz.y))
    elif axis == "x":
        ref = max(1e-4, sz.x)
    elif axis == "y":
        ref = max(1e-4, sz.y)
    else:
        ref = max(1e-4, max(sz.x, sz.y, sz.z))
    sf = target_dim / ref
    cx = 0.5 * (bmin.x + bmax.x)
    cy = 0.5 * (bmin.y + bmax.y)
    for o in objs:
        o.scale = (o.scale.x * sf, o.scale.y * sf, o.scale.z * sf)
        o.location = (
            (o.location.x - cx) * sf,
            (o.location.y - cy) * sf,
            (o.location.z - bmin.z) * sf - sink,
        )
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return _bounds(objs)


def split_into_two_clusters(ob: bpy.types.Object, split_axis: int = 0) -> tuple[bpy.types.Object, bpy.types.Object]:
    """Separate loose mesh islands and group them cleanly into 2 cohesive objects along split_axis (0=X,1=Y,2=Z)."""
    base_name = ob.name
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.separate(type="LOOSE")
    bpy.ops.object.mode_set(mode="OBJECT")

    parts = [o for o in bpy.context.selected_objects if o.type == "MESH"]
    if len(parts) < 2:
        bpy.ops.object.select_all(action="DESELECT")
        return ob, ob

    info = []
    for p in parts:
        bmin, bmax = _bounds([p])
        ctr = (bmin + bmax) * 0.5
        info.append((p, ctr[split_axis], max(1, len(p.data.vertices))))
    vals = [x[1] for x in info]
    c0, c1 = min(vals), max(vals)
    for _ in range(10):
        g0 = [x for x in info if abs(x[1] - c0) <= abs(x[1] - c1)]
        g1 = [x for x in info if abs(x[1] - c0) > abs(x[1] - c1)]
        if g0:
            c0 = sum(x[1] * x[2] for x in g0) / sum(x[2] for x in g0)
        if g1:
            c1 = sum(x[1] * x[2] for x in g1) / sum(x[2] for x in g1)
    grp_a = [x[0] for x in info if abs(x[1] - c0) <= abs(x[1] - c1)]
    grp_b = [x[0] for x in info if abs(x[1] - c0) > abs(x[1] - c1)]
    if not grp_a or not grp_b:
        info.sort(key=lambda x: x[1])
        mid = len(info) // 2
        grp_a = [x[0] for x in info[:mid]]
        grp_b = [x[0] for x in info[mid:]]

    def join_group(grp: list[bpy.types.Object], nm: str) -> bpy.types.Object:
        bpy.ops.object.select_all(action="DESELECT")
        for o in grp:
            o.select_set(True)
        bpy.context.view_layer.objects.active = grp[0]
        if len(grp) > 1:
            bpy.ops.object.join()
        res = bpy.context.active_object
        res.name = nm
        return res

    oa = join_group(grp_a, f"{base_name}_A")
    ob2 = join_group(grp_b, f"{base_name}_B")
    return oa, ob2


def build_unified_terrain_glb() -> None:
    hm_path = TERRAIN_DIR / "servier_2km_heightmap.json"
    if not hm_path.exists():
        print("[Blender] WARNING: servier_2km_heightmap.json not found — skipping unified terrain GLB!")
        return
    data = json.loads(hm_path.read_text(encoding="utf-8"))
    ws = float(data["world_size"])
    res = int(data["resolution"])
    heights = data["heights"]

    reset_scene()
    verts = []
    faces = []
    for iz in range(res):
        wz = (iz / float(res - 1)) * ws
        for ix in range(res):
            wx = (ix / float(res - 1)) * ws
            wy = float(heights[iz * res + ix])
            # Blender Z-up -> Godot Y-up (glTF maps (x, y_b, z_b) -> (x, z_b, -y_b))
            verts.append((wx, -wz, wy))

    for iz in range(res - 1):
        for ix in range(res - 1):
            i00 = iz * res + ix
            i10 = iz * res + ix + 1
            i01 = (iz + 1) * res + ix
            i11 = (iz + 1) * res + ix + 1
            # CCW for +Z UP normal
            faces.append((i00, i01, i11))
            faces.append((i00, i11, i10))

    mesh = bpy.data.meshes.new("ServierUnified2km")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    uv_layer = mesh.uv_layers.new(name="UVMap").data
    for poly in mesh.polygons:
        poly.use_smooth = True
        for li in poly.loop_indices:
            co = mesh.vertices[mesh.loops[li].vertex_index].co
            u = co.x / ws
            v = 1.0 - ((-co.y) / ws)
            uv_layer[li].uv = (u, v)

    ob = bpy.data.objects.new("ServierUnified2km", mesh)
    bpy.context.collection.objects.link(ob)
    mat = solid_pbr_mat("TerrainBase", (0.32, 0.29, 0.24, 1.0), metallic=0.0, roughness=0.92)
    ob.data.materials.append(mat)
    export_glb_selection([ob], TERRAIN_DIR / "servier_2km_terrain.glb")


def build_starter_kit() -> None:
    STARTER_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Modular Brick Arch Tunnel Segment
    reset_scene()
    m_brick = ensure_pbr_material("BrickTunnel", "brick_tunnel", metallic=0.0, uv_scale=2.0)
    m_conc = ensure_pbr_material("ConcreteFloor", "concrete_tunnel", metallic=0.0, rough_bias=0.95, uv_scale=2.0)
    m_wood = ensure_pbr_material("TimberBrace", "wood_plank", metallic=0.0, uv_scale=1.5)
    m_rust = ensure_pbr_material("PipeRust", "rust_metal", metallic=0.82, rough_bias=0.7, uv_scale=1.5)
    parts = [
        _add_box("TunnelFloor-col", (0.0, 0.0, -0.15), (5.4, 8.0, 0.30), m_conc),
        _add_box("WallLeft-col", (-2.65, 0.0, 1.05), (0.45, 8.0, 2.1), m_brick),
        _add_box("WallRight-col", (2.65, 0.0, 1.05), (0.45, 8.0, 2.1), m_brick),
    ]
    n_arch = 11
    rx, rz = 2.65, 2.25
    for i in range(n_arch):
        ang = math.pi * (i + 0.5) / n_arch
        cx = -rx * math.cos(ang)
        cz = 2.1 + rz * math.sin(ang)
        tilt = (math.pi * 0.5) - ang
        parts.append(_add_box(f"ArchSeg_{i}-col", (cx, 0.0, cz), (0.45, 8.0, (math.pi * rx / n_arch) * 1.16), m_brick, rot=(0.0, -tilt, 0.0)))
    for y_frame in (-2.6, 2.6):
        parts.append(_add_box(f"PostL_{y_frame}-col", (-2.28, y_frame, 1.85), (0.22, 0.22, 3.7), m_wood))
        parts.append(_add_box(f"PostR_{y_frame}-col", (2.28, y_frame, 1.85), (0.22, 0.22, 3.7), m_wood))
        parts.append(_add_box(f"Header_{y_frame}-col", (0.0, y_frame, 3.65), (4.8, 0.24, 0.24), m_wood))
    parts.append(_add_cyl("PipeTop1", (1.65, 0.0, 3.45), 0.075, 8.0, m_rust, rot=(math.pi * 0.5, 0.0, 0.0)))
    export_glb_selection(parts, STARTER_DIR / "tunnel_brick_arch.glb")

    # 2. Railway Track 8m Segment
    reset_scene()
    m_wood = ensure_pbr_material("TieWood", "wood_plank", metallic=0.0, uv_scale=1.0)
    m_rail = ensure_pbr_material("RailSteel", "rust_metal", metallic=0.88, rough_bias=0.5, uv_scale=1.5)
    parts = [_add_box(f"Sleeper_{k}", (0.0, -3.69 + k * (7.38 / 12.0), 0.045), (2.15, 0.22, 0.09), m_wood) for k in range(13)]
    parts.append(_add_box("RailL", (-0.72, 0.0, 0.14), (0.11, 8.0, 0.12), m_rail))
    parts.append(_add_box("RailR", (0.72, 0.0, 0.14), (0.11, 8.0, 0.12), m_rail))
    export_glb_selection(parts, STARTER_DIR / "rail_track_8m.glb")

    # 3. Rusty Barrel, Wood Crate & Bear Trap
    reset_scene()
    m_rust = ensure_pbr_material("BarrelRust", "rust_metal", metallic=0.72, rough_bias=0.85, uv_scale=1.2)
    export_glb_selection([
        _add_cyl("RustyBarrel-col", (0.0, 0.0, 0.48), 0.30, 0.96, m_rust, verts=14),
        _add_cyl("RimBot", (0.0, 0.0, 0.28), 0.315, 0.04, m_rust, verts=14),
        _add_cyl("RimTop", (0.0, 0.0, 0.68), 0.315, 0.04, m_rust, verts=14),
    ], STARTER_DIR / "rusty_barrel.glb")

    reset_scene()
    m_wood = ensure_pbr_material("CrateWood", "wood_plank", metallic=0.0, uv_scale=1.0)
    export_glb_selection([_add_box("SupplyCrate-col", (0.0, 0.0, 0.45), (0.90, 0.90, 0.90), m_wood)], STARTER_DIR / "wood_crate.glb")

    reset_scene()
    m_iron = ensure_pbr_material("TrapIron", "rust_metal", metallic=0.88, rough_bias=0.72, uv_scale=1.0)
    tp = [
        _add_box("BaseFrame", (0.0, 0.0, 0.02), (0.62, 0.08, 0.04), m_iron),
        _add_box("CenterPan", (0.0, 0.0, 0.055), (0.20, 0.20, 0.03), m_iron),
        _add_box("JawLeft", (0.0, 0.22, 0.06), (0.56, 0.05, 0.06), m_iron),
        _add_box("JawRight", (0.0, -0.22, 0.06), (0.56, 0.05, 0.06), m_iron),
    ]
    for sx in (-0.20, -0.10, 0.0, 0.10, 0.20):
        tp.append(_add_box(f"ToothL_{sx}", (sx, 0.19, 0.11), (0.03, 0.03, 0.07), m_iron))
        tp.append(_add_box(f"ToothR_{sx}", (sx, -0.19, 0.11), (0.03, 0.03, 0.07), m_iron))
    export_glb_selection(tp, STARTER_DIR / "bear_trap.glb")


def auto_rig_smooth_humanoid(ob: bpy.types.Object, height: float) -> bpy.types.Object:
    """Create 9-bone proportional humanoid rig with smooth top-2 inverse-distance bone weights."""
    h = max(height, 1.0)
    bpy.ops.object.armature_add(enter_editmode=True, location=(0.0, 0.0, 0.0))
    arm_obj = bpy.context.active_object
    arm_obj.name = "KabirRig"
    eb = arm_obj.data.edit_bones
    eb.remove(eb[0])

    specs = [
        ("Hips", None, (0.0, 0.0, h * 0.49), (0.0, 0.0, h * 0.56)),
        ("Spine", "Hips", (0.0, 0.0, h * 0.56), (0.0, 0.0, h * 0.80)),
        ("Head", "Spine", (0.0, 0.0, h * 0.81), (0.0, 0.0, h * 0.99)),
        ("ArmL", "Spine", (-h * 0.14, 0.0, h * 0.77), (-h * 0.24, 0.0, h * 0.52)),
        ("ArmR", "Spine", (h * 0.14, 0.0, h * 0.77), (h * 0.24, 0.0, h * 0.52)),
        ("ThighL", "Hips", (-h * 0.075, 0.0, h * 0.49), (-h * 0.08, 0.0, h * 0.26)),
        ("ShinL", "ThighL", (-h * 0.08, 0.0, h * 0.26), (-h * 0.08, 0.0, h * 0.02)),
        ("ThighR", "Hips", (h * 0.075, 0.0, h * 0.49), (h * 0.08, 0.0, h * 0.26)),
        ("ShinR", "ThighR", (h * 0.08, 0.0, h * 0.26), (h * 0.08, 0.0, h * 0.02)),
    ]
    segs = {}
    for bname, parent, hd, tl in specs:
        b = eb.new(bname)
        b.head = Vector(hd)
        b.tail = Vector(tl)
        if parent:
            b.parent = eb[parent]
        segs[bname] = (Vector(hd), Vector(tl))
    bpy.ops.object.mode_set(mode="OBJECT")

    ob.parent = arm_obj
    mod = ob.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj
    vgroups = {bn: ob.vertex_groups.new(name=bn) for bn in segs}

    for v in ob.data.vertices:
        p = v.co
        dists = []
        for bn, (a, b) in segs.items():
            # Prevent left/right cross-bleeding on legs/arms
            if bn.endswith("L") and p.x > 0.03:
                continue
            if bn.endswith("R") and p.x < -0.03:
                continue
            ab = b - a
            denom = ab.dot(ab)
            t = max(0.0, min(1.0, (p - a).dot(ab) / denom)) if denom > 1e-6 else 0.0
            d = (p - (a + ab * t)).length
            # Keep backpack/torso vertices anchored cleanly to Spine instead of arms
            if bn in ("ArmL", "ArmR") and abs(p.x) < h * 0.115:
                d += 0.25
            if bn == "Head" and p.z < h * 0.78:
                d += 0.35
            dists.append((d, bn))
        dists.sort(key=lambda x: x[0])
        top = dists[:2]
        w_vals = [1.0 / ((d + 0.045) ** 2.4) for d, _ in top]
        w_sum = sum(w_vals)
        for (_, bn), wv in zip(top, w_vals):
            vgroups[bn].add([v.index], wv / w_sum, "REPLACE")
    return arm_obj


def _import_custom_obj(folder: Path) -> bpy.types.Object | None:
    obj_path = folder / "base.obj"
    if not obj_path.exists():
        found = list(folder.glob("*.obj"))
        if not found:
            return None
        obj_path = found[0]
    bpy.ops.wm.obj_import(filepath=str(obj_path))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        return None
    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.active_object
    ob.name = folder.name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return ob


def _apply_custom_mat(ob: bpy.types.Object, folder: Path, fallback_preset: str, metallic: float = 0.1, tint=None, em_str: float = 3.5) -> None:
    mat = make_image_pbr_mat(f"Mat_{folder.name}", folder, emission_strength=em_str)
    if mat is None:
        mat = ensure_pbr_material(f"Mat_{folder.name}", fallback_preset, metallic=metallic, uv_scale=1.5, tint=tint)
        ensure_uv_and_normals(ob, smooth=True, smart_uv=True)
    else:
        ensure_uv_and_normals(ob, smooth=True, smart_uv=False)
    ob.data.materials.clear()
    ob.data.materials.append(mat)


def process_custom_user_assets() -> None:
    if not CUSTOM_RAW_DIR.exists():
        print("[Blender] No CUSTOM_RAW_DIR found — skipping custom assets.")
        return

    # Spec: (folder, out_subdir, out_name, target_faces, target_dim, axis, rot_deg, add_col, preset, metallic, tint, em_str)
    SINGLE_SPECS = [
        ("camping_tent_lantern", "props_tools", "camping_tent_lantern", 8000, 2.3, "h", (0, 0, 0), True, "fabric_khaki", 0.0, None, 2.5),
        ("log_cabin", "map_environment", "log_cabin", 13000, 7.6, "h", (0, 0, 0), True, "wood_plank", 0.0, None, 1.0),
        ("padlock_keys", "props_tools", "padlock_keys", 3000, 0.36, "h", (0, 0, 0), False, "rust_metal", 0.85, None, 0.0),
        ("tunnel_portal_overgrown", "tunnels_maze", "tunnel_portal_overgrown", 14000, 7.4, "h", (0, 0, 0), True, "cavern_rock", 0.0, None, 0.0),
        ("cliff_rock_slab", "map_environment", "cliff_rock_slab", 9000, 8.5, "h", (0, 0, 0), True, "cavern_rock", 0.0, None, 0.0),
        ("stone_rail_bridge", "map_environment", "stone_rail_bridge", 14000, 34.0, "max_xy", (0, 0, 0), True, "cavern_rock", 0.0, None, 0.0),
        ("rope_bridge", "map_environment", "rope_bridge", 9000, 22.0, "max_xy", (0, 0, 0), True, "wood_plank", 0.0, None, 0.0),
        ("helipad_pad", "map_environment", "helipad_pad", 10000, 23.0, "max_xy", (0, 0, 0), True, "concrete_tunnel", 0.05, None, 5.2),
        ("mining_locomotive", "map_environment", "mining_locomotive", 12000, 9.5, "max_xy", (0, 0, 0), True, "rust_metal", 0.72, None, 0.0),
        ("ore_cart", "props_tools", "ore_cart", 5500, 2.2, "max_xy", (0, 0, 0), True, "rust_metal", 0.78, None, 0.0),
        ("industrial_steel_gate", "map_environment", "industrial_steel_gate", 7000, 6.4, "x", (0, 0, 0), True, "rust_metal", 0.85, None, 0.0),
        ("rail_handcar", "props_tools", "rail_handcar", 5500, 2.6, "max_xy", (0, 0, 0), True, "rust_metal", 0.75, None, 0.0),
        ("shadow_crawler", "characters_creatures", "shadow_crawler", 11000, 1.9, "max_xy", (0, 0, 0), False, "cavern_rock", 0.0, None, 0.0),
        ("stone_arch_gate", "map_environment", "stone_arch_gate", 14000, 11.5, "h", (0, 0, 0), True, "sandstone_ruins", 0.08, (0.76, 0.72, 0.64), 0.0),
        ("rescue_jeep", "map_environment", "rescue_jeep", 12000, 4.7, "max_xy", (0, 0, 0), True, "rust_metal", 0.42, (0.34, 0.39, 0.28), 0.0),
        ("flare_gun_set", "props_tools", "flare_gun_set", 3000, 0.42, "max_xy", (0, 0, 0), False, "rust_metal", 0.35, (0.86, 0.26, 0.14), 0.0),
        ("tunnel_excavator", "map_environment", "tunnel_excavator", 13000, 9.8, "max_xy", (0, 0, 0), True, "rust_metal", 0.65, (0.78, 0.56, 0.18), 0.0),
        ("radio_tower", "map_environment", "radio_tower", 9000, 22.0, "h", (0, 0, 0), True, "rust_metal", 0.85, (0.58, 0.60, 0.62), 0.0),
        ("wooden_signpost", "props_tools", "wooden_signpost", 3500, 2.7, "h", (0, 0, 0), True, "wood_plank", 0.0, (0.78, 0.68, 0.56), 0.0),
        ("inflatable_raft", "map_environment", "inflatable_raft", 6500, 4.2, "max_xy", (0, 0, 0), True, "fabric_khaki", 0.0, (0.72, 0.38, 0.18), 0.0),
        ("ribbed_tunnel_segment", "tunnels_maze", "ribbed_tunnel_segment", 10000, 9.5, "max_xy", (90, 0, 0), True, "concrete_tunnel", 0.22, (0.64, 0.66, 0.68), 0.0),
    ]

    for folder_nm, sub, out_nm, t_faces, t_dim, axis, rot_d, add_col, preset, met, tint, em_s in SINGLE_SPECS:
        folder = CUSTOM_RAW_DIR / folder_nm
        if not folder.exists():
            print(f"[Blender] Custom missing: {folder_nm}")
            continue
        reset_scene()
        ob = _import_custom_obj(folder)
        if not ob:
            continue
        decimate_obj(ob, t_faces)
        _normalize_to_origin([ob], t_dim, axis=axis, rot_deg=rot_d, sink=0.04 if add_col and folder_nm != "helipad_pad" else 0.0)
        _apply_custom_mat(ob, folder, preset, met, tint=tint, em_str=em_s)
        ob.name = f"{out_nm}-col" if add_col else out_nm
        export_glb_selection([ob], CUSTOM_DIR / sub / f"{out_nm}.glb")

    # 2. Compound splits (4 pairs -> 8 crisp standalone GLBs!)
    # a) flashlight_torch_pair
    f_pair = CUSTOM_RAW_DIR / "flashlight_torch_pair"
    if f_pair.exists():
        reset_scene()
        ob = _import_custom_obj(f_pair)
        if ob:
            decimate_obj(ob, 4500)
            _apply_custom_mat(ob, f_pair, "rust_metal", 0.75)
            oa, ob2 = split_into_two_clusters(ob, split_axis=0)
            if oa != ob2:
                _, am = _bounds([oa])
                bmin_a, _ = _bounds([oa])
                _, bm = _bounds([ob2])
                bmin_b, _ = _bounds([ob2])
                ha = am.z - bmin_a.z
                hb = bm.z - bmin_b.z
                torch_o, flash_o = (oa, ob2) if ha >= hb else (ob2, oa)
                _normalize_to_origin([flash_o], 0.28, axis="h")
                flash_o.name = "flashlight"
                export_glb_selection([flash_o], CUSTOM_DIR / "props_tools" / "flashlight.glb")
                _normalize_to_origin([torch_o], 0.56, axis="h")
                torch_o.name = "fire_torch"
                export_glb_selection([torch_o], CUSTOM_DIR / "props_tools" / "fire_torch.glb")
            else:
                _normalize_to_origin([ob], 0.48, axis="h")
                export_glb_selection([ob], CUSTOM_DIR / "props_tools" / "fire_torch.glb")

    # b) catwalk_stairs_ladder
    c_pair = CUSTOM_RAW_DIR / "catwalk_stairs_ladder"
    if c_pair.exists():
        reset_scene()
        ob = _import_custom_obj(c_pair)
        if ob:
            decimate_obj(ob, 10000)
            _apply_custom_mat(ob, c_pair, "rust_metal", 0.78)
            oa, ob2 = split_into_two_clusters(ob, split_axis=0)
            if oa != ob2:
                bmin_a, bmax_a = _bounds([oa])
                bmin_b, bmax_b = _bounds([ob2])
                wa = (bmax_a.x - bmin_a.x) + (bmax_a.y - bmin_a.y)
                wb = (bmax_b.x - bmin_b.x) + (bmax_b.y - bmin_b.y)
                stairs_o, lad_o = (oa, ob2) if wa >= wb else (ob2, oa)
                _normalize_to_origin([stairs_o], 4.8, axis="h")
                stairs_o.name = "catwalk_stairs-col"
                export_glb_selection([stairs_o], CUSTOM_DIR / "map_environment" / "catwalk_stairs.glb")
                _normalize_to_origin([lad_o], 5.6, axis="h")
                lad_o.name = "caged_ladder-col"
                export_glb_selection([lad_o], CUSTOM_DIR / "map_environment" / "caged_ladder.glb")
            else:
                _normalize_to_origin([ob], 5.2, axis="h")
                ob.name = "catwalk_stairs-col"
                export_glb_selection([ob], CUSTOM_DIR / "map_environment" / "catwalk_stairs.glb")

    # c) airdrop_crate_parachute
    a_pair = CUSTOM_RAW_DIR / "airdrop_crate_parachute"
    if a_pair.exists():
        reset_scene()
        ob = _import_custom_obj(a_pair)
        if ob:
            decimate_obj(ob, 10000)
            _apply_custom_mat(ob, a_pair, "wood_plank", 0.1)
            oa, ob2 = split_into_two_clusters(ob, split_axis=1)
            if oa != ob2:
                bmin_a, bmax_a = _bounds([oa])
                bmin_b, bmax_b = _bounds([ob2])
                ha = bmax_a.z - bmin_a.z
                hb = bmax_b.z - bmin_b.z
                crate_o, chute_o = (oa, ob2) if ha >= hb else (ob2, oa)
                _normalize_to_origin([crate_o], 1.45, axis="h")
                crate_o.name = "airdrop_crate-col"
                export_glb_selection([crate_o], CUSTOM_DIR / "props_tools" / "airdrop_crate.glb")
                _normalize_to_origin([chute_o], 4.2, axis="max_xy")
                chute_o.name = "parachute"
                export_glb_selection([chute_o], CUSTOM_DIR / "props_tools" / "parachute.glb")
            else:
                _normalize_to_origin([ob], 2.0, axis="h")
                ob.name = "airdrop_crate-col"
                export_glb_selection([ob], CUSTOM_DIR / "props_tools" / "airdrop_crate.glb")

    # d) vent_duct_fan (split corrugated pipe + square spinning fan!)
    v_pair = CUSTOM_RAW_DIR / "vent_duct_fan"
    if v_pair.exists():
        reset_scene()
        ob = _import_custom_obj(v_pair)
        if ob:
            decimate_obj(ob, 8000)
            _apply_custom_mat(ob, v_pair, "rust_metal", 0.80, tint=(0.64, 0.66, 0.68))
            oa, ob2 = split_into_two_clusters(ob, split_axis=1)
            if oa != ob2:
                bmin_a, bmax_a = _bounds([oa])
                bmin_b, bmax_b = _bounds([ob2])
                va = (bmax_a.x - bmin_a.x) * (bmax_a.y - bmin_a.y) * (bmax_a.z - bmin_a.z)
                vb = (bmax_b.x - bmin_b.x) * (bmax_b.y - bmin_b.y) * (bmax_b.z - bmin_b.z)
                duct_o, fan_o = (oa, ob2) if va >= vb else (ob2, oa)
                _normalize_to_origin([duct_o], 3.8, axis="h")
                duct_o.name = "vent_duct-col"
                export_glb_selection([duct_o], CUSTOM_DIR / "tunnels_maze" / "vent_duct.glb")
                _normalize_to_origin([fan_o], 2.1, axis="h")
                fan_o.name = "exhaust_fan"
                export_glb_selection([fan_o], CUSTOM_DIR / "props_tools" / "exhaust_fan.glb")
            else:
                _normalize_to_origin([ob], 3.6, axis="h")
                ob.name = "vent_duct-col"
                export_glb_selection([ob], CUSTOM_DIR / "tunnels_maze" / "vent_duct.glb")

    # 3. HERO: Real Kabir (`5c6f0693...zip`) decimated, PBR textured & smoothly auto-rigged!
    k_dir = CUSTOM_RAW_DIR / "kabir_hero"
    if k_dir.exists():
        reset_scene()
        ob = _import_custom_obj(k_dir)
        if ob:
            decimate_obj(ob, 14000)
            bmin, bmax = _normalize_to_origin([ob], 1.78, axis="h")
            # Ensure backpack sits behind Kabir (+Y in Blender -> +Z in Godot) so -Y/-Z is forward
            mid_verts = [v.co.y for v in ob.data.vertices if 1.05 < v.co.z < 1.50]
            if mid_verts:
                pos_ext = max(mid_verts)
                neg_ext = abs(min(mid_verts))
                if neg_ext > pos_ext * 1.12:
                    ob.rotation_euler = Euler((0.0, 0.0, math.pi), "XYZ")
                    bpy.ops.object.select_all(action="DESELECT")
                    ob.select_set(True)
                    bpy.context.view_layer.objects.active = ob
                    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
                    print("[Blender] Kabir auto-flipped 180 deg so backpack faces +Z rear.")
            _apply_custom_mat(ob, k_dir, "fabric_khaki", 0.05)
            ob.name = "KabirMesh"
            arm = auto_rig_smooth_humanoid(ob, 1.78)
            export_glb_selection([arm], CUSTOM_DIR / "characters_creatures" / "kabir.glb")
            print("[Blender] REAL Kabir hero auto-rigged cleanly!")

    # Optional pre-rigged + animated user character drop-in slot (`assets_raw/characters_creatures/*.{glb,gltf,fbx}`)
    char_drop_dir = ROOT / "assets_raw" / "characters_creatures"
    if char_drop_dir.exists():
        cands = sorted(
            [p for p in char_drop_dir.iterdir() if p.is_file() and p.suffix.lower() in (".glb", ".gltf", ".fbx")],
            key=lambda p: p.name.lower(),
        )
        if cands:
            src = cands[0]
            reset_scene()
            if src.suffix.lower() == ".fbx":
                bpy.ops.import_scene.fbx(filepath=str(src))
            else:
                bpy.ops.import_scene.gltf(filepath=str(src))
            roots = [o for o in bpy.context.scene.objects if o.parent is None]
            if roots:
                bpy.ops.object.select_all(action="DESELECT")
                for o in bpy.context.scene.objects:
                    o.select_set(True)
                bpy.ops.export_scene.gltf(
                    filepath=str(CUSTOM_DIR / "characters_creatures" / "kabir_rigged.glb"),
                    export_format="GLB",
                    use_selection=True,
                    export_apply=False,
                    export_animations=True,
                    export_skins=True,
                    export_materials="EXPORT",
                )
                print(f"[Blender] Exported pre-rigged animated character drop-in: {src.name} -> kabir_rigged.glb")


def build_missing_checklist_placeholders() -> None:
    """Build crisp procedural wooden/PBR stand-in props for all 9 missing checklist sections."""
    PH_DIR.mkdir(parents=True, exist_ok=True)

    # Z8: Crystal Clusters (Cyan & Magenta) + Crystal Boulder
    for nm, rgb in [("crystal_cluster_cyan", (0.28, 0.88, 1.0)), ("crystal_cluster_mag", (0.90, 0.30, 0.96))]:
        reset_scene()
        m_c = solid_pbr_mat(nm, (*rgb, 1.0), metallic=0.1, roughness=0.18, emission=(*rgb, 1.0), em_str=3.8)
        m_r = ensure_pbr_material("BaseRock", "cavern_rock", metallic=0.0, uv_scale=1.5)
        parts = [_add_cyl("RockBase-col", (0, 0, 0.35), 1.35, 0.7, m_r, verts=8)]
        specs = [(0, 0, 2.2, 0.52, 4.4, (0.05, 0.04, 0)), (0.7, 0.3, 1.6, 0.38, 3.2, (0.22, -0.35, 0)),
                 (-0.65, -0.25, 1.5, 0.36, 3.0, (-0.18, 0.30, 0)), (0.2, -0.75, 1.15, 0.28, 2.3, (0.35, 0.1, 0)),
                 (-0.3, 0.7, 1.3, 0.30, 2.6, (-0.32, -0.15, 0))]
        for i, (x, y, z, r, dp, rt) in enumerate(specs):
            parts.append(_add_cone(f"Shard_{i}", (x, y, z), r, 0.02, dp, m_c, rot=rt, verts=6))
        export_glb_selection(parts, PH_DIR / f"{nm}.glb")

    # Z9: Root Maze Wall, Root Arch, Glowing Spore Pod
    reset_scene()
    m_root = ensure_pbr_material("RootWood", "wood_plank", metallic=0.0, uv_scale=2.0, tint=(0.54, 0.38, 0.24))
    rw = [_add_box("RootCore-col", (0, 0, 2.0), (4.0, 0.85, 4.0), m_root)]
    for i in range(6):
        rw.append(_add_cyl(f"RootRib_{i}", (-1.6 + i * 0.64, (i % 2 - 0.5) * 0.5, 2.0), 0.22, 4.2, m_root, rot=(0.15 * (i % 2 - 0.5), 0.18, 0), verts=7))
    export_glb_selection(rw, PH_DIR / "root_maze_wall.glb")

    reset_scene()
    m_root = ensure_pbr_material("RootArchWood", "wood_plank", metallic=0.0, uv_scale=2.0, tint=(0.50, 0.35, 0.22))
    ra = [_add_cyl("RootPillarL-col", (-2.2, 0, 2.0), 0.42, 4.0, m_root, rot=(0, 0.12, 0), verts=8),
          _add_cyl("RootPillarR-col", (2.2, 0, 2.0), 0.42, 4.0, m_root, rot=(0, -0.12, 0), verts=8),
          _add_cyl("RootSpan-col", (0, 0, 3.85), 0.45, 5.2, m_root, rot=(0, math.pi * 0.5, 0), verts=8)]
    export_glb_selection(ra, PH_DIR / "root_arch.glb")

    reset_scene()
    m_sp = solid_pbr_mat("SporeGlow", (0.85, 0.62, 0.18, 1.0), metallic=0.0, roughness=0.4, emission=(0.95, 0.66, 0.18, 1.0), em_str=3.0)
    m_st = ensure_pbr_material("SporeStem", "wood_plank", metallic=0.0, tint=(0.45, 0.32, 0.20))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.42, location=(0, 0, 0.78))
    bulb = bpy.context.active_object
    bulb.name = "SporeBulb"
    bulb.data.materials.append(m_sp)
    export_glb_selection([_add_cyl("SporeStem", (0, 0, 0.32), 0.14, 0.65, m_st, verts=8), bulb], PH_DIR / "spore_pod.glb")

    # Z2: Subway Turnstile, Bench, Subway Tile Arch
    reset_scene()
    m_st = ensure_pbr_material("SubwaySteel", "rust_metal", metallic=0.80, tint=(0.55, 0.58, 0.60))
    ts = []
    for k in (-1.1, 0.0, 1.1):
        ts.append(_add_box(f"GateCab_{k}-col", (k, 0, 0.52), (0.28, 1.15, 1.04), m_st))
        ts.append(_add_cyl(f"Arm_{k}", (k + 0.42, 0, 0.78), 0.03, 0.65, m_st, rot=(0, math.pi * 0.5, 0)))
    export_glb_selection(ts, PH_DIR / "subway_turnstile.glb")

    reset_scene()
    m_w = ensure_pbr_material("BenchWood", "wood_plank", metallic=0.0)
    m_m = ensure_pbr_material("BenchIron", "rust_metal", metallic=0.85)
    export_glb_selection([
        _add_box("Seat-col", (0, 0, 0.46), (2.2, 0.52, 0.09), m_w),
        _add_box("Back-col", (0, 0.24, 0.80), (2.2, 0.08, 0.48), m_w),
        _add_box("LegL", (-0.95, 0, 0.23), (0.12, 0.48, 0.46), m_m),
        _add_box("LegR", (0.95, 0, 0.23), (0.12, 0.48, 0.46), m_m),
    ], PH_DIR / "subway_bench.glb")

    reset_scene()
    m_tile = ensure_pbr_material("SubwayTiles", "subway_tiles", metallic=0.05, uv_scale=2.2)
    m_trim = ensure_pbr_material("SubwayTrim", "rust_metal", metallic=0.75)
    sa = [
        _add_box("WallL-col", (-2.6, 0, 1.8), (0.45, 5.2, 3.6), m_tile),
        _add_box("WallR-col", (2.6, 0, 1.8), (0.45, 5.2, 3.6), m_tile),
        _add_box("Header-col", (0, 0, 3.45), (5.6, 5.2, 0.45), m_tile),
        _add_box("TrimBeamL", (-2.35, -2.55, 1.8), (0.20, 0.20, 3.6), m_trim),
        _add_box("TrimBeamR", (2.35, -2.55, 1.8), (0.20, 0.20, 3.6), m_trim),
    ]
    export_glb_selection(sa, PH_DIR / "subway_tile_arch.glb")

    # Z5: Bio-Lab Specimen Pod, Server Rack
    reset_scene()
    m_m = ensure_pbr_material("PodMetal", "concrete_tunnel", metallic=0.65, tint=(0.35, 0.40, 0.44))
    m_g = solid_pbr_mat("BioGlass", (0.18, 0.88, 0.96, 1.0), metallic=0.1, roughness=0.12, emission=(0.15, 0.86, 0.98, 1.0), em_str=2.6)
    export_glb_selection([
        _add_cyl("PodBase-col", (0, 0, 0.25), 0.92, 0.5, m_m, verts=16),
        _add_cyl("PodGlass-col", (0, 0, 1.85), 0.72, 2.7, m_g, verts=16),
        _add_cyl("PodCap", (0, 0, 3.35), 0.92, 0.45, m_m, verts=16),
    ], PH_DIR / "bio_specimen_pod.glb")

    reset_scene()
    m_r = ensure_pbr_material("RackDark", "rust_metal", metallic=0.75, tint=(0.24, 0.28, 0.30))
    m_led = solid_pbr_mat("RackLED", (0.2, 1.0, 0.45, 1.0), emission=(0.2, 1.0, 0.45, 1.0), em_str=3.5)
    export_glb_selection([
        _add_box("ServerBody-col", (0, 0, 1.15), (0.95, 0.85, 2.3), m_r),
        _add_box("LedStrip", (0, -0.44, 1.7), (0.65, 0.04, 0.08), m_led),
    ], PH_DIR / "server_rack.glb")

    # Z7: Chemical Vat (using toxic_sludge PBR base + glowing green gauges) & Toxic Sludge Pool
    reset_scene()
    m_s = ensure_pbr_material("VatSteel", "rust_metal", metallic=0.78, tint=(0.45, 0.48, 0.45))
    m_tx = solid_pbr_mat("ToxicFluid", (0.30, 0.94, 0.22, 1.0), roughness=0.2, emission=(0.28, 0.98, 0.18, 1.0), em_str=2.8)
    m_pl = ensure_pbr_material("VatPlinth", "toxic_sludge", metallic=0.05, uv_scale=1.6)
    export_glb_selection([
        _add_box("VatPad-col", (0, 0, 0.15), (4.6, 4.6, 0.30), m_pl),
        _add_cyl("TankShell-col", (0, 0, 3.15), 1.9, 6.0, m_s, verts=16),
        _add_cyl("LevelTube", (1.98, 0, 2.95), 0.28, 4.2, m_tx, verts=10),
        _add_cyl("TankTop", (0, 0, 6.25), 1.96, 0.25, m_s, verts=16),
    ], PH_DIR / "chemical_vat.glb")

    reset_scene()
    m_sludge = ensure_pbr_material("SludgeBasin", "toxic_sludge", metallic=0.04, rough_bias=0.55, uv_scale=2.5, emission_rgb=(0.18, 0.52, 0.08), emission_strength=0.45)
    m_rim = ensure_pbr_material("SludgeCurb", "concrete_tunnel", metallic=0.0, uv_scale=2.0)
    export_glb_selection([
        _add_box("SludgeFloor-col", (0, 0, 0.08), (11.5, 11.5, 0.16), m_sludge),
        _add_box("CurbN-col", (0, -5.8, 0.32), (12.2, 0.5, 0.64), m_rim),
        _add_box("CurbS-col", (0, 5.8, 0.32), (12.2, 0.5, 0.64), m_rim),
        _add_box("CurbW-col", (-5.8, 0, 0.32), (0.5, 11.2, 0.64), m_rim),
        _add_box("CurbE-col", (5.8, 0, 0.32), (0.5, 11.2, 0.64), m_rim),
    ], PH_DIR / "toxic_sludge_pool.glb")

    # Z4: Fluted Pillar, Sarcophagus, Fire Brazier, Obelisk (AI sandstone_ruins PBR!)
    reset_scene()
    m_sa = ensure_pbr_material("TempleStone", "sandstone_ruins", metallic=0.0, uv_scale=1.6)
    export_glb_selection([
        _add_box("Plinth-col", (0, 0, 0.25), (1.5, 1.5, 0.5), m_sa),
        _add_cyl("Column-col", (0, 0, 2.8), 0.55, 4.8, m_sa, verts=12),
        _add_box("Capital-col", (0, 0, 5.4), (1.45, 1.45, 0.45), m_sa),
    ], PH_DIR / "fluted_pillar.glb")

    reset_scene()
    m_sa = ensure_pbr_material("CoffinStone", "sandstone_ruins", metallic=0.0, uv_scale=1.4, tint=(0.88, 0.84, 0.78))
    export_glb_selection([
        _add_box("SarcBase-col", (0, 0, 0.48), (1.25, 2.45, 0.96), m_sa),
        _add_box("SarcLid-col", (0.14, 0.1, 1.05), (1.32, 2.52, 0.24), m_sa, rot=(0, 0, 0.08)),
    ], PH_DIR / "stone_sarcophagus.glb")

    reset_scene()
    m_ir = ensure_pbr_material("BrazierIron", "rust_metal", metallic=0.85)
    m_fl = solid_pbr_mat("BrazierFire", (1.0, 0.55, 0.12, 1.0), emission=(1.0, 0.52, 0.08, 1.0), em_str=4.5)
    export_glb_selection([
        _add_cyl("Stand", (0, 0, 0.55), 0.28, 1.1, m_ir, verts=8),
        _add_cone("Bowl-col", (0, 0, 1.25), 0.25, 0.62, 0.48, m_ir, verts=10),
        _add_cone("Flame", (0, 0, 1.65), 0.34, 0.02, 0.55, m_fl, verts=8),
    ], PH_DIR / "fire_brazier.glb")

    reset_scene()
    m_sa = ensure_pbr_material("ObeliskStone", "sandstone_ruins", metallic=0.0, uv_scale=1.8, tint=(0.85, 0.80, 0.72))
    export_glb_selection([
        _add_box("Base-col", (0, 0, 0.35), (1.7, 1.7, 0.7), m_sa),
        _add_cone("Shaft-col", (0, 0, 3.0), 0.72, 0.34, 4.6, m_sa, verts=4),
    ], PH_DIR / "stone_obelisk.glb")

    # Logging Village: Sawmill Table, Log Pile, Chopping Block, Tool Shed (AI shingle_roof PBR!)
    reset_scene()
    m_w = ensure_pbr_material("SawWood", "wood_plank", metallic=0.0)
    m_b = ensure_pbr_material("SawBlade", "rust_metal", metallic=0.88)
    export_glb_selection([
        _add_box("SawTable-col", (0, 0, 0.92), (3.8, 1.35, 0.18), m_w),
        _add_box("Leg1", (-1.6, 0, 0.46), (0.28, 1.1, 0.92), m_w),
        _add_box("Leg2", (1.6, 0, 0.46), (0.28, 1.1, 0.92), m_w),
        _add_cyl("Blade", (0.2, 0, 1.18), 0.58, 0.05, m_b, rot=(math.pi * 0.5, 0, 0), verts=16),
    ], PH_DIR / "sawmill_table.glb")

    reset_scene()
    m_bark = ensure_pbr_material("LogBark", "wood_plank", metallic=0.0, tint=(0.58, 0.42, 0.28))
    logs = []
    for row, cnt, z0 in [(0, 4, 0.36), (1, 3, 0.96), (2, 2, 1.54)]:
        for i in range(cnt):
            x_off = (i - (cnt - 1) * 0.5) * 0.74
            logs.append(_add_cyl(f"Log_{row}_{i}-col", (x_off, 0, z0), 0.35, 4.6, m_bark, rot=(math.pi * 0.5, 0, 0), verts=10))
    export_glb_selection(logs, PH_DIR / "log_pile.glb")

    reset_scene()
    m_w = ensure_pbr_material("StumpWood", "wood_plank", metallic=0.0, tint=(0.68, 0.52, 0.36))
    m_a = ensure_pbr_material("AxeIron", "rust_metal", metallic=0.88)
    export_glb_selection([
        _add_cyl("Stump-col", (0, 0, 0.42), 0.42, 0.84, m_w, verts=12),
        _add_box("AxeHead", (0.04, 0, 0.92), (0.22, 0.04, 0.16), m_a, rot=(0, 0.38, 0)),
        _add_box("AxeHandle", (-0.16, 0, 1.18), (0.05, 0.05, 0.65), m_w, rot=(0, 0.58, 0)),
    ], PH_DIR / "chopping_block.glb")

    reset_scene()
    m_w = ensure_pbr_material("ShedWood", "wood_plank", metallic=0.0)
    m_roof = ensure_pbr_material("ShedShingles", "shingle_roof", metallic=0.05, uv_scale=2.0)
    export_glb_selection([
        _add_box("ShedBody-col", (0, 0, 1.35), (2.6, 2.4, 2.7), m_w),
        _add_box("ShedRoof-col", (0, 0, 2.88), (3.1, 2.9, 0.18), m_roof, rot=(0.16, 0, 0)),
    ], PH_DIR / "tool_shed.glb")

    # Swamp / Outpost: Wooden Lake Dock, Swamp Boardwalk, Water Well, Wooden Rowboat
    reset_scene()
    m_w = ensure_pbr_material("DockWood", "wood_plank", metallic=0.0, uv_scale=2.0)
    dk = [_add_box("DockDeck-col", (0, 0, 0.95), (3.4, 12.0, 0.18), m_w)]
    for px in (-1.45, 1.45):
        for py in (-5.0, -1.7, 1.7, 5.0):
            dk.append(_add_cyl(f"Post_{px}_{py}-col", (px, py, 0.45), 0.16, 2.2, m_w, verts=8))
    export_glb_selection(dk, PH_DIR / "wooden_dock.glb")

    reset_scene()
    m_w = ensure_pbr_material("WalkWood", "wood_plank", metallic=0.0, tint=(0.62, 0.54, 0.44))
    bw = []
    for k in range(8):
        if k == 4:
            continue
        bw.append(_add_box(f"Plank_{k}-col", ((k % 2 - 0.5) * 0.1, -3.5 + k * 1.0, 0.28), (1.85, 0.65, 0.10), m_w, rot=(0, 0.06 * (k % 3 - 1), 0.04)))
    export_glb_selection(bw, PH_DIR / "swamp_boardwalk.glb")

    reset_scene()
    m_st = ensure_pbr_material("WellStone", "sandstone_ruins", metallic=0.0)
    m_w = ensure_pbr_material("WellWood", "wood_plank", metallic=0.0)
    m_rf = ensure_pbr_material("WellRoof", "shingle_roof", metallic=0.0, uv_scale=1.6)
    export_glb_selection([
        _add_cyl("WellWall-col", (0, 0, 0.55), 0.95, 1.1, m_st, verts=12),
        _add_box("PostL", (-0.82, 0, 1.55), (0.14, 0.14, 1.6), m_w),
        _add_box("PostR", (0.82, 0, 1.55), (0.14, 0.14, 1.6), m_w),
        _add_box("RoofL", (0, -0.45, 2.45), (2.2, 1.15, 0.12), m_rf, rot=(0.45, 0, 0)),
        _add_box("RoofR", (0, 0.45, 2.45), (2.2, 1.15, 0.12), m_rf, rot=(-0.45, 0, 0)),
    ], PH_DIR / "water_well.glb")

    reset_scene()
    m_bw = ensure_pbr_material("BoatWood", "wood_plank", metallic=0.0, tint=(0.68, 0.54, 0.40))
    m_bm = ensure_pbr_material("BoatOar", "wood_plank", metallic=0.0, tint=(0.82, 0.72, 0.56))
    export_glb_selection([
        _add_box("HullKeel-col", (0, 0, 0.14), (1.35, 3.2, 0.16), m_bw),
        _add_box("SideL-col", (-0.72, 0, 0.42), (0.12, 3.3, 0.55), m_bw, rot=(0, -0.22, 0)),
        _add_box("SideR-col", (0.72, 0, 0.42), (0.12, 3.3, 0.55), m_bw, rot=(0, 0.22, 0)),
        _add_box("BowCap", (0, 1.72, 0.42), (0.65, 0.55, 0.48), m_bw, rot=(0.2, 0, math.pi * 0.25)),
        _add_box("SternTransom", (0, -1.62, 0.42), (1.28, 0.14, 0.52), m_bw),
        _add_box("Bench1", (0, -0.45, 0.46), (1.32, 0.34, 0.08), m_bm),
        _add_box("Bench2", (0, 0.55, 0.46), (1.18, 0.34, 0.08), m_bm),
        _add_cyl("OarL", (-0.52, 0.10, 0.62), 0.035, 2.2, m_bm, rot=(math.pi * 0.45, 0.12, 0), verts=8),
    ], PH_DIR / "wooden_rowboat.glb")

    # Z6 Quarry: Headframe Shaft Tower & Tunnel Boring Machine (TBM)
    reset_scene()
    m_st = ensure_pbr_material("HeadframeSteel", "rust_metal", metallic=0.82, tint=(0.62, 0.50, 0.42))
    m_wk = ensure_pbr_material("HeadframeDeck", "wood_plank", metallic=0.0)
    hf = [
        _add_box("BaseFrame-col", (0, 0, 0.25), (6.8, 6.8, 0.5), m_st),
        _add_box("LegNW-col", (-2.2, -2.2, 7.6), (0.42, 0.42, 15.6), m_st, rot=(-0.10, 0.10, 0)),
        _add_box("LegNE-col", (2.2, -2.2, 7.6), (0.42, 0.42, 15.6), m_st, rot=(-0.10, -0.10, 0)),
        _add_box("LegSW-col", (-2.2, 2.2, 7.6), (0.42, 0.42, 15.6), m_st, rot=(0.10, 0.10, 0)),
        _add_box("LegSE-col", (2.2, 2.2, 7.6), (0.42, 0.42, 15.6), m_st, rot=(0.10, -0.10, 0)),
        _add_box("CageDeck", (0, 0, 6.2), (4.2, 4.2, 0.24), m_wk),
        _add_box("TopCrown-col", (0, 0, 15.2), (3.8, 3.8, 0.48), m_st),
        _add_cyl("PulleyWheel", (0, 0, 16.5), 1.45, 0.35, m_st, rot=(0, math.pi * 0.5, 0), verts=16),
    ]
    export_glb_selection(hf, PH_DIR / "quarry_headframe.glb")

    reset_scene()
    m_y = ensure_pbr_material("TBMShell", "rust_metal", metallic=0.72, tint=(0.86, 0.58, 0.16))
    m_h = ensure_pbr_material("TBMHead", "rust_metal", metallic=0.88, tint=(0.45, 0.46, 0.48))
    m_l = solid_pbr_mat("TBMLight", (1.0, 0.65, 0.15, 1.0), emission=(1.0, 0.60, 0.12, 1.0), em_str=4.0)
    tbm = [
        _add_box("TrackL-col", (-1.15, 0, 0.48), (0.72, 4.6, 0.92), m_h),
        _add_box("TrackR-col", (1.15, 0, 0.48), (0.72, 4.6, 0.92), m_h),
        _add_cyl("DrillDrum-col", (0, 0.2, 1.85), 1.42, 4.2, m_y, rot=(math.pi * 0.5, 0, 0), verts=16),
        _add_cone("CutterHead-col", (0, -2.55, 1.85), 1.55, 0.22, 1.85, m_h, rot=(math.pi * 0.5, 0, 0), verts=12),
        _add_box("OperatorCab-col", (-0.85, 1.65, 2.95), (1.1, 1.4, 1.15), m_y),
        _add_cyl("Beacon", (-0.85, 1.65, 3.68), 0.18, 0.28, m_l, verts=8),
    ]
    export_glb_selection(tbm, PH_DIR / "tunnel_drill_tbm.glb")

    # Z10: Windsock Pole, Floodlight Tower, Sandbag Wall, Barracks Shed, Chainlink Fence
    reset_scene()
    m_p = ensure_pbr_material("PoleMetal", "rust_metal", metallic=0.8)
    m_or = solid_pbr_mat("SockOrange", (0.96, 0.36, 0.08, 1.0), roughness=0.7)
    export_glb_selection([
        _add_cyl("Mast-col", (0, 0, 2.6), 0.07, 5.2, m_p, verts=8),
        _add_cone("Sock", (0.95, 0, 4.95), 0.34, 0.12, 1.75, m_or, rot=(0, math.pi * 0.5, 0), verts=10),
    ], PH_DIR / "windsock_pole.glb")

    reset_scene()
    m_p = ensure_pbr_material("TowerSteel", "rust_metal", metallic=0.82)
    m_lamp = solid_pbr_mat("FloodLamp", (1.0, 0.96, 0.85, 1.0), emission=(1.0, 0.94, 0.80, 1.0), em_str=5.2)
    export_glb_selection([
        _add_cyl("Pole-col", (0, 0, 4.8), 0.16, 9.6, m_p, verts=8),
        _add_box("CrossBar", (0, 0, 9.5), (2.4, 0.25, 0.25), m_p),
        _add_box("LampHead", (0, -0.25, 9.65), (2.1, 0.22, 0.45), m_lamp),
    ], PH_DIR / "floodlight_tower.glb")

    reset_scene()
    m_sb = ensure_pbr_material("SandbagMat", "fabric_khaki", metallic=0.0, tint=(0.76, 0.70, 0.58))
    sbs = []
    for row in range(3):
        for i in range(4):
            sbs.append(_add_box(f"Bag_{row}_{i}-col", (-1.5 + i * 1.0 + (row % 2) * 0.22, 0, 0.22 + row * 0.38), (0.92, 0.52, 0.36), m_sb))
    export_glb_selection(sbs, PH_DIR / "sandbag_wall.glb")

    reset_scene()
    m_wall = ensure_pbr_material("BarracksWall", "concrete_tunnel", metallic=0.08, tint=(0.56, 0.58, 0.52))
    m_roof = ensure_pbr_material("BarracksRoof", "shingle_roof", metallic=0.05, uv_scale=2.4)
    m_door = ensure_pbr_material("BarracksDoor", "rust_metal", metallic=0.72)
    export_glb_selection([
        _add_box("BarracksBody-col", (0, 0, 1.55), (6.2, 4.2, 3.1), m_wall),
        _add_box("BarracksRoofL-col", (0, -1.15, 3.45), (6.6, 2.5, 0.22), m_roof, rot=(0.28, 0, 0)),
        _add_box("BarracksRoofR-col", (0, 1.15, 3.45), (6.6, 2.5, 0.22), m_roof, rot=(-0.28, 0, 0)),
        _add_box("DoorFrame", (0, -2.14, 1.15), (1.35, 0.14, 2.2), m_door),
    ], PH_DIR / "z10_barracks_shed.glb")

    reset_scene()
    m_f = ensure_pbr_material("FenceSteel", "rust_metal", metallic=0.85, tint=(0.66, 0.68, 0.70))
    m_mesh = solid_pbr_mat("FenceScreen", (0.48, 0.52, 0.54, 1.0), metallic=0.65, roughness=0.45)
    fc = [
        _add_cyl("PostL-col", (-2.0, 0, 1.25), 0.08, 2.5, m_f, verts=8),
        _add_cyl("PostR-col", (2.0, 0, 1.25), 0.08, 2.5, m_f, verts=8),
        _add_box("RailTop-col", (0, 0, 2.35), (4.0, 0.08, 0.08), m_f),
        _add_box("RailMid-col", (0, 0, 1.25), (4.0, 0.06, 0.06), m_f),
        _add_box("FencePanel-col", (0, 0, 1.25), (3.88, 0.03, 2.15), m_mesh),
    ]
    export_glb_selection(fc, PH_DIR / "chainlink_fence.glb")


TREE_TARGET_HEIGHTS = {
    "spruce": 17.5,
    "biggerpine": 18.0,
    "bigpine": 16.0,
    "forestpine": 10.5,
    "juniper": 8.2,
    "beech": 13.5,
    "oakbigger": 12.8,
}


def _clean_material_foliage(mat: bpy.types.Material, fallback_img: Path | None = None, opaque: bool = False) -> None:
    if not mat:
        return
    mat.use_nodes = True
    mat.use_backface_culling = False
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 0.88
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.14
    tex_nodes = [n for n in nt.nodes if n.type == "TEX_IMAGE"]
    for tn in tex_nodes:
        img = tn.image
        if fallback_img and fallback_img.exists() and (img is None or img.size[0] <= 4):
            tn.image = bpy.data.images.load(str(fallback_img), check_existing=True)
    tex_src = next((n for n in tex_nodes if n.image), None)
    if bsdf and tex_src:
        nt.links.new(tex_src.outputs["Color"], bsdf.inputs["Base Color"])
        if not opaque:
            nt.links.new(tex_src.outputs["Alpha"], bsdf.inputs["Alpha"])
    if hasattr(mat, "blend_method"):
        mat.blend_method = "OPAQUE" if opaque else "CLIP"
        if not opaque and hasattr(mat, "alpha_threshold"):
            mat.alpha_threshold = 0.42


def process_deer_packs() -> None:
    raw_root = Path(os.environ.get("DEER_RAW_GLB_DIR", "/tmp/deer_raw_glbs"))
    if not raw_root.exists():
        print("[Blender] No staged DEER_RAW_GLB_DIR found.")
        return

    out_p2 = ROOT / "game" / "assets" / "02_trees_rocks_mountains"
    tex_fallback_dir = raw_root / "tree_textures"

    # Trees: keep clean dense Pacific Northwest evergreens (cap high-poly trees for smooth mobile FPS!)
    raw_trees = raw_root / "trees"
    if raw_trees.exists():
        for src in sorted(raw_trees.glob("*.glb")):
            reset_scene()
            bpy.ops.import_scene.gltf(filepath=str(src))
            meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
            real_meshes = [o for o in meshes if len(o.data.vertices) >= 40]
            if not real_meshes:
                continue
            for o in meshes:
                if o not in real_meshes:
                    bpy.data.objects.remove(o, do_unlink=True)
            bpy.ops.object.select_all(action="DESELECT")
            for o in real_meshes:
                o.select_set(True)
            bpy.context.view_layer.objects.active = real_meshes[0]
            if len(real_meshes) > 1:
                bpy.ops.object.join()
            ob = bpy.context.active_object
            ob.name = src.stem
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            ln = src.stem.lower()
            fb_img = None
            if "oak" in ln:
                fb_img = tex_fallback_dir / "oak_leaves_color.png"
            elif "beech" in ln:
                fb_img = tex_fallback_dir / "beech_leaves_2_color.png"
            for m in ob.data.materials:
                _clean_material_foliage(m, fallback_img=fb_img, opaque=False)
            decimate_obj(ob, 2600)
            coords = [ob.matrix_world @ v.co for v in ob.data.vertices]
            min_z, max_z = min(c.z for c in coords), max(c.z for c in coords)
            h = max(1e-3, max_z - min_z)
            cx = 0.5 * (min(c.x for c in coords) + max(c.x for c in coords))
            cy = 0.5 * (min(c.y for c in coords) + max(c.y for c in coords))
            target_h = 14.0
            for k, th in TREE_TARGET_HEIGHTS.items():
                if k in ln:
                    target_h = th
                    break
            sf = target_h / h
            ob.scale = (sf, sf, sf)
            ob.location = (-cx * sf, -cy * sf, -min_z * sf - 0.18)
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            export_glb_selection([ob], out_p2 / "trees" / f"{src.stem}.glb")

    # Rocks
    raw_rocks = raw_root / "rocks"
    if raw_rocks.exists():
        for src in sorted(raw_rocks.glob("*.glb")):
            reset_scene()
            bpy.ops.import_scene.gltf(filepath=str(src))
            meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and len(o.data.vertices) >= 30]
            if not meshes:
                continue
            best = max(meshes, key=lambda o: len(o.data.vertices))
            for o in list(bpy.context.scene.objects):
                if o != best:
                    bpy.data.objects.remove(o, do_unlink=True)
            bpy.ops.object.select_all(action="DESELECT")
            best.select_set(True)
            bpy.context.view_layer.objects.active = best
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            for m in best.data.materials:
                _clean_material_foliage(m, fallback_img=None, opaque=True)
            decimate_obj(best, 1600)
            coords = [best.matrix_world @ v.co for v in best.data.vertices]
            min_z, max_z = min(c.z for c in coords), max(c.z for c in coords)
            h = max(1e-3, max_z - min_z)
            cx = 0.5 * (min(c.x for c in coords) + max(c.x for c in coords))
            cy = 0.5 * (min(c.y for c in coords) + max(c.y for c in coords))
            sf = 1.65 / h if h < 0.7 else (5.2 / h if h > 7.5 else 1.0)
            best.scale = (sf, sf, sf)
            best.location = (-cx * sf, -cy * sf, -min_z * sf - 0.15)
            best.name = f"{src.stem}-col"
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            export_glb_selection([best], out_p2 / "rocks" / f"{src.stem}.glb")

    # Distant Mountains Ring
    raw_mts = raw_root / "distant_mountains"
    if raw_mts.exists():
        for src in sorted(raw_mts.glob("*.glb")):
            reset_scene()
            bpy.ops.import_scene.gltf(filepath=str(src))
            meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and len(o.data.vertices) >= 50]
            if not meshes:
                continue
            bpy.ops.object.select_all(action="DESELECT")
            for o in meshes:
                o.select_set(True)
            bpy.context.view_layer.objects.active = meshes[0]
            if len(meshes) > 1:
                bpy.ops.object.join()
            ob = bpy.context.active_object
            ob.name = src.stem
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            decimate_obj(ob, 5000)
            coords = [ob.matrix_world @ v.co for v in ob.data.vertices]
            cx = 0.5 * (min(c.x for c in coords) + max(c.x for c in coords))
            cy = 0.5 * (min(c.y for c in coords) + max(c.y for c in coords))
            min_z = min(c.z for c in coords)
            ob.location = (-cx, -cy, -min_z - 25.0)
            bpy.ops.object.transform_apply(location=True)
            for m in ob.data.materials:
                _clean_material_foliage(m, fallback_img=None, opaque=True)
            export_glb_selection([ob], out_p2 / "distant_mountains" / f"{src.stem}.glb")


def main() -> None:
    if not (TEX_DIR / "brick_tunnel_albedo.png").exists():
        if str(ROOT / "tools") not in sys.path:
            sys.path.insert(0, str(ROOT / "tools"))
        import texture_synth
        texture_synth.build_all_textures(ROOT / "assets_raw" / "textures_ai", TEX_DIR)

    build_unified_terrain_glb()
    build_starter_kit()
    build_missing_checklist_placeholders()
    process_custom_user_assets()
    process_deer_packs()
    print("[Blender] v0.3.0 AAA Mobile pipeline completed cleanly!")


if __name__ == "__main__":
    main()
