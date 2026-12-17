#!/usr/bin/env python3
"""Visual, character, eye-patch, HUD, and map overhaul helpers for Sheru Simulator by X."""

from __future__ import annotations

import math
from typing import Iterable
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def _read_safe(obj):
    try:
        return obj.read()
    except Exception:
        return None


def _get_comp_objs(go) -> list:
    out = []
    for cpptr in getattr(go, "m_Component", []):
        p = getattr(cpptr, "component", cpptr)
        if not p or not getattr(p, "path_id", 0) or not getattr(p, "assets_file", None):
            continue
        cobj = p.assets_file.objects.get(p.path_id)
        if cobj:
            out.append(cobj)
    return out


def _save_tex(obj, new_img: Image.Image) -> None:
    d = obj.read()
    w, h = int(d.m_Width), int(d.m_Height)
    if new_img.size != (w, h):
        new_img = new_img.resize((w, h), Image.Resampling.LANCZOS)
    d.image = new_img.convert("RGBA")
    d.save()


def _rgb_to_hsv_np(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Convert float32 RGB [0..1] (..., 3) to (H [0..360), S [0..1], V [0..1])."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    df = mx - mn

    h = np.zeros_like(mx)
    nz = df > 1e-6
    r_m = nz & (mx == r)
    g_m = nz & (mx == g)
    b_m = nz & (mx == b)
    h[r_m] = (60.0 * ((g[r_m] - b[r_m]) / df[r_m]) + 360.0) % 360.0
    h[g_m] = (60.0 * ((b[g_m] - r[g_m]) / df[g_m]) + 120.0) % 360.0
    h[b_m] = (60.0 * ((r[b_m] - g[b_m]) / df[b_m]) + 240.0) % 360.0

    s = np.where(mx > 1e-6, df / mx, 0.0)
    v = mx
    return h, s, v


def _hsv_to_rgb_np(h: np.ndarray, s: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Convert (H [0..360), S [0..1], V [0..1]) back to float32 RGB [0..1] (..., 3)."""
    h60 = (h % 360.0) / 60.0
    i = np.floor(h60).astype(np.int32) % 6
    f = h60 - np.floor(h60)
    p = v * (1.0 - s)
    q = v * (1.0 - f * s)
    t = v * (1.0 - (1.0 - f) * s)

    r = np.empty_like(v)
    g = np.empty_like(v)
    b = np.empty_like(v)

    for idx, (rr, gg, bb) in enumerate([(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)]):
        m = i == idx
        r[m], g[m], b[m] = rr[m], gg[m], bb[m]

    return np.stack([r, g, b], axis=-1)


def _transform_hsv_masked(
    img: Image.Image,
    mask_fn,
    hue_shift: float = 0.0,
    sat_mul: float = 1.0,
    val_mul: float = 1.0,
    target_hue: float | None = None,
) -> Image.Image:
    arr = np.asarray(img.convert("RGBA"), dtype=np.float32) / 255.0
    rgb, alpha = arr[..., :3], arr[..., 3:]
    h, s, v = _rgb_to_hsv_np(rgb)
    mask = mask_fn(h, s, v)
    if np.any(mask):
        if target_hue is not None:
            h[mask] = target_hue
        else:
            h[mask] = (h[mask] + hue_shift) % 360.0
        s[mask] = np.clip(s[mask] * sat_mul, 0.0, 1.0)
        v[mask] = np.clip(v[mask] * val_mul, 0.0, 1.0)
    new_rgb = _hsv_to_rgb_np(h, s, v)
    out = np.concatenate([new_rgb, alpha], axis=-1)
    return Image.fromarray(np.clip(out * 255.0, 0, 255).astype(np.uint8), "RGBA")


# ---------------------------------------------------------------------------
# 1. Remove Eye Patch ("Sheru King Leather Eye Patch")
# ---------------------------------------------------------------------------
def remove_eyepatches(env, dirty_files: set[str]) -> int:
    removed = 0
    for sname in ("level1", "level2"):
        af = env.file.files.get(sname)
        if not af or not hasattr(af, "objects"):
            continue
        for pid, obj in af.objects.items():
            if obj.type.name != "GameObject":
                continue
            d = _read_safe(obj)
            if not d:
                continue
            nl = (getattr(d, "m_Name", "") or "").lower()
            if "eye patch" in nl or "eyepatch" in nl:
                tt = obj.read_typetree()
                if tt.get("m_IsActive", True):
                    tt["m_IsActive"] = False
                    obj.save_typetree(tt)
                    dirty_files.add(sname)
                    removed += 1
                    print(f"[Overhaul] Disabled {sname} GO pid={pid} ({d.m_Name!r})")
    return removed


# ---------------------------------------------------------------------------
# 2. Character & Clothing Color Overhaul
# ---------------------------------------------------------------------------
def recolor_characters(env, dirty_files: set[str]) -> int:
    changed = 0

    def apply_res_or_sa2(fname: str, pid: int, expected_sub: str, xform_fn) -> None:
        nonlocal changed
        af = env.file.files.get(fname)
        if not af or pid not in af.objects:
            return
        obj = af.objects[pid]
        if obj.type.name != "Texture2D":
            return
        d = _read_safe(obj)
        if not d or expected_sub.lower() not in (d.m_Name or "").lower():
            return
        new_img = xform_fn(d.image)
        _save_tex(obj, new_img)
        dirty_files.add(fname)
        changed += 1
        print(f"[Overhaul] Recolored character texture {fname}[{pid}] ({d.m_Name!r})")

    # Sheru White Gold Suit -> Obsidian Matte Black Jacket/Pants + Metallic Gold Trim (preserve warm lion fur)
    apply_res_or_sa2(
        "resources.assets",
        96,
        "Suit White Gold",
        lambda im: _transform_hsv_masked(
            im,
            lambda h, s, v: (s < 0.18) & (v > 0.42),
            hue_shift=0.0,
            sat_mul=1.1,
            val_mul=0.22,
        ),
    )

    # Sherni Begum (Wife): Red Sari -> Royal Emerald / Peacock Teal (preserve gold zari & white fur)
    def recolor_sherni(im: Image.Image) -> Image.Image:
        out = _transform_hsv_masked(
            im,
            lambda h, s, v: ((h <= 18) | (h >= 335)) & (s > 0.42) & (v > 0.20),
            hue_shift=165.0,
            sat_mul=0.92,
            val_mul=0.88,
        )
        return out

    apply_res_or_sa2("sharedassets2.assets", 824, "tripo_rgb_4ed1a9c0", recolor_sherni)
    apply_res_or_sa2("sharedassets2.assets", 499, "portrait_wife", recolor_sherni)

    # Chhotu Sheru: shift dark-brown boots/accessories to Royal Indigo-Cobalt while keeping cream lion fur crisp
    apply_res_or_sa2(
        "sharedassets2.assets",
        740,
        "white_lion_3d_model_basecolor",
        lambda im: _transform_hsv_masked(
            im,
            lambda h, s, v: (h >= 12) & (h <= 45) & (s > 0.22) & (v < 0.58),
            hue_shift=195.0,
            sat_mul=1.25,
            val_mul=1.05,
        ),
    )

    # Tiger Boss Mask: Dark Crimson brocade jacket -> Royal Midnight Navy (preserve orange tiger fur)
    apply_res_or_sa2(
        "resources.assets",
        167,
        "tripo_node_1520dd88",
        lambda im: _transform_hsv_masked(
            im,
            lambda h, s, v: ((h <= 16) | (h >= 330)) & (s > 0.45) & (v < 0.62),
            hue_shift=215.0,
            sat_mul=0.95,
            val_mul=0.95,
        ),
    )

    # Gorilla Guard: Red tie/cuffs -> Gold, charcoal coat slightly navy-tinted
    apply_res_or_sa2(
        "resources.assets",
        197,
        "tripo_node_33cd4da4",
        lambda im: _transform_hsv_masked(
            im,
            lambda h, s, v: ((h <= 15) | (h >= 340)) & (s > 0.60),
            target_hue=44.0,
            sat_mul=0.95,
            val_mul=1.05,
        ),
    )

    # Giraffe Star Mask: Vivid Blue suit -> Royal Crimson/Burgundy (preserve golden giraffe spots)
    apply_res_or_sa2(
        "resources.assets",
        82,
        "tripo_node_ed4ebffb",
        lambda im: _transform_hsv_masked(
            im,
            lambda h, s, v: (h >= 190) & (h <= 250) & (s > 0.45),
            hue_shift=145.0,
            sat_mul=0.88,
            val_mul=0.86,
        ),
    )

    # Enemy Tactical Armor: Green -> Deep Spec-Ops Cobalt Blue
    apply_res_or_sa2(
        "resources.assets",
        122,
        "Texture_Enemy",
        lambda im: _transform_hsv_masked(
            im,
            lambda h, s, v: (h >= 85) & (h <= 170) & (s > 0.25),
            hue_shift=115.0,
            sat_mul=0.95,
            val_mul=0.92,
        ),
    )

    # Civilian Pedestrians (Character tex): Shift clothing colors while skipping warm human skin tones
    apply_res_or_sa2(
        "sharedassets2.assets",
        476,
        "Character tex",
        lambda im: _transform_hsv_masked(
            im,
            lambda h, s, v: ((h > 42) | (h < 8)) & (s > 0.24) & (v > 0.16),
            hue_shift=95.0,
            sat_mul=1.05,
            val_mul=0.98,
        ),
    )

    return changed


# ---------------------------------------------------------------------------
# 3. Gameplay HUD Buttons & Joystick Redesign (Obsidian Glass + Neon Gold)
# ---------------------------------------------------------------------------
def _make_octagon_points(cx: float, cy: float, r: float, chamfer: float = 0.34) -> list[tuple[float, float]]:
    d = r * (1.0 - chamfer)
    return [
        (cx - d, cy - r),
        (cx + d, cy - r),
        (cx + r, cy - d),
        (cx + r, cy + d),
        (cx + d, cy + r),
        (cx - d, cy + r),
        (cx - r, cy + d),
        (cx - r, cy - d),
    ]


def _make_tactical_badge(w: int, h: int, selected: bool = False, is_octagon: bool = True) -> Image.Image:
    # Supersample 2x for crisp anti-aliased edges
    sw, sh = w * 2, h * 2
    img = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    cx, cy = sw / 2.0, sh / 2.0
    m = min(sw, sh) * 0.45

    fill_col = (26, 20, 12, 228) if selected else (14, 18, 28, 215)
    rim_col = (255, 215, 78, 255) if selected else (218, 168, 54, 240)
    inner_rim = (255, 242, 175, 160) if selected else (90, 110, 145, 125)

    if is_octagon:
        outer = _make_octagon_points(cx, cy, m, chamfer=0.33)
        inner = _make_octagon_points(cx, cy, m * 0.87, chamfer=0.33)
        draw.polygon(outer, fill=fill_col, outline=rim_col)
        draw.line(outer + [outer[0]], fill=rim_col, width=max(3, int(min(sw, sh) * 0.032)))
        draw.line(inner + [inner[0]], fill=inner_rim, width=max(2, int(min(sw, sh) * 0.014)))
    else:
        pad = int(min(sw, sh) * 0.06)
        rad = int(min(sw, sh) * 0.24)
        draw.rounded_rectangle([pad, pad, sw - pad, sh - pad], radius=rad, fill=fill_col, outline=rim_col, width=max(3, int(min(sw, sh) * 0.03)))
        ipad = int(min(sw, sh) * 0.12)
        draw.rounded_rectangle([ipad, ipad, sw - ipad, sh - ipad], radius=int(rad * 0.78), outline=inner_rim, width=max(2, int(min(sw, sh) * 0.012)))

    # Subtle top-half glass sheen
    sheen = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sheen)
    sd.ellipse([cx - m * 0.75, cy - m * 0.95, cx + m * 0.75, cy + m * 0.05], fill=(255, 255, 255, 24))
    img = Image.alpha_composite(img, sheen)
    return img.resize((w, h), Image.Resampling.LANCZOS)


def _extract_center_icon(orig: Image.Image) -> Image.Image:
    """Extract the central icon out of legacy grey circular HUD buttons."""
    rgba = orig.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.float32)
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = (w - 1) / 2.0, (h - 1) / 2.0
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    max_r = min(w, h) * 0.388

    r, g, b, a = arr[..., 0], arr[..., 1], arr[..., 2], arr[..., 3]
    # Foreground pixels inside inner circle: bright white (>210), dark vehicle interior (<80), or colorful (saturation > 30)
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    chroma = mx - mn
    lum = 0.299 * r + 0.587 * g + 0.114 * b

    # Detect background grey around median of annulus 0.30..0.37
    ring = (dist > min(w, h) * 0.28) & (dist < max_r) & (a > 128)
    bg_lum = float(np.median(lum[ring])) if np.any(ring) else 150.0

    is_icon = (dist <= max_r) & (a > 40) & ((np.abs(lum - bg_lum) > 28) | (chroma > 26))
    # Smooth icon alpha softly
    icon_arr = arr.copy()
    icon_arr[~is_icon, 3] = 0.0
    # Boost white icon brightness cleanly
    white_parts = is_icon & (lum > bg_lum + 30) & (chroma < 30)
    icon_arr[white_parts, 0] = 252
    icon_arr[white_parts, 1] = 248
    icon_arr[white_parts, 2] = 235
    icon_arr[white_parts, 3] = np.clip((lum[white_parts] - (bg_lum + 22)) * 5.0, 0, 255)
    return Image.fromarray(icon_arr.astype(np.uint8), "RGBA")


def _make_joystick_pad(w: int, h: int) -> Image.Image:
    sw, sh = w * 2, h * 2
    img = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    cx, cy = sw / 2.0, sh / 2.0
    m = min(sw, sh) * 0.46

    outer = _make_octagon_points(cx, cy, m, chamfer=0.29)
    inner = _make_octagon_points(cx, cy, m * 0.86, chamfer=0.29)
    draw.polygon(outer, fill=(12, 16, 26, 200))
    draw.line(outer + [outer[0]], fill=(224, 172, 56, 235), width=max(4, int(min(sw, sh) * 0.025)))
    draw.line(inner + [inner[0]], fill=(100, 130, 175, 95), width=max(2, int(min(sw, sh) * 0.01)))

    # Crisp gold cardinal arrows
    arm = m * 0.68
    tri = m * 0.09
    gold = (245, 198, 78, 220)
    draw.polygon([(cx, cy - arm - tri), (cx - tri, cy - arm + tri), (cx + tri, cy - arm + tri)], fill=gold)
    draw.polygon([(cx, cy + arm + tri), (cx - tri, cy + arm - tri), (cx + tri, cy + arm - tri)], fill=gold)
    draw.polygon([(cx - arm - tri, cy), (cx - arm + tri, cy - tri), (cx - arm + tri, cy + tri)], fill=gold)
    draw.polygon([(cx + arm + tri, cy), (cx + arm - tri, cy - tri), (cx + arm - tri, cy + tri)], fill=gold)

    return img.resize((w, h), Image.Resampling.LANCZOS)


def _make_joystick_knob(w: int, h: int) -> Image.Image:
    sw, sh = w * 2, h * 2
    img = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    cx, cy = sw / 2.0, sh / 2.0
    m = min(sw, sh) * 0.44

    outer = _make_octagon_points(cx, cy, m, chamfer=0.29)
    mid = _make_octagon_points(cx, cy, m * 0.72, chamfer=0.29)
    draw.polygon(outer, fill=(24, 30, 44, 245))
    draw.line(outer + [outer[0]], fill=(245, 196, 75, 255), width=max(3, int(min(sw, sh) * 0.04)))
    draw.polygon(mid, fill=(42, 50, 68, 255))
    r_dot = max(4, int(m * 0.28))
    draw.ellipse([cx - r_dot, cy - r_dot, cx + r_dot, cy + r_dot], fill=(255, 210, 82, 240))
    return img.resize((w, h), Image.Resampling.LANCZOS)


def _make_map_frame(w: int, h: int, is_border: bool) -> Image.Image:
    sw, sh = w * 2, h * 2
    img = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    cx, cy = sw / 2.0, sh / 2.0
    m = min(sw, sh) * 0.46
    pts = _make_octagon_points(cx, cy, m, chamfer=0.24)
    if is_border:
        draw.line(pts + [pts[0]], fill=(228, 176, 60, 255), width=max(6, int(min(sw, sh) * 0.036)))
        inner = _make_octagon_points(cx, cy, m * 0.91, chamfer=0.24)
        draw.line(inner + [inner[0]], fill=(20, 26, 38, 235), width=max(4, int(min(sw, sh) * 0.022)))
        # Compass ticks
        t = m * 0.06
        draw.polygon([(cx, cy - m - t), (cx - t, cy - m + t), (cx + t, cy - m + t)], fill=(255, 224, 115, 255))
    else:
        draw.polygon(pts, fill=(255, 255, 255, 255))
    return img.resize((w, h), Image.Resampling.LANCZOS)


def _restyle_panel_preserving_alpha(orig: Image.Image, selected: bool = False) -> Image.Image:
    """Restyle non-circular button panels (e.g., vehicle steering trapezoids) while preserving exact alpha silhouette."""
    rgba = orig.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.float32)
    h, w, _ = arr.shape
    a = arr[..., 3]
    lum = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]

    out = np.zeros_like(arr)
    # Bright white/cyan rim in original -> Neon Gold rim
    rim = (a > 60) & (lum > 185)
    body = (a > 20) & ~rim

    if selected:
        out[body, :3] = [32, 24, 14]
        out[rim, :3] = [255, 222, 92]
    else:
        out[body, :3] = [14, 18, 28]
        out[rim, :3] = [218, 168, 54]
    out[..., 3] = a
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")


def redesign_hud_and_joystick(env, dirty_files: set[str]) -> int:
    changed = 0

    def update_tex(af, fname: str, pid: int, builder_fn):
        nonlocal changed
        obj = af.objects.get(pid)
        if not obj or obj.type.name != "Texture2D":
            return
        d = _read_safe(obj)
        if not d:
            return
        w, h = int(d.m_Width), int(d.m_Height)
        new_img = builder_fn(d.image, w, h)
        _save_tex(obj, new_img)
        dirty_files.add(fname)
        changed += 1
        print(f"[Overhaul] Redesigned HUD {fname}[{pid}] ({d.m_Name!r}, {w}x{h})")

    res = env.file.files.get("resources.assets")
    if res:
        update_tex(res, "resources.assets", 231, lambda im, w, h: _make_tactical_badge(w, h, selected=False, is_octagon=True))
        update_tex(res, "resources.assets", 129, lambda im, w, h: _make_joystick_pad(w, h))
        update_tex(res, "resources.assets", 236, lambda im, w, h: _make_joystick_knob(w, h))
        update_tex(res, "resources.assets", 260, lambda im, w, h: Image.alpha_composite(_make_tactical_badge(w, h, selected=False, is_octagon=True), _extract_center_icon(im)))

    sa2 = env.file.files.get("sharedassets2.assets")
    if sa2:
        # Joystick pads & thumbsticks
        for pid in (851, 927):
            update_tex(sa2, "sharedassets2.assets", pid, lambda im, w, h: _make_joystick_pad(w, h))
        for pid in (885, 939):
            update_tex(sa2, "sharedassets2.assets", pid, lambda im, w, h: _make_joystick_knob(w, h))

        # Empty button base
        update_tex(sa2, "sharedassets2.assets", 961, lambda im, w, h: _make_tactical_badge(w, h, selected=False, is_octagon=True))

        # Circular action buttons with centered icons -> extract icon onto tactical octagon badge
        unselect_pids = (
            776,  # jump
            685,  # run
            816,  # pickup btn
            889,  # throw btn
            903,  # talk_button
            923,  # fly_car_button
            535,  # Car Jump Button
            445,  # bike wheelie btn
            926,  # cycle bell btn
            433,  # tank btn
            549,  # tank unselect btn
            681,  # setting btn
            635,  # camera btn
        )
        select_pids = (
            481,  # bike wheelie select btn
            864,  # cycle bell select btn
            958,  # tank select btn
        )
        for pid in unselect_pids:
            update_tex(
                sa2,
                "sharedassets2.assets",
                pid,
                lambda im, w, h: Image.alpha_composite(
                    _make_tactical_badge(w, h, selected=False, is_octagon=True),
                    _extract_center_icon(im),
                ),
            )
        for pid in select_pids:
            update_tex(
                sa2,
                "sharedassets2.assets",
                pid,
                lambda im, w, h: Image.alpha_composite(
                    _make_tactical_badge(w, h, selected=True, is_octagon=True),
                    _extract_center_icon(im),
                ),
            )

        # Vehicle steering trapezoid panels -> preserve exact alpha geometry, restyle obsidian + gold
        for pid in (784, 486, 590, 713):
            update_tex(sa2, "sharedassets2.assets", pid, lambda im, w, h: _restyle_panel_preserving_alpha(im, selected=False))
        for pid in (519, 642):
            update_tex(sa2, "sharedassets2.assets", pid, lambda im, w, h: _restyle_panel_preserving_alpha(im, selected=True))

        # Punch select (lime -> vibrant neon gold) & unselect
        for pid in (573, 613):
            update_tex(
                sa2,
                "sharedassets2.assets",
                pid,
                lambda im, w, h: _transform_hsv_masked(
                    im, lambda H, S, V: S > 0.25, target_hue=44.0, sat_mul=1.0, val_mul=1.05
                ),
            )

        # Minimap shape & compass border
        update_tex(sa2, "sharedassets2.assets", 493, lambda im, w, h: _make_map_frame(w, h, is_border=False))
        update_tex(sa2, "sharedassets2.assets", 764, lambda im, w, h: _make_map_frame(w, h, is_border=True))

    return changed


# ---------------------------------------------------------------------------
# 4. Safe Map & Building Visual + Non-Road-Blocking Layout Overhaul
# ---------------------------------------------------------------------------
def recolor_map_and_buildings(env, dirty_files: set[str]) -> int:
    changed = 0
    sa2 = env.file.files.get("sharedassets2.assets")
    if not sa2:
        return 0

    # Curated palette shifts per architectural atlas (keeps walls/bricks natural while giving a new Sunset Vice city vibe)
    rules: dict[int, tuple[str, object]] = {
        # 001.city_modern: Generic blue glass -> Emerald-Teal & Bronze-Gold glass
        703: ("001.city_modern", lambda im: _transform_hsv_masked(im, lambda h, s, v: (h >= 180) & (h <= 250) & (s > 0.28), hue_shift=-42.0, sat_mul=0.82, val_mul=0.96)),
        # 01.city_classical: Shift red/green/ochre stone accents subtly
        912: ("01.city_classical", lambda im: _transform_hsv_masked(im, lambda h, s, v: s > 0.26, hue_shift=28.0, sat_mul=0.92, val_mul=1.02)),
        # buildings-atlas-2-texture: garish mint-green / sky-blue facades -> warm sandstone & slate-teal
        625: ("buildings-atlas-2-texture", lambda im: _transform_hsv_masked(im, lambda h, s, v: (h >= 95) & (h <= 245) & (s > 0.25), hue_shift=135.0, sat_mul=0.72, val_mul=0.94)),
        # building-atlas-3-texture: pink/orange/blue downtown stores -> cool teal & copper
        758: ("building-atlas-3-texture", lambda im: _transform_hsv_masked(im, lambda h, s, v: s > 0.28, hue_shift=48.0, sat_mul=0.90, val_mul=0.98)),
        # Buildings & Buildings A & building texture
        520: ("Buildings", lambda im: _transform_hsv_masked(im, lambda h, s, v: s > 0.22, hue_shift=40.0, sat_mul=0.95, val_mul=0.98)),
        606: ("Buildings A", lambda im: _transform_hsv_masked(im, lambda h, s, v: s > 0.20, hue_shift=35.0, sat_mul=0.95, val_mul=0.96)),
        822: ("building texture", lambda im: _transform_hsv_masked(im, lambda h, s, v: s > 0.22, hue_shift=55.0, sat_mul=0.90, val_mul=0.98)),
        # SkyScrapers & Emissions
        855: ("SkyScrapers", lambda im: _transform_hsv_masked(im, lambda h, s, v: s > 0.16, hue_shift=35.0, sat_mul=1.10, val_mul=0.95)),
        624: ("SkyScrapers Emissions", lambda im: _transform_hsv_masked(im, lambda h, s, v: v > 0.18, target_hue=40.0, sat_mul=1.15, val_mul=1.10)),
        # Shops, House, Airport, Fuel Stations, Industrial
        460: ("shop-texture", lambda im: _transform_hsv_masked(im, lambda h, s, v: s > 0.30, hue_shift=140.0, sat_mul=0.88, val_mul=0.96)),
        833: ("beach shope copy", lambda im: _transform_hsv_masked(im, lambda h, s, v: s > 0.28, hue_shift=110.0, sat_mul=0.92, val_mul=0.98)),
        900: ("house 1", lambda im: _transform_hsv_masked(im, lambda h, s, v: s > 0.24, hue_shift=155.0, sat_mul=0.85, val_mul=0.98)),
        463: ("airport building", lambda im: _transform_hsv_masked(im, lambda h, s, v: s > 0.22, hue_shift=165.0, sat_mul=0.90, val_mul=0.98)),
        818: ("airport atls", lambda im: _transform_hsv_masked(im, lambda h, s, v: s > 0.22, hue_shift=165.0, sat_mul=0.90, val_mul=0.98)),
        895: ("Atlas-01-Fuel-Station", lambda im: _transform_hsv_masked(im, lambda h, s, v: s > 0.28, hue_shift=180.0, sat_mul=0.92, val_mul=0.98)),
        474: ("Atlas-02-Fuel-Station", lambda im: _transform_hsv_masked(im, lambda h, s, v: s > 0.28, hue_shift=180.0, sat_mul=0.92, val_mul=0.98)),
        647: ("city_industrial", lambda im: _transform_hsv_masked(im, lambda h, s, v: s > 0.24, hue_shift=120.0, sat_mul=0.90, val_mul=0.96)),
        528: ("city_props", lambda im: _transform_hsv_masked(im, lambda h, s, v: s > 0.28, hue_shift=70.0, sat_mul=0.95, val_mul=0.98)),
        638: ("city_props_b", lambda im: _transform_hsv_masked(im, lambda h, s, v: s > 0.28, hue_shift=70.0, sat_mul=0.95, val_mul=0.98)),
        # Fresh darker asphalt look on roads (preserves white/yellow markings cleanly)
        964: ("road 4 PSD", lambda im: _transform_hsv_masked(im, lambda h, s, v: (s < 0.20) & (v < 0.65), hue_shift=0.0, sat_mul=1.0, val_mul=0.82)),
    }

    for pid, (expected_name, xform) in rules.items():
        obj = sa2.objects.get(pid)
        if not obj or obj.type.name != "Texture2D":
            continue
        d = _read_safe(obj)
        if not d or expected_name.lower() not in (d.m_Name or "").lower():
            continue
        _save_tex(obj, xform(d.image))
        dirty_files.add("sharedassets2.assets")
        changed += 1
        print(f"[Overhaul] Recolored map/building texture sharedassets2[{pid}] ({d.m_Name!r})")

    return changed


def _world_xz(tf_pid: int, tfs: dict, cache: dict[int, tuple[float, float, float]]) -> tuple[float, float, float]:
    if tf_pid in cache:
        return cache[tf_pid]
    tf = tfs.get(tf_pid)
    if not tf:
        return (0.0, 0.0, 0.0)
    lp = tf.m_LocalPosition
    par = getattr(getattr(tf, "m_Father", None), "path_id", 0)
    if not par:
        cache[tf_pid] = (lp.x, lp.y, lp.z)
        return cache[tf_pid]
    # Simplified parent translation check (sufficient for distance filter around safe anchors)
    px, py, pz = _world_xz(par, tfs, cache)
    cache[tf_pid] = (px + lp.x, py + lp.y, pz + lp.z)
    return cache[tf_pid]


def safe_swap_buildings_and_landmarks(env, dirty_files: set[str]) -> int:
    """Safely swap/relocate only verified non-static-batched buildings of matching footprint & sky landmarks."""
    af = env.file.files.get("level2")
    if not af or not hasattr(af, "objects"):
        return 0

    gos, tfs, tf_children = {}, {}, {}
    for pid, obj in af.objects.items():
        if obj.type.name == "GameObject":
            d = _read_safe(obj)
            if d:
                gos[pid] = d
        elif obj.type.name in ("Transform", "RectTransform"):
            d = _read_safe(obj)
            if d:
                tfs[pid] = d

    go_to_tf = {}
    for tpid, tf in tfs.items():
        gpid = getattr(getattr(tf, "m_GameObject", None), "path_id", 0)
        if gpid:
            go_to_tf[gpid] = tpid
        par = getattr(getattr(tf, "m_Father", None), "path_id", 0)
        if par:
            tf_children.setdefault(par, []).append(tpid)

    # Collect protected coordinates (House Centre, Mission triggers, Spawn positions)
    wcache: dict[int, tuple[float, float, float]] = {}
    protected_xz: list[tuple[float, float]] = []
    for gpid, go in gos.items():
        n = go.m_Name or ""
        if n in ("House Centre", "Mission01Pickup", "Mission02Pickup") or n.endswith("_SP"):
            tpid = go_to_tf.get(gpid)
            if tpid:
                wx, _, wz = _world_xz(tpid, tfs, wcache)
                protected_xz.append((wx, wz))

    def is_far_from_anchors(tpid: int, min_dist: float = 45.0) -> bool:
        wx, _, wz = _world_xz(tpid, tfs, wcache)
        for ax, az in protected_xz:
            if math.hypot(wx - ax, wz - az) < min_dist:
                return False
        return True

    def is_subtree_non_static(tpid: int) -> bool:
        stack = [tpid]
        while stack:
            cur = stack.pop()
            tf = tfs.get(cur)
            if not tf:
                continue
            gpid = getattr(getattr(tf, "m_GameObject", None), "path_id", 0)
            go = gos.get(gpid)
            if go:
                for cobj in _get_comp_objs(go):
                    if cobj.type.name == "MeshRenderer":
                        cd = _read_safe(cobj)
                        sb = getattr(cd, "m_StaticBatchInfo", None) if cd else None
                        if sb and getattr(sb, "subMeshCount", 0) > 0:
                            return False
            stack.extend(tf_children.get(cur, []))
        return True

    def mesh_footprint(tpid: int) -> tuple[float, float] | None:
        tf = tfs.get(tpid)
        if not tf:
            return None
        gpid = getattr(getattr(tf, "m_GameObject", None), "path_id", 0)
        go = gos.get(gpid)
        if not go:
            return None
        for cobj in _get_comp_objs(go):
            if cobj.type.name == "MeshFilter":
                mf = _read_safe(cobj)
                mp = getattr(mf, "m_Mesh", None) if mf else None
                mobj = mp.assets_file.objects.get(mp.path_id) if (mp and mp.path_id and mp.assets_file) else None
                md = _read_safe(mobj) if mobj else None
                aabb = getattr(md, "m_LocalAABB", None) if md else None
                ext = getattr(aabb, "m_Extent", None) if aabb else None
                ctr = getattr(aabb, "m_Center", None) if aabb else None
                if ext and ctr:
                    sc = tf.m_LocalScale
                    if abs(ctr.x * sc.x) > 3.0 or abs(ctr.z * sc.z) > 3.0:
                        return None
                    return (abs(ext.x * sc.x) * 2.0, abs(ext.z * sc.z) * 2.0)
        return None

    # Find individual direct-child buildings inside major building containers
    target_groups = {"buildings", "buildings 2", "buildings (1)", "buildings atlas 2", "shops", "shops (1)"}
    candidates = []
    for gpid, go in gos.items():
        if (go.m_Name or "").lower() in target_groups:
            gtf = go_to_tf.get(gpid)
            if not gtf:
                continue
            for c_tf in tf_children.get(gtf, []):
                if not tf_children.get(c_tf) and is_subtree_non_static(c_tf) and is_far_from_anchors(c_tf, 50.0):
                    fp = mesh_footprint(c_tf)
                    if fp and 4.0 <= fp[0] <= 75.0 and 4.0 <= fp[1] <= 75.0:
                        candidates.append((c_tf, fp))

    swapped = 0
    used = set()
    # Swap pairs of buildings with matching parent & very similar footprint (<=20% difference) so roads are never overlapped
    for i in range(len(candidates)):
        tf_a, (wa, da) = candidates[i]
        if tf_a in used:
            continue
        par_a = tfs[tf_a].m_Father.path_id
        best_j = None
        for j in range(i + 1, len(candidates)):
            tf_b, (wb, db) = candidates[j]
            if tf_b in used or tfs[tf_b].m_Father.path_id != par_a:
                continue
            pos_a, pos_b = tfs[tf_a].m_LocalPosition, tfs[tf_b].m_LocalPosition
            dist = math.hypot(pos_a.x - pos_b.x, pos_a.z - pos_b.z)
            if dist < 15.0:
                continue
            if abs(wa - wb) <= 0.20 * max(wa, wb) and abs(da - db) <= 0.20 * max(da, db):
                best_j = j
                break
        if best_j is not None:
            tf_b, _ = candidates[best_j]
            used.add(tf_a)
            used.add(tf_b)
            ta_tt = af.objects[tf_a].read_typetree()
            tb_tt = af.objects[tf_b].read_typetree()
            ta_pos = dict(ta_tt["m_LocalPosition"])
            tb_pos = dict(tb_tt["m_LocalPosition"])
            ta_tt["m_LocalPosition"] = tb_pos
            tb_tt["m_LocalPosition"] = ta_pos
            af.objects[tf_a].save_typetree(ta_tt)
            af.objects[tf_b].save_typetree(tb_tt)
            dirty_files.add("level2")
            swapped += 1
            ga = gos[tfs[tf_a].m_GameObject.path_id].m_Name
            gb = gos[tfs[tf_b].m_GameObject.path_id].m_Name
            print(f"[Overhaul] Safe building swap: {ga!r} <-> {gb!r}")
            if swapped >= 12:
                break

    # Also relocate high sky Airship (go=6196) to give skyline a fresh landmark position
    if 6196 in go_to_tf:
        air_tf = go_to_tf[6196]
        if is_subtree_non_static(air_tf):
            att = af.objects[air_tf].read_typetree()
            att["m_LocalPosition"] = {"x": 145.0, "y": 152.0, "z": 210.0}
            af.objects[air_tf].save_typetree(att)
            dirty_files.add("level2")
            swapped += 1
            print("[Overhaul] Relocated sky Airship landmark -> (145, 152, 210)")

    return swapped
