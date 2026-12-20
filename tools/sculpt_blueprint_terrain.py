#!/usr/bin/env python3
"""Sculpt ONE unified 2km x 2km terrain directly from docs/blueprint_layout.json
by cutting, shaping, and fusing organic micro-relief from Deer's ColoradoTerrain_mesh.glb.

Outputs:
- game/assets_generated/terrain/servier_2km_heightmap.json  (201x201 float heights, 10m grid)
- game/assets_generated/terrain/servier_2km_splatmap.png    (1024x1024 RGBA earth/rock/dirt/mud)
- game/assets_generated/terrain/{forest_earth,slate_rock,dirt_trail,wet_mud}_{albedo,normal,roughness}.png
"""

from __future__ import annotations

import json
import struct
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
BLUEPRINT_PATH = ROOT / "docs" / "blueprint_layout.json"
OUT_DIR = ROOT / "game" / "assets_generated" / "terrain"
DEER_TERRAIN_GLB = Path("/tmp/deer_raw_glbs/terrains/ColoradoTerrain_mesh.glb")

RES = 201  # 200x200 quads (10m spacing) -> sharp river canyon, quarry walls & ramps
SPLAT_SZ = 1024


def grid_xz(col: float, row: float, cell_size: float = 200.0) -> tuple[float, float]:
    return col * cell_size, row * cell_size


def fbm_2d(res: int, seed: int, octaves: list[tuple[int, float]]) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((res, res), dtype=np.float32)
    amp_sum = 0.0
    for grid, amp in octaves:
        low = rng.uniform(0.0, 1.0, (grid, grid)).astype(np.float32)
        im = Image.fromarray((low * 255.0).astype(np.uint8), "L").resize((res, res), Image.Resampling.BICUBIC)
        acc += (np.asarray(im, dtype=np.float32) / 255.0) * amp
        amp_sum += amp
    return np.clip(acc / max(amp_sum, 1e-6), 0.0, 1.0)


def sample_deer_terrain_relief(res: int) -> np.ndarray | None:
    """Parse glTF2 binary POSITION buffer from Deer ColoradoTerrain_mesh.glb
    and resample normalized zero-mean organic terrain relief onto (res, res).
    """
    if not DEER_TERRAIN_GLB.exists():
        print(f"[TerrainSculpt] Note: {DEER_TERRAIN_GLB} not staged yet, using procedural fbm relief fallback.")
        return None
    try:
        raw = DEER_TERRAIN_GLB.read_bytes()
        magic, _version, _length = struct.unpack_from("<III", raw, 0)
        if magic != 0x46546C67:
            return None
        off = 12
        json_chunk = None
        bin_chunk = b""
        while off + 8 <= len(raw):
            clen, ctype = struct.unpack_from("<II", raw, off)
            off += 8
            data = raw[off : off + clen]
            off += clen
            if ctype == 0x4E4F534A:
                json_chunk = json.loads(data.decode("utf-8"))
            elif ctype == 0x004E4942:
                bin_chunk = data
        if not json_chunk or not bin_chunk:
            return None

        accessors = json_chunk.get("accessors", [])
        buffer_views = json_chunk.get("bufferViews", [])
        pts_list = []
        for mesh in json_chunk.get("meshes", []):
            for prim in mesh.get("primitives", []):
                pos_idx = prim.get("attributes", {}).get("POSITION")
                if pos_idx is None:
                    continue
                acc = accessors[pos_idx]
                bv = buffer_views[acc["bufferView"]]
                byte_off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
                stride = bv.get("byteStride", 12)
                count = acc["count"]
                if stride == 12:
                    arr = np.frombuffer(bin_chunk, dtype="<f4", count=count * 3, offset=byte_off).reshape((count, 3))
                else:
                    arr = np.zeros((count, 3), dtype=np.float32)
                    for i in range(count):
                        arr[i] = struct.unpack_from("<fff", bin_chunk, byte_off + i * stride)
                pts_list.append(arr)

        if not pts_list:
            return None
        pts = np.vstack(pts_list)
        if len(pts) < 100:
            return None

        spans = pts.max(axis=0) - pts.min(axis=0)
        up_axis = 1 if spans[1] < spans[0] * 0.85 and spans[1] < spans[2] * 0.85 else int(np.argmin(spans))
        horiz_axes = [a for a in (0, 1, 2) if a != up_axis]
        u = pts[:, horiz_axes[0]]
        v = pts[:, horiz_axes[1]]
        y = pts[:, up_axis]

        u_min, u_max = float(u.min()), float(u.max())
        v_min, v_max = float(v.min()), float(v.max())
        grid_n = 96
        ix = np.clip(((u - u_min) / max(1e-5, u_max - u_min) * (grid_n - 1)).astype(np.int32), 0, grid_n - 1)
        iz = np.clip(((v - v_min) / max(1e-5, v_max - v_min) * (grid_n - 1)).astype(np.int32), 0, grid_n - 1)

        acc_y = np.zeros((grid_n, grid_n), dtype=np.float64)
        cnt = np.zeros((grid_n, grid_n), dtype=np.float64)
        np.add.at(acc_y, (iz, ix), y)
        np.add.at(cnt, (iz, ix), 1.0)

        filled = cnt > 0
        grid = np.where(filled, acc_y / np.maximum(cnt, 1.0), float(y.mean()))
        for _ in range(8):
            if bool(filled.all()):
                break
            nb = (
                np.roll(grid, 1, 0) + np.roll(grid, -1, 0) +
                np.roll(grid, 1, 1) + np.roll(grid, -1, 1)
            ) * 0.25
            nb_has = (
                np.roll(filled, 1, 0) | np.roll(filled, -1, 0) |
                np.roll(filled, 1, 1) | np.roll(filled, -1, 1)
            )
            grow = (~filled) & nb_has
            if not bool(grow.any()):
                break
            grid = np.where(grow, nb, grid)
            filled = filled | grow

        # Normalize & keep organic medium/fine detail without warping blueprint macro heights
        grid = grid - float(grid.mean())
        std = float(grid.std())
        if std > 1e-4:
            grid = np.clip(grid / std, -2.5, 2.5)
        img = Image.fromarray(((grid / 5.0 + 0.5) * 65535.0).clip(0, 65535).astype(np.float32), mode="F")
        res_arr = np.asarray(img.resize((res, res), Image.Resampling.BICUBIC), dtype=np.float32) / 65535.0
        relief = (res_arr - 0.5) * 5.0
        print(f"[TerrainSculpt] Fused Deer ColoradoTerrain_mesh.glb relief ({len(pts)} vertices, up_axis={up_axis})")
        return relief.astype(np.float32)
    except Exception as exc:
        print(f"[TerrainSculpt] Deer terrain parse warning ({exc}); using procedural fbm fallback.")
        return None


def dist_to_polyline(X: np.ndarray, Z: np.ndarray, pts_grid: list[list[float]], cell_size: float) -> np.ndarray:
    best = np.full_like(X, 1e9, dtype=np.float32)
    for i in range(len(pts_grid) - 1):
        ax, az = grid_xz(pts_grid[i][0], pts_grid[i][1], cell_size)
        bx, bz = grid_xz(pts_grid[i + 1][0], pts_grid[i + 1][1], cell_size)
        abx, abz = bx - ax, bz - az
        lsq = abx * abx + abz * abz
        if lsq < 1e-3:
            d = np.hypot(X - ax, Z - az)
        else:
            t = np.clip(((X - ax) * abx + (Z - az) * abz) / lsq, 0.0, 1.0)
            d = np.hypot(X - (ax + abx * t), Z - (az + abz * t))
        best = np.minimum(best, d)
    return best


def smoothstep(e0: float, e1: float, x: np.ndarray | float) -> np.ndarray | float:
    t = np.clip((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def load_blueprint() -> dict:
    return json.loads(BLUEPRINT_PATH.read_text(encoding="utf-8"))


def build_heightfield(bp: dict, res: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    world_size = float(bp.get("world_size", 2000.0))
    cell_size = float(bp.get("cell_size", 200.0))
    xs = np.linspace(0.0, world_size, res, dtype=np.float32)
    zs = np.linspace(0.0, world_size, res, dtype=np.float32)
    X, Z = np.meshgrid(xs, zs)
    nz = Z / world_size

    n_macro = fbm_2d(res, 71, [(4, 0.50), (10, 0.30), (22, 0.20)])
    n_detail = fbm_2d(res, 113, [(18, 0.55), (46, 0.45)])
    deer_relief = sample_deer_terrain_relief(res)
    if deer_relief is not None:
        organic = deer_relief * 2.35 + (n_detail - 0.5) * 2.8
    else:
        organic = (n_macro - 0.5) * 14.0 + (n_detail - 0.5) * 4.5

    # Base rolling forested topography sloping gently from North highlands toward South valley
    h = 11.0 + (1.0 - nz) * 11.5 + organic

    # 1. NW Waterfall Cliff Plateau & Sheer Drop (col 0.0..1.75, row 0.0..2.75)
    wf_cliff_x, wf_cliff_z = grid_xz(0.95, 1.65, cell_size)
    wf_plateau = np.exp(-((X - wf_cliff_x) ** 2 / (250.0 ** 2) + (Z - wf_cliff_z) ** 2 / (185.0 ** 2)))
    h += wf_plateau * 27.0
    # Upper waterfall stream chute feeding from [0.55,1.38] -> [1.22,2.22]
    d_upper = dist_to_polyline(X, Z, bp.get("upper_stream", [[0.55, 1.38], [1.22, 2.22]]), cell_size)
    upper_chute = 1.0 - smoothstep(10.0, 28.0, d_upper)
    h -= upper_chute * 4.5

    # 2. North Rescue Hill Mesa (Z10 at [6.25, 1.88], 42m high rocky summit) + SW approach ramp
    z10_x, z10_z = grid_xz(6.25, 1.88, cell_size)
    h += np.exp(-((X - z10_x) ** 2 / (225.0 ** 2) + (Z - z10_z) ** 2 / (180.0 ** 2))) * 26.0
    ramp_pts = [[5.16, 3.35], [5.58, 2.88], [5.88, 2.48], [6.15, 2.08]]
    d_ramp = dist_to_polyline(X, Z, ramp_pts, cell_size)
    # Ramp target height climbs smoothly from 16m at Ranger Outpost to 42m at Z10 rim
    ramp_t = np.clip((grid_xz(5.16, 3.35, cell_size)[1] - Z) / max(1.0, grid_xz(5.16, 3.35, cell_size)[1] - z10_z), 0.0, 1.0)
    ramp_h = 16.0 + ramp_t * 25.5
    ramp_blend = 1.0 - smoothstep(12.0, 34.0, d_ramp)
    h = h * (1.0 - ramp_blend * 0.85) + ramp_h * (ramp_blend * 0.85)

    # 3. SW Swamp Marsh low flat waterlogged basin ([1.35, 8.88])
    sw_x, sw_z = grid_xz(1.35, 8.88, cell_size)
    sw_mask = np.exp(-((X - sw_x) ** 2 / (215.0 ** 2) + (Z - sw_z) ** 2 / (185.0 ** 2)))
    h = h * (1.0 - sw_mask * 0.88) + 1.6 * (sw_mask * 0.88)

    # 4. Outer border mountain horizon ring (leaving river exit near [5.15, 10.0] lower)
    edge_d = np.minimum(np.minimum(X, world_size - X), np.minimum(Z, world_size - Z))
    rim = 1.0 - smoothstep(38.0, 195.0, edge_d)
    rx_exit, rz_exit = grid_xz(5.15, 10.0, cell_size)
    river_exit = np.exp(-((X - rx_exit) ** 2 / (125.0 ** 2) + (Z - rz_exit) ** 2 / (145.0 ** 2)))
    h += rim * (34.0 + n_detail * 18.0) * (1.0 - river_exit * 0.88)

    # 5. Stepped rocky quarry rim around SE Z6 ([7.48, 7.98]) — notch left clear toward NW portal [6.76, 7.36]
    qx, qz = grid_xz(7.48, 7.98, cell_size)
    qd = np.hypot(X - qx, Z - qz)
    qpx, qpz = grid_xz(6.76, 7.36, cell_size)
    d_q_entry = dist_to_polyline(X, Z, [[6.45, 7.05], [6.76, 7.36], [7.25, 7.75]], cell_size)
    q_notch = 1.0 - smoothstep(18.0, 44.0, d_q_entry)
    quarry_berm = np.exp(-((qd - 96.0) ** 2) / (28.0 ** 2)) * 16.5 * (1.0 - q_notch * 0.90)
    h += quarry_berm

    # 6. Horseshoe cliff wall framing N/W/E sides of Z3 Flooded Cavern ([1.22, 7.22]), opening South toward Swamp
    z3x, z3z = grid_xz(1.22, 7.22, cell_size)
    z3_dx, z3_dz = X - z3x, Z - z3z
    z3_r = np.hypot(z3_dx, z3_dz)
    z3_u_wall = np.exp(-((z3_r - 68.0) ** 2) / (22.0 ** 2)) * smoothstep(-35.0, 15.0, -z3_dz) * 11.5
    h += z3_u_wall

    # 7. Z1 Start Pit rim ridge on West & South framing the 8.5m pit
    z1x, z1z = grid_xz(3.85, 9.08, cell_size)
    z1_r = np.hypot(X - z1x, Z - z1z)
    z1_rim = np.exp(-((z1_r - 58.0) ** 2) / (18.0 ** 2)) * 5.2
    h += z1_rim

    # 8. Flatten Zones & Landmarks smoothly to exact blueprint elevations
    for z in bp["zones"]:
        zx, zz = grid_xz(z["grid"][0], z["grid"][1], cell_size)
        cr = float(z["clear_r"])
        ty = float(z["surface_y"])
        d = np.hypot(X - zx, Z - zz)
        blend = 1.0 - smoothstep(cr * 0.65, cr * 1.75, d)
        h = h * (1.0 - blend) + ty * blend
        # Z2 cutaway recessed X-hub floor inside central 30m ring
        if z["id"] == "Z2":
            recess = 1.0 - smoothstep(14.0, 34.0, d)
            h -= recess * 2.4

    for lm in bp["landmarks"]:
        lx, lz = grid_xz(lm["grid"][0], lm["grid"][1], cell_size)
        cr = float(lm["clear_r"])
        ty = float(lm["surface_y"])
        d = np.hypot(X - lx, Z - lz)
        blend = 1.0 - smoothstep(cr * 0.60, cr * 1.65, d)
        h = h * (1.0 - blend) + ty * blend

    # 9. Cut deep continuous Winding River Canyon right down the map center (A3 -> F10)
    river_pts = bp.get("river_points", [])
    d_river = dist_to_polyline(X, Z, river_pts, cell_size)
    river_cut = 1.0 - smoothstep(14.0, 38.0, d_river)
    h -= river_cut * 4.8

    # Smooth bridge approaches at Ruined Rail Bridge & South Rail Bridge
    for lm in bp["landmarks"]:
        if lm["kind"] == "bridge":
            bx, bz = grid_xz(lm["grid"][0], lm["grid"][1], cell_size)
            bd = np.hypot(X - bx, Z - bz)
            # Keep riverbed beneath bridges low, raise banks right alongside
            bank_shoulder = (1.0 - smoothstep(18.0, 38.0, bd)) * smoothstep(14.0, 24.0, d_river)
            h = h * (1.0 - bank_shoulder * 0.75) + float(lm["surface_y"]) * (bank_shoulder * 0.75)

    # 10. Gentle grading along dirt roads & rail lines so paths never cross razor ridges
    d_roads = np.full_like(h, 1e9)
    for rp in bp.get("dirt_roads", []):
        d_roads = np.minimum(d_roads, dist_to_polyline(X, Z, rp, cell_size))
    d_rails = np.full_like(h, 1e9)
    for rp in bp.get("rail_lines", []):
        d_rails = np.minimum(d_rails, dist_to_polyline(X, Z, rp, cell_size))

    return np.clip(h, 0.2, 110.0), d_river, d_upper, d_roads, d_rails


def build_splatmap(
    bp: dict,
    h: np.ndarray,
    d_river: np.ndarray,
    d_upper: np.ndarray,
    d_roads: np.ndarray,
    d_rails: np.ndarray,
) -> Image.Image:
    """RGBA splat weights:
    R = dark Pacific NW pine forest earth
    G = slate cliff rock / Z10 mesa rim / Z6 quarry walls / NW waterfall rock
    B = dirt roads / rail beds / Z1,Z2,Z4,Z5,Z6,Z9,Z10,Village,Outpost clearings
    A = wet riverbeds / Swamp Marsh / Z3 Flooded Cavern / Outpost Pond
    """
    world_size = float(bp.get("world_size", 2000.0))
    cell_size = float(bp.get("cell_size", 200.0))
    res = h.shape[0]
    step = world_size / float(res - 1)
    gy, gx = np.gradient(h, step)
    slope = np.hypot(gx, gy)

    xs = np.linspace(0.0, world_size, res, dtype=np.float32)
    zs = np.linspace(0.0, world_size, res, dtype=np.float32)
    X, Z = np.meshgrid(xs, zs)

    noise = fbm_2d(res, 991, [(14, 0.50), (42, 0.35), (96, 0.15)])
    w_earth = np.ones_like(h) * 0.90

    # Slate rock on steep slopes, high peaks & quarry bowl walls
    w_rock = smoothstep(0.22, 0.52, slope) * 1.55
    w_rock += smoothstep(30.0, 52.0, h) * 0.70
    qx, qz = grid_xz(7.48, 7.98, cell_size)
    w_rock += (1.0 - smoothstep(42.0, 118.0, np.hypot(X - qx, Z - qz))) * 0.75

    # Dirt roads, rail beds & main hub/town clearings
    w_dirt = (1.0 - smoothstep(4.2, 11.2, d_roads)) * 1.30
    w_dirt += (1.0 - smoothstep(3.5, 9.5, d_rails)) * 1.10
    for z in bp["zones"]:
        if z["id"] in ("Z1", "Z2", "Z4", "Z5", "Z6", "Z9", "Z10"):
            zx, zz = grid_xz(z["grid"][0], z["grid"][1], cell_size)
            cr = float(z["clear_r"])
            w_dirt += (1.0 - smoothstep(cr * 0.42, cr * 1.08, np.hypot(X - zx, Z - zz))) * 0.92
    for lm in bp["landmarks"]:
        if lm["kind"] in ("village", "wreck", "outpost", "tower"):
            lx, lz = grid_xz(lm["grid"][0], lm["grid"][1], cell_size)
            cr = float(lm["clear_r"])
            w_dirt += (1.0 - smoothstep(cr * 0.42, cr * 1.08, np.hypot(X - lx, Z - lz))) * 0.92

    # Wet mud along riverbeds, upper stream, swamp, Z3 cavern & pond
    w_mud = (1.0 - smoothstep(10.0, 34.0, d_river)) * 1.60
    w_mud += (1.0 - smoothstep(8.0, 24.0, d_upper)) * 1.25
    for grid_xy, r0, r1, wt in [
        ([1.35, 8.88], 38.0, 125.0, 1.50),  # Swamp Marsh
        ([1.22, 7.22], 18.0, 62.0, 1.20),   # Z3 Flooded Cavern
        ([5.56, 3.88], 10.0, 34.0, 1.30),   # Outpost Pond
    ]:
        px, pz = grid_xz(grid_xy[0], grid_xy[1], cell_size)
        w_mud += (1.0 - smoothstep(r0, r1, np.hypot(X - px, Z - pz))) * wt

    w_earth *= 0.78 + noise * 0.42
    w_rock = np.clip(w_rock * (0.74 + noise * 0.50), 0.0, 2.2)
    w_dirt = np.clip(w_dirt * (0.80 + noise * 0.38), 0.0, 2.2)
    w_mud = np.clip(w_mud * (0.82 + noise * 0.34), 0.0, 2.2)

    total = np.maximum(w_earth + w_rock + w_dirt + w_mud, 1e-4)
    rgba = np.stack([
        np.clip(w_earth / total * 255.0, 0, 255),
        np.clip(w_rock / total * 255.0, 0, 255),
        np.clip(w_dirt / total * 255.0, 0, 255),
        np.clip(w_mud / total * 255.0, 0, 255),
    ], axis=-1).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA").resize((SPLAT_SZ, SPLAT_SZ), Image.Resampling.BILINEAR)


def height_to_normal(albedo: np.ndarray, strength: float = 3.6) -> np.ndarray:
    lum = (0.299 * albedo[..., 0] + 0.587 * albedo[..., 1] + 0.114 * albedo[..., 2]) / 255.0
    dx = (np.roll(lum, -1, axis=1) - np.roll(lum, 1, axis=1)) * strength
    dy = (np.roll(lum, -1, axis=0) - np.roll(lum, 1, axis=0)) * strength
    nx, ny, nz = -dx, -dy, np.ones_like(lum)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.clip(
        np.stack([(nx * inv * 0.5 + 0.5) * 255.0, (ny * inv * 0.5 + 0.5) * 255.0, (nz * inv * 0.5 + 0.5) * 255.0], axis=-1),
        0,
        255,
    ).astype(np.uint8)


def save_pbr_layer(stem: str, albedo: np.ndarray, base_rough: float, n_str: float) -> None:
    Image.fromarray(albedo, "RGB").save(OUT_DIR / f"{stem}_albedo.png", optimize=True)
    Image.fromarray(height_to_normal(albedo, n_str), "RGB").save(OUT_DIR / f"{stem}_normal.png", optimize=True)
    lum = (0.299 * albedo[..., 0] + 0.587 * albedo[..., 1] + 0.114 * albedo[..., 2]) / 255.0
    rough = np.clip(base_rough + (0.5 - lum) * 0.25, 0.25, 0.96) * 255.0
    Image.fromarray(np.stack([rough, rough, rough], axis=-1).astype(np.uint8), "RGB").save(OUT_DIR / f"{stem}_roughness.png", optimize=True)


def synth_natural_ground_layers() -> None:
    sz = 512
    rng = np.random.default_rng(77)
    specs = [
        ("forest_earth", 31, 0.90, 4.2),
        ("slate_rock", 53, 0.84, 5.2),
        ("dirt_trail", 61, 0.92, 4.0),
        ("wet_mud", 83, 0.44, 3.2),
    ]
    for stem, seed, rough, n_str in specs:
        if (OUT_DIR / f"{stem}_albedo.png").exists():
            print(f"[TerrainSculpt] Using AI PBR {stem}!")
            continue
        n1 = fbm_2d(sz, seed, [(8, 0.48), (24, 0.32), (72, 0.20)])
        speck = (rng.random((sz, sz)) > 0.93).astype(np.float32) * 20.0
        if stem == "forest_earth":
            alb = np.clip(np.stack([64 + n1 * 42 + speck, 60 + n1 * 38 + speck * 0.8, 44 + n1 * 26 + speck * 0.4], axis=-1), 0, 255).astype(np.uint8)
        elif stem == "slate_rock":
            alb = np.clip(np.stack([68 + n1 * 64, 68 + n1 * 60, 66 + n1 * 56], axis=-1), 0, 255).astype(np.uint8)
        elif stem == "dirt_trail":
            alb = np.clip(np.stack([92 + n1 * 46 + speck, 77 + n1 * 38 + speck * 0.8, 58 + n1 * 28 + speck * 0.6], axis=-1), 0, 255).astype(np.uint8)
        else:
            alb = np.clip(np.stack([42 + n1 * 28, 39 + n1 * 26, 31 + n1 * 20], axis=-1), 0, 255).astype(np.uint8)
        save_pbr_layer(stem, alb, rough, n_str)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bp = load_blueprint()
    world_size = float(bp.get("world_size", 2000.0))
    h, d_river, d_upper, d_roads, d_rails = build_heightfield(bp, RES)
    splat = build_splatmap(bp, h, d_river, d_upper, d_roads, d_rails)
    splat.save(OUT_DIR / "servier_2km_splatmap.png", optimize=True)

    payload = {
        "world_size": world_size,
        "resolution": RES,
        "min_height": float(h.min()),
        "max_height": float(h.max()),
        "heights": [round(float(x), 3) for x in h.flatten()],
    }
    (OUT_DIR / "servier_2km_heightmap.json").write_text(json.dumps(payload), encoding="utf-8")
    synth_natural_ground_layers()
    print(f"[TerrainSculpt] Built unified 2km x 2km terrain ({RES}x{RES}, h={h.min():.1f}..{h.max():.1f}m) + 1024px RGBA splatmap!")


if __name__ == "__main__":
    main()
