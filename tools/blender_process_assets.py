#!/usr/bin/env python3
"""Headless Blender 4.2 asset factory & cleanup pipeline for Servier Game (KABIR).

Run via:
  blender --background --python tools/blender_process_assets.py

Responsibilities:
1. Build starter high-detail PBR + rigged GLB kit (`game/assets_generated/starter/`).
2. Auto-convert every recovered asset in `assets_raw/*` (`.obj`, `.fbx`, `.glb`, `.gltf`):
   - Scale normalization + bottom-snap to Y=0 (Godot units)
   - Normals consistency + Smart UV Project when UVs are absent
   - Automatic PBR Material binding (Base Color + Normal Map + Roughness Map)
   - Automatic `-col` collision generation for `map_environment` & `tunnels_maze`
   - Humanoid / creature auto-rigging for unrigged `characters_creatures`
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Vector

ROOT = Path(__file__).resolve().parent.parent
TEX_DIR = ROOT / "game" / "assets_generated" / "textures"
STARTER_DIR = ROOT / "game" / "assets_generated" / "starter"
CUSTOM_DIR = ROOT / "game" / "assets_generated" / "custom"
RAW_DIR = ROOT / "assets_raw"

MAT_CACHE: dict[str, bpy.types.Material] = {}


def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MAT_CACHE.clear()


def ensure_pbr_material(name: str, preset_stem: str, metallic: float = 0.05, rough_bias: float = 1.0, uv_scale: float = 1.0, emission_rgb=None, emission_strength: float = 0.0) -> bpy.types.Material:
    key = f"{name}:{preset_stem}:{metallic}:{uv_scale}:{emission_strength}"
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
        links.new(tex_a.outputs["Color"], bsdf.inputs["Base Color"])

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


def ensure_uv_and_normals(obj: bpy.types.Object) -> None:
    if obj.type != "MESH" or len(obj.data.polygons) == 0:
        return
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    if not obj.data.uv_layers:
        bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")
    for p in obj.data.polygons:
        p.use_smooth = False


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
    )
    print(f"[Blender] Exported {out_path.relative_to(ROOT)} ({out_path.stat().st_size:,} B)")


def _add_box(name: str, loc: tuple[float, float, float], size: tuple[float, float, float], mat: bpy.types.Material) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(scale=True)
    ob.data.materials.append(mat)
    ensure_uv_and_normals(ob)
    return ob


def _add_cyl(name: str, loc: tuple[float, float, float], r: float, depth: float, mat: bpy.types.Material, rot=(0.0, 0.0, 0.0), verts: int = 16) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.data.materials.append(mat)
    ensure_uv_and_normals(ob)
    return ob


def build_starter_kit() -> None:
    """Build modular Starter PBR & Rigged GLBs matching the survival tunnel concept sheets."""
    STARTER_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Modular Brick Arch Tunnel Segment (8m long, 5.2m wide, 4.4m tall, hollow interior + `-col` collider)
    reset_scene()
    m_brick = ensure_pbr_material("BrickTunnel", "brick_tunnel", metallic=0.0, rough_bias=1.0, uv_scale=2.0)
    m_conc = ensure_pbr_material("ConcreteFloor", "concrete_tunnel", metallic=0.0, rough_bias=0.95, uv_scale=2.0)
    m_wood = ensure_pbr_material("TimberBrace", "wood_plank", metallic=0.0, rough_bias=1.0, uv_scale=1.5)
    m_rust = ensure_pbr_material("PipeRust", "rust_metal", metallic=0.82, rough_bias=0.7, uv_scale=1.5)

    parts = []
    # Floor slab (-0.25..0 Z in Blender -> Godot Y)
    parts.append(_add_box("TunnelFloor-col", (0.0, 0.0, -0.15), (5.4, 8.0, 0.30), m_conc))
    # Arch ring built from 11 thick segments around semi-cylinder + lower straight walls
    wall_h = 2.1
    parts.append(_add_box("WallLeft-col", (-2.65, 0.0, wall_h * 0.5), (0.45, 8.0, wall_h), m_brick))
    parts.append(_add_box("WallRight-col", (2.65, 0.0, wall_h * 0.5), (0.45, 8.0, wall_h), m_brick))
    n_arch = 11
    rx, rz = 2.65, 2.25
    for i in range(n_arch):
        ang = math.pi * (i + 0.5) / n_arch
        cx = -rx * math.cos(ang)
        cz = wall_h + rz * math.sin(ang)
        tilt = (math.pi * 0.5) - ang
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, 0.0, cz), rotation=(0.0, -tilt, 0.0))
        seg = bpy.context.active_object
        seg.name = f"ArchSeg_{i}-col"
        seg.scale = (0.45, 8.0, (math.pi * rx / n_arch) * 1.16)
        bpy.ops.object.transform_apply(scale=True)
        seg.data.materials.append(m_brick)
        ensure_uv_and_normals(seg)
        parts.append(seg)

    # Overhead rusty pipes & timber beam frame
    for y_frame in (-2.6, 2.6):
        parts.append(_add_box(f"PostL_{y_frame}-col", (-2.28, y_frame, 1.85), (0.22, 0.22, 3.7), m_wood))
        parts.append(_add_box(f"PostR_{y_frame}-col", (2.28, y_frame, 1.85), (0.22, 0.22, 3.7), m_wood))
        parts.append(_add_box(f"Header_{y_frame}-col", (0.0, y_frame, 3.65), (4.8, 0.24, 0.24), m_wood))
    parts.append(_add_cyl("PipeTop1", (1.65, 0.0, 3.45), 0.075, 8.0, m_rust, rot=(math.pi * 0.5, 0.0, 0.0)))
    parts.append(_add_cyl("PipeTop2", (1.88, 0.0, 3.32), 0.055, 8.0, m_rust, rot=(math.pi * 0.5, 0.0, 0.0)))
    export_glb_selection(parts, STARTER_DIR / "tunnel_brick_arch.glb")

    # 2. Railway Track 8m Segment
    reset_scene()
    m_wood = ensure_pbr_material("TieWood", "wood_plank", metallic=0.0, uv_scale=1.0)
    m_rail = ensure_pbr_material("RailSteel", "rust_metal", metallic=0.88, rough_bias=0.5, uv_scale=1.5)
    parts = []
    for k in range(13):
        yy = -3.69 + k * (7.38 / 12.0)
        parts.append(_add_box(f"Sleeper_{k}", (0.0, yy, 0.045), (2.15, 0.22, 0.09), m_wood))
    for rx_pos in (-0.72, 0.72):
        parts.append(_add_box(f"Rail_{rx_pos}", (rx_pos, 0.0, 0.14), (0.11, 8.0, 0.12), m_rail))
    export_glb_selection(parts, STARTER_DIR / "rail_track_8m.glb")

    # 3. Rusty Oil Barrel & Wood Supply Crate
    reset_scene()
    m_rust = ensure_pbr_material("BarrelRust", "rust_metal", metallic=0.72, rough_bias=0.85, uv_scale=1.2)
    b = _add_cyl("RustyBarrel-col", (0.0, 0.0, 0.48), 0.30, 0.96, m_rust, verts=20)
    r1 = _add_cyl("RimBot", (0.0, 0.0, 0.28), 0.315, 0.04, m_rust, verts=20)
    r2 = _add_cyl("RimTop", (0.0, 0.0, 0.68), 0.315, 0.04, m_rust, verts=20)
    export_glb_selection([b, r1, r2], STARTER_DIR / "rusty_barrel.glb")

    reset_scene()
    m_wood = ensure_pbr_material("CrateWood", "wood_plank", metallic=0.0, uv_scale=1.0)
    c_core = _add_box("SupplyCrate-col", (0.0, 0.0, 0.45), (0.90, 0.90, 0.90), m_wood)
    export_glb_selection([c_core], STARTER_DIR / "wood_crate.glb")

    # 4. Rusty Bear Trap (jaws + pan)
    reset_scene()
    m_iron = ensure_pbr_material("TrapIron", "rust_metal", metallic=0.88, rough_bias=0.72, uv_scale=1.0)
    parts = [
        _add_box("BaseFrame", (0.0, 0.0, 0.02), (0.62, 0.08, 0.04), m_iron),
        _add_box("CenterPan", (0.0, 0.0, 0.055), (0.20, 0.20, 0.03), m_iron),
        _add_box("JawLeft", (0.0, 0.22, 0.06), (0.56, 0.05, 0.06), m_iron),
        _add_box("JawRight", (0.0, -0.22, 0.06), (0.56, 0.05, 0.06), m_iron),
    ]
    for sx in (-0.20, -0.10, 0.0, 0.10, 0.20):
        parts.append(_add_box(f"ToothL_{sx}", (sx, 0.19, 0.11), (0.03, 0.03, 0.07), m_iron))
        parts.append(_add_box(f"ToothR_{sx}", (sx, -0.19, 0.11), (0.03, 0.03, 0.07), m_iron))
    export_glb_selection(parts, STARTER_DIR / "bear_trap.glb")

    # 5. Rigged Hero Character: KABIR (12-bone clean Skeleton3D hierarchy with helmet, headlamp, backpack, survival jacket)
    reset_scene()
    m_jacket = ensure_pbr_material("KabirJacket", "fabric_khaki", metallic=0.0, uv_scale=1.4)
    m_pants = solid_pbr_mat("KabirPants", (0.14, 0.15, 0.12, 1.0), metallic=0.0, roughness=0.85)
    m_skin = solid_pbr_mat("KabirSkin", (0.62, 0.43, 0.32, 1.0), metallic=0.0, roughness=0.62)
    m_hair = solid_pbr_mat("KabirBeard", (0.08, 0.06, 0.05, 1.0), metallic=0.0, roughness=0.90)
    m_helmet = solid_pbr_mat("KabirHelmet", (0.82, 0.80, 0.74, 1.0), metallic=0.1, roughness=0.38)
    m_lamp = solid_pbr_mat("HeadlampLED", (1.0, 0.96, 0.82, 1.0), metallic=0.2, roughness=0.1, emission=(1.0, 0.94, 0.78, 1.0), em_str=5.5)
    m_pack = solid_pbr_mat("KabirPack", (0.28, 0.27, 0.20, 1.0), metallic=0.0, roughness=0.88)
    m_boots = solid_pbr_mat("KabirBoots", (0.18, 0.12, 0.08, 1.0), metallic=0.0, roughness=0.78)

    bpy.ops.object.armature_add(enter_editmode=True, location=(0.0, 0.0, 0.0))
    arm_obj = bpy.context.active_object
    arm_obj.name = "KabirRig"
    eb = arm_obj.data.edit_bones
    eb.remove(eb[0])

    def add_bone(name, head, tail, parent=None):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent:
            b.parent = eb[parent]
        return b

    add_bone("Hips", (0, 0, 0.90), (0, 0, 1.06))
    add_bone("Spine", (0, 0, 1.06), (0, 0, 1.44), "Hips")
    add_bone("Head", (0, 0, 1.48), (0, 0, 1.76), "Spine")
    add_bone("ArmL", (-0.23, 0, 1.40), (-0.30, 0, 1.12), "Spine")
    add_bone("ForeArmL", (-0.30, 0, 1.12), (-0.32, -0.10, 0.86), "ArmL")
    add_bone("ArmR", (0.23, 0, 1.40), (0.30, 0, 1.12), "Spine")
    add_bone("ForeArmR", (0.30, 0, 1.12), (0.32, -0.10, 0.86), "ArmR")
    add_bone("ThighL", (-0.11, 0, 0.88), (-0.12, 0, 0.46), "Hips")
    add_bone("ShinL", (-0.12, 0, 0.46), (-0.12, 0, 0.06), "ThighL")
    add_bone("ThighR", (0.11, 0, 0.88), (0.12, 0, 0.46), "Hips")
    add_bone("ShinR", (0.12, 0, 0.46), (0.12, 0, 0.06), "ThighR")
    bpy.ops.object.mode_set(mode="OBJECT")

    def attach_mesh(ob: bpy.types.Object, bone_name: str) -> None:
        ob.parent = arm_obj
        mod = ob.modifiers.new(name="Armature", type="ARMATURE")
        mod.object = arm_obj
        vg = ob.vertex_groups.new(name=bone_name)
        all_idx = [v.index for v in ob.data.vertices]
        if all_idx:
            vg.add(all_idx, 1.0, "REPLACE")

    # In Blender Z-up, -Y is forward (matches Godot -Z forward after Y-up glTF export)
    attach_mesh(_add_box("Pelvis", (0, 0, 0.92), (0.32, 0.21, 0.16), m_pants), "Hips")
    attach_mesh(_add_box("TorsoJacket", (0, 0, 1.24), (0.38, 0.23, 0.44), m_jacket), "Spine")
    attach_mesh(_add_box("Backpack", (0, 0.19, 1.25), (0.30, 0.18, 0.40), m_pack), "Spine")
    attach_mesh(_add_box("BackpackRoll", (0, 0.20, 1.49), (0.28, 0.12, 0.11), m_jacket), "Spine")

    bpy.ops.mesh.primitive_uv_sphere_add(segments=18, ring_count=12, radius=0.115, location=(0, -0.01, 1.61))
    head = bpy.context.active_object
    head.name = "HeadMesh"
    head.data.materials.append(m_skin)
    attach_mesh(head, "Head")

    attach_mesh(_add_box("Beard", (0, -0.06, 1.56), (0.14, 0.11, 0.11), m_hair), "Head")

    bpy.ops.mesh.primitive_uv_sphere_add(segments=18, ring_count=10, radius=0.138, location=(0, 0.0, 1.66))
    helmet = bpy.context.active_object
    helmet.name = "HelmetShell"
    helmet.scale = (1.0, 1.05, 0.78)
    bpy.ops.object.transform_apply(scale=True)
    helmet.data.materials.append(m_helmet)
    attach_mesh(helmet, "Head")

    attach_mesh(_add_box("HeadlampHousing", (0, -0.14, 1.68), (0.09, 0.04, 0.055), m_pack), "Head")
    attach_mesh(_add_box("HeadlampLens", (0, -0.165, 1.68), (0.065, 0.015, 0.038), m_lamp), "Head")

    attach_mesh(_add_cyl("UpperArmL", (-0.26, 0, 1.27), 0.058, 0.28, m_jacket, rot=(0, -0.22, 0)), "ArmL")
    attach_mesh(_add_cyl("LowerArmL", (-0.31, -0.05, 0.99), 0.048, 0.26, m_jacket, rot=(0.35, 0, 0)), "ForeArmL")
    attach_mesh(_add_cyl("UpperArmR", (0.26, 0, 1.27), 0.058, 0.28, m_jacket, rot=(0, 0.22, 0)), "ArmR")
    attach_mesh(_add_cyl("LowerArmR", (0.31, -0.05, 0.99), 0.048, 0.26, m_jacket, rot=(0.35, 0, 0)), "ForeArmR")

    attach_mesh(_add_cyl("ThighMeshL", (-0.11, 0, 0.68), 0.075, 0.42, m_pants), "ThighL")
    attach_mesh(_add_cyl("ShinMeshL", (-0.12, 0, 0.28), 0.062, 0.40, m_pants), "ShinL")
    attach_mesh(_add_box("BootL", (-0.12, -0.04, 0.055), (0.11, 0.24, 0.11), m_boots), "ShinL")

    attach_mesh(_add_cyl("ThighMeshR", (0.11, 0, 0.68), 0.075, 0.42, m_pants), "ThighR")
    attach_mesh(_add_cyl("ShinMeshR", (0.12, 0, 0.28), 0.062, 0.40, m_pants), "ShinR")
    attach_mesh(_add_box("BootR", (0.12, -0.04, 0.055), (0.11, 0.24, 0.11), m_boots), "ShinR")

    export_glb_selection([arm_obj], STARTER_DIR / "kabir_hero.glb")


def _pick_preset_for_name(name: str, category: str) -> tuple[str, float]:
    n = name.lower()
    if "brick" in n or "catacomb" in n:
        return "brick_tunnel", 0.0
    if "concrete" in n or "bunker" in n or "subway" in n or "station" in n:
        return "concrete_tunnel", 0.05
    if "rock" in n or "cave" in n or "stalac" in n or "stone" in n or "boulder" in n:
        return "cavern_rock", 0.0
    if any(k in n for k in ["barrel", "trap", "rail", "loco", "cart", "cage", "door", "fuse", "electric", "pipe", "fan", "catwalk", "pump", "tank"]):
        return "rust_metal", 0.78
    if any(k in n for k in ["wood", "plank", "crate", "bridge", "log", "timber", "torch", "barricade", "fence"]):
        return "wood_plank", 0.0
    if any(k in n for k in ["kabir", "jacket", "backpack", "bag"]):
        return "fabric_khaki", 0.0
    if category == "tunnels_maze":
        return "concrete_tunnel", 0.02
    if category == "map_environment":
        return "jungle_earth", 0.0
    if category in ("traps", "props_tools"):
        return "rust_metal", 0.65
    return "cavern_rock", 0.0


def _auto_rig_humanoid(meshes: list[bpy.types.Object], center_x: float, center_y: float, height: float) -> bpy.types.Object:
    """Create a 9-bone proportional humanoid Armature and assign smooth vertex-distance weights (never fails on dirty OBJs)."""
    h = max(height, 1.0)
    bpy.ops.object.armature_add(enter_editmode=True, location=(center_x, center_y, 0.0))
    arm_obj = bpy.context.active_object
    arm_obj.name = "AutoRigHumanoid"
    eb = arm_obj.data.edit_bones
    eb.remove(eb[0])

    specs = [
        ("Hips", None, (center_x, center_y, h * 0.48), (center_x, center_y, h * 0.56)),
        ("Spine", "Hips", (center_x, center_y, h * 0.56), (center_x, center_y, h * 0.79)),
        ("Head", "Spine", (center_x, center_y, h * 0.80), (center_x, center_y, h * 0.99)),
        ("ArmL", "Spine", (center_x - h * 0.14, center_y, h * 0.76), (center_x - h * 0.34, center_y, h * 0.52)),
        ("ArmR", "Spine", (center_x + h * 0.14, center_y, h * 0.76), (center_x + h * 0.34, center_y, h * 0.52)),
        ("LegL", "Hips", (center_x - h * 0.08, center_y, h * 0.48), (center_x - h * 0.09, center_y, h * 0.02)),
        ("LegR", "Hips", (center_x + h * 0.08, center_y, h * 0.48), (center_x + h * 0.09, center_y, h * 0.02)),
    ]
    bone_segs = {}
    for bname, p, hd, tl in specs:
        b = eb.new(bname)
        b.head = Vector(hd)
        b.tail = Vector(tl)
        if p:
            b.parent = eb[p]
        bone_segs[bname] = (Vector(hd), Vector(tl))
    bpy.ops.object.mode_set(mode="OBJECT")

    for ob in meshes:
        ob.parent = arm_obj
        mod = ob.modifiers.new(name="Armature", type="ARMATURE")
        mod.object = arm_obj
        vgroups = {bn: ob.vertex_groups.new(name=bn) for bn in bone_segs}
        mw = ob.matrix_world
        for v in ob.data.vertices:
            wp = mw @ v.co
            best_bn = "Spine"
            best_d = 1e9
            for bn, (a, b) in bone_segs.items():
                ab = b - a
                denom = ab.dot(ab)
                t = max(0.0, min(1.0, (wp - a).dot(ab) / denom)) if denom > 1e-6 else 0.0
                d = (wp - (a + ab * t)).length
                if d < best_d:
                    best_d = d
                    best_bn = bn
            vgroups[best_bn].add([v.index], 1.0, "REPLACE")
    return arm_obj


def process_raw_drop_folder() -> None:
    """Process any user-supplied .obj / .fbx / .glb / .gltf dropped into assets_raw/*."""
    supported = {".obj", ".fbx", ".glb", ".gltf"}
    for cat_dir in sorted(RAW_DIR.iterdir()):
        if not cat_dir.is_dir() or cat_dir.name == "textures_ai":
            continue
        category = cat_dir.name
        for src in sorted(cat_dir.rglob("*")):
            if not src.is_file() or src.suffix.lower() not in supported:
                continue
            reset_scene()
            ext = src.suffix.lower()
            if ext == ".obj":
                bpy.ops.wm.obj_import(filepath=str(src))
            elif ext == ".fbx":
                bpy.ops.import_scene.fbx(filepath=str(src))
            else:
                bpy.ops.import_scene.gltf(filepath=str(src))

            meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
            if not meshes:
                continue

            # Compute world bounds across imported meshes
            xs, ys, zs = [], [], []
            for o in meshes:
                for c in o.bound_box:
                    wc = o.matrix_world @ Vector(c)
                    xs.append(wc.x)
                    ys.append(wc.y)
                    zs.append(wc.z)
            min_z = min(zs)
            max_z = max(zs)
            h = max(1e-4, max_z - min_z)
            cx = 0.5 * (min(xs) + max(xs))
            cy = 0.5 * (min(ys) + max(ys))

            # Normalize units if absurdly huge (>200m for non-map) or millimeter-tiny (<0.15m for humanoid/tunnel)
            scale_fac = 1.0
            if category == "characters_creatures" and (h < 0.35 or h > 15.0):
                scale_fac = 1.78 / h
            elif category in ("tunnels_maze", "traps", "props_tools") and h > 120.0:
                scale_fac = 0.01  # cm -> m

            for o in meshes:
                if scale_fac != 1.0:
                    o.scale = (o.scale.x * scale_fac, o.scale.y * scale_fac, o.scale.z * scale_fac)
                o.location = (o.location.x - cx * scale_fac, o.location.y - cy * scale_fac, o.location.z - min_z * scale_fac)
            bpy.ops.object.select_all(action="DESELECT")
            for o in meshes:
                o.select_set(True)
            bpy.context.view_layer.objects.active = meshes[0]
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

            preset_stem, metallic = _pick_preset_for_name(src.stem, category)
            mat = ensure_pbr_material(f"Mat_{src.stem}", preset_stem, metallic=metallic, uv_scale=1.5)

            for idx, o in enumerate(meshes):
                ensure_uv_and_normals(o)
                # Preserve existing image-textured materials ONLY if they already have image textures
                has_img = False
                for m in o.data.materials:
                    if m and m.use_nodes:
                        if any(nd.type == "TEX_IMAGE" and nd.image for nd in m.node_tree.nodes):
                            has_img = True
                if not has_img:
                    o.data.materials.clear()
                    o.data.materials.append(mat)
                if category in ("map_environment", "tunnels_maze", "props_tools") and "-col" not in o.name:
                    o.name = f"{src.stem}_{idx}-col"

            has_armature = any(o.type == "ARMATURE" for o in bpy.context.scene.objects)
            export_roots = list(bpy.context.scene.objects)
            if category == "characters_creatures" and not has_armature:
                # Re-measure after scaling
                zs2 = [(o.matrix_world @ Vector(c)).z for o in meshes for c in o.bound_box]
                arm = _auto_rig_humanoid(meshes, 0.0, 0.0, max(zs2) - min(zs2))
                export_roots = [arm]

            out_glb = CUSTOM_DIR / category / f"{src.stem}.glb"
            export_glb_selection(export_roots, out_glb)


TREE_TARGET_HEIGHTS = {
    "spruce": 15.0,
    "biggerpine": 14.5,
    "bigpine": 13.5,
    "forestpine": 8.5,
    "juniper": 7.5,
    "beech": 12.0,
    "oakbigger": 11.5,
    "acacia": 8.5,
    "deserttree": 6.5,
    "cactus": 3.4,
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
            bsdf.inputs["Specular IOR Level"].default_value = 0.15

    # Replace 2x2 dummy images if standalone fallback texture is supplied
    tex_nodes = [n for n in nt.nodes if n.type == "TEX_IMAGE"]
    for tn in tex_nodes:
        img = tn.image
        if fallback_img and fallback_img.exists() and (img is None or img.size[0] <= 4):
            tn.image = bpy.data.images.load(str(fallback_img), check_existing=True)

    tex_src = next((n for n in tex_nodes if n.image), None)
    if bsdf and tex_src:
        # Bypass any baseColorFactor multiplier (e.g. standalone glTF 0.4x darkening)
        nt.links.new(tex_src.outputs["Color"], bsdf.inputs["Base Color"])
        if not opaque:
            nt.links.new(tex_src.outputs["Alpha"], bsdf.inputs["Alpha"])

    if hasattr(mat, "blend_method"):
        if opaque:
            mat.blend_method = "OPAQUE"
        else:
            mat.blend_method = "CLIP"
            if hasattr(mat, "alpha_threshold"):
                mat.alpha_threshold = 0.42


def process_deer_packs() -> None:
    """Normalize & clean staged DeerAssetsFactory terrains, trees, rocks & distant mountains."""
    import os
    raw_root = Path(os.environ.get("DEER_RAW_GLB_DIR", "/tmp/deer_raw_glbs"))
    if not raw_root.exists():
        print("[Blender] No staged DEER_RAW_GLB_DIR found, skipping Deer packs.")
        return

    out_p1_terr = ROOT / "game" / "assets" / "01_map_terrain" / "terrains"
    out_p2 = ROOT / "game" / "assets" / "02_trees_rocks_mountains"
    tex_fallback_dir = raw_root / "tree_textures"

    # 1. Terrains: Compute smooth Vertex Normals + planar UV0 matching PNG Y-order
    raw_terr = raw_root / "terrains"
    if raw_terr.exists():
        for src in sorted(raw_terr.glob("*_mesh.glb")):
            tname = src.stem.replace("_mesh", "")
            reset_scene()
            bpy.ops.import_scene.gltf(filepath=str(src))
            meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
            if not meshes:
                continue
            bpy.ops.object.select_all(action="DESELECT")
            for m in meshes:
                m.select_set(True)
            bpy.context.view_layer.objects.active = meshes[0]
            if len(meshes) > 1:
                bpy.ops.object.join()
            ob = bpy.context.active_object
            ob.name = f"{tname}_Surface"
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

            xs = [v.co.x for v in ob.data.vertices]
            ys = [v.co.y for v in ob.data.vertices]
            min_x, max_x = min(xs), max(xs)
            min_y, max_y = min(ys), max(ys)
            sx = max(1e-3, max_x - min_x)
            sy = max(1e-3, max_y - min_y)

            mesh = ob.data
            if not mesh.uv_layers:
                mesh.uv_layers.new(name="UVMap")
            uv_layer = mesh.uv_layers.active.data
            for poly in mesh.polygons:
                poly.use_smooth = True
                for li in poly.loop_indices:
                    co = mesh.vertices[mesh.loops[li].vertex_index].co
                    # Blender Y is -Godot_Z: map (-co.y) 0..world_z -> Blender V 0..1 -> glTF V 1..0
                    u = (co.x - min_x) / sx
                    v = (-co.y + max_y) / sy
                    uv_layer[li].uv = (u, v)

            out_glb = out_p1_terr / tname / f"{tname}_mesh.glb"
            export_glb_selection([ob], out_glb)

    # 2. Trees: Strip 4/8/14-vert placeholder cubes/billboards, fix UVs/materials, normalize to metric heights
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

            # Determine fallback texture for Oak/Beech/Acacia standalone meshes
            ln = src.stem.lower()
            fb_img = None
            if "oak" in ln:
                fb_img = tex_fallback_dir / "oak_leaves_color.png"
            elif "beech" in ln:
                fb_img = tex_fallback_dir / "beech_leaves_2_color.png"
            elif "acacia" in ln:
                fb_img = tex_fallback_dir / "acacia_leaves_color.png"

            for m in ob.data.materials:
                _clean_material_foliage(m, fallback_img=fb_img, opaque=False)

            coords = [ob.matrix_world @ v.co for v in ob.data.vertices]
            min_z = min(c.z for c in coords)
            max_z = max(c.z for c in coords)
            h = max(1e-3, max_z - min_z)
            cx = 0.5 * (min(c.x for c in coords) + max(c.x for c in coords))
            cy = 0.5 * (min(c.y for c in coords) + max(c.y for c in coords))

            target_h = 12.0
            for k, th in TREE_TARGET_HEIGHTS.items():
                if k in ln:
                    target_h = th
                    break
            sf = target_h / h
            ob.scale = (sf, sf, sf)
            ob.location = (-cx * sf, -cy * sf, -min_z * sf - 0.15)
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            export_glb_selection([ob], out_p2 / "trees" / f"{src.stem}.glb")

    # 3. Rocks: Keep ONLY highest-detail sub-mesh (strip LOD + billboard quad), normalize & add `-col`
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

            coords = [best.matrix_world @ v.co for v in best.data.vertices]
            min_z = min(c.z for c in coords)
            max_z = max(c.z for c in coords)
            h = max(1e-3, max_z - min_z)
            cx = 0.5 * (min(c.x for c in coords) + max(c.x for c in coords))
            cy = 0.5 * (min(c.y for c in coords) + max(c.y for c in coords))
            sf = 1.0
            if h < 0.7:
                sf = 1.65 / h
            elif h > 7.5:
                sf = 5.2 / h
            best.scale = (sf, sf, sf)
            best.location = (-cx * sf, -cy * sf, -min_z * sf - 0.12)
            best.name = f"{src.stem}-col"
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            export_glb_selection([best], out_p2 / "rocks" / f"{src.stem}.glb")

    # 4. Distant Mountains Ring: Clean & base-center for horizon ring placement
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

            coords = [ob.matrix_world @ v.co for v in ob.data.vertices]
            cx = 0.5 * (min(c.x for c in coords) + max(c.x for c in coords))
            cy = 0.5 * (min(c.y for c in coords) + max(c.y for c in coords))
            min_z = min(c.z for c in coords)
            ob.location = (-cx, -cy, -min_z - 20.0)
            bpy.ops.object.transform_apply(location=True)

            for m in ob.data.materials:
                _clean_material_foliage(m, fallback_img=None, opaque=True)
            export_glb_selection([ob], out_p2 / "distant_mountains" / f"{src.stem}.glb")


def main() -> None:
    if not (TEX_DIR / "brick_tunnel_albedo.png").exists():
        if str(ROOT / "tools") not in sys.path:
            sys.path.insert(0, str(ROOT / "tools"))
        import texture_synth
        texture_synth.build_all_textures(RAW_DIR / "textures_ai", TEX_DIR)
    build_starter_kit()
    process_deer_packs()
    process_raw_drop_folder()
    print("[Blender] Pipeline completed cleanly.")


if __name__ == "__main__":
    main()

