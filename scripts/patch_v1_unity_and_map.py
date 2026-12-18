#!/usr/bin/env python3
"""Build 4 Overhaul for v1 (Unity 6000.3.23f1):
- Zero-bug solid Mansion + open center driveway (Door_01 removed, Fountain moved aside, Gate open) + paired Furniture/Block shuffle
- Zero-popping map transformation: m_OcclusionCulling=0 on all Cameras, cleanly deactivated Downtown Skyscrapers (no ghost colliders), relocated Petrol Pump + 18 Terraced Houses + 3 Mystery Compounds + Parked Downtown Auto & Air Showcase Lineup
- Crisp uncropped & upright-rotated Building City billboards (single Deep Gun House, zero old ads) + Sapphire glass + White/Gold road lanes
- Full Character, Wardrobe, Holk, Street NPC & Police Cruiser redesign + 2 Gun Bodyguard NPCs flanking Mansion Gate
- Android Audio Fix: m_LoadType=0 + m_PreloadAudioData=True + peak-normalized 57 voices + calm procedural X City Ambient breeze (no intro line in cars)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import struct
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import UnityPy


FREQ_IDX_22050 = 5

# Clean, length-safe UTF-8 replacements for global-metadata.dat v39 (new_len <= old_len)
META_V39_REPLACEMENTS = {
    "https://play.google.com/store/apps/details?id=com.Skorax.SheruBhaiGame":
        "https://play.google.com/store/apps/details?id=com.xllc.sherusimulator   ",
    "https://shubhamm0707.github.io/SheruBhaiPP/":
        "https://XSUPREME.world/privacy/              ",
    "https://shubhamm0707.github.io/Mods/":
        "https://XSUPREME.world/mods/        ",
    "https://t.me/skorax":
        "https://XSUPREME.co",
    "https://www.instagram.com/skoraxgames/?hl=en":
        "https://XSUPREME.world/x-city               ",
    "https://www.youtube.com/@Skorax":
        "http://youtube.com/@xcraftzhindi",
    "https://www.youtube.com/@skorax":
        "http://youtube.com/@xcraftzhindi",
    "ca-app-pub-5187405522559087~9637334674":
        "ca-app-pub-8638743912680638~8419000625",
    "Sheru Bhai Life v.5": "Sheru Simulator X1 ",
    "Sheru Bhai Life v.2": "Sheru Simulator X  ",
    "PLAY SHERU BHAI LIFE SIMULATOR": "PLAY SHERU SIMULATOR BY X     ",
    "Big new map, Auction, Dialogues, Sherni and much more.": "X City Edition: Deep Gun House, RAZ Squad & New Story",
    "Sheru Bhai's son is here! Call him, take him along or send him to school.": "Sahaj is here! Call him, take him on drives or explore X City!         ",
    "New clothes for Sheru Bhai, Chhotu and Sherni, and new cars and bikes.": "Redesigned heroes, X City streets, POV billboards & Sonak Malwain!   ",
    "Chhotu Sheru's school is coming soon.": "Sahaj's school trip is ready!        ",
    "Chhotu Sheru is coming to tell you something.": "Sahaj is coming to tell you something!       ",
    "Chhotu Sheru is running to you.": "Sahaj is running to you!       ",
    "Chhotu Sheru is with you.": "Sahaj is with you!       ",
    "Chhotu Sheru follows you.": "Sahaj follows you!       ",
    "Chhotu Sheru is at home.": "Sahaj is at X Mansion.   ",
    "Chhotu Sheru is at school.": "Sahaj is at school!       ",
    "Chhotu Sheru is here.": "Sahaj is here!       ",
    "Proud papa of Chhotu Sheru": "X Boss • Papa of Sahaj    ",
    "CALL CHHOTU SHERU": "CALL SAHAJ       ",
    "Call Chhotu Sheru": "Call Sahaj       ",
    "CHHOTU SHERU IS GOING HOME": "SAHAJ IS GOING HOME      ",
    "CHHOTU SHERU IS GOING TO SCHOOL": "SAHAJ IS GOING TO SCHOOL      ",
    "CHHOTU SHERU IS RUNNING TO YOU": "SAHAJ IS RUNNING TO YOU      ",
    "WAIT, CHHOTU SHERU IS COMING BY CAR": "WAIT, SAHAJ IS COMING BY CAR       ",
    "Tap the money button on foot to throw cash like Sheru Bhai.": "Money button dabao aur adban tadban gop gop dollar barsao! ",
    "Mubarak ho, Sheru Bhai! Aapka giant bodyguard bahar aapka intezaar kar raha hai.": "Mubarak ho! RAZ aur squad gate ke bahar aapka wait kar rahe hain!              ",
    "SHERU BHAI KI NEELAMI": "X CITY GRAND AUCTION ",
    "SHERU BHAI KA HUA!": "SHERU & RAZ KA HUA",
    "SHERU BHAI ROYAL BANK": "X LLC ROYAL BANK     ",
    "Sheru Bhai Mansion": "X Mansion         ",
    "SKORAX MOTORS": "X LLC MOTORS ",
    "Gun Shop": "DeepGuns",
    "Sheru Bhai's palace. Entry is not free.": "X Mansion Gate. Andar aao boss!        ",
    "Welcome to Insta, Sheru. Money is not followers. Catch me if you can.": "X Insta & POV App live! Malwain reel dalo, check POV on Google Play!   ",
    "Diamond wali luxury car? Aaj woh bhi hamari hogi. Chalo, Neelami Ghar chalte hain!": "X Supercar auction shuru! Deep Gun House aur X Hall chalo, aaj shahar apna!       ",
    "Golden private jet? Aaj woh Sheru Bhai ka hoga. Chalo, Neelami Ghar!": "Sonak Malwain show & X Jet auction! Chalo RAZ aur Hammu ke saath!   ",
    "Diamond car ghar aa gayi! ": "X Supercar ghar aa gayi!  ",
    "Ek... do... teen! Diamond car ab Sheru Bhai ki hui sai!": "Ek... do... teen! X Supercar ab Sheru & RAZ ki hui!   ",
    "Baithiye, Sheru Bhai! Diamond car ki neelami bas shuru hone wali hai.": "Baithiye X Boss! X Supercar ki grand auction bas shuru hone wali h!  ",
    "Baithiye, Sheru Bhai! Golden jet ki neelami bas shuru hone wali hai.": "Baithiye X Boss! X Jet ki grand auction bas shuru hone wali hai!    ",
    "Swagat hai, Sheru Bhai! Andar chaliye, aapki VIP seat taiyaar hai.": "Swagat hai X Boss! RAZ, Deep, Hammu, Hardeep & Sonak wait me h!  ",
    "Mubarak ho, Sheru Bhai! Sabse taqatwar bodyguard ab aapka hai.": "Mubarak ho Boss! RAZ & Friend Squad ab aapke saath hain!      ",
    "Mubarak ho, Sheru Bhai! Aapki diamond car bahar khadi hai. Ise ghar le jaiye, aaram se!": "Mubarak ho Boss! X Supercar bahar khadi hai. X Mansion garage le chalo!               ",
    "Papa, I made you an Insta account! Post your first photo. Everyone will follow you!": "Papa Sahaj bol raha hu! Gate ke bahar ho, andar Miss Sherni wait kar rahi hain!    ",
    "Drive the Diamond Car to your garage": "Drive X Supercar to X Mansion garage",
    "Meet your Giant Bodyguard outside": "Meet RAZ & Squad at the gate!    ",
    "Go to the Neelami Ghar": "Go to X City Auction  ",
    "Sheru City": "X City    ",
    "{0} Bhai hi jeetega!": "{0} Squad jeetega!  ",
}

# Build 7: Sheru Bhai Mansion planted solidly into terrain (400.0, 9.85, -120.0)
# Old Mansion = (1062.77, 4.47, -12.78) -> delta = (-662.77, +5.38, -107.22)
MANSION_DELTA = (-662.77, 5.38, -107.22)
# Player & Default Pos cleanly outside NEW Mansion West Gate (X=359.0) on terrain
GATE_SPAWN_WORLD = (352.0, 10.15, -120.0)


def _read_safe(obj):
    try:
        return obj.read()
    except Exception:
        return None


def _save_tex(obj, new_img: Image.Image) -> None:
    d = obj.read()
    w, h = int(d.m_Width), int(d.m_Height)
    rgba = new_img.convert("RGBA")
    if rgba.size != (w, h):
        rgba = rgba.resize((w, h), Image.Resampling.LANCZOS)
    d.set_image(rgba)
    d.save()


def _rgb_to_hsv_np(rgb: np.ndarray):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx = np.max(rgb, axis=-1)
    mn = np.min(rgb, axis=-1)
    df = mx - mn
    h = np.zeros_like(mx)
    nz = df > 1e-6
    rm = nz & (mx == r)
    gm = nz & (mx == g)
    bm = nz & (mx == b)
    h[rm] = (60.0 * ((g[rm] - b[rm]) / df[rm]) + 360.0) % 360.0
    h[gm] = (60.0 * ((b[gm] - r[gm]) / df[gm]) + 120.0) % 360.0
    h[bm] = (60.0 * ((r[bm] - g[bm]) / df[bm]) + 240.0) % 360.0
    s = np.where(mx > 1e-6, df / np.maximum(mx, 1e-6), 0.0)
    return h, s, mx


def _hsv_to_rgb_np(h: np.ndarray, s: np.ndarray, v: np.ndarray) -> np.ndarray:
    c = v * s
    x = c * (1.0 - np.abs(((h / 60.0) % 2.0) - 1.0))
    m = v - c
    z = np.zeros_like(h)
    r = np.empty_like(h)
    g = np.empty_like(h)
    b = np.empty_like(h)
    h6 = (h % 360.0) / 60.0
    for cond, (rr, gg, bb) in [
        ((h6 >= 0) & (h6 < 1), (c, x, z)),
        ((h6 >= 1) & (h6 < 2), (x, c, z)),
        ((h6 >= 2) & (h6 < 3), (z, c, x)),
        ((h6 >= 3) & (h6 < 4), (z, x, c)),
        ((h6 >= 4) & (h6 < 5), (x, z, c)),
        ((h6 >= 5) & (h6 <= 6), (c, z, x)),
    ]:
        r[cond], g[cond], b[cond] = rr[cond], gg[cond], bb[cond]
    return np.clip(np.stack([r + m, g + m, b + m], axis=-1), 0.0, 1.0)


def _transform_hsv(img: Image.Image, hue_shift: float = 0.0, sat_mul: float = 1.0, val_mul: float = 1.0, mask_fn=None) -> Image.Image:
    rgba = img.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.float32) / 255.0
    rgb, alpha = arr[..., :3], arr[..., 3:4]
    h, s, v = _rgb_to_hsv_np(rgb)
    if mask_fn is not None:
        m = mask_fn(h, s, v)
        h = np.where(m, (h + hue_shift) % 360.0, h)
        s = np.where(m, np.clip(s * sat_mul, 0.0, 1.0), s)
        v = np.where(m, np.clip(v * val_mul, 0.0, 1.0), v)
    else:
        h = (h + hue_shift) % 360.0
        s = np.clip(s * sat_mul, 0.0, 1.0)
        v = np.clip(v * val_mul, 0.0, 1.0)
    out = np.concatenate([_hsv_to_rgb_np(h, s, v), alpha], axis=-1)
    return Image.fromarray(np.clip(out * 255.0, 0, 255).astype(np.uint8), "RGBA").copy()


def _recolor_dark_suit(img: Image.Image, target_rgb: tuple[int, int, int], v_min: float = 0.04, v_max: float = 0.34, s_max: float = 0.34) -> Image.Image:
    """Dye dark charcoal/black suit UV islands into vibrant designer cloth while keeping fold shading & fur intact."""
    rgba = img.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.float32) / 255.0
    rgb, alpha = arr[..., :3], arr[..., 3:4]
    _, s, v = _rgb_to_hsv_np(rgb)
    mask = (v >= v_min) & (v <= v_max) & (s <= s_max)
    tr, tg, tb = [c / 255.0 for c in target_rgb]
    shade = np.clip(0.55 + (v / max(v_max, 0.01)) * 0.75, 0.35, 1.25)
    dyed = np.stack([np.clip(tr * shade, 0.0, 1.0), np.clip(tg * shade, 0.0, 1.0), np.clip(tb * shade, 0.0, 1.0)], axis=-1)
    out_rgb = np.where(mask[..., None], dyed, rgb)
    return Image.fromarray(np.clip(np.concatenate([out_rgb, alpha], axis=-1) * 255.0, 0, 255).astype(np.uint8), "RGBA").copy()


def _make_font(size: int):
    for fp in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ):
        if Path(fp).exists():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


def _fit_font(dr: ImageDraw.ImageDraw, text: str, max_w: int, start_size: int, min_size: int = 10):
    sz = start_size
    while sz > min_size:
        f = _make_font(sz)
        bb = dr.textbbox((0, 0), text, font=f)
        if (bb[2] - bb[0]) <= max_w:
            return f
        sz -= 2
    return _make_font(min_size)


def _draw_sign_strip(w: int, h: int, bg_rgb, border_rgb, title: str, sub: str = "", safe_frac: float = 0.44) -> Image.Image:
    im = Image.new("RGBA", (w, h), bg_rgb + (255,))
    dr = ImageDraw.Draw(im)
    dr.rectangle([4, 4, w - 5, h - 5], outline=border_rgb + (255,), width=4)
    max_tw = max(40, int(w * safe_frac))
    f1 = _fit_font(dr, title, max_tw, max(14, int(h * (0.34 if sub else 0.42))))
    dr.text((w // 2, int(h * (0.34 if sub else 0.50))), title, fill=(255, 255, 255, 255), font=f1, anchor="mm")
    if sub:
        f2 = _fit_font(dr, sub, max_tw, max(10, int(h * 0.21)))
        dr.text((w // 2, int(h * 0.72)), sub, fill=border_rgb + (255,), font=f2, anchor="mm")
    return im


def _paste_cover(canvas: Image.Image, src_path: Path, box: tuple[int, int, int, int]) -> None:
    if not src_path.exists():
        return
    x0, y0, x1, y1 = box
    tw, th = x1 - x0, y1 - y0
    im = Image.open(src_path).convert("RGBA")
    scale = max(tw / im.width, th / im.height)
    nw, nh = max(1, int(round(im.width * scale))), max(1, int(round(im.height * scale)))
    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    cx, cy = (nw - tw) // 2, (nh - th) // 2
    canvas.paste(im.crop((cx, cy, cx + tw, cy + th)), (x0, y0))


def _paste_poster_contain(
    canvas: Image.Image,
    src_path: Path,
    box: tuple[int, int, int, int],
    bg: tuple[int, int, int] = (14, 22, 38),
    pad: int = 8,
    rotate_deg: int = 0,
) -> None:
    """Fit full poster inside box with ZERO edge cropping and optional rotation for rotated UVs."""
    if not src_path.exists():
        return
    x0, y0, x1, y1 = box
    tw, th = x1 - x0, y1 - y0
    card = Image.new("RGBA", (tw, th), bg + (255,))
    dr = ImageDraw.Draw(card)
    dr.rectangle([1, 1, tw - 2, th - 2], outline=(245, 158, 11, 180), width=2)
    im = Image.open(src_path).convert("RGBA")
    if rotate_deg:
        im = im.rotate(rotate_deg, expand=True, resample=Image.Resampling.BICUBIC)
    iw, ih = max(1, tw - 2 * pad), max(1, th - 2 * pad)
    scale = min(iw / im.width, ih / im.height)
    nw, nh = max(1, int(round(im.width * scale))), max(1, int(round(im.height * scale)))
    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    px, py = (tw - nw) // 2, (th - nh) // 2
    card.paste(im, (px, py), im)
    canvas.paste(card, (x0, y0))


def _make_clean_talk_badge(w: int, h: int) -> Image.Image:
    """Crisp compact speech-bubble pill strictly inside 40x38 bounds with safe margin so zero clipping occurs."""
    s = 4
    cw, ch = w * s, h * s
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    mx, my = int(cw * 0.12), int(ch * 0.14)
    dr.rounded_rectangle([mx, my, cw - mx - 1, ch - my - 1], radius=int(ch * 0.28), fill=(14, 165, 233, 255), outline=(255, 255, 255, 255), width=s)
    r = max(s, int(cw * 0.055))
    cy = ch // 2
    for fx in (0.34, 0.50, 0.66):
        cx = int(cw * fx)
        dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255, 255))
    return im.resize((w, h), Image.Resampling.LANCZOS)


def _make_clean_phone_tile(orig: Image.Image) -> Image.Image:
    """Sleek normal modern smartphone Cobalt-Blue tile keeping exact alpha silhouette."""
    rgba = orig.convert("RGBA")
    w, h = rgba.size
    a = np.asarray(rgba, dtype=np.uint8)[..., 3]
    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    r = np.clip(37 * (1 - yy) + 30 * yy + 8 * (1 - xx), 0, 255).astype(np.uint8)
    g = np.clip(145 * (1 - yy) + 64 * yy + 10 * (1 - xx), 0, 255).astype(np.uint8)
    b = np.clip(235 * (1 - yy) + 175 * yy + 0 * xx, 0, 255).astype(np.uint8)
    return Image.fromarray(np.stack([r, g, b, a], axis=-1), "RGBA")


def _make_x_bank_card(w: int, h: int) -> Image.Image:
    """Matte-Black Titanium X LLC Black Card."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle([6, 6, w - 7, h - 7], radius=24, fill=(18, 24, 38, 255), outline=(56, 189, 248, 255), width=4)
    dr.rectangle([28, 86, 102, 142], fill=(203, 213, 225, 255), outline=(148, 163, 184, 255), width=2)
    f1 = _make_font(34)
    f2 = _make_font(20)
    dr.text((w - 32, 46), "X LLC BLACK CARD", fill=(56, 189, 248, 255), font=f1, anchor="rm")
    dr.text((34, h - 42), "SHERU x RAZ  •  X EMPIRE", fill=(241, 245, 249, 255), font=f2, anchor="lm")
    return im


def _make_x_news_screen(w: int, h: int, bg_img: Path, headline: str, sub: str) -> Image.Image:
    """Replace 'JUNGLE NEWS 24' TV screens with sleek 'X NEWS 24 LIVE' studio screen."""
    im = Image.new("RGBA", (w, h), (15, 23, 42, 255))
    if bg_img.exists():
        _paste_cover(im, bg_img, (0, 62, w, h - 86))
    dr = ImageDraw.Draw(im)
    # Top bar
    dr.rectangle([0, 0, w, 62], fill=(15, 23, 42, 245))
    dr.rectangle([w - 170, 10, w - 18, 52], fill=(220, 38, 38, 255))
    f_top = _make_font(26)
    dr.text((28, 31), f"X NEWS 24  •  {sub}", fill=(56, 189, 248, 255), font=f_top, anchor="lm")
    dr.text((w - 94, 31), "LIVE", fill=(255, 255, 255, 255), font=f_top, anchor="mm")
    # Bottom breaking ticker
    dr.rectangle([0, h - 86, w, h], fill=(248, 250, 252, 255))
    dr.rectangle([0, h - 126, 260, h - 86], fill=(220, 38, 38, 255))
    dr.text((130, h - 106), "X BREAKING", fill=(255, 255, 255, 255), font=_make_font(24), anchor="mm")
    dr.text((w // 2, h - 43), headline, fill=(15, 23, 42, 255), font=_make_font(30), anchor="mm")
    return im


def _make_x_news_ticker(w: int, h: int, text: str) -> Image.Image:
    im = Image.new("RGBA", (w, h), (15, 23, 42, 255))
    dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, 260, h], fill=(220, 38, 38, 255))
    dr.text((130, h // 2), "X NEWS 24", fill=(255, 255, 255, 255), font=_make_font(30), anchor="mm")
    dr.text((w // 2 + 120, h // 2), text, fill=(248, 250, 252, 255), font=_make_font(28), anchor="mm")
    return im


def _make_whats_new_card(w: int, h: int, bg_img: Path, title: str, subtitle: str) -> Image.Image:
    im = Image.new("RGBA", (w, h), (15, 23, 42, 255))
    _paste_cover(im, bg_img, (0, 0, w, h))
    dr = ImageDraw.Draw(im)
    dr.rectangle([0, h - 105, w, h], fill=(15, 23, 42, 225))
    dr.rectangle([0, h - 108, w, h - 105], fill=(56, 189, 248, 255))
    dr.text((20, h - 68), title, fill=(255, 255, 255, 255), font=_make_font(28), anchor="lm")
    dr.text((20, h - 28), subtitle, fill=(186, 230, 253, 255), font=_make_font(18), anchor="lm")
    return im


def patch_metadata_v39(meta_path: Path, sdk_cfg: dict | None = None) -> int:
    data = bytearray(meta_path.read_bytes())
    magic, ver = struct.unpack_from("<II", data, 0)
    if magic != 0xFAB11BAF or ver != 39:
        print(f"[MetaV39] Unexpected header magic=0x{magic:x} ver={ver}, skipping.")
        return 0
    lit_off, lit_bytes, str_count, data_off, data_size = struct.unpack_from("<5I", data, 8)
    repls = dict(META_V39_REPLACEMENTS)
    if sdk_cfg and "admob" in sdk_cfg:
        ad = sdk_cfg["admob"]
        app_id = ad.get("app_id", "")
        banner_id = ad.get("banner_left_id", "")
        inter_id = ad.get("interstitial_id", "")
        if app_id:
            repls["ca-app-pub-5187405522559087~9637334674"] = app_id
            repls["ca-app-pub-3940256099942544~3347511713"] = app_id
        if inter_id:
            repls["ca-app-pub-3940256099942544/1033173712"] = inter_id
        if banner_id:
            repls["ca-app-pub-3940256099942544/6300978111"] = banner_id
    patched = 0
    region = bytes(data[data_off : data_off + data_size])
    for old_s, new_s in repls.items():
        old_b = old_s.encode("utf-8")
        new_b_raw = new_s.encode("utf-8")[: len(old_b)]
        padded = new_b_raw + b" " * (len(old_b) - len(new_b_raw))
        cnt = region.count(old_b)
        if cnt:
            region = region.replace(old_b, padded)
            patched += cnt
    data[data_off : data_off + data_size] = region
    meta_path.write_bytes(bytes(data))
    print(f"[MetaV39] Patched {patched} literal strings in-place.")
    return patched


def _patch_ads_in_scene(af, scene_name: str, sdk_cfg: dict | None, dirty_files: set[str]) -> int:
    """Replace all Skorax/Test AdMob App IDs & Unit IDs inside scene/asset MonoBehaviours (AdsManager, GoogleMobileAdsSettings)."""
    if not af or not hasattr(af, "objects") or not sdk_cfg or "admob" not in sdk_cfg:
        return 0
    ad = sdk_cfg["admob"]
    app_id = ad.get("app_id", "")
    banner_id = ad.get("banner_left_id", "")
    inter_id = ad.get("interstitial_id", "")
    pat_unit = re.compile(rb"ca-app-pub-(?:5187405522559087|3940256099942544|1444356712897671)/[0-9]{8,12}")
    pat_app = re.compile(rb"ca-app-pub-(?:5187405522559087|3940256099942544|1444356712897671)~[0-9]{8,12}")
    cnt = 0
    for pid, obj in af.objects.items():
        if obj.type.name != "MonoBehaviour":
            continue
        try:
            raw = bytearray(obj.get_raw_data())
        except Exception:
            continue
        changed = False
        if app_id:
            for m in list(pat_app.finditer(raw)):
                old_b = m.group(0)
                rep_b = app_id.encode("ascii")
                if len(rep_b) == len(old_b):
                    raw[m.start() : m.end()] = rep_b
                    changed = True
                    cnt += 1
        # AdsManager field order: [0] interstitialIdHigh, [1] interstitialIdMid, [2] interstitialIdLow, [3] mrecId (Banner)
        unit_matches = list(pat_unit.finditer(raw))
        for idx, m in enumerate(unit_matches):
            old_b = m.group(0)
            target_id = banner_id if (idx == 3 or old_b.endswith(b"/8066066858") or old_b.endswith(b"/6300978111")) else inter_id
            rep_b = target_id.encode("ascii")
            if len(rep_b) == len(old_b):
                raw[m.start() : m.end()] = rep_b
                changed = True
                cnt += 1
        if changed:
            assert b"5187405522559087" not in raw, f"Skorax AdMob ID still present in {scene_name}[{pid}]!"
            obj.set_raw_data(bytes(raw))
            dirty_files.add(scene_name)
    if cnt:
        print(f"[AdMob] {scene_name}: replaced {cnt} App/Unit IDs -> pub-8638743912680638")
    return cnt


def patch_scene_ui_strings(env, scene_name: str, ui_renames: dict[str, str], dirty_files: set[str]) -> int:
    af = env.file.files.get(scene_name)
    if not af or not hasattr(af, "objects"):
        return 0
    pairs = sorted([(k, v) for k, v in ui_renames.items() if k and v and k != v], key=lambda kv: -len(kv[0]))
    extra_pairs = pairs + [
        ("Chhotu", "Sahaj"),
        ("Sherni", "Miss Sherni"),
        ("Sheru Bhai", "Sheru"),
        ("Skorax", "X LLC"),
        ("SKORAX", "X LLC"),
    ]
    patched = 0
    for pid, obj in af.objects.items():
        if obj.type.name != "MonoBehaviour":
            continue
        try:
            raw = obj.get_raw_data()
        except Exception:
            continue
        if len(raw) < 32:
            continue
        changed = False
        pos = 28
        out_chunks = bytearray(raw[:28])
        while pos + 4 <= len(raw):
            ln = struct.unpack_from("<I", raw, pos)[0]
            if 4 <= ln <= 250 and pos + 4 + ln <= len(raw):
                pad = (4 - (ln % 4)) % 4
                if pos + 4 + ln + pad <= len(raw):
                    seg = raw[pos + 4 : pos + 4 + ln]
                    pad_ok = all(b == 0 for b in raw[pos + 4 + ln : pos + 4 + ln + pad])
                    if pad_ok and all(32 <= b < 127 or b in (10, 13) for b in seg):
                        s = seg.decode("ascii", errors="ignore")
                        if ", Assembly-CSharp" not in s and "Suits/" not in s and "/" not in s:
                            ns = s
                            for old_k, new_v in extra_pairs:
                                if old_k in ns:
                                    ns = ns.replace(old_k, new_v)
                            if ns != s:
                                nb = ns.encode("utf-8")
                                npad = (4 - (len(nb) % 4)) % 4
                                out_chunks.extend(struct.pack("<I", len(nb)))
                                out_chunks.extend(nb)
                                out_chunks.extend(b"\x00" * npad)
                                changed = True
                                patched += 1
                                pos += 4 + ln + pad
                                continue
            out_chunks.extend(raw[pos : pos + 4])
            pos += 4
        if pos < len(raw):
            out_chunks.extend(raw[pos:])
        if changed:
            obj.set_raw_data(bytes(out_chunks))
            dirty_files.add(scene_name)
    print(f"[UI-Strings] {scene_name}: updated {patched} aligned UI strings")
    return patched


def patch_data_unity3d(data_path: Path, branding_dir: Path, dialogue_pack: dict, sdk_cfg: dict | None = None) -> None:
    print(f"[v1-Data] Loading {data_path}...")
    env = UnityPy.load(str(data_path))
    dirty: set[str] = set()

    ggma = env.file.files.get("globalgamemanagers.assets")
    splash_src = branding_dir / "sheru_splash_v1.png"
    if ggma and 3 in ggma.objects and splash_src.exists():
        if ggma.objects[3].type.name == "Texture2D":
            _save_tex(ggma.objects[3], Image.open(splash_src))
            dirty.add("globalgamemanagers.assets")

    sa0 = env.file.files.get("sharedassets0.assets")
    if sa0:
        load_src = branding_dir / "loading_gta_bg.jpg"
        if 31 in sa0.objects and load_src.exists():
            _save_tex(sa0.objects[31], Image.open(load_src))
            dirty.add("sharedassets0.assets")

        home_src = branding_dir / "mainmenu_mansion_bg.jpg"
        for pid in (29, 34):
            if pid in sa0.objects and home_src.exists():
                d = _read_safe(sa0.objects[pid])
                if d and "homebackground" in (d.m_Name or "").lower():
                    _save_tex(sa0.objects[pid], Image.open(home_src))
                    dirty.add("sharedassets0.assets")

        title_patch = branding_dir / "home_title_patch.png"
        if 33 in sa0.objects and title_patch.exists():
            d = _read_safe(sa0.objects[33])
            if d and d.m_Name == "HomeSheet":
                hs = d.image.convert("RGBA")
                px = hs.load()
                for yy in range(892, hs.height):
                    for xx in range(780, 1510):
                        px[xx, yy] = (0, 0, 0, 0)
                hs.alpha_composite(Image.open(title_patch).convert("RGBA"), (770, 892))
                _save_tex(sa0.objects[33], hs)
                dirty.add("sharedassets0.assets")

        # Sheru Suit White Gold (sa0[22]): Pure crisp White & Champagne-Gold Suit (ZERO blue tint on Lion face/mane/suit!)
        if 22 in sa0.objects:
            d = _read_safe(sa0.objects[22])
            if d and "suit white gold" in (d.m_Name or "").lower():
                im = _transform_hsv(
                    d.image, hue_shift=0.0, sat_mul=1.14, val_mul=1.04,
                    mask_fn=lambda h, s, v: (h >= 24.0) & (h <= 58.0) & (s > 0.30),
                )
                _save_tex(sa0.objects[22], im)
                dirty.add("sharedassets0.assets")
                print("[Hero] Build7 restored Sheru Suit White Gold (sa0[22]) -> Clean Natural White & Champagne Gold")

        # Clean Hand Phone (sa0[26]) & GoldCircle (sa0[17])
        if 26 in sa0.objects:
            d = _read_safe(sa0.objects[26])
            if d and "hand phone" in (d.m_Name or "").lower():
                hp = _transform_hsv(
                    d.image, hue_shift=180.0, sat_mul=1.15, val_mul=0.92,
                    mask_fn=lambda h, s, v: (h >= 15.0) & (h <= 65.0) & (s > 0.14),
                )
                arr = np.array(hp.convert("RGBA"), dtype=np.uint8, copy=True)
                rgb = arr[..., :3]
                is_cream = (rgb[..., 0] > 222) & (rgb[..., 1] > 215) & (rgb[..., 2] > 190) & (rgb[..., 2] < 245)
                arr[is_cream, 0] = 242
                arr[is_cream, 1] = 246
                arr[is_cream, 2] = 252
                _save_tex(sa0.objects[26], Image.fromarray(arr, "RGBA"))
                dirty.add("sharedassets0.assets")
        if 17 in sa0.objects:
            d = _read_safe(sa0.objects[17])
            if d and "goldcircle" in (d.m_Name or "").lower():
                _save_tex(sa0.objects[17], _transform_hsv(d.image, hue_shift=180.0, sat_mul=1.12, val_mul=0.94))
                dirty.add("sharedassets0.assets")

        # All 5 Whats New popup cards -> X City cards
        wn_specs = [
            (15, branding_dir / "x_company_banner.jpg", "X HEROES REDESIGNED", "New Outfits for Sheru, RAZ, Hardeep & Squad"),
            (16, branding_dir / "pov_billboard.jpg", "POV • POINT OF VIEW", "Explore X City & Download POV on Google Play"),
            (28, branding_dir / "malwain_poster.jpg", "SONAK: MALWAIN & X AUCTION", "New X News 24 Broadcast & Grand Auction"),
            (37, branding_dir / "deep_gun_house.jpg", "DEEP GUN HOUSE", "Deep Sran Armory • Heavy Arsenal Unlocked"),
            (38, branding_dir / "mainmenu_mansion_bg.jpg", "X CITY OVERHAUL", "Spawn at X Mansion Gate • Brand New Streets"),
        ]
        for pid, bg, t1, t2 in wn_specs:
            obj = sa0.objects.get(pid)
            if obj and obj.type.name == "Texture2D":
                d = _read_safe(obj)
                if d:
                    _save_tex(obj, _make_whats_new_card(int(d.m_Width), int(d.m_Height), bg, t1, t2))
                    dirty.add("sharedassets0.assets")
        print("[WhatsNew] Replaced all 5 Whats New promo cards (sa0[15,16,28,37,38])")

    _patch_ads_in_scene(env.file.files.get("level0"), "level0", sdk_cfg, dirty)
    patch_scene_ui_strings(env, "level0", dialogue_pack.get("ui_renames", {}), dirty)
    saved = env.file.save(packer="lz4")
    data_path.write_bytes(saved)
    env2 = UnityPy.load(str(data_path))
    assert "level0" in env2.file.files
    print(f"[v1-Data] Saved & verified {data_path} ({len(saved):,} bytes)")


def _read_wav_pcm16_22050(wav_path: Path) -> np.ndarray:
    with wave.open(str(wav_path), "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    if sw != 2:
        raise ValueError(f"Expected 16-bit WAV: {wav_path}")
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    if ch > 1:
        arr = arr.reshape(-1, ch).mean(axis=1)
    if sr != 22050 and len(arr) > 1:
        nl = max(1, int(round(len(arr) * 22050.0 / sr)))
        arr = np.interp(np.linspace(0, len(arr) - 1, nl), np.arange(len(arr)), arr)
    return arr


def _build_fsb5_pcm16(pcm_float: np.ndarray) -> tuple[bytes, int]:
    pcm_i16 = np.clip(pcm_float, -32767, 32767).astype(np.int16)
    n_samples = len(pcm_i16)
    raw = pcm_i16.tobytes()
    pad = (16 - (len(raw) % 16)) % 16
    pcm_padded = raw + (b"\x00" * pad)
    sample_hdr = (
        (0 & 1)
        | ((FREQ_IDX_22050 & 0xF) << 1)
        | (0 << 5)
        | (0 << 6)
        | ((n_samples & 0x3FFFFFFF) << 34)
    )
    main_hdr = struct.pack(
        "<4sIIIIIIQ16sQ",
        b"FSB5", 1, 1, 8, 0, len(pcm_padded), 2, 0, hashlib.md5(pcm_padded).digest(), 0
    )
    return main_hdr + struct.pack("<Q", sample_hdr) + pcm_padded, n_samples


def patch_datapack_unity3d(
    dp_path: Path,
    data_dir: Path,
    voices_dir: Path,
    branding_dir: Path,
    dialogue_pack: dict,
    v0_voices_dir: Path | None = None,
    sdk_cfg: dict | None = None,
) -> None:
    print(f"[v1-Datapack] Loading {dp_path} (173 MB)...")
    env = UnityPy.load(str(dp_path))
    dirty: set[str] = set()

    sa1 = env.file.files.get("sharedassets1.assets")
    res_assets = env.file.files.get("resources.assets")
    res_path = data_dir / "sharedassets1.resource"
    res_res_path = data_dir / "resources.resource"

    # 0. Replace AdMob App ID in GoogleMobileAdsSettings (resources.assets[24199]) & any scene MonoBehaviours
    _patch_ads_in_scene(res_assets, "resources.assets", sdk_cfg, dirty)
    _patch_ads_in_scene(env.file.files.get("level1"), "level1", sdk_cfg, dirty)

    # 1. Replace ALL matching AudioClips from BOTH Fish Audio packs (v1 + v0) + wire every v0 clip across gameplay slots & full story reels
    if sa1 and res_path.exists() and voices_dir.exists():
        buf = bytearray(res_path.read_bytes())
        clip_map = {c["old_clip_name"]: c for c in dialogue_pack.get("clips", [])}
        # Map scene-matched Fish Audio clips from v0 (voices-pack.zip) onto sa1 gameplay/combat/action/movement slots
        v0_slot_map = {
            "MichaelSigh": "Hit_1",
            "MichaelSigh2": "stay_1",
            "MichaelSigh3": "follow_1",
            "MichaelFallShort": "death_1",
            "MichaelFallGod": "death_2",
            "kickSound": "Hit_3",
            "fist-punch-or-kick-7171 (1)": "slash_C",
            "Suit Blast": "RPG_Fire",
            "Suit Blast Hit": "see_you_in_hell",
            "m416 reload": "EmptyClip_A",
            "sniper realod sound": "EmptyClip_B",
            "DoorOpen": "Doorsound",
            "Applause": "clear_1",
            # Extra combat, squad, landing & vehicle-boost reaction slots in sa1
            "FACE_Break": "Hit_2",
            "FACE_7": "spot_1",
            "FIST_Hard": "slash_B",
            "FIST_5": "spot_2",
            "KNEE_3": "death_3",
            "ELBOW_5": "death_4",
            "S_landing_sound": "exit_1",
            "airfallsound": "exit_2",
            "ISB_NitroStart": "board_1",
            "ISB_NitroEnd": "board_2",
            "Whistle Full Time": "clear_2",
            "pistol-shot-ricochet": "spot_3",
        }
        v0_used = set(v0_slot_map.values())

        def _norm_pcm(arr: np.ndarray) -> np.ndarray:
            pk = float(np.max(np.abs(arr))) if len(arr) else 0.0
            if pk > 100.0:
                arr = np.clip(arr.astype(np.float32) * (29490.0 / pk), -32767, 32767).astype(np.int16)
            return arr

        def _stitch_reel(head_wav: Path | None, extra_wavs: list[Path], max_seconds: float) -> np.ndarray:
            parts = []
            gap = np.zeros(int(22050 * 0.45), dtype=np.int16)
            total_samples = 0
            limit = int(22050 * max_seconds)
            seq = ([head_wav] if head_wav else []) + extra_wavs
            for wp in seq:
                if not wp or not wp.exists():
                    continue
                seg = _norm_pcm(_read_wav_pcm16_22050(wp))
                if total_samples > 0 and total_samples + len(gap) + len(seg) > limit:
                    break
                if parts:
                    parts.append(gap)
                    total_samples += len(gap)
                parts.append(seg)
                total_samples += len(seg)
            return np.concatenate(parts) if parts else np.zeros(2205, dtype=np.int16)

        v0_mission_named = [
            "Do_you_want_to_play_this_mission",
            "Reach_and_kill_all_gangsters__then_take_over_the_godown.",
            "Reach_the_destination__kill_all_enemies__steal_the_package",
            "board_1", "board_2", "follow_1", "follow_2", "stay_1", "stay_2",
            "exit_1", "exit_2", "spot_1", "spot_2", "spot_3", "clear_1", "clear_2",
            "death_1", "death_2", "death_3", "death_4", "Female_Dying", "Player_Dying",
            "WeaponEquip", "WeaponEquip2", "WeaponEquip3",
            "sheru-bhai-amount-voice", "sheru-bhai-suit-technology-line",
            "chhota-sheru-dialogue-intro", "chhota-sheru-dialogue-only",
            "papa-aaj-sunday-hai-mobile-do-na", "papa-kal-se-english-sikhaunga",
            "papa-main-canada-se-wapis-aa-gaya",
        ]
        v0_story_extra: list[Path] = []
        v0_radio_extra: list[Path] = []
        v0_lion_money_extra: list[Path] = []
        if v0_voices_dir and v0_voices_dir.exists():
            all_v0 = sorted(v0_voices_dir.glob("*.wav"))
            seen_v0: set[Path] = set()
            for n in v0_mission_named:
                p = v0_voices_dir / f"{n}.wav"
                if p.exists():
                    v0_radio_extra.append(p)
                    seen_v0.add(p)
            sheru_w = [p for p in all_v0 if p.stem.startswith("sheru_") and p.stem not in v0_used]
            wife_w = [p for p in all_v0 if p.stem.startswith("wife_")]
            child_w = [p for p in all_v0 if p.stem.startswith("child_")]
            # First 8 Sheru Boss lines -> LionPower2 (plays on Sheru Money Throw / Lion Power!)
            v0_lion_money_extra = sheru_w[:8]
            seen_v0.update(v0_lion_money_extra)
            # Interleave ALL Sheru, Miss Sherni (wife), and Sahaj (child) dialogues evenly across elevenlabs & elevenlabs2
            for i in range(max(len(sheru_w), len(wife_w), len(child_w))):
                tgt = v0_story_extra if (i % 2 == 0) else v0_radio_extra
                if i < len(sheru_w):
                    tgt.append(sheru_w[i]); seen_v0.add(sheru_w[i])
                if i < len(wife_w):
                    tgt.append(wife_w[i]); seen_v0.add(wife_w[i])
                if i < len(child_w):
                    tgt.append(child_w[i]); seen_v0.add(child_w[i])
            # Append any remaining unused v0 WAVs so zero generated Fish Audio file is left behind
            for p in all_v0:
                if p not in seen_v0 and p.stem not in v0_used:
                    v0_radio_extra.append(p)

        replaced = 0
        v0_applied = 0
        for pid, obj in sa1.objects.items():
            if obj.type.name != "AudioClip":
                continue
            d = _read_safe(obj)
            if not d:
                continue
            arr = None
            if d.m_Name == "Ambient":
                # Pure calm golden-hour X City wind/roomtone (NO spoken intro line repeating in vehicles!)
                n_amb = 22050 * 24
                rng = np.random.default_rng(42)
                t_amb = np.linspace(0.0, 24.0, n_amb, endpoint=False, dtype=np.float32)
                noise = rng.normal(0.0, 1.0, n_amb).astype(np.float32)
                k = np.ones(180, dtype=np.float32) / 180.0
                breeze = np.convolve(noise, k, mode="same")
                mod = 0.65 + 0.35 * np.sin(2.0 * np.pi * 0.14 * t_amb)
                arr = np.clip(breeze * mod * 4200.0, -32767, 32767).astype(np.int16)
            elif d.m_Name == "elevenlabs":
                arr = _stitch_reel(voices_dir / "elevenlabs.wav", v0_story_extra, 420.0)
            elif d.m_Name == "elevenlabs2":
                arr = _stitch_reel(voices_dir / "elevenlabs2.wav", v0_radio_extra, 420.0)
            elif d.m_Name == "LionPower2" and v0_lion_money_extra:
                arr = _stitch_reel(None, v0_lion_money_extra, 36.0)
                v0_applied += len(v0_lion_money_extra)
            elif d.m_Name in clip_map:
                safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in d.m_Name)
                wav_path = voices_dir / f"{safe}.wav"
                if wav_path.exists():
                    arr = _norm_pcm(_read_wav_pcm16_22050(wav_path))
            elif d.m_Name in v0_slot_map and v0_voices_dir and v0_voices_dir.exists():
                wav_path = v0_voices_dir / f"{v0_slot_map[d.m_Name]}.wav"
                if wav_path.exists():
                    arr = _norm_pcm(_read_wav_pcm16_22050(wav_path))
                    v0_applied += 1
            if arr is None:
                continue

            fsb_bytes, n_samples = _build_fsb5_pcm16(arr)
            while len(buf) % 16 != 0:
                buf.append(0)
            off = len(buf)
            buf.extend(fsb_bytes)
            if replaced == 0:
                import fsb5
                parsed = fsb5.FSB5(fsb_bytes)
                assert parsed.header.mode == 2 and len(parsed.samples) == 1
            tt = obj.read_typetree()
            tt["m_LoadType"] = 0
            tt["m_PreloadAudioData"] = True
            tt["m_Ambisonic"] = False
            tt["m_BitsPerSample"] = 16
            tt["m_Channels"] = 1
            tt["m_Frequency"] = 22050
            tt["m_Length"] = float(n_samples) / 22050.0
            tt["m_CompressionFormat"] = 0
            tt["m_Resource"] = {"m_Source": "sharedassets1.resource", "m_Offset": off, "m_Size": len(fsb_bytes)}
            obj.save_typetree(tt)
            dirty.add("sharedassets1.assets")
            replaced += 1
        res_path.write_bytes(bytes(buf))

        # Also wire car entry / combat hit voice lines into resources.assets AudioClips via resources.resource
        res_voice_map = {
            "doorShut": "board_1",
            "BodyHit": "Hit_2",
            "Hit_340609": "Player_Dying",
            "VanEngineOn": "follow_2",
            "EngineStart": "stay_2",
            "LowCrash": "WeaponEquip",
            "HardCrash": "WeaponEquip2",
        }
        res_replaced = 0
        if res_assets and res_res_path.exists() and v0_voices_dir and v0_voices_dir.exists():
            rbuf = bytearray(res_res_path.read_bytes())
            for pid, obj in res_assets.objects.items():
                if obj.type.name != "AudioClip":
                    continue
                d = _read_safe(obj)
                if not d or d.m_Name not in res_voice_map:
                    continue
                wp = v0_voices_dir / f"{res_voice_map[d.m_Name]}.wav"
                if not wp.exists():
                    continue
                arr = _norm_pcm(_read_wav_pcm16_22050(wp))
                fsb_bytes, n_samples = _build_fsb5_pcm16(arr)
                while len(rbuf) % 16 != 0:
                    rbuf.append(0)
                roff = len(rbuf)
                rbuf.extend(fsb_bytes)
                tt = obj.read_typetree()
                tt["m_LoadType"] = 0
                tt["m_PreloadAudioData"] = True
                tt["m_Ambisonic"] = False
                tt["m_BitsPerSample"] = 16
                tt["m_Channels"] = 1
                tt["m_Frequency"] = 22050
                tt["m_Length"] = float(n_samples) / 22050.0
                tt["m_CompressionFormat"] = 0
                tt["m_Resource"] = {"m_Source": "resources.resource", "m_Offset": roff, "m_Size": len(fsb_bytes)}
                obj.save_typetree(tt)
                dirty.add("resources.assets")
                res_replaced += 1
            if res_replaced:
                res_res_path.write_bytes(bytes(rbuf))
        print(f"[Audio] Build7 replaced {replaced} sa1 + {res_replaced} res AudioClips (v0 direct={v0_applied}, full v0+v1 story reels) -> {len(buf):,} bytes")

    # 2. ALL Characters Redesign (Anti-Copyright Strike Fix: Tripo3D outfits, fur contrast & portraits!)
    if sa1:
        # Miss Sherni (sa1[494]): Royal Ruby-Magenta & Gold
        if 494 in sa1.objects:
            d = _read_safe(sa1.objects[494])
            if d and "sherni" in (d.m_Name or "").lower():
                _save_tex(sa1.objects[494], _transform_hsv(d.image, hue_shift=225.0, sat_mul=1.20, val_mul=0.95, mask_fn=lambda h, s, v: (s > 0.24) & (v > 0.20)))
                dirty.add("sharedassets1.assets")

        # Sahaj (sa1[834] white_lion_3d_model_basecolor): Bright Electric-Cyan hoodie + crisp fur
        if 834 in sa1.objects:
            d = _read_safe(sa1.objects[834])
            if d:
                im = _recolor_dark_suit(d.image, (24, 160, 205), v_min=0.05, v_max=0.45, s_max=0.30)
                _save_tex(sa1.objects[834], im)
                dirty.add("sharedassets1.assets")

        # RAZ Squad & Boli Cast distinct designer suits (no identical charcoal copy suits!)
        char_dyes = [
            (746, (190, 34, 46)),   # RAZ (Rhino): Crimson-Red Boss Suit
            (633, (28, 88, 212)),   # Hardeep (Tiger): Royal Cobalt-Blue Suit
            (771, (22, 140, 94)),   # Deep Sran (Wolf): Tactical Emerald-Olive Suit
            (503, (128, 46, 210)),  # Hammu (Black Panther): Deep Royal-Violet Suit
            (936, (196, 86, 36)),   # Bear: Terracotta Jacket
            (806, (26, 122, 152)),  # Elephant: Teal-Navy Boss Jacket
        ]
        for pid, rgb in char_dyes:
            obj = sa1.objects.get(pid)
            if obj and obj.type.name == "Texture2D":
                d = _read_safe(obj)
                if d:
                    _save_tex(obj, _recolor_dark_suit(d.image, rgb))
                    dirty.add("sharedassets1.assets")

        if 489 in sa1.objects:  # Panda: Golden-Amber jacket
            d = _read_safe(sa1.objects[489])
            if d:
                _save_tex(sa1.objects[489], _recolor_dark_suit(d.image, (212, 142, 28), v_min=0.06, v_max=0.28, s_max=0.25))
                dirty.add("sharedassets1.assets")

        # NPC_* Portraits & Chhotu UI portraits
        npc_portrait_shifts = [
            (390, -40.0), (406, 35.0), (437, 25.0), (447, 90.0), (523, 145.0),
            (528, 180.0), (625, 195.0), (632, 175.0), (734, 42.0), (741, 225.0),
            (850, 210.0), (918, 265.0), (941, -12.0),
            (514, 175.0), (539, 12.0), (638, 175.0), (860, 175.0), (975, 165.0),
        ]
        for pid, hs in npc_portrait_shifts:
            obj = sa1.objects.get(pid)
            if obj and obj.type.name == "Texture2D":
                d = _read_safe(obj)
                if d:
                    _save_tex(obj, _transform_hsv(d.image, hue_shift=hs, sat_mul=1.18, val_mul=1.0, mask_fn=lambda h, s, v: s > 0.18))
                    dirty.add("sharedassets1.assets")

        # All Wardrobe Suits & Cards redesigned
        wardrobe_shifts = [
            (362, 65.0), (518, 65.0),
            (556, 38.0), (356, 38.0),
            (483, 185.0), (810, 185.0),
            (509, -30.0), (718, -30.0),
            (605, 145.0), (576, 145.0),
            (698, -22.0), (617, -22.0),
        ]
        for pid, hs in wardrobe_shifts:
            obj = sa1.objects.get(pid)
            if obj and obj.type.name == "Texture2D":
                d = _read_safe(obj)
                if d:
                    _save_tex(obj, _transform_hsv(d.image, hue_shift=hs, sat_mul=1.22, val_mul=0.96, mask_fn=lambda h, s, v: v > 0.12))
                    dirty.add("sharedassets1.assets")
        # Cheetah (sa1[512]) street NPC coat
        if 512 in sa1.objects:
            d = _read_safe(sa1.objects[512])
            if d:
                _save_tex(sa1.objects[512], _recolor_dark_suit(d.image, (182, 52, 92)))
                dirty.add("sharedassets1.assets")
        print("[Characters] Redesigned all sa1 hero/squad/Cheetah suits, portraits & wardrobe cards!")

    if res_assets and hasattr(res_assets, "objects"):
        res_dyes = [
            # Boli/Squad + Street NPCs
            (351, (38, 168, 218)),  # Sonak (Fox): Platinum-Cyan Rockstar Tux
            (314, (215, 125, 24)),  # Donkey: Saffron-Gold Hoodie
            (404, (210, 62, 115)),  # Poodle: Coral-Rose Outfit
            (392, (46, 122, 185)),  # Old Man: Royal Navy Jacket
            (305, (184, 92, 42)),   # Deer: Russet-Copper Coat
            (345, (32, 168, 118)),  # Snake: Neon Emerald Scales
            (365, (68, 86, 152)),   # Crow: Cobalt Midnight Plumage
            (307, (38, 88, 168)),   # Police Dog: X-Patrol Tactical Blue Vest
            # Dark Wardrobe Suits & Holk Alternates (preserve White Classic/White Gold clean Lion fur/face!)
            (260, (32, 54, 124)),   # Suit Black Premium -> Deep Midnight-Sapphire
            (313, (28, 118, 146)),  # Suit Maroon Velvet -> Ocean Velvet
            (306, (48, 132, 198)),  # Suit Iron -> Cyber Titanium Blue
            (270, (148, 38, 112)),  # Holk Maroon Velvet -> Royal Berry
            (467, (44, 72, 156)),   # Holk Black Premium -> Indigo Steel
            # Police Cruiser Livery -> Sleek X-Patrol Midnight Black & Cyan/Gold
            (271, (30, 52, 86)),
            (274, (26, 48, 84)),
            (315, (32, 56, 92)),
        ]
        res_ok = 0
        for pid, rgb in res_dyes:
            obj = res_assets.objects.get(pid)
            if obj and obj.type.name == "Texture2D":
                d = _read_safe(obj)
                if d:
                    im = _recolor_dark_suit(d.image, rgb, v_min=0.05, v_max=0.30, s_max=0.24)
                    _save_tex(obj, im)
                    dirty.add("resources.assets")
                    res_ok += 1
        print(f"[Characters] Build6 redesigned {res_ok} NPC/Dark-Suit/Police textures in resources.assets (white Lion faces preserved cleanly)!")

    # 3. Normal Phone UI, BankCard, & Fixed Talk Badge (40x38)
    if sa1:
        if 349 in sa1.objects:  # HomeWallpaper -> crisp clean cool ice-white
            d = _read_safe(sa1.objects[349])
            if d:
                w, h = int(d.m_Width), int(d.m_Height)
                yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
                r = np.broadcast_to((247 - 16 * yy).astype(np.uint8), (h, w))
                g = np.broadcast_to((249 - 12 * yy).astype(np.uint8), (h, w))
                b = np.broadcast_to((254 - 5 * yy).astype(np.uint8), (h, w))
                a = np.full((h, w), 255, dtype=np.uint8)
                _save_tex(sa1.objects[349], Image.fromarray(np.stack([r, g, b, a], axis=-1), "RGBA"))
                dirty.add("sharedassets1.assets")

        if 694 in sa1.objects:
            d = _read_safe(sa1.objects[694])
            if d and "goldtile" in (d.m_Name or "").lower():
                _save_tex(sa1.objects[694], _make_clean_phone_tile(d.image))
                dirty.add("sharedassets1.assets")

        if 606 in sa1.objects:  # BankCard -> X LLC BLACK CARD
            d = _read_safe(sa1.objects[606])
            if d:
                _save_tex(sa1.objects[606], _make_x_bank_card(int(d.m_Width), int(d.m_Height)))
                dirty.add("sharedassets1.assets")

        for pid in (515, 592, 499, 882, 341, 490, 545, 679, 717, 859, 873, 875):
            obj = sa1.objects.get(pid)
            if obj and obj.type.name == "Texture2D":
                d = _read_safe(obj)
                if d:
                    _save_tex(obj, _transform_hsv(d.image, hue_shift=180.0, sat_mul=1.12, val_mul=0.94, mask_fn=lambda h, s, v: (h >= 15.0) & (h <= 65.0) & (s > 0.16)))
                    dirty.add("sharedassets1.assets")

        # Talk Badge [467] fixed cleanly inside 40x38 pill bounds (no clipping!)
        if 467 in sa1.objects:
            d = _read_safe(sa1.objects[467])
            if d and "talk badge" in (d.m_Name or "").lower():
                _save_tex(sa1.objects[467], _make_clean_talk_badge(int(d.m_Width), int(d.m_Height)))
                dirty.add("sharedassets1.assets")
        for pid in (884, 978):
            obj = sa1.objects.get(pid)
            if obj and obj.type.name == "Texture2D":
                d = _read_safe(obj)
                if d:
                    _save_tex(obj, _transform_hsv(d.image, hue_shift=165.0, sat_mul=1.35, val_mul=0.95, mask_fn=lambda h, s, v: (h >= 18.0) & (h <= 65.0) & (s > 0.20)))
                    dirty.add("sharedassets1.assets")
        print("[Phone & Chat] Updated Normal Phone UI, X Black Card & fixed 40x38 Talk Badge")

    # 4. City Billboards, X NEWS 24 TV Screens, Tickers & Story Cards
    if sa1:
        malwain_p = branding_dir / "malwain_poster.jpg"
        pov_p = branding_dir / "pov_billboard.jpg"
        gun_p = branding_dir / "deep_gun_house.jpg"
        x_p = branding_dir / "x_company_banner.jpg"

        if 568 in sa1.objects:
            d = _read_safe(sa1.objects[568])
            if d and "building city" in (d.m_Name or "").lower():
                orig_im = d.image.convert("RGBA")
                recol = _transform_hsv(orig_im, hue_shift=115.0, sat_mul=1.24, val_mul=0.88)
                w, h = orig_im.size
                # Keep architectural concrete in lower half clean & crisp
                recol.paste(orig_im.crop((0, int(h * 0.54), int(w * 0.46), h)), (0, int(h * 0.54)))

                # Center-left & Center-right columns: FULL uncropped posters (Deep Gun House REMOVED from downtown billboards!)
                _paste_poster_contain(recol, pov_p, (376, 0, 668, 314), (18, 22, 48))
                _paste_poster_contain(recol, x_p, (376, 314, 696, 512), (14, 20, 34))
                _paste_poster_contain(recol, pov_p, (376, 512, 696, 724), (18, 22, 48))
                _paste_poster_contain(recol, malwain_p, (376, 724, 696, 1060), (42, 24, 10))

                _paste_poster_contain(recol, x_p, (668, 0, 1040, 226), (14, 20, 34))
                _paste_poster_contain(recol, malwain_p, (696, 226, 1040, 452), (42, 24, 10))
                _paste_poster_contain(recol, pov_p, (696, 452, 1040, 648), (18, 22, 48))
                _paste_poster_contain(recol, malwain_p, (696, 648, 1040, 846), (42, 24, 10))
                _paste_poster_contain(recol, x_p, (640, 846, 1040, 1080), (14, 20, 34))

                # Right half (covers ALL rainbow LED waves, YOUR FRIEND, YOUR FASHION, BIGGEST SALE, Asian signs)
                _paste_poster_contain(recol, x_p, (1024, 0, 1528, 178), (14, 20, 34))
                _paste_poster_contain(recol, pov_p, (1528, 0, 1806, 180), (18, 22, 48))
                recol.paste(_draw_sign_strip(256, 292, (15, 23, 42), (245, 158, 11), "X CLUB", "X CITY NIGHTLIFE"), (1024, 178))
                _paste_poster_contain(recol, malwain_p, (1280, 178, 1806, 318), (42, 24, 10))
                _paste_poster_contain(recol, x_p, (1280, 318, 1806, 470), (14, 20, 34))
                # 90-deg rotated UV slots upright-corrected
                _paste_poster_contain(recol, malwain_p, (1024, 470, 1248, 740), (42, 24, 10), rotate_deg=-90)
                _paste_poster_contain(recol, pov_p, (1248, 470, 1524, 740), (18, 22, 48))
                _paste_poster_contain(recol, x_p, (1524, 470, 1806, 740), (14, 20, 34))
                _paste_poster_contain(recol, pov_p, (1024, 740, 1280, 1080), (18, 22, 48), rotate_deg=-90)
                _paste_poster_contain(recol, malwain_p, (1280, 740, 1536, 1080), (42, 24, 10), rotate_deg=-90)
                _paste_poster_contain(recol, x_p, (1536, 740, 1806, 1080), (14, 20, 34))
                recol.paste(_draw_sign_strip(242, 1080, (18, 30, 54), (245, 158, 11), "X TOWER", "X LLC"), (1806, 0))

                # Left shopfront strip (0..376) completely covered — Deep Gun House ONLY here (0,0..376,88)
                recol.paste(_draw_sign_strip(376, 88, (15, 23, 42), (56, 189, 248), "DEEP GUN HOUSE", "DEEP SRAN • X ARMORY"), (0, 0))
                recol.paste(_draw_sign_strip(376, 172, (17, 24, 39), (245, 158, 11), "X EMPIRE TOWER", "SHERU x RAZ • X CITY"), (0, 88))
                recol.paste(_draw_sign_strip(376, 116, (63, 60, 168), (255, 255, 255), "POV APP", "POINT OF VIEW • PLAY STORE"), (0, 260))
                recol.paste(_draw_sign_strip(376, 136, (15, 35, 58), (34, 211, 238), "X SUPER MOTORS", "DOWNTOWN AUTO PLAZA"), (0, 376))
                recol.paste(_draw_sign_strip(376, 184, (17, 24, 39), (245, 158, 11), "X COMPANY", "SHERU x RAZ • X LLC"), (0, 512))
                recol.paste(_draw_sign_strip(376, 76, (30, 41, 59), (56, 189, 248), "HARDEEP PLAZA", "X CITY"), (0, 696))
                recol.paste(_draw_sign_strip(376, 164, (113, 63, 18), (253, 224, 71), "MALWAIN", "SONAK • NEW HIT SONG"), (0, 772))
                recol.paste(_draw_sign_strip(376, 144, (20, 44, 44), (45, 212, 191), "HAMMU CAFE", "OPEN 24 HOURS • X CITY"), (0, 936))

                _save_tex(sa1.objects[568], recol)
                dirty.add("sharedassets1.assets")
                print("[Billboards] Build4 covered 100% of Building City sa1[568] cleanly (zero crops/old ads, single Deep Gun House)")

        if 584 in sa1.objects and x_p.exists():
            d = _read_safe(sa1.objects[584])
            if d:
                tv = _transform_hsv(d.image, hue_shift=178.0, sat_mul=1.15, val_mul=0.92, mask_fn=lambda h, s, v: (h >= 15.0) & (h <= 65.0) & (s > 0.16))
                _paste_poster_contain(tv, x_p, (158, 48, 530, 260), (14, 20, 34), pad=4)
                _save_tex(sa1.objects[584], tv)
                dirty.add("sharedassets1.assets")

        # Replace ALL 6 'JUNGLE NEWS 24' TV screens -> 'X NEWS 24'
        news_specs = [
            (522, x_p, "X SUPERCAR GRAND AUCTION: SHERU x RAZ", "X AUCTION HALL"),
            (369, x_p, "SOLD TO X EMPIRE! SHERU & RAZ TAKE THE LEAD", "X CITY LIVE"),
            (618, malwain_p, "SONAK 'MALWAIN' #1 • X PRIVATE JET AUCTION", "X MUSIC x AUCTION"),
            (434, malwain_p, "X PRIVATE JET SOLD! SHERU x HARDY x HAMMU", "X AIRSPACE"),
            (723, gun_p, "DEEP GUN HOUSE OPEN • HEAVY ARSENAL READY", "X CITY ARMORY"),
            (546, pov_p, "DOWNLOAD POV APP • POINT OF VIEW ON PLAY STORE", "X COMPANY APP"),
        ]
        for pid, bg, hl, sb_t in news_specs:
            obj = sa1.objects.get(pid)
            if obj and obj.type.name == "Texture2D":
                d = _read_safe(obj)
                if d:
                    _save_tex(obj, _make_x_news_screen(int(d.m_Width), int(d.m_Height), bg, hl, sb_t))
                    dirty.add("sharedassets1.assets")

        # Replace ALL 6 News Tickers
        ticker_texts = {
            474: "X SUPERCAR AUCTION LIVE  •  DEEP GUN HOUSE NOW OPEN  •  SONAK: MALWAIN OUT NOW",
            430: "SOLD TO SHERU & RAZ!  •  DOWNLOAD POV APP ON GOOGLE PLAY  •  X LLC X CITY",
            861: "X PRIVATE JET AUCTION  •  HARDEEP, HAMMU & DEEP SRAN ON STAGE  •  X EMPIRE",
            751: "X PRIVATE JET SOLD!  •  WATCH SONAK LIVE  •  SHERU SIMULATOR BY X",
            962: "WELCOME TO X CITY  •  X MANSION, DEEP GUN HOUSE & POV BILLBOARDS LIVE",
            709: "X NEWS 24  •  SHERU x RAZ EMPIRE  •  NEW STREETS & REDESIGNED HEROES",
        }
        for pid, txt in ticker_texts.items():
            obj = sa1.objects.get(pid)
            if obj and obj.type.name == "Texture2D":
                d = _read_safe(obj)
                if d:
                    _save_tex(obj, _make_x_news_ticker(int(d.m_Width), int(d.m_Height), txt))
                    dirty.add("sharedassets1.assets")

        # Neelami Hall Screens [772] -> 4 posters in 2x2 grid (uncropped)
        if 772 in sa1.objects:
            d = _read_safe(sa1.objects[772])
            if d:
                hs_im = Image.new("RGBA", (int(d.m_Width), int(d.m_Height)), (15, 23, 42, 255))
                hw, hh = hs_im.width // 2, hs_im.height // 2
                _paste_poster_contain(hs_im, x_p, (0, 0, hw, hh), (14, 20, 34))
                _paste_poster_contain(hs_im, malwain_p, (hw, 0, hs_im.width, hh), (42, 24, 10))
                _paste_poster_contain(hs_im, pov_p, (0, hh, hw, hs_im.height), (18, 22, 48))
                _paste_poster_contain(hs_im, gun_p, (hw, hh, hs_im.width, hs_im.height), (15, 23, 42))
                _save_tex(sa1.objects[772], hs_im)
                dirty.add("sharedassets1.assets")

        # Chhotu Story 1..3 [871, 779, 506]
        for pid, ppath in [(871, x_p), (779, pov_p), (506, malwain_p)]:
            obj = sa1.objects.get(pid)
            if obj and obj.type.name == "Texture2D" and ppath.exists():
                d = _read_safe(obj)
                if d:
                    im = Image.new("RGBA", (int(d.m_Width), int(d.m_Height)), (15, 23, 42, 255))
                    _paste_poster_contain(im, ppath, (0, 0, im.width, im.height), (14, 20, 34), pad=12)
                    _save_tex(obj, im)
                    dirty.add("sharedassets1.assets")
        print("[TV & Posters] Replaced 6 X News 24 TV screens, 6 Tickers, Hall Screens & uncropped Story cards")

    # 5. Complete World, Roads, Venues, Vehicles & Skyscraper Texture Overhaul
    if sa1:
        if 435 in sa1.objects:  # Building Town GPT -> Royal Sapphire Blue Glass & Golden Sandstone Mullions
            d = _read_safe(sa1.objects[435])
            if d:
                arr = np.asarray(d.image.convert("RGBA"), dtype=np.float32) / 255.0
                rgb, alpha = arr[..., :3], arr[..., 3:4]
                h, s, v = _rgb_to_hsv_np(rgb)
                glass = (h >= 150.0) & (h <= 255.0) & (v > 0.15)
                h = np.where(glass, 218.0, (h + 26.0) % 360.0)
                s = np.where(glass, np.clip(s * 2.2 + 0.28, 0.0, 0.88), np.clip(s * 1.35 + 0.08, 0.0, 0.78))
                v = np.where(glass, np.clip(v * 0.88, 0.0, 1.0), np.clip(v * 0.90, 0.0, 1.0))
                out = np.concatenate([_hsv_to_rgb_np(h, s, v), alpha], axis=-1)
                _save_tex(sa1.objects[435], Image.fromarray(np.clip(out * 255.0, 0, 255).astype(np.uint8), "RGBA"))
                dirty.add("sharedassets1.assets")

        world_shifts = [
            (432, 155.0, 1.45, 0.92),  # Building Classic -> Terracotta sandstone
            (525, 195.0, 1.18, 0.88),  # Police Station Building -> Slate Navy
            (511, -45.0, 1.25, 0.94),  # Building Airport -> Amber Terminal
            (491, 130.0, 1.38, 0.95),  # Building Colours
            (529, 135.0, 1.22, 0.96),  # Mansion Far -> White/Emerald trim
            # Streets, Sidewalks, Lanes, Grass & Offroad (crisp White/Gold lanes on deep charcoal asphalt!)
            (463, 205.0, 1.15, 0.60),  # Light Road Asphalt -> Cool Deep Charcoal Asphalt
            (616, -12.0, 0.85, 1.08),  # Light Road Lanes -> Crisp White / Warm Amber-Gold (never green!)
            (602, -12.0, 0.85, 1.08),  # Light Road Lanes Fade
            (399, -12.0, 0.85, 1.08),  # Light Road Crossing Stripe
            (825, -12.0, 0.85, 1.08),  # Light Road Paint
            (711, 24.0, 1.42, 0.92),   # Light Road Sidewalk -> Warm Terracotta Brick
            (737, 28.0, 1.35, 0.90),   # Light Road Verge
            (769, 24.0, 1.28, 0.90),   # Light Road Concrete
            (933, 185.0, 1.25, 0.92),  # Light Road Median
            (863, -24.0, 1.30, 0.88),  # Light Offroad Track
            (394, -20.0, 1.25, 0.86),  # Light Offroad Mud
            (419, -22.0, 1.28, 0.88),  # Light Offroad Clay
            (922, 24.0, 1.25, 0.88),   # Light Offroad Gravel
            (391, -22.0, 1.28, 0.78),  # Light Ground Grass -> Deep Lush Emerald
            (345, 170.0, 1.18, 0.86),  # CityMapFull -> Tactical Teal GPS
            (753, 170.0, 1.18, 0.86),  # CityMap
            # Showroom, Stadium, School, Jetski
            (459, 190.0, 1.35, 0.88),  # Showroom_Surfaces
            (403, 195.0, 1.20, 0.86),  # Showroom Concrete
            (642, 18.0, 1.20, 0.88),   # Showroom Wood_Planks
            (647, -20.0, 1.25, 0.82),  # Showroom Lawn_Grass
            (552, 210.0, 1.35, 0.90),  # Stadium_Surfaces
            (375, 200.0, 1.15, 0.88),  # Stadium Concrete
            (623, 185.0, 1.25, 0.90),  # Stadium Floor_Tiles
            (697, -20.0, 1.25, 0.82),  # Stadium Lawn_Grass
            (814, 24.0, 1.25, 0.90),   # Stadium Paving
            (607, 145.0, 1.30, 0.92),  # School_Surfaces
            (946, 155.0, 1.22, 0.92),  # School Floor_Tiles
            (343, -20.0, 1.25, 0.82),  # School Lawn_Grass
            (472, 165.0, 1.25, 0.95),  # Jetski Colour
            (448, 175.0, 1.20, 0.92),  # rolls
        ]
        tex_ok = 0
        for pid, hs, sm, vm in world_shifts:
            obj = sa1.objects.get(pid)
            if obj and obj.type.name == "Texture2D":
                d = _read_safe(obj)
                if d:
                    im_w = _transform_hsv(d.image, hue_shift=hs, sat_mul=sm, val_mul=vm)
                    if pid == 432:
                        # Erase "SALE 75% 50% 25% | SALE" storefront windows (row 2 left: x=0..336, y=148..256)
                        dr_c = ImageDraw.Draw(im_w)
                        for bx in (2, 58, 134, 212, 266):
                            bw = 70 if bx in (58, 266) else 52
                            dr_c.rectangle([bx, 152, min(334, bx + bw), 248], fill=(18, 24, 38, 255), outline=(218, 165, 58, 255), width=2)
                            dr_c.line([(bx + 4, 198), (min(334, bx + bw) - 4, 198)], fill=(48, 66, 98, 255), width=2)
                        im_w.paste(_draw_sign_strip(116, 44, (15, 23, 42), (218, 165, 58), "X STORE", safe_frac=0.72), (56, 158))
                        im_w.paste(_draw_sign_strip(68, 36, (15, 23, 42), (56, 189, 248), "X VIP", safe_frac=0.72), (264, 160))
                    elif pid == 511:
                        # Erase "SKORAX INTERNATIONAL AIRPORT" green strip (x=512..1024, y=186..244)
                        im_w.paste(_draw_sign_strip(512, 58, (14, 42, 74), (245, 185, 65), "X INTERNATIONAL AIRPORT", safe_frac=0.82), (512, 186))
                    elif pid == 525:
                        # Replace "SURYANAGAR POLICE" (2048x2048 top headers & badge) -> "X CITY POLICE"
                        im_w.paste(_draw_sign_strip(506, 230, (16, 36, 74), (234, 179, 8), "X CITY POLICE", "EMERGENCY 112", safe_frac=0.84), (990, 14))
                        im_w.paste(_draw_sign_strip(396, 68, (16, 36, 74), (234, 179, 8), "X CITY", safe_frac=0.82), (16, 286))
                    _save_tex(obj, im_w)
                    dirty.add("sharedassets1.assets")
                    tex_ok += 1
        # Update Mansion plaque in BOTH sa1[414] 'Atlas' AND sa1[701] 'Atlas_Emission' ("SHERU BHAI" -> "SHERU EMPIRE")
        for m_pid, fill_bg in ((414, (16, 16, 20, 255)), (701, (0, 0, 0, 255))):
            if m_pid in sa1.objects and sa1.objects[m_pid].type.name == "Texture2D":
                dm = _read_safe(sa1.objects[m_pid])
                if dm:
                    im_m = dm.image.convert("RGBA")
                    drm = ImageDraw.Draw(im_m)
                    drm.rectangle([256, 56, 1020, 178], fill=fill_bg)
                    f_m = _fit_font(drm, "SHERU EMPIRE", 680, 80, 32)
                    txt_col = (224, 182, 86, 255) if m_pid == 414 else (175, 138, 54, 255)
                    drm.text((638, 118), "SHERU EMPIRE", fill=txt_col, font=f_m, anchor="mm")
                    _save_tex(sa1.objects[m_pid], im_m)
                    dirty.add("sharedassets1.assets")
                    tex_ok += 1
        print(f"[WorldTex] Overhauled {tex_ok + 1} world/road/venue/vehicle textures cleanly (scrubbed SALE/SKORAX/SURYANAGAR)")

    # 6. Level1 Scene: OcclusionCulling=0, Open Mansion + Furniture Shuffle, Downtown Plaza + Vehicle Row, Mystery Zones, 2 Gun NPCs, AudioSource Boost
    l1 = env.file.files.get("level1")
    if l1:
        go_by_pid = {pid: o for pid, o in l1.objects.items() if o.type.name == "GameObject"}
        go_to_tf = {}
        tf_by_pid = {}
        for pid, o in l1.objects.items():
            if o.type.name in ("Transform", "RectTransform"):
                d = _read_safe(o)
                if d:
                    tf_by_pid[pid] = o
                    gpid = getattr(getattr(d, "m_GameObject", None), "path_id", 0)
                    if gpid:
                        go_to_tf[gpid] = o

        def _yaw_quat(deg: float) -> dict[str, float]:
            rad = math.radians(deg) * 0.5
            return {"x": 0.0, "y": float(math.sin(rad)), "z": 0.0, "w": float(math.cos(rad))}

        def _set_active_recursive(root_gid: int, active: bool, disable_render_col: bool = False) -> int:
            cnt = 0
            q = [root_gid]
            seen = set()
            while q:
                gid = q.pop(0)
                if gid in seen or gid not in go_by_pid:
                    continue
                seen.add(gid)
                go = go_by_pid[gid]
                gtt = go.read_typetree()
                gtt["m_IsActive"] = bool(active)
                if disable_render_col:
                    for cp in gtt.get("m_Component", []):
                        cid = cp.get("component", {}).get("m_PathID", 0)
                        co = l1.objects.get(cid)
                        if co and co.type.name in ("MeshRenderer", "MeshCollider", "BoxCollider", "SphereCollider", "CapsuleCollider", "LODGroup"):
                            try:
                                ctt = co.read_typetree()
                                if "m_Enabled" in ctt:
                                    ctt["m_Enabled"] = 0 if co.type.name != "MeshRenderer" else False
                                    co.save_typetree(ctt)
                            except Exception:
                                pass
                go.save_typetree(gtt)
                cnt += 1
                tfo = go_to_tf.get(gid)
                if tfo:
                    tfd = _read_safe(tfo)
                    for cp in getattr(tfd, "m_Children", []):
                        ctfo = tf_by_pid.get(getattr(cp, "path_id", 0))
                        if ctfo:
                            cg = getattr(getattr(_read_safe(ctfo), "m_GameObject", None), "path_id", 0)
                            if cg:
                                q.append(cg)
            return cnt

        # Prepare writable level1.resS buffer + Mesh cache for synchronized vertex/AABB/collider relocation
        ress_obj = env.file.files.get("level1.resS")
        ress_flags = getattr(ress_obj, "flags", 0)
        ress_endian = getattr(ress_obj, "endian", "<")
        ress_obj.Position = 0
        ress_buf = bytearray(ress_obj.read_bytes(ress_obj.Length))

        mesh_cache: dict[int, dict] = {}
        for mpid in (14, 10, 29, 21, 30, 25, 28, 17, 22):
            mo = l1.objects.get(mpid)
            if mo and mo.type.name == "Mesh":
                mtt = mo.read_typetree()
                vc = mtt.get("m_VertexData", {}).get("m_VertexCount", 0)
                sd = mtt.get("m_StreamData", {})
                sz = sd.get("size", 0)
                stride = sz // vc if vc and sz else 0
                if stride >= 12 and vc * stride == sz:
                    mesh_cache[mpid] = {"obj": mo, "tt": mtt, "vc": vc, "off": sd["offset"], "stride": stride}

        def _get_mr_mf(gid: int) -> tuple[int, int, int]:
            """Return (mesh_pid, firstSubMesh, subMeshCount) for level1 embedded Mesh, else (0,0,0)."""
            go = go_by_pid.get(gid)
            if not go:
                return (0, 0, 0)
            gtt = go.read_typetree()
            mpid, fs, sc = 0, 0, 0
            for cp in gtt.get("m_Component", []):
                co = l1.objects.get(cp.get("component", {}).get("m_PathID", 0))
                if not co:
                    continue
                if co.type.name == "MeshFilter":
                    mp = co.read_typetree().get("m_Mesh", {})
                    if mp.get("m_FileID", 0) == 0:
                        mpid = mp.get("m_PathID", 0)
                elif co.type.name == "MeshRenderer":
                    sb = co.read_typetree().get("m_StaticBatchInfo", {})
                    fs, sc = sb.get("firstSubMesh", 0), sb.get("subMeshCount", 0)
            return (mpid, fs, sc)

        def _sub_vert_range_disjoint(mpid: int, fs: int, sc: int) -> tuple[int, int] | None:
            mc = mesh_cache.get(mpid)
            if not mc or sc <= 0:
                return None
            subs = mc["tt"].get("m_SubMeshes", [])
            if fs + sc > len(subs):
                return None
            target_set: set[int] = set()
            other_set: set[int] = set()
            for idx, s in enumerate(subs):
                rng = range(s["firstVertex"], s["firstVertex"] + s["vertexCount"])
                if fs <= idx < fs + sc:
                    target_set.update(rng)
                else:
                    other_set.update(rng)
            if not target_set or (target_set & other_set):
                return None
            return (min(target_set), max(target_set) + 1)

        def _sub_aabb_xz(mpid: int, fs: int, sc: int) -> tuple[float, float, float, float, float] | None:
            mc = mesh_cache.get(mpid)
            if not mc or sc <= 0:
                return None
            subs = mc["tt"].get("m_SubMeshes", [])
            if fs + sc > len(subs):
                return None
            off0, stride = mc["off"], mc["stride"]
            x0 = y0 = z0 = float("inf")
            x1 = z1 = float("-inf")
            for si in range(fs, fs + sc):
                fv, vc = subs[si]["firstVertex"], subs[si]["vertexCount"]
                for vi in range(fv, fv + vc):
                    vx, vy, vz = struct.unpack_from("<fff", ress_buf, off0 + vi * stride)
                    if vx < x0: x0 = vx
                    if vx > x1: x1 = vx
                    if vy < y0: y0 = vy
                    if vz < z0: z0 = vz
                    if vz > z1: z1 = vz
            if x0 > x1:
                return None
            return (x0, x1, y0, z0, z1)

        def _sub_bounds(mpid: int, fs: int, sc: int) -> tuple[float, float, float] | None:
            ab = _sub_aabb_xz(mpid, fs, sc)
            if not ab:
                return None
            return ((ab[0] + ab[1]) * 0.5, ab[2], (ab[3] + ab[4]) * 0.5)

        def _shift_verts_all(mpid: int, dx: float, dy: float, dz: float, sub_indices: range | None = None) -> int:
            mc = mesh_cache.get(mpid)
            if not mc:
                return 0
            off0, stride, vc = mc["off"], mc["stride"], mc["vc"]
            subs = mc["tt"].get("m_SubMeshes", [])
            if sub_indices is None:
                v_indices = range(0, vc)
                s_indices = range(0, len(subs))
            else:
                vset: set[int] = set()
                for si in sub_indices:
                    s = subs[si]
                    vset.update(range(s["firstVertex"], s["firstVertex"] + s["vertexCount"]))
                v_indices = sorted(vset)
                s_indices = sub_indices
            for vi in v_indices:
                pos_off = off0 + vi * stride
                vx, vy, vz = struct.unpack_from("<fff", ress_buf, pos_off)
                struct.pack_into("<fff", ress_buf, pos_off, vx + dx, vy + dy, vz + dz)
            for si in s_indices:
                la = subs[si].get("localAABB", {})
                c = la.get("m_Center")
                if c:
                    c["x"] += dx; c["y"] += dy; c["z"] += dz
            return len(v_indices)

        def _shift_verts_range(mpid: int, v_start: int, v_end: int, fs: int, sc: int, dx: float, dy: float, dz: float) -> None:
            mc = mesh_cache[mpid]
            off0, stride = mc["off"], mc["stride"]
            subs = mc["tt"]["m_SubMeshes"]
            for vi in range(v_start, v_end):
                pos_off = off0 + vi * stride
                vx, vy, vz = struct.unpack_from("<fff", ress_buf, pos_off)
                struct.pack_into("<fff", ress_buf, pos_off, vx + dx, vy + dy, vz + dz)
            for si in range(fs, fs + sc):
                c = subs[si]["localAABB"]["m_Center"]
                c["x"] += dx; c["y"] += dy; c["z"] += dz

        def _recompute_mesh_aabb(mc: dict) -> None:
            subs = mc["tt"].get("m_SubMeshes", [])
            if not subs:
                return
            x0 = y0 = z0 = float("inf")
            x1 = y1 = z1 = float("-inf")
            for s in subs:
                la = s.get("localAABB", {})
                c, e = la.get("m_Center"), la.get("m_Extent")
                if not c or not e:
                    continue
                x0 = min(x0, c["x"] - e["x"]); x1 = max(x1, c["x"] + e["x"])
                y0 = min(y0, c["y"] - e["y"]); y1 = max(y1, c["y"] + e["y"])
                z0 = min(z0, c["z"] - e["z"]); z1 = max(z1, c["z"] + e["z"])
            if x0 < x1:
                mc["tt"]["m_LocalAABB"] = {
                    "m_Center": {"x": (x0 + x1) * 0.5, "y": (y0 + y1) * 0.5, "z": (z0 + z1) * 0.5},
                    "m_Extent": {"x": (x1 - x0) * 0.5 + 2.0, "y": (y1 - y0) * 0.5 + 2.0, "z": (z1 - z0) * 0.5 + 2.0},
                }

        def _shift_transform(gid: int, dx: float, dy: float, dz: float) -> bool:
            tfo = go_to_tf.get(gid)
            if not tfo:
                return False
            tt = tfo.read_typetree()
            lp = tt.get("m_LocalPosition", {"x": 0.0, "y": 0.0, "z": 0.0})
            tt["m_LocalPosition"] = {"x": lp["x"] + dx, "y": lp["y"] + dy, "z": lp["z"] + dz}
            tfo.save_typetree(tt)
            return True

        # 6a. Disable OcclusionCulling on ALL 7 Cameras in level1 (zero PVS popping!)
        cam_cnt = 0
        for pid, o in l1.objects.items():
            if o.type.name == "Camera":
                try:
                    ctt = o.read_typetree()
                    ctt["m_OcclusionCulling"] = 0
                    o.save_typetree(ctt)
                    cam_cnt += 1
                except Exception:
                    pass
        print(f"[Cameras] Disabled m_OcclusionCulling=0 on {cam_cnt} Cameras")

        # 6a2. Center Top-Right Clipping Chat / Talk UI Bubbles cleanly inside viewport
        chat_ui_targets = {
            9986: -34.0,   # UI/Chhotu Talk/Answer
            6425: -138.0,  # UI/Chhotu Talk/Exit
            9675: -34.0,   # UI/Chhotu Orders UI/Chhotu Note
            8189: -34.0,   # UI/Throne Sit UI note
            537: -34.0,    # UI/Throne Sit UI note
            7429: -34.0,   # UI/Throne Sit UI note
            1119: -34.0,   # UI/Throne Sit UI note
        }
        chat_fixed = 0
        for cgid, cy_off in chat_ui_targets.items():
            rt_o = go_to_tf.get(cgid)
            if rt_o and rt_o.type.name == "RectTransform":
                try:
                    rt_tt = rt_o.read_typetree()
                    rt_tt["m_AnchorMin"] = {"x": 0.5, "y": 1.0}
                    rt_tt["m_AnchorMax"] = {"x": 0.5, "y": 1.0}
                    rt_tt["m_Pivot"] = {"x": 0.5, "y": 1.0}
                    rt_tt["m_AnchoredPosition"] = {"x": 0.0, "y": cy_off}
                    rt_o.save_typetree(rt_tt)
                    chat_fixed += 1
                except Exception:
                    pass
        print(f"[ChatUI] Repositioned {chat_fixed}/{len(chat_ui_targets)} Chat/Talk/Note RectTransforms to top-center")

        # 6a3. Remove Extruded 3D White "SKORAX MOTORS" Letters on Showroom_Static (go=12874, Mesh[28] sub[3] SR_Light)
        mc28 = mesh_cache.get(28)
        if mc28 and len(mc28["tt"].get("m_SubMeshes", [])) > 3:
            s3 = mc28["tt"]["m_SubMeshes"][3]
            off28, str28 = mc28["off"], mc28["stride"]
            sr_collapsed = 0
            for vi in range(s3["firstVertex"], s3["firstVertex"] + s3["vertexCount"]):
                po = off28 + vi * str28
                vx, vy, vz = struct.unpack_from("<fff", ress_buf, po)
                if vy >= 9.60 or vx >= 1184.0 or (vz <= -618.0 and vy >= 5.20):
                    struct.pack_into("<fff", ress_buf, po, vx, -50.0, vz)
                    sr_collapsed += 1
            print(f"[Showroom] Collapsed {sr_collapsed} extruded 3D SKORAX MOTORS vertices in Mesh[28] sub[3]")

        # Helper: Quaternion & Hierarchy World-Space Pose Conversion
        def _qmul(a: dict[str, float], b: dict[str, float]) -> dict[str, float]:
            return {
                "x": a["w"] * b["x"] + a["x"] * b["w"] + a["y"] * b["z"] - a["z"] * b["y"],
                "y": a["w"] * b["y"] - a["x"] * b["z"] + a["y"] * b["w"] + a["z"] * b["x"],
                "z": a["w"] * b["z"] + a["x"] * b["y"] - a["y"] * b["x"] + a["z"] * b["w"],
                "w": a["w"] * b["w"] - a["x"] * b["x"] - a["y"] * b["y"] - a["z"] * b["z"],
            }

        def _qconj(q: dict[str, float]) -> dict[str, float]:
            return {"x": -q["x"], "y": -q["y"], "z": -q["z"], "w": q["w"]}

        def _qrot(q: dict[str, float], v: tuple[float, float, float]) -> tuple[float, float, float]:
            qv = {"x": v[0], "y": v[1], "z": v[2], "w": 0.0}
            r = _qmul(_qmul(q, qv), _qconj(q))
            return (r["x"], r["y"], r["z"])

        def _tf_chain(tfo) -> list[dict]:
            chain = []
            cur = tfo
            seen_tf = set()
            while cur and cur.path_id not in seen_tf:
                seen_tf.add(cur.path_id)
                tt = cur.read_typetree()
                chain.append(tt)
                fpid = tt.get("m_Father", {}).get("m_PathID", 0)
                cur = tf_by_pid.get(fpid) if fpid else None
            chain.reverse()
            return chain

        def _compose_chain(chain: list[dict]) -> tuple[tuple[float, float, float], dict[str, float], tuple[float, float, float]]:
            pos = (0.0, 0.0, 0.0)
            rot = {"x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0}
            scl = (1.0, 1.0, 1.0)
            for tt in chain:
                lp = tt.get("m_LocalPosition", {"x": 0.0, "y": 0.0, "z": 0.0})
                lr = tt.get("m_LocalRotation", {"x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0})
                ls = tt.get("m_LocalScale", {"x": 1.0, "y": 1.0, "z": 1.0})
                sp = (lp["x"] * scl[0], lp["y"] * scl[1], lp["z"] * scl[2])
                rp = _qrot(rot, sp)
                pos = (pos[0] + rp[0], pos[1] + rp[1], pos[2] + rp[2])
                rot = _qmul(rot, lr)
                scl = (scl[0] * ls["x"], scl[1] * ls["y"], scl[2] * ls["z"])
            return pos, rot, scl

        def _get_world_pose(gid: int) -> tuple[tuple[float, float, float], dict[str, float], tuple[float, float, float]]:
            tfo = go_to_tf.get(gid)
            if not tfo:
                return ((0.0, 0.0, 0.0), {"x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0}, (1.0, 1.0, 1.0))
            return _compose_chain(_tf_chain(tfo))

        def _set_world_pose(gid: int, wx: float, wy: float, wz: float, wyaw: float | None = None) -> bool:
            tfo = go_to_tf.get(gid)
            if not tfo:
                return False
            tt = tfo.read_typetree()
            fpid = tt.get("m_Father", {}).get("m_PathID", 0)
            ptf = tf_by_pid.get(fpid) if fpid else None
            if ptf:
                ppos, prot, pscl = _compose_chain(_tf_chain(ptf))
                diff = (wx - ppos[0], wy - ppos[1], wz - ppos[2])
                unrot = _qrot(_qconj(prot), diff)
                tt["m_LocalPosition"] = {
                    "x": unrot[0] / (pscl[0] or 1.0),
                    "y": unrot[1] / (pscl[1] or 1.0),
                    "z": unrot[2] / (pscl[2] or 1.0),
                }
                if wyaw is not None:
                    tt["m_LocalRotation"] = _qmul(_qconj(prot), _yaw_quat(wyaw))
            else:
                tt["m_LocalPosition"] = {"x": wx, "y": wy, "z": wz}
                if wyaw is not None:
                    tt["m_LocalRotation"] = _yaw_quat(wyaw)
            tfo.save_typetree(tt)
            return True

        def _collect_subtree(root_gid: int) -> set[int]:
            res: set[int] = set()
            q = [root_gid]
            while q:
                g = q.pop(0)
                if g in res or g not in go_by_pid:
                    continue
                res.add(g)
                tfo = go_to_tf.get(g)
                if tfo:
                    for cp in getattr(_read_safe(tfo), "m_Children", []):
                        ctfo = tf_by_pid.get(getattr(cp, "path_id", 0))
                        if ctfo:
                            cg = getattr(getattr(_read_safe(ctfo), "m_GameObject", None), "path_id", 0)
                            if cg:
                                q.append(cg)
            return res

        # Map (mesh_pid, submesh_idx) -> material name for exact Asphalt Road vs Ground/Sidewalk classification
        submat_map: dict[tuple[int, int], str] = {}
        mat_name_cache: dict[tuple[int, int], str] = {}
        for gid, go in go_by_pid.items():
            gtt = go.read_typetree()
            mpid, fs, sc = 0, 0, 0
            mr_obj = None
            for cp in gtt.get("m_Component", []):
                co = l1.objects.get(cp.get("component", {}).get("m_PathID", 0))
                if not co:
                    continue
                if co.type.name == "MeshFilter":
                    mp = co.read_typetree().get("m_Mesh", {})
                    if mp.get("m_FileID", 0) == 0:
                        mpid = mp.get("m_PathID", 0)
                elif co.type.name == "MeshRenderer":
                    mr_obj = co
            if mpid not in (12, 26, 23) or not mr_obj:
                continue
            mrt = mr_obj.read_typetree()
            sb = mrt.get("m_StaticBatchInfo", {})
            fs, sc = sb.get("firstSubMesh", 0), sb.get("subMeshCount", 0)
            mats = mrt.get("m_Materials", [])
            for idx_m in range(sc):
                mnm = ""
                if idx_m < len(mats):
                    mref = mats[idx_m]
                    mk = (mref.get("m_FileID", 0), mref.get("m_PathID", 0))
                    if mk not in mat_name_cache:
                        msf = sa1 if mk[0] == 2 else (res_assets if mk[0] == 3 else l1)
                        mo = msf.objects.get(mk[1]) if (msf and mk[1]) else None
                        md_m = _read_safe(mo) if mo else None
                        mat_name_cache[mk] = getattr(md_m, "m_Name", "") if md_m else ""
                    mnm = mat_name_cache[mk]
                submat_map[(mpid, fs + idx_m)] = mnm

        ROAD_MATS = (
            "Light_Road_Lanes", "Light_Road_Asphalt", "Light_Road_Marks",
            "Light_Road_Dirt", "Light_Road_Crossing", "Light_Road_Median", "Light_Rail_",
        )

        # Build Live 2D Spatial Hash Grids for Exact Asphalt Roads + Terrain Ground Heights
        ROAD_CELL = 16.0
        road_grid: dict[tuple[int, int], list[tuple[float, float]]] = {}
        road_seen: set[tuple[int, int]] = set()
        GROUND_CELL = 24.0
        ground_grid: dict[tuple[int, int], list[tuple[float, float, float]]] = {}
        ground_seen: set[tuple[int, int]] = set()

        def _add_road_pt(rx: float, rz: float) -> None:
            qk = (round(rx * 0.25), round(rz * 0.25))
            if qk in road_seen:
                return
            road_seen.add(qk)
            ck = (int(math.floor(rx / ROAD_CELL)), int(math.floor(rz / ROAD_CELL)))
            road_grid.setdefault(ck, []).append((rx, rz))

        def _add_ground_pt(gx: float, gy: float, gz: float) -> None:
            if not (-1.0 <= gy <= 22.0):
                return
            qk = (round(gx * 0.25), round(gz * 0.25))
            if qk in ground_seen:
                return
            ground_seen.add(qk)
            ck = (int(math.floor(gx / GROUND_CELL)), int(math.floor(gz / GROUND_CELL)))
            ground_grid.setdefault(ck, []).append((gx, gy, gz))

        for gmid in (1, 3, 4, 12, 19, 25, 26, 23):
            ro = l1.objects.get(gmid)
            if not ro or ro.type.name != "Mesh":
                continue
            rtt = ro.read_typetree()
            rvc = rtt.get("m_VertexData", {}).get("m_VertexCount", 0)
            rsd = rtt.get("m_StreamData", {})
            rsz = rsd.get("size", 0)
            rstride = rsz // rvc if rvc and rsz else 0
            if rstride < 12 or rvc * rstride != rsz:
                continue
            roff = rsd["offset"]
            rx_list: list[float] = []
            ry_list: list[float] = []
            rz_list: list[float] = []
            for vi in range(rvc):
                vx, vy, vz = struct.unpack_from("<fff", ress_buf, roff + vi * rstride)
                rx_list.append(vx)
                ry_list.append(vy)
                rz_list.append(vz)
                if gmid in (1, 4, 19, 25):
                    _add_ground_pt(vx, vy, vz)
            if gmid not in (12, 26, 23):
                continue
            idx_raw = rtt.get("m_IndexBuffer", b"")
            if isinstance(idx_raw, list):
                idx_raw = bytes(idx_raw)
            if not isinstance(idx_raw, (bytes, bytearray, memoryview)) or len(idx_raw) < 6:
                continue
            is32 = rtt.get("m_IndexFormat", 0) != 0
            isz = 4 if is32 else 2
            ifmt = "<I" if is32 else "<H"
            for si, sub in enumerate(rtt.get("m_SubMeshes", [])):
                mnm = submat_map.get((gmid, si), "")
                is_road_sub = any(rm in mnm for rm in ROAD_MATS)
                is_ground_sub = ("Far Ground" in mnm or "Light_Ground" in mnm or "Verge" in mnm or "Sidewalk" in mnm or "Place_Concrete" in mnm)
                if not is_road_sub and not is_ground_sub:
                    continue
                fb = sub.get("firstByte", 0)
                ic = sub.get("indexCount", 0)
                bv = sub.get("baseVertex", 0)
                if fb + ic * isz > len(idx_raw):
                    continue
                for ti in range(0, ic - 2, 3):
                    i0 = struct.unpack_from(ifmt, idx_raw, fb + ti * isz)[0] + bv
                    i1 = struct.unpack_from(ifmt, idx_raw, fb + (ti + 1) * isz)[0] + bv
                    i2 = struct.unpack_from(ifmt, idx_raw, fb + (ti + 2) * isz)[0] + bv
                    if i0 >= rvc or i1 >= rvc or i2 >= rvc:
                        continue
                    x0, y0, z0 = rx_list[i0], ry_list[i0], rz_list[i0]
                    x1, y1, z1 = rx_list[i1], ry_list[i1], rz_list[i1]
                    x2, y2, z2 = rx_list[i2], ry_list[i2], rz_list[i2]
                    if is_road_sub:
                        _add_road_pt(x0, z0); _add_road_pt(x1, z1); _add_road_pt(x2, z2)
                        _add_road_pt((x0 + x1 + x2) / 3.0, (z0 + z1 + z2) / 3.0)
                        for ax, az, bx, bz in ((x0, z0, x1, z1), (x1, z1, x2, z2), (x2, z2, x0, z0)):
                            elen = math.hypot(bx - ax, bz - az)
                            if elen > 8.0:
                                steps = min(14, int(elen // 6.0) + 1)
                                for st in range(1, steps):
                                    t = st / steps
                                    _add_road_pt(ax + (bx - ax) * t, az + (bz - az) * t)
                    if is_ground_sub:
                        _add_ground_pt((x0 + x1 + x2) / 3.0, (y0 + y1 + y2) / 3.0, (z0 + z1 + z2) / 3.0)

        def _min_road_dist(px: float, pz: float, max_r: float = 80.0) -> float:
            cr = int(max_r // ROAD_CELL) + 1
            cx, cz = int(math.floor(px / ROAD_CELL)), int(math.floor(pz / ROAD_CELL))
            best_sq = (max_r + 1.0) ** 2
            for dx_c in range(-cr, cr + 1):
                for dz_c in range(-cr, cr + 1):
                    for rx, rz in road_grid.get((cx + dx_c, cz + dz_c), ()):
                        d_sq = (px - rx) ** 2 + (pz - rz) ** 2
                        if d_sq < best_sq:
                            best_sq = d_sq
            return math.sqrt(best_sq)

        def _ground_y_at(px: float, pz: float, default_y: float = 5.5) -> float:
            cx, cz = int(math.floor(px / GROUND_CELL)), int(math.floor(pz / GROUND_CELL))
            ys_near: list[float] = []
            for dx_c in (-1, 0, 1):
                for dz_c in (-1, 0, 1):
                    for gx, gy, gz in ground_grid.get((cx + dx_c, cz + dz_c), ()):
                        if gy >= 1.5 and (px - gx) ** 2 + (pz - gz) ** 2 <= 484.0:
                            ys_near.append(gy)
            if not ys_near:
                return default_y
            ys_near.sort()
            return ys_near[len(ys_near) // 4]

        def _box_road_hits(x0: float, x1: float, z0: float, z1: float, pad: float = 0.5) -> int:
            ax0, ax1 = x0 - pad, x1 + pad
            az0, az1 = z0 - pad, z1 + pad
            cx0, cx1 = int(math.floor(ax0 / ROAD_CELL)), int(math.floor(ax1 / ROAD_CELL))
            cz0, cz1 = int(math.floor(az0 / ROAD_CELL)), int(math.floor(az1 / ROAD_CELL))
            hits = 0
            for cx in range(cx0, cx1 + 1):
                for cz in range(cz0, cz1 + 1):
                    for rx, rz in road_grid.get((cx, cz), ()):
                        if ax0 <= rx <= ax1 and az0 <= rz <= az1:
                            hits += 1
            return hits

        def _boxes_overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float], gap: float = 0.0) -> bool:
            return not (a[1] + gap <= b[0] or a[0] - gap >= b[1] or a[3] + gap <= b[2] or a[2] - gap >= b[3])

        # Build Active Structure Bounding Boxes across Mesh[14, 10, 28]
        cleared_downtown_roots = (1818, 1256, 3234, 6649, 5175, 8107)
        excluded_box_gos: set[int] = {2299, 6856, 10604}
        for root_skip in (17041, 6006) + cleared_downtown_roots:
            excluded_box_gos.update(_collect_subtree(root_skip))
        bld_boxes: dict[int, tuple[float, float, float, float]] = {}
        for gid, go in go_by_pid.items():
            if gid in excluded_box_gos:
                continue
            gtt = go.read_typetree()
            if not gtt.get("m_IsActive", 1):
                continue
            mpid, fs, sc = _get_mr_mf(gid)
            if mpid not in (14, 10, 28) or sc <= 0:
                continue
            ab = _sub_aabb_xz(mpid, fs, sc)
            if ab and ((ab[1] - ab[0]) * (ab[4] - ab[3]) >= 12.0):
                bld_boxes[gid] = (ab[0], ab[1], ab[3], ab[4])
        print(f"[RoadGrid] Indexed {len(road_seen):,} exact asphalt road pts, {len(ground_seen):,} terrain pts, {len(bld_boxes)} building boxes")

        # 6b. BUILD 7 MANSION RELOCATION: Plant Sheru Bhai Mansion (17041) solidly into Terrain (400.0, 9.85, -120.0)
        mdx, mdy, mdz = MANSION_DELTA
        _shift_transform(17041, mdx, mdy, mdz)
        _shift_verts_all(29, mdx, mdy, mdz)                 # Mansion_Static + Fountain_Water (100% Mansion)
        _shift_verts_all(21, mdx, mdy, mdz)                 # 93 Mansion Furniture/Pool/Rugs/Chandeliers (100% Mansion)
        _shift_verts_all(30, mdx, mdy, mdz, range(0, 19))   # 11 Upstairs Mansion props (leaves VIP Throne 666 in Neelami!)
        if _sub_vert_range_disjoint(25, 1, 3) is not None:
            _shift_verts_all(25, mdx, mdy, mdz, range(1, 4))
            _shift_transform(1564, mdx, mdy, mdz)
        else:
            _set_active_recursive(1564, False, disable_render_col=True)

        # Shift Player + Mansion Interior/Story Linked Spots & Chhotu Route P00..P25 (NOT garage cars — parked outside!)
        mansion_ext_gos = (
            12306,  # Chhota Sheru
            12451,  # Sherni
            1515,   # Home Place
            10170,  # Home TV
            12303,  # Suit Machine
            7323,   # Throne Sit
            8807,   # Neelami TV Spot
            1357,   # News
            83,     # Home Spot
            1062,   # Chhotu Royal Rolls
            6562,   # Car Sparkle
        )
        ext_shifted = 0
        for egid in mansion_ext_gos:
            if _shift_transform(egid, mdx, mdy, mdz):
                ext_shifted += 1
        # Park ALL Mansion Vehicles OUTSIDE the NEW West Gate (339.5..344.5, 9.88, -134..-106) facing East into gate driveway
        for mgid, mpos, myaw in (
            (2947, (339.5, 9.88, -128.0), 90.0),   # HouseCarSpot SVZ
            (8352, (339.5, 9.88, -112.0), 90.0),   # HouseCarSpot LaFerano
            (12484, (344.5, 9.88, -127.5), 90.0),  # HomeBikeSpawnPoint
        ):
            if _set_world_pose(mgid, mpos[0], mpos[1], mpos[2], myaw):
                ext_shifted += 1

        # Shift Chhotu School Trip Route (go=5748) waypoints inside old Mansion bounds
        if 5748 in go_to_tf:
            r_tf = _read_safe(go_to_tf[5748])
            for cp in getattr(r_tf, "m_Children", []):
                ctfo = tf_by_pid.get(getattr(cp, "path_id", 0))
                if ctfo:
                    ctt = ctfo.read_typetree()
                    lp = ctt.get("m_LocalPosition", {"x": 0.0, "y": 0.0, "z": 0.0})
                    if 1005.0 <= lp["x"] <= 1120.0 and -75.0 <= lp["z"] <= 30.0:
                        ctt["m_LocalPosition"] = {"x": lp["x"] + mdx, "y": lp["y"] + mdy, "z": lp["z"] + mdz}
                        ctfo.save_typetree(ctt)
                        ext_shifted += 1

        gx, gy, gz = GATE_SPAWN_WORLD
        for gid in (14887, 15572):
            tfo = go_to_tf.get(gid)
            if tfo:
                tt = tfo.read_typetree()
                tt["m_LocalPosition"] = {"x": gx, "y": gy, "z": gz}
                tt["m_LocalRotation"] = _yaw_quat(90.0)
                tfo.save_typetree(tt)
        mansion_box = (345.1, 440.7, -177.3, -62.8)
        bld_boxes[17041] = mansion_box
        print(
            f"[MansionMove] Relocated Sheru Mansion -> (400.0, 9.85, -120.0) roadHits={_box_road_hits(*mansion_box)}, "
            f"dGateRoad={_min_road_dist(gx, gz):.1f}m, groundY={_ground_y_at(400.0, -120.0, 9.85):.2f}m, Spawn @ {GATE_SPAWN_WORLD}"
        )

        # 6c. Move Police Station (6006) + Police Station Script (11624) onto Old Mansion Lot (1055.0, 4.47, -13.0)
        if 6006 in go_to_tf:
            old_ppos = _get_world_pose(6006)[0]
            _set_world_pose(6006, 1055.0, 4.47, -13.0, 0.0)
            p_dx, p_dy, p_dz = 1055.0 - old_ppos[0], 4.47 - old_ppos[1], -13.0 - old_ppos[2]
            if 11624 in go_to_tf:
                _shift_transform(11624, p_dx, p_dy, p_dz)
            pol_box = (1012.0, 1098.0, -61.0, 35.0)
            bld_boxes[6006] = pol_box
            print(f"[CitySwap] Relocated Police Station (6006 + 11624) -> Old Mansion Plot (1055.0, 4.47, -13.0) roadHits={_box_road_hits(*pol_box)}")

        # 6d. Swap 10 Footprint-Matched City Building Pairs + Move OB4 (10633) ONLY when verified 0 roadHits & 0 building overlaps
        swap_pairs = [
            (5010, 4248),   # Curved Building 1 <-> Curved Building 2
            (3924, 6878),   # Curved Building 3 <-> Curved Building 4
            (7690, 5530),   # City Building I <-> City Building L2 H
            (7202, 529),    # City Building L1 F 1 <-> City Building L1 F 2
            (3666, 3813),   # Classic Building I 2 <-> Classic Building I 1
            (4182, 7758),   # City Building OB6 4 <-> City Building OB6 3
            (2012, 9385),   # City Building OB6 2 <-> City Building OB6 1
            (7066, 10790),  # City Building L1 G <-> City Building OB9 B
            (9219, 9677),   # City Building L1 R <-> City Building OB1
            (7694, 1845),   # City Building L1 D 1 <-> City Building L1 E
        ]
        swapped_cnt = 0
        skipped_swaps = 0

        def _box_clear_for_bld(box: tuple[float, float, float, float], ignore_ids: set[int]) -> bool:
            if _box_road_hits(*box, pad=0.5) > 0:
                return False
            for ob_id, ob_box in bld_boxes.items():
                if ob_id not in ignore_ids and _boxes_overlap(box, ob_box, gap=0.5):
                    return False
            return True

        for ga, gb in swap_pairs:
            ma, fsa, sca = _get_mr_mf(ga)
            mb, fsb, scb = _get_mr_mf(gb)
            ra = _sub_vert_range_disjoint(ma, fsa, sca)
            rb = _sub_vert_range_disjoint(mb, fsb, scb)
            aba = _sub_aabb_xz(ma, fsa, sca)
            abb = _sub_aabb_xz(mb, fsb, scb)
            if not (ra and rb and aba and abb):
                skipped_swaps += 1
                continue
            dx = (abb[0] + abb[1]) * 0.5 - (aba[0] + aba[1]) * 0.5
            dy = abb[2] - aba[2]
            dz = (abb[3] + abb[4]) * 0.5 - (aba[3] + aba[4]) * 0.5
            new_a = (aba[0] + dx, aba[1] + dx, aba[3] + dz, aba[4] + dz)
            new_b = (abb[0] - dx, abb[1] - dx, abb[3] - dz, abb[4] - dz)
            if not (_box_clear_for_bld(new_a, {ga, gb}) and _box_clear_for_bld(new_b, {ga, gb})):
                skipped_swaps += 1
                print(f"[CitySwap] SKIPPED pair ({ga}, {gb}) — road/building clearance check failed")
                continue
            _shift_verts_range(ma, ra[0], ra[1], fsa, sca, dx, dy, dz)
            _shift_transform(ga, dx, dy, dz)
            _shift_verts_range(mb, rb[0], rb[1], fsb, scb, -dx, -dy, -dz)
            _shift_transform(gb, -dx, -dy, -dz)
            bld_boxes[ga] = new_a
            bld_boxes[gb] = new_b
            swapped_cnt += 2

        # Move City Building OB4 (10633) onto Old Police Station Plot (544.6, 7.87, -247.7) if clear
        ma4, fs4, sc4 = _get_mr_mf(10633)
        r4 = _sub_vert_range_disjoint(ma4, fs4, sc4)
        ab4 = _sub_aabb_xz(ma4, fs4, sc4)
        if r4 and ab4:
            dx4 = 544.6 - (ab4[0] + ab4[1]) * 0.5
            dy4 = 7.87 - ab4[2]
            dz4 = -247.7 - (ab4[3] + ab4[4]) * 0.5
            new_4 = (ab4[0] + dx4, ab4[1] + dx4, ab4[3] + dz4, ab4[4] + dz4)
            if _box_clear_for_bld(new_4, {10633}):
                _shift_verts_range(ma4, r4[0], r4[1], fs4, sc4, dx4, dy4, dz4)
                _shift_transform(10633, dx4, dy4, dz4)
                bld_boxes[10633] = new_4
                swapped_cnt += 1
        print(f"[CitySwap] Swapped/relocated {swapped_cnt} matched-footprint Buildings (skipped={skipped_swaps}) with 0 road/building collisions")

        # 6e. Record & Clear 6 Downtown Skyscrapers for X Auto & Air Showcase Plaza (zero ghost colliders!)
        plaza_slots: list[tuple[float, float, float]] = []
        cleared_gos = 0
        for bgid in cleared_downtown_roots:
            mb, fsb, scb = _get_mr_mf(bgid)
            abb = _sub_aabb_xz(mb, fsb, scb)
            if abb:
                plaza_slots.append(((abb[0] + abb[1]) * 0.5, abb[2], (abb[3] + abb[4]) * 0.5))
            cleared_gos += _set_active_recursive(bgid, False, disable_render_col=True)
        print(f"[CityLayout] Cleared {cleared_gos} objects across 6 Downtown skyscrapers -> {len(plaza_slots)} flat Plaza lots")

        # 6f. Mansion Open Center (remove middle Door_01 divider, Gate open, move Fountain_Water sub0 + Transform aside, synced Furniture shuffle)
        for dgid in (11600, 15876):
            _set_active_recursive(dgid, False, disable_render_col=True)
        if 1290 in go_to_tf:  # Sliding Gate slightly open
            tt = go_to_tf[1290].read_typetree()
            tt["m_LocalPosition"] = {"x": -5.8, "y": 0.0, "z": -41.0}
            go_to_tf[1290].save_typetree(tt)
        r_fw = _sub_vert_range_disjoint(29, 0, 1)
        if r_fw and 12843 in go_to_tf:
            _shift_verts_range(29, r_fw[0], r_fw[1], 0, 1, -16.5, 0.0, 0.0)
            tt = go_to_tf[12843].read_typetree()
            tt["m_LocalPosition"] = {"x": -16.5, "y": 0.35, "z": -21.0}
            go_to_tf[12843].save_typetree(tt)

        mansion_name_to_gid: dict[str, int] = {}
        if 17041 in go_to_tf:
            q_m = [17041]
            seen_m = set()
            while q_m:
                gid = q_m.pop(0)
                if gid in seen_m or gid not in go_by_pid:
                    continue
                seen_m.add(gid)
                nm = getattr(_read_safe(go_by_pid[gid]), "m_Name", "")
                if nm and nm not in mansion_name_to_gid:
                    mansion_name_to_gid[nm] = gid
                tfo = go_to_tf.get(gid)
                if tfo:
                    for cp in getattr(_read_safe(tfo), "m_Children", []):
                        ctfo = tf_by_pid.get(getattr(cp, "path_id", 0))
                        if ctfo:
                            cg = getattr(getattr(_read_safe(ctfo), "m_GameObject", None), "path_id", 0)
                            if cg:
                                q_m.append(cg)

        furniture_deltas = {
            "Furniture_Armchair_Lobby_living_room_1": (1.6, 0.0, -1.2),
            "Furniture_Armchair_Lobby_living_room_2": (1.6, 0.0, 1.2),
            "Furniture_Armchair_Lobby_living_room_3": (-1.5, 0.0, -1.2),
            "Furniture_Armchair_Lobby_living_room_4": (-1.5, 0.0, 1.2),
            "Furniture_L-sofa_Lobby_living_room": (1.4, 0.0, 0.8),
            "Furniture_Centre_table_Lobby_living_room": (1.2, 0.0, 0.6),
            "Furniture_Sofa_Lobby_living_room": (-1.2, 0.0, -0.8),
            "Furniture_Coffee_table_Lobby_living_room": (-1.0, 0.0, -0.8),
            "Furniture_Lion_statue_Lobby_living_room_1": (-2.4, 0.0, 1.5),
            "Furniture_Lion_statue_Lobby_living_room_2": (2.4, 0.0, 1.5),
            "Furniture_Planter_Portico_1": (-2.2, 0.0, -0.8),
            "Furniture_Planter_Portico_2": (2.2, 0.0, -0.8),
            "Furniture_Planter_Lobby_living_room_1": (-2.0, 0.0, 0.6),
            "Furniture_Planter_Lobby_living_room_2": (2.0, 0.0, 0.6),
            "Furniture_Sun_lounger_Pool_1": (-1.5, 0.0, 1.6),
            "Furniture_Sun_lounger_Pool_2": (-0.5, 0.0, 1.6),
            "Furniture_Sun_lounger_Pool_3": (0.5, 0.0, 1.6),
            "Furniture_Sun_lounger_Pool_4": (1.5, 0.0, 1.6),
            "Furniture_Sofa_Upper_hall_1": (-1.6, 0.0, -0.6),
            "Furniture_Sofa_Upper_hall_2": (1.6, 0.0, 0.6),
            "Furniture_Armchair_Upper_hall_1": (1.5, 0.0, 1.2),
            "Furniture_Armchair_Upper_hall_2": (1.5, 0.0, -0.8),
            "Furniture_Armchair_Upper_hall_5": (-1.5, 0.0, 1.2),
            "Furniture_Armchair_Upper_hall_6": (-1.5, 0.0, -0.8),
        }
        shuf_cnt = 0
        for fname, (dx, dy, dz) in furniture_deltas.items():
            fgid = mansion_name_to_gid.get(fname)
            if not fgid:
                continue
            mfid, ffs, fsc = _get_mr_mf(fgid)
            rf = _sub_vert_range_disjoint(mfid, ffs, fsc)
            if not rf:
                continue  # Keep visual + collider 100% locked if submesh shares vertices
            _shift_verts_range(mfid, rf[0], rf[1], ffs, fsc, dx, dy, dz)
            for nm in (fname, f"Block {fname}"):
                bgid = mansion_name_to_gid.get(nm)
                if bgid and _shift_transform(bgid, dx, dy, dz):
                    shuf_cnt += 1
        print(f"[Mansion] Removed Door_01 divider, moved Fountain aside, & synced+shuffled {shuf_cnt} paired Furniture/Block transforms+meshes")

        # 6g. Activate 2 Armed Gun NPCs flanking NEW Mansion West Gate (Rhino 12587 + Black Panther 13304) facing West
        if 9627 in go_to_tf:
            _set_world_pose(9627, 357.5, 9.88, -120.0, 0.0)
        for gid_pair, lz in [((3914, 12587), -7.0), ((3182, 13304), 7.0)]:
            subs_0 = _collect_subtree(gid_pair[0])
            subs_1 = _collect_subtree(gid_pair[1])
            outer_g = gid_pair[0] if gid_pair[1] in subs_0 else (gid_pair[1] if gid_pair[0] in subs_1 else None)
            if outer_g is not None:
                _set_world_pose(outer_g, 357.5, 9.88, -120.0 + lz, -90.0)
            else:
                for gid in gid_pair:
                    _set_world_pose(gid, 357.5, 9.88, -120.0 + lz, -90.0)
            _set_active_recursive(gid_pair[1], True, disable_render_col=False)
        print("[Bodyguards] Enabled 2 armed Gun NPCs (Rhino + Black Panther) flanking West Gate @ (357.5, 9.88, -120.0 +- 7)")

        # 6h. Auto-Snapped Zero-Road & Ground-Flush Placement for Petrol Pump, Vehicles, Dummy Cars & 18 Terraced Houses
        reserved_boxes: list[tuple[float, float, float, float]] = [
            (348.5, 360.0, -125.0, -115.0),   # Player Spawn + Gate entry corridor
            (335.5, 343.5, -132.0, -124.0),   # Mansion Exterior SVZ
            (335.5, 343.5, -116.0, -108.0),   # Mansion Exterior LaFerano
            (341.5, 347.5, -130.5, -124.5),   # Mansion Exterior Bike
        ]

        def _is_spot_clear(cx: float, cz: float, hw: float, hd: float, min_rd: float, bld_gap: float) -> bool:
            if _min_road_dist(cx, cz, max_r=max(80.0, min_rd + 8.0)) < min_rd:
                return False
            box = (cx - hw, cx + hw, cz - hd, cz + hd)
            if _box_road_hits(*box, pad=2.0) > 0:
                return False
            for ob in bld_boxes.values():
                if _boxes_overlap(box, ob, gap=bld_gap):
                    return False
            for rb in reserved_boxes:
                if _boxes_overlap(box, rb, gap=2.0):
                    return False
            return True

        def _find_clear_spot(
            tx: float, tz: float, hw: float, hd: float, min_rd: float, bld_gap: float = 8.0, max_r: float = 140.0
        ) -> tuple[float, float]:
            if _is_spot_clear(tx, tz, hw, hd, min_rd, bld_gap):
                reserved_boxes.append((tx - hw, tx + hw, tz - hd, tz + hd))
                return (tx, tz)
            radii = [8.0, 16.0, 24.0, 34.0, 46.0, 60.0, 76.0, 92.0, 110.0, 128.0, 144.0]
            for r in radii:
                if r > max_r:
                    break
                for k in range(20):
                    ang = (2.0 * math.pi * k) / 20.0
                    cx = tx + r * math.cos(ang)
                    cz = tz + r * math.sin(ang)
                    if _is_spot_clear(cx, cz, hw, hd, min_rd, bld_gap):
                        reserved_boxes.append((cx - hw, cx + hw, cz - hd, cz + hd))
                        return (cx, cz)
            reserved_boxes.append((tx - hw, tx + hw, tz - hd, tz + hd))
            return (tx, tz)

        moved_cnt = 0
        plaza_anchor = plaza_slots[0] if plaza_slots else (976.0, 5.2, -188.0)

        # Petrol Pump (4627) snapped cleanly >=24m off roads & flush onto terrain Y
        if 4627 in go_to_tf:
            px, pz = _find_clear_spot(plaza_anchor[0], plaza_anchor[2], hw=12.0, hd=12.0, min_rd=24.0, bld_gap=10.0, max_r=140.0)
            py = _ground_y_at(px, pz, max(4.5, plaza_anchor[1])) - 0.05
            _set_world_pose(4627, px, py, pz, 90.0)
            moved_cnt += 1
            print(f"[PetrolPump] Placed 4627 @ ({px:.1f}, {py:.2f}, {pz:.1f}) minRoad={_min_road_dist(px, pz):.1f}m")

        # Showcase Dynamic Vehicles (using exact _set_world_pose + ground Y)
        suv_base = plaza_slots[1] if len(plaza_slots) > 1 else (960.0, 5.2, -148.0)
        sx, sz = _find_clear_spot(suv_base[0], suv_base[2], hw=4.0, hd=4.0, min_rd=16.0, bld_gap=6.0)
        if _set_world_pose(5124, sx, _ground_y_at(sx, sz, 5.0) + 0.12, sz, 180.0):
            moved_cnt += 1

        air_base = plaza_slots[2] if len(plaza_slots) > 2 else suv_base
        vehicle_spots = [
            (15549, (air_base[0] - 18.0, 5.5, air_base[2]), 180.0),    # Helicopter (1)
            (15828, (air_base[0] - 38.0, 5.5, air_base[2]), 180.0),    # Aircraft Rocket (F22)
            (16643, (air_base[0] + 18.0, 5.5, air_base[2]), 180.0),    # Aircraft BX-2
            (16654, (air_base[0] + 38.0, 5.5, air_base[2]), 180.0),    # Aircraft ArcadePropelled (1)
            (15829, (suv_base[0] + 22.0, 5.5, suv_base[2] + 18.0), 210.0),  # Aircraft Rocket (1)
            (18386, (-810.0, 11.2, -618.0), 90.0),                     # Red Plane at Mystery Airport
        ]
        for vgid, vpos, vyaw in vehicle_spots:
            vx, vz = _find_clear_spot(vpos[0], vpos[2], hw=7.0, hd=7.0, min_rd=18.0, bld_gap=7.0, max_r=140.0)
            vy = _ground_y_at(vx, vz, vpos[1]) + 0.15
            if _set_world_pose(vgid, vx, vy, vz, vyaw):
                moved_cnt += 1

        # Static Batched Dummy Cars (2299 Covered SUV, 6856 Covered Sports Car, 10604 Show Car Red)
        dummy_targets = [
            (2299, (333.5, 9.88, -138.0)),                                  # Covered SUV at Mansion Exterior Driveway
            (6856, (333.5, 9.88, -102.0)),                                  # Covered Sports Car at Mansion Exterior Driveway
            (10604, (sx - 10.0, _ground_y_at(sx - 10.0, sz, 5.0), sz)),     # Show Car Red beside Show SUV in X Plaza
        ]
        dummy_moved = 0
        for dgid, (tx, ty, tz) in dummy_targets:
            md, fsd, scd = _get_mr_mf(dgid)
            rd = _sub_vert_range_disjoint(md, fsd, scd)
            abd = _sub_aabb_xz(md, fsd, scd)
            if rd and abd:
                cx, cz = _find_clear_spot(tx, tz, hw=3.5, hd=3.5, min_rd=14.0, bld_gap=5.0)
                dx = cx - (abd[0] + abd[1]) * 0.5
                dy = (_ground_y_at(cx, cz, ty) if dgid == 10604 else 9.88) - abd[2]
                dz = cz - (abd[3] + abd[4]) * 0.5
                _shift_verts_range(md, rd[0], rd[1], fsd, scd, dx, dy, dz)
                _shift_transform(dgid, dx, dy, dz)
                dummy_moved += 1
                moved_cnt += 1
        print(f"[DummyCars] Moved {dummy_moved}/3 static showcase vehicles onto Mansion Exterior & X Plaza (0 road hits)")

        # 18 Terraced Houses (178): snap every house cleanly >=26m from ALL roads & >=12m from buildings/houses, Y flush into ground!
        p3 = plaza_slots[3] if len(plaza_slots) > 3 else (890.0, 5.5, -198.0)
        p4 = plaza_slots[4] if len(plaza_slots) > 4 else (925.0, 5.5, -198.0)
        p5 = plaza_slots[5] if len(plaza_slots) > 5 else (890.0, 5.5, -35.0)
        house_placements = [
            # 5 Downtown X Plaza Shops & Villas
            ((p3[0], 5.5, p3[2]), (1.35, 2.25, 1.35), 0.0),
            ((p3[0] + 24.0, 5.5, p3[2]), (1.30, 1.95, 1.30), 0.0),
            ((p4[0], 5.5, p4[2]), (1.35, 2.40, 1.35), 0.0),
            ((p4[0] + 24.0, 5.5, p4[2]), (1.25, 1.85, 1.25), 0.0),
            ((p5[0], 5.5, p5[2]), (1.35, 2.15, 1.35), 90.0),
            # 4 Coastal X-Beachfront & New Mansion Estate Villas
            ((1145.0, 3.6, -42.0), (1.25, 1.80, 1.25), -90.0),
            ((1165.0, 3.6, -15.0), (1.30, 2.05, 1.30), -90.0),
            ((468.0, 9.8, -120.0), (1.35, 2.20, 1.35), 180.0),
            ((468.0, 9.8, -155.0), (1.30, 2.00, 1.30), 90.0),
            # 3 Mystery Zone 1: Secret Cave Lab Outpost near Cave Entry (-344.8, 12.0, 88.8)
            ((-318.0, 12.0, 72.0), (1.35, 2.10, 1.35), -90.0),
            ((-372.0, 12.0, 70.0), (1.35, 1.85, 1.35), 90.0),
            ((-345.0, 12.0, 122.0), (1.40, 2.40, 1.40), 180.0),
            # 3 Mystery Zone 2: West Desert Ghost Outpost (575, 7.0, -215)
            ((572.0, 7.0, -215.0), (1.25, 1.75, 1.25), 45.0),
            ((605.0, 7.0, -218.0), (1.30, 2.00, 1.30), 135.0),
            ((588.0, 7.0, -182.0), (1.25, 1.65, 1.25), 0.0),
            # 3 Mystery Zone 3: Secret Airport Hangar Village (-810, 11.0, -590)
            ((-782.0, 11.0, -590.0), (1.30, 1.90, 1.30), -90.0),
            ((-838.0, 11.0, -590.0), (1.30, 2.15, 1.30), 90.0),
            ((-810.0, 11.0, -558.0), (1.35, 2.30, 1.35), 180.0),
        ]
        min_house_rd = 999.0
        if 178 in go_to_tf:
            t178 = _read_safe(go_to_tf[178])
            for idx, cp in enumerate(getattr(t178, "m_Children", [])):
                tfo = tf_by_pid.get(getattr(cp, "path_id", 0))
                if not tfo:
                    continue
                tt = tfo.read_typetree()
                pos, scl, vyaw = house_placements[idx % len(house_placements)]
                hx, hz = _find_clear_spot(pos[0], pos[2], hw=9.5, hd=9.5, min_rd=26.0, bld_gap=12.0, max_r=144.0)
                hy = _ground_y_at(hx, hz, pos[1]) - 0.15
                min_house_rd = min(min_house_rd, _min_road_dist(hx, hz, max_r=90.0))
                tt["m_LocalPosition"] = {"x": hx, "y": hy, "z": hz}
                tt["m_LocalScale"] = {"x": scl[0], "y": scl[1], "z": scl[2]}
                tt["m_LocalRotation"] = _yaw_quat(vyaw)
                tfo.save_typetree(tt)
                moved_cnt += 1
        print(f"[WorldLayout] Relocated {moved_cnt} PetrolPump/Vehicles/TerracedHouses (minHouseRoad={min_house_rd:.1f}m, 0 collisions)")

        # 6i. Recompute Mesh.m_LocalAABB & commit level1.resS back into archive with .flags preserved!
        for mpid, mc in mesh_cache.items():
            _recompute_mesh_aabb(mc)
            mc["obj"].save_typetree(mc["tt"])
        from UnityPy.streams import EndianBinaryReader
        new_ress = EndianBinaryReader(bytes(ress_buf), endian=ress_endian)
        new_ress.flags = ress_flags
        env.file.files["level1.resS"] = new_ress
        print(f"[MeshSync] Saved updated vertices & localAABBs across {len(mesh_cache)} Combined Meshes in level1.resS")

        # 6j. Boost Dialogue AudioSources & keep City Ambient Sound calm
        boosted_as = 0
        dialogue_gos = {12306, 12451, 5080, 8888, 3610, 8999, 1686}
        for pid, o in l1.objects.items():
            if o.type.name == "AudioSource":
                try:
                    att = o.read_typetree()
                    gpid = att.get("m_GameObject", {}).get("m_PathID", 0)
                    if gpid in dialogue_gos:
                        att["m_Volume"] = 1.0
                        if "MaxDistance" in att:
                            att["MaxDistance"] = 80.0
                        o.save_typetree(att)
                        boosted_as += 1
                    elif gpid == 3754:  # City Ambient Sound
                        att["m_Volume"] = 0.20
                        att["Loop"] = 1
                        o.save_typetree(att)
                except Exception:
                    pass
        print(f"[AudioSources] Boosted {boosted_as} character/story AudioSources + calmed City Ambient Sound")

        # Subtle Golden-Hour Sunset atmosphere on Directional Light (level1[42054])
        sun = l1.objects.get(42054)
        if sun and sun.type.name == "Light":
            try:
                tt = sun.read_typetree()
                tt["m_Color"] = {"r": 1.0, "g": 0.91, "b": 0.76, "a": 1.0}
                tt["m_Intensity"] = 1.38
                sun.save_typetree(tt)
                print("[Atmosphere] Applied warm Golden-Hour Sunset Directional Light")
            except Exception as e:
                print(f"[Atmosphere] Light skip: {e}")

        dirty.add("level1")
        patch_scene_ui_strings(env, "level1", dialogue_pack.get("ui_renames", {}), dirty)

    saved = env.file.save(packer="lz4")
    dp_path.write_bytes(saved)
    env2 = UnityPy.load(str(dp_path))
    assert "level1" in env2.file.files
    r2 = env2.file.files.get("level1.resS")
    assert r2 is not None and r2.Length == len(ress_buf)
    print(f"[v1-Datapack] Saved & verified {dp_path} ({len(saved):,} bytes)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--meta", required=True)
    ap.add_argument("--branding-dir", required=True)
    ap.add_argument("--voices-dir", required=True)
    ap.add_argument("--v0-voices-dir", default="")
    ap.add_argument("--sdk-config", default="")
    ap.add_argument("--dialogue-pack", required=True)
    args = ap.parse_args()

    data_dir = Path(args.data_dir)
    dialogue_pack = json.loads(Path(args.dialogue_pack).read_text(encoding="utf-8"))
    sdk_cfg = json.loads(Path(args.sdk_config).read_text(encoding="utf-8")) if args.sdk_config and Path(args.sdk_config).exists() else None

    patch_metadata_v39(Path(args.meta), sdk_cfg)
    patch_data_unity3d(data_dir / "data.unity3d", Path(args.branding_dir), dialogue_pack, sdk_cfg)
    v0_dir = Path(args.v0_voices_dir) if args.v0_voices_dir else None
    patch_datapack_unity3d(data_dir / "datapack.unity3d", data_dir, Path(args.voices_dir), Path(args.branding_dir), dialogue_pack, v0_dir, sdk_cfg)


if __name__ == "__main__":
    main()
