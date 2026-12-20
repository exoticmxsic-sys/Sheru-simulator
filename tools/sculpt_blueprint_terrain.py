#!/usr/bin/env python3
"""Sculpt ONE unified 2km x 2km terrain directly from the THE ENDLESS TUNNELS
tactical map blueprint (world_map_data.gd coordinates: X=0..2000m W->E, Z=0..2000m N->S).

Outputs:
- game/assets_generated/terrain/servier_2km_heightmap.json  (exact 161x161 float heights)
- game/assets_generated/terrain/servier_2km_splatmap.png    (1024x1024 RGBA natural earthy/rock/dirt/mud)
- game/assets_generated/terrain/forest_earth_{albedo,normal,roughness}.png
- game/assets_generated/terrain/slate_rock_{albedo,normal,roughness}.png
- game/assets_generated/terrain/dirt_trail_{albedo,normal,roughness}.png
- game/assets_generated/terrain/wet_mud_{albedo,normal,roughness}.png

Blender 4.2 reads servier_2km_heightmap.json and builds the exact smooth GLB terrain mesh.
ZERO bright/neon green grass tint — realistic Pacific Northwest damp loam, slate rock, muddy roads & dark marsh!
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "game" / "assets_generated" / "terrain"

WORLD_SIZE = 2000.0
CELL_SIZE = 200.0
RES = 161  # 160x160 quads -> 51,200 smooth tris (super fast on mobile Vulkan!)
SPLAT_SZ = 1024


def grid_xz(col: float, row: float) -> tuple[float, float]:
    return col * CELL_SIZE, row * CELL_SIZE


# Exact zone coordinates mirroring game/scripts/world_map_data.gd
ZONES = [
    ("Z1", 4.35, 9.20, 46.0, 11.5),   # South Start Tunnel valley
    ("Z2", 5.05, 5.75, 64.0, 14.0),   # Central Mega Subway Hub terrace
    ("Z3", 1.45, 7.15, 50.0, 4.2),    # Flooded Cavern sunken shelf
    ("Z4", 1.25, 4.95, 56.0, 19.5),   # Ancient Catacombs western terrace
    ("Z5", 8.65, 5.20, 58.0, 21.0),   # Military Bunker fortified bench
    ("Z6", 7.45, 8.05, 62.0, 6.2),    # Deep Mining Quarry pit (surrounded by rim!)
    ("Z7", 7.95, 3.35, 50.0, 12.5),   # Toxic Chemical Vault basin
    ("Z8", 2.55, 2.30, 46.0, 34.0),   # Crystal Cave upper NW ridge
    ("Z9", 3.85, 3.35, 52.0, 22.0),   # Secret Root Maze plateau
    ("Z10", 6.35, 1.95, 58.0, 39.0),  # Rescue Hill & Helipad high plateau
]

LANDMARKS = [
    ("waterfall", 1.52, 2.38, 30.0, 14.0),       # Splash basin under NW cliff
    ("swamp", 1.75, 8.65, 68.0, 2.1),            # Flat SW Swamp Marsh basin
    ("logging_village", 2.68, 6.22, 44.0, 12.0), # West jungle clearing
    ("crashed_heli", 3.48, 8.05, 28.0, 10.8),    # Crash site clearing
    ("ranger_outpost", 5.22, 3.45, 40.0, 16.5),  # Outpost bench
    ("ranger_pond", 5.55, 3.92, 26.0, 13.0),     # Shallow pond depression
    ("watchtower", 6.48, 4.42, 24.0, 24.5),      # Watchtower knoll
]

RIVER_PTS = [
    (1.48, 2.55), (1.85, 3.30), (2.45, 3.82), (3.12, 4.25),
    (3.48, 4.78), (3.26, 5.50), (3.58, 6.26), (4.06, 6.94),
    (4.72, 7.58), (5.22, 8.36), (5.28, 9.24), (5.12, 10.0),
]

ROADS = [
    [(4.25, 9.05), (3.75, 8.45), (3.42, 7.95), (2.90, 7.15), (2.70, 6.30), (2.15, 5.65), (1.50, 5.10)],
    [(2.58, 6.35), (2.05, 6.85), (1.58, 7.15)],
    [(5.05, 5.35), (5.18, 4.55), (5.22, 3.55), (5.78, 2.95), (6.22, 2.25)],
    [(5.45, 5.50), (6.05, 4.88), (6.48, 4.42), (7.15, 3.85), (7.85, 3.45)],
    [(6.55, 4.52), (7.45, 4.85), (8.42, 5.15)],
    [(8.55, 4.95), (8.35, 4.15), (8.05, 3.55)],
    [(8.45, 5.55), (7.98, 6.75), (7.55, 7.80)],
    [(5.08, 3.48), (4.42, 3.42), (3.92, 3.35)],
    [(3.62, 7.85), (4.25, 7.15), (4.82, 6.08)],
]

RAILS = [
    [(3.45, 7.55), (4.05, 6.85), (5.05, 5.75), (6.25, 6.95), (6.95, 7.62)],
    [(2.75, 4.02), (3.38, 4.45), (4.15, 5.05), (5.05, 5.75), (6.05, 6.22)],
    [(6.95, 7.75), (6.90, 8.28), (7.25, 8.68), (7.78, 8.68), (8.05, 8.32)],
]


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


def dist_to_polyline(X: np.ndarray, Z: np.ndarray, pts_grid: list[tuple[float, float]]) -> np.ndarray:
    best = np.full_like(X, 1e9, dtype=np.float32)
    for i in range(len(pts_grid) - 1):
        ax, az = grid_xz(*pts_grid[i])
        bx, bz = grid_xz(*pts_grid[i + 1])
        abx, abz = bx - ax, bz - az
        lsq = abx * abx + abz * abz
        if lsq < 1e-3:
            d = np.hypot(X - ax, Z - az)
        else:
            t = np.clip(((X - ax) * abx + (Z - az) * abz) / lsq, 0.0, 1.0)
            px = ax + abx * t
            pz = az + abz * t
            d = np.hypot(X - px, Z - pz)
        best = np.minimum(best, d)
    return best


def smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def build_heightfield(res: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    xs = np.linspace(0.0, WORLD_SIZE, res, dtype=np.float32)
    zs = np.linspace(0.0, WORLD_SIZE, res, dtype=np.float32)
    X, Z = np.meshgrid(xs, zs)  # shape (res, res): axis 0 = Z (North->South), axis 1 = X (West->East)

    nx = X / WORLD_SIZE
    nz = Z / WORLD_SIZE

    # Base rolling forested topography (higher North, sloping smoothly down toward SW marsh & river valley)
    n_macro = fbm_2d(res, 71, [(4, 0.50), (9, 0.30), (20, 0.20)])
    n_detail = fbm_2d(res, 113, [(18, 0.55), (42, 0.45)])
    h = 9.0 + (1.0 - nz) * 16.0 + (n_macro - 0.5) * 16.0 + (n_detail - 0.5) * 4.5

    # Dramatic NW Waterfall Cliff & Z8 Ridge
    wf_x, wf_z = grid_xz(1.20, 1.70)
    wf_ridge = np.exp(-((X - wf_x) ** 2 / (260.0 ** 2) + (Z - wf_z) ** 2 / (180.0 ** 2)))
    h += wf_ridge * 38.0

    # N Rescue Hill broad massif (Z10 overlooks valley)
    z10_x, z10_z = grid_xz(6.35, 1.95)
    h += np.exp(-((X - z10_x) ** 2 / (290.0 ** 2) + (Z - z10_z) ** 2 / (220.0 ** 2))) * 20.0

    # SW Swamp Marsh gentle low basin
    sw_x, sw_z = grid_xz(1.75, 8.65)
    sw_mask = np.exp(-((X - sw_x) ** 2 / (230.0 ** 2) + (Z - sw_z) ** 2 / (210.0 ** 2)))
    h = h * (1.0 - sw_mask * 0.78) + 2.0 * (sw_mask * 0.78)

    # Outer border mountain rim so playable 2km world blends organically into horizon ring
    edge_d = np.minimum(np.minimum(X, WORLD_SIZE - X), np.minimum(Z, WORLD_SIZE - Z))
    rim = 1.0 - smoothstep(45.0, 210.0, edge_d)
    # Keep river exit near south border (X~1024, Z~2000) lower
    river_exit = np.exp(-((X - 1024.0) ** 2 / (110.0 ** 2) + (Z - 1980.0) ** 2 / (140.0 ** 2)))
    h += rim * (38.0 + n_detail * 18.0) * (1.0 - river_exit * 0.85)

    # Carve SE Z6 Mining Quarry bowl + rocky berm
    q_x, q_z = grid_xz(7.45, 8.05)
    qd = np.hypot(X - q_x, Z - q_z)
    berm = np.exp(-((qd - 92.0) ** 2) / (30.0 ** 2)) * 12.0
    h += berm

    # Flatten Zone & Landmark pads smoothly
    for _zid, gc, gr, cr, target_y in ZONES:
        zx, zz = grid_xz(gc, gr)
        d = np.hypot(X - zx, Z - zz)
        blend = 1.0 - smoothstep(cr * 0.72, cr * 1.95, d)
        h = h * (1.0 - blend) + target_y * blend

    for _lid, gc, gr, cr, target_y in LANDMARKS:
        lx, lz = grid_xz(gc, gr)
        d = np.hypot(X - lx, Z - lz)
        blend = 1.0 - smoothstep(cr * 0.65, cr * 1.75, d)
        h = h * (1.0 - blend) + target_y * blend

    # Winding River trench (continuous smooth channel)
    d_river = dist_to_polyline(X, Z, RIVER_PTS)
    river_cut = 1.0 - smoothstep(14.0, 38.0, d_river)
    h = h - river_cut * 3.8

    # Gentle road & rail bed flattening
    d_roads = np.full_like(h, 1e9)
    for rp in ROADS:
        d_roads = np.minimum(d_roads, dist_to_polyline(X, Z, rp))
    d_rails = np.full_like(h, 1e9)
    for rp in RAILS:
        d_rails = np.minimum(d_rails, dist_to_polyline(X, Z, rp))

    return np.clip(h, 0.2, 110.0), d_river, d_roads, d_rails


def build_splatmap(h: np.ndarray, d_river: np.ndarray, d_roads: np.ndarray, d_rails: np.ndarray) -> Image.Image:
    """R = dark forest soil / pine needles, G = rocky slate / cliffs / quarry,
    B = worn dirt roads / rail bed / clearings, A = wet dark swamp / riverbank mud."""
    res = h.shape[0]
    step = WORLD_SIZE / float(res - 1)
    gy, gx = np.gradient(h, step)
    slope = np.hypot(gx, gy)  # rise/run

    xs = np.linspace(0.0, WORLD_SIZE, res, dtype=np.float32)
    zs = np.linspace(0.0, WORLD_SIZE, res, dtype=np.float32)
    X, Z = np.meshgrid(xs, zs)

    noise = fbm_2d(res, 991, [(12, 0.50), (36, 0.35), (84, 0.15)])

    # Base forest loam / pine-needle earth (R)
    w_earth = np.ones_like(h) * 0.85

    # Steep cliffs, high peaks, quarry rim -> Slate Rock (G)
    w_rock = smoothstep(0.24, 0.55, slope) * 1.45
    w_rock += smoothstep(33.0, 56.0, h) * 0.65
    q_x, q_z = grid_xz(7.45, 8.05)
    w_rock += (1.0 - smoothstep(45.0, 110.0, np.hypot(X - q_x, Z - q_z))) * 0.70

    # Dirt roads, rail beds, village/outpost/Z1/Z2 clearings -> Dusty Dirt Trail (B)
    w_dirt = (1.0 - smoothstep(4.5, 11.5, d_roads)) * 1.25
    w_dirt += (1.0 - smoothstep(3.5, 9.5, d_rails)) * 1.05
    for zid, gc, gr, cr, _ty in ZONES:
        if zid in ("Z1", "Z2", "Z4", "Z5", "Z6", "Z9", "Z10"):
            zx, zz = grid_xz(gc, gr)
            w_dirt += (1.0 - smoothstep(cr * 0.45, cr * 1.15, np.hypot(X - zx, Z - zz))) * 0.85
    for lid, gc, gr, cr, _ty in LANDMARKS:
        if lid in ("logging_village", "crashed_heli", "ranger_outpost", "watchtower"):
            lx, lz = grid_xz(gc, gr)
            w_dirt += (1.0 - smoothstep(cr * 0.45, cr * 1.15, np.hypot(X - lx, Z - lz))) * 0.85

    # Swamp marsh + river banks + pond + flooded cavern -> Wet Dark Mud (A)
    w_mud = (1.0 - smoothstep(10.0, 34.0, d_river)) * 1.55
    sw_x, sw_z = grid_xz(1.75, 8.65)
    w_mud += (1.0 - smoothstep(35.0, 115.0, np.hypot(X - sw_x, Z - sw_z))) * 1.35
    z3_x, z3_z = grid_xz(1.45, 7.15)
    w_mud += (1.0 - smoothstep(18.0, 62.0, np.hypot(X - z3_x, Z - z3_z))) * 1.10
    p_x, p_z = grid_xz(5.55, 3.92)
    w_mud += (1.0 - smoothstep(10.0, 34.0, np.hypot(X - p_x, Z - p_z))) * 1.25

    # Natural organic break-up
    w_earth *= (0.75 + noise * 0.45)
    w_rock = np.clip(w_rock * (0.72 + noise * 0.55), 0.0, 2.0)
    w_dirt = np.clip(w_dirt * (0.80 + noise * 0.40), 0.0, 2.0)
    w_mud = np.clip(w_mud * (0.80 + noise * 0.35), 0.0, 2.0)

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
    return np.clip(np.stack([(nx * inv * 0.5 + 0.5) * 255.0, (ny * inv * 0.5 + 0.5) * 255.0, (nz * inv * 0.5 + 0.5) * 255.0], axis=-1), 0, 255).astype(np.uint8)


def save_pbr_layer(stem: str, albedo: np.ndarray, base_rough: float, n_str: float) -> None:
    Image.fromarray(albedo, "RGB").save(OUT_DIR / f"{stem}_albedo.png", optimize=True)
    Image.fromarray(height_to_normal(albedo, n_str), "RGB").save(OUT_DIR / f"{stem}_normal.png", optimize=True)
    lum = (0.299 * albedo[..., 0] + 0.587 * albedo[..., 1] + 0.114 * albedo[..., 2]) / 255.0
    rough = np.clip(base_rough + (0.5 - lum) * 0.25, 0.25, 0.96) * 255.0
    Image.fromarray(np.stack([rough, rough, rough], axis=-1).astype(np.uint8), "RGB").save(OUT_DIR / f"{stem}_roughness.png", optimize=True)


def synth_natural_ground_layers() -> None:
    sz = 512
    rng = np.random.default_rng(77)

    # 1. Forest Earth / Dark Pine-Needle Loam (warm damp olive-brown, NO bright green!)
    if not (OUT_DIR / "forest_earth_albedo.png").exists():
        n1 = fbm_2d(sz, 31, [(8, 0.45), (24, 0.30), (72, 0.15), (192, 0.10)])
        n2 = fbm_2d(sz, 37, [(16, 0.55), (64, 0.45)])
        r = 66.0 + n1 * 42.0 + n2 * 14.0
        g = 62.0 + n1 * 38.0 + n2 * 16.0
        b = 45.0 + n1 * 26.0 + n2 * 10.0
        speck = (rng.random((sz, sz)) > 0.94).astype(np.float32) * 22.0
        alb_earth = np.clip(np.stack([r + speck * 0.9, g + speck * 0.7, b + speck * 0.4], axis=-1), 0, 255).astype(np.uint8)
        save_pbr_layer("forest_earth", alb_earth, 0.90, 4.2)
    else:
        print("[TerrainSculpt] Using AI PBR forest_earth!")

    # 2. Slate Cliff Rock (cool dark charcoal-brown matching stormy video cliffs!)
    if not (OUT_DIR / "slate_rock_albedo.png").exists():
        rk1 = fbm_2d(sz, 53, [(6, 0.50), (18, 0.30), (54, 0.20)])
        rk2 = fbm_2d(sz, 59, [(12, 0.55), (48, 0.45)])
        strata = np.sin(np.linspace(0, 10 * np.pi, sz)[:, None] + rk1 * 4.5) * 0.5 + 0.5
        v = rk1 * 0.52 + rk2 * 0.32 + strata * 0.16
        alb_rock = np.clip(np.stack([68.0 + v * 66.0, 68.0 + v * 62.0, 66.0 + v * 58.0], axis=-1), 0, 255).astype(np.uint8)
        save_pbr_layer("slate_rock", alb_rock, 0.84, 5.2)
    else:
        print("[TerrainSculpt] Using AI PBR slate_rock!")

    # 3. Dirt Trail / Quarry Gravel (natural dusty brown-ochre)
    if not (OUT_DIR / "dirt_trail_albedo.png").exists():
        d1 = fbm_2d(sz, 61, [(8, 0.45), (28, 0.35), (96, 0.20)])
        peb = (rng.random((sz, sz)) > 0.92).astype(np.float32) * 28.0
        alb_dirt = np.clip(np.stack([92.0 + d1 * 48.0 + peb, 77.0 + d1 * 40.0 + peb * 0.9, 58.0 + d1 * 28.0 + peb * 0.7], axis=-1), 0, 255).astype(np.uint8)
        save_pbr_layer("dirt_trail", alb_dirt, 0.92, 4.0)
    else:
        print("[TerrainSculpt] Using AI PBR dirt_trail!")

    # 4. Wet Dark Mud / Swamp Marsh (damp reflective dark peat)
    if not (OUT_DIR / "wet_mud_albedo.png").exists():
        m1 = fbm_2d(sz, 83, [(6, 0.50), (20, 0.32), (64, 0.18)])
        alb_mud = np.clip(np.stack([42.0 + m1 * 28.0, 39.0 + m1 * 26.0, 31.0 + m1 * 20.0], axis=-1), 0, 255).astype(np.uint8)
        save_pbr_layer("wet_mud", alb_mud, 0.44, 3.2)
    else:
        print("[TerrainSculpt] Using AI PBR wet_mud!")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    h, d_river, d_roads, d_rails = build_heightfield(RES)
    splat = build_splatmap(h, d_river, d_roads, d_rails)
    splat.save(OUT_DIR / "servier_2km_splatmap.png", optimize=True)

    payload = {
        "world_size": WORLD_SIZE,
        "resolution": RES,
        "min_height": float(h.min()),
        "max_height": float(h.max()),
        "heights": [round(float(x), 3) for x in h.flatten()],
    }
    (OUT_DIR / "servier_2km_heightmap.json").write_text(json.dumps(payload), encoding="utf-8")
    synth_natural_ground_layers()
    print(f"[TerrainSculpt] Built unified 2km x 2km terrain ({RES}x{RES}, h={h.min():.1f}..{h.max():.1f}m) + 1024px RGBA splatmap + 4 natural PBR layers!")


if __name__ == "__main__":
    main()
