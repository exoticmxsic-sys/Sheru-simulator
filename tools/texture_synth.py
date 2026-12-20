#!/usr/bin/env python3
"""Generate seamless 1024x1024 PBR texture sets (albedo, tangent normal, roughness)
from AI reference photos in assets_raw/textures_ai/ or rich procedural synthesis.
"""

from __future__ import annotations

import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

SIZE = 768


def _make_seamless(arr: np.ndarray, margin_frac: float = 0.08) -> np.ndarray:
    """Keep center 84%+ of photo crisp while cross-blending only the outer border band
    with a half-offset copy so opposing tile edges wrap with mathematically zero seam."""
    h, w = arr.shape[:2]
    mx = max(4, int(w * margin_frac))
    my = max(4, int(h * margin_frac))
    wx = np.ones(w, dtype=np.float32)
    wy = np.ones(h, dtype=np.float32)
    ramp_x = 0.5 - 0.5 * np.cos(np.pi * np.linspace(0.0, 1.0, mx, dtype=np.float32))
    ramp_y = 0.5 - 0.5 * np.cos(np.pi * np.linspace(0.0, 1.0, my, dtype=np.float32))
    wx[:mx] = ramp_x
    wx[w - mx:] = ramp_x[::-1]
    wy[:my] = ramp_y
    wy[h - my:] = ramp_y[::-1]
    mask = np.clip(wy[:, None] * wx[None, :], 0.0, 1.0)
    if arr.ndim == 3:
        mask = mask[..., None]
    shifted = np.roll(np.roll(arr, h // 2, axis=0), w // 2, axis=1)
    return arr * mask + shifted * (1.0 - mask)


def height_to_normal_and_roughness(albedo: np.ndarray, strength: float = 3.2, base_rough: float = 0.72) -> tuple[np.ndarray, np.ndarray]:
    """Derive a clean tangent-space OpenGL normal map and roughness map from luminance."""
    lum = (0.299 * albedo[..., 0] + 0.587 * albedo[..., 1] + 0.114 * albedo[..., 2]) / 255.0
    # Tileable central finite differences
    dx = (np.roll(lum, -1, axis=1) - np.roll(lum, 1, axis=1)) * strength
    dy = (np.roll(lum, -1, axis=0) - np.roll(lum, 1, axis=0)) * strength
    nx = -dx
    ny = -dy
    nz = np.ones_like(lum)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    normal = np.stack([
        (nx * inv_len * 0.5 + 0.5) * 255.0,
        (ny * inv_len * 0.5 + 0.5) * 255.0,
        (nz * inv_len * 0.5 + 0.5) * 255.0,
    ], axis=-1)

    rough = np.clip(base_rough + (0.5 - lum) * 0.35, 0.18, 0.96) * 255.0
    rough_rgb = np.stack([rough, rough, rough], axis=-1)
    return np.clip(normal, 0, 255).astype(np.uint8), np.clip(rough_rgb, 0, 255).astype(np.uint8)


def _fbm(size: int, seed: int, octaves: list[tuple[int, float]]) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    amp_sum = 0.0
    for grid, amp in octaves:
        low = rng.uniform(0.0, 1.0, (grid, grid)).astype(np.float32)
        im = Image.fromarray((low * 255.0).astype(np.uint8), "L").resize((size, size), Image.Resampling.BICUBIC)
        acc += (np.asarray(im, dtype=np.float32) / 255.0) * amp
        amp_sum += amp
    return np.clip(acc / max(amp_sum, 1e-6), 0.0, 1.0)


def synth_brick(size: int = SIZE) -> tuple[np.ndarray, float, float]:
    n = _fbm(size, 101, [(8, 0.45), (24, 0.35), (64, 0.20)])
    rows, cols = 12, 6
    yy, xx = np.mgrid[0:size, 0:size]
    bh = size / rows
    bw = size / cols
    row_idx = (yy // bh).astype(np.int32)
    x_off = (xx + (row_idx % 2) * (bw * 0.5)) % size
    ly = (yy % bh) / bh
    lx = (x_off % bw) / bw
    mortar = (ly < 0.09) | (ly > 0.94) | (lx < 0.05) | (lx > 0.96)
    col_idx = (x_off // bw).astype(np.int32)
    brick_var = ((row_idx * 37 + col_idx * 91) % 17) / 17.0
    r = np.where(mortar, 64 + n * 35, 118 + n * 58 + brick_var * 28)
    g = np.where(mortar, 61 + n * 32, 68 + n * 38 + brick_var * 14)
    b = np.where(mortar, 56 + n * 28, 52 + n * 30 + brick_var * 10)
    # Damp cave moss near bottom mortar joints
    damp = np.clip((n - 0.58) * 2.5, 0.0, 1.0)
    r = r * (1 - damp * 0.35) + 46 * (damp * 0.35)
    g = g * (1 - damp * 0.20) + 74 * (damp * 0.20)
    rgb = np.clip(np.stack([r, g, b], axis=-1), 0, 255).astype(np.uint8)
    return rgb, 3.8, 0.80


def synth_concrete(size: int = SIZE) -> tuple[np.ndarray, float, float]:
    n = _fbm(size, 202, [(6, 0.45), (18, 0.30), (54, 0.15), (128, 0.10)])
    yy, xx = np.mgrid[0:size, 0:size]
    streak = _fbm(size, 209, [(4, 0.6), (16, 0.4)])
    seam = ((yy % (size // 4)) < 5) | ((xx % (size // 2)) < 4)
    base = 92.0 + n * 64.0 - streak * 26.0
    base = np.where(seam, base * 0.68, base)
    rgb = np.stack([base * 0.98, base * 0.99, base * 0.95], axis=-1)
    return np.clip(rgb, 0, 255).astype(np.uint8), 3.0, 0.78


def synth_cavern_rock(size: int = SIZE) -> tuple[np.ndarray, float, float]:
    n1 = _fbm(size, 303, [(6, 0.50), (20, 0.30), (64, 0.20)])
    n2 = _fbm(size, 307, [(12, 0.55), (48, 0.45)])
    strata = np.sin(np.linspace(0, 12 * np.pi, size)[:, None] + n1 * 4.0) * 0.5 + 0.5
    v = n1 * 0.55 + n2 * 0.30 + strata * 0.15
    rgb = np.stack([66 + v * 68, 63 + v * 64, 57 + v * 56], axis=-1)
    return np.clip(rgb, 0, 255).astype(np.uint8), 4.6, 0.84


def synth_rust_metal(size: int = SIZE) -> tuple[np.ndarray, float, float]:
    n = _fbm(size, 404, [(8, 0.4), (24, 0.35), (72, 0.25)])
    streak = _fbm(size, 405, [(4, 0.5), (32, 0.5)])
    rust_mask = np.clip((n * 0.6 + streak * 0.4 - 0.38) * 2.4, 0.0, 1.0)
    steel_r, steel_g, steel_b = 98 + n * 48, 106 + n * 50, 114 + n * 52
    rust_r, rust_g, rust_b = 136 + n * 55, 66 + n * 34, 34 + n * 20
    r = steel_r * (1 - rust_mask) + rust_r * rust_mask
    g = steel_g * (1 - rust_mask) + rust_g * rust_mask
    b = steel_b * (1 - rust_mask) + rust_b * rust_mask
    return np.clip(np.stack([r, g, b], axis=-1), 0, 255).astype(np.uint8), 3.4, 0.54


def synth_wood_plank(size: int = SIZE) -> tuple[np.ndarray, float, float]:
    n = _fbm(size, 505, [(6, 0.4), (24, 0.4), (96, 0.2)])
    yy, xx = np.mgrid[0:size, 0:size]
    plank = (yy // (size // 6)) % 6
    gap = (yy % (size // 6)) < 7
    grain = np.sin(yy * 0.22 + n * 10.0) * 0.5 + 0.5
    var = (plank * 23 % 11) / 11.0
    r = np.where(gap, 28, 92 + grain * 42 + var * 24 + n * 20)
    g = np.where(gap, 22, 66 + grain * 30 + var * 16 + n * 14)
    b = np.where(gap, 18, 44 + grain * 20 + var * 10 + n * 10)
    return np.clip(np.stack([r, g, b], axis=-1), 0, 255).astype(np.uint8), 3.6, 0.85


def synth_jungle_earth(size: int = SIZE) -> tuple[np.ndarray, float, float]:
    n = _fbm(size, 606, [(8, 0.5), (24, 0.3), (72, 0.2)])
    damp = np.clip((n - 0.52) * 2.4, 0.0, 1.0)
    r = 72 + n * 42 - damp * 14
    g = 62 + n * 35 - damp * 6
    b = 46 + n * 25 - damp * 10
    return np.clip(np.stack([r, g, b], axis=-1), 0, 255).astype(np.uint8), 3.8, 0.90


def synth_fabric_khaki(size: int = SIZE) -> tuple[np.ndarray, float, float]:
    n = _fbm(size, 707, [(12, 0.5), (48, 0.5)])
    yy, xx = np.mgrid[0:size, 0:size]
    weave = (((xx // 2) + (yy // 2)) % 2) * 10.0
    r = 114 + n * 34 + weave
    g = 100 + n * 30 + weave * 0.9
    b = 72 + n * 24 + weave * 0.7
    return np.clip(np.stack([r, g, b], axis=-1), 0, 255).astype(np.uint8), 1.8, 0.88


TERRAIN_LAYER_STEMS = {
    "forest_earth": (768, 4.0, 0.90),
    "slate_rock": (768, 4.8, 0.84),
    "dirt_trail": (768, 3.8, 0.91),
    "wet_mud": (768, 3.4, 0.42),
}

STRUCT_AI_TUNING = {
    "brick_tunnel": (4.4, 0.82),
    "concrete_tunnel": (3.2, 0.78),
    "cavern_rock": (4.8, 0.84),
    "rust_metal": (3.6, 0.54),
    "wood_plank": (3.8, 0.86),
    "fabric_khaki": (2.0, 0.88),
    "jungle_earth": (3.8, 0.90),
    "sandstone_ruins": (4.2, 0.88),
    "subway_tiles": (3.4, 0.62),
    "shingle_roof": (4.0, 0.88),
    "toxic_sludge": (3.4, 0.52),
}

SYNTH_PRESETS = {
    "brick_tunnel": synth_brick,
    "concrete_tunnel": synth_concrete,
    "cavern_rock": synth_cavern_rock,
    "rust_metal": synth_rust_metal,
    "wood_plank": synth_wood_plank,
    "jungle_earth": synth_jungle_earth,
    "fabric_khaki": synth_fabric_khaki,
}


def build_all_textures(ai_dir: Path, out_dir: Path) -> dict[str, dict[str, str]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    terrain_dir = out_dir.parent / "terrain"
    terrain_dir.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, dict[str, str]] = {}

    # 1. Convert any AI HD photos in assets_raw/textures_ai/ -> seamless PBR trio
    if ai_dir.exists():
        for img_path in sorted(ai_dir.iterdir()):
            if img_path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
                continue
            stem = img_path.stem.lower().replace(" ", "_")
            if stem in TERRAIN_LAYER_STEMS:
                t_sz, n_str, r_base = TERRAIN_LAYER_STEMS[stem]
                target_dir = terrain_dir
                margin = 0.09
            else:
                t_sz = SIZE
                n_str, r_base = STRUCT_AI_TUNING.get(stem, (3.4, 0.75))
                target_dir = out_dir
                margin = 0.06

            im = Image.open(img_path).convert("RGB").resize((t_sz, t_sz), Image.Resampling.LANCZOS)
            arr = _make_seamless(np.asarray(im, dtype=np.float32), margin_frac=margin).astype(np.uint8)
            norm, rough = height_to_normal_and_roughness(arr, strength=n_str, base_rough=r_base)
            a_p = target_dir / f"{stem}_albedo.png"
            n_p = target_dir / f"{stem}_normal.png"
            r_p = target_dir / f"{stem}_roughness.png"
            Image.fromarray(arr, "RGB").save(a_p, optimize=True)
            Image.fromarray(norm, "RGB").save(n_p, optimize=True)
            Image.fromarray(rough, "RGB").save(r_p, optimize=True)
            manifest[stem] = {"albedo": str(a_p), "normal": str(n_p), "roughness": str(r_p)}
            print(f"[TexSynth] AI Photo -> Seamless PBR set ({t_sz}px): {target_dir.name}/{stem}")

    # Fallback: if caller uses jungle_earth on terrain pads, alias forest_earth AI photo if provided
    if "jungle_earth" not in manifest and (ai_dir / "forest_earth.jpg").exists():
        fe_src = ai_dir / "forest_earth.jpg"
        im = Image.open(fe_src).convert("RGB").resize((SIZE, SIZE), Image.Resampling.LANCZOS)
        arr = _make_seamless(np.asarray(im, dtype=np.float32), margin_frac=0.08).astype(np.uint8)
        norm, rough = height_to_normal_and_roughness(arr, strength=3.8, base_rough=0.90)
        for suffix, data_arr in [("albedo", arr), ("normal", norm), ("roughness", rough)]:
            Image.fromarray(data_arr, "RGB").save(out_dir / f"jungle_earth_{suffix}.png", optimize=True)
        manifest["jungle_earth"] = {"albedo": str(out_dir / "jungle_earth_albedo.png")}
        print("[TexSynth] AI Photo -> jungle_earth fallback mapped from forest_earth")

    # 2. Ensure all core preset PBR trios exist (without overwriting AI-supplied custom versions!)
    for name, fn in SYNTH_PRESETS.items():
        if name in manifest:
            continue
        rgb, n_str, r_base = fn(SIZE)
        norm, rough = height_to_normal_and_roughness(rgb, strength=n_str, base_rough=r_base)
        a_p = out_dir / f"{name}_albedo.png"
        n_p = out_dir / f"{name}_normal.png"
        r_p = out_dir / f"{name}_roughness.png"
        Image.fromarray(rgb, "RGB").save(a_p, optimize=True)
        Image.fromarray(norm, "RGB").save(n_p, optimize=True)
        Image.fromarray(rough, "RGB").save(r_p, optimize=True)
        manifest[name] = {"albedo": str(a_p), "normal": str(n_p), "roughness": str(r_p)}
        print(f"[TexSynth] Synthesized PBR set: {name}")

    return manifest


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    build_all_textures(root / "assets_raw" / "textures_ai", root / "game" / "assets_generated" / "textures")
