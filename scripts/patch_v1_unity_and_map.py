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
        "https://XSUPREME.world/xllc    ",
    "https://www.youtube.com/@skorax":
        "https://XSUPREME.world/xllc    ",
    "ca-app-pub-5187405522559087~9637334674":
        "ca-app-pub-3940256099942544~3347511713",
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

# Build 5: Sheru Bhai Mansion relocated to North-West Park Estate (740.0, 6.45, 145.0)
# Old Mansion = (1062.77, 4.47, -12.78) -> delta = (-322.77, +1.98, +157.78)
MANSION_DELTA = (-322.77, 1.98, 157.78)
# Player & Default Pos cleanly outside NEW Mansion Gate facing North (+Z) into Mansion
GATE_SPAWN_WORLD = (740.03, 6.78, 97.28)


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


def _draw_sign_strip(w: int, h: int, bg_rgb, border_rgb, title: str, sub: str = "") -> Image.Image:
    im = Image.new("RGBA", (w, h), bg_rgb + (255,))
    dr = ImageDraw.Draw(im)
    dr.rectangle([4, 4, w - 5, h - 5], outline=border_rgb + (255,), width=4)
    f1 = _make_font(max(16, int(h * (0.36 if sub else 0.44))))
    dr.text((w // 2, int(h * (0.34 if sub else 0.50))), title, fill=(255, 255, 255, 255), font=f1, anchor="mm")
    if sub:
        f2 = _make_font(max(12, int(h * 0.22)))
        dr.text((w // 2, int(h * 0.73)), sub, fill=border_rgb + (255,), font=f2, anchor="mm")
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


def patch_metadata_v39(meta_path: Path) -> int:
    data = bytearray(meta_path.read_bytes())
    magic, ver = struct.unpack_from("<II", data, 0)
    if magic != 0xFAB11BAF or ver != 39:
        print(f"[MetaV39] Unexpected header magic=0x{magic:x} ver={ver}, skipping.")
        return 0
    lit_off, lit_bytes, str_count, data_off, data_size = struct.unpack_from("<5I", data, 8)
    patched = 0
    region = bytes(data[data_off : data_off + data_size])
    for old_s, new_s in META_V39_REPLACEMENTS.items():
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


def patch_data_unity3d(data_path: Path, branding_dir: Path, dialogue_pack: dict) -> None:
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

        # Sheru Suit White Gold (sa0[22]): Vivid Royal Sapphire-Teal & Champagne-Gold Suit while preserving Lion fur/mane & bright accents
        if 22 in sa0.objects:
            d = _read_safe(sa0.objects[22])
            if d and "suit white gold" in (d.m_Name or "").lower():
                im = _recolor_dark_suit(d.image, (24, 92, 128), v_min=0.44, v_max=0.90, s_max=0.14)
                im = _recolor_dark_suit(im, (18, 108, 86), v_min=0.04, v_max=0.38, s_max=0.28)
                im = _transform_hsv(
                    im, hue_shift=0.0, sat_mul=1.18, val_mul=1.06,
                    mask_fn=lambda h, s, v: (h >= 22.0) & (h <= 60.0) & (s > 0.28),
                )
                _save_tex(sa0.objects[22], im)
                dirty.add("sharedassets0.assets")
                print("[Hero] Build4 redesigned Sheru Suit White Gold (sa0[22]) -> Royal Sapphire-Teal & Gold")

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


def patch_datapack_unity3d(dp_path: Path, data_dir: Path, voices_dir: Path, branding_dir: Path, dialogue_pack: dict) -> None:
    print(f"[v1-Datapack] Loading {dp_path} (173 MB)...")
    env = UnityPy.load(str(dp_path))
    dirty: set[str] = set()

    sa1 = env.file.files.get("sharedassets1.assets")
    res_assets = env.file.files.get("resources.assets")
    res_path = data_dir / "sharedassets1.resource"

    # 1. Replace all 58 AudioClips (calm city wind on Ambient; loud DecompressOnLoad+PreloadAudioData PCM on 57 voices)
    if sa1 and res_path.exists() and voices_dir.exists():
        buf = bytearray(res_path.read_bytes())
        clip_map = {c["old_clip_name"]: c for c in dialogue_pack.get("clips", [])}
        replaced = 0
        for pid, obj in sa1.objects.items():
            if obj.type.name != "AudioClip":
                continue
            d = _read_safe(obj)
            if not d or d.m_Name not in clip_map:
                continue
            if d.m_Name == "Ambient":
                # Pure calm golden-hour X City wind/roomtone (NO spoken intro line repeating in vehicles!)
                n_amb = 22050 * 24
                rng = np.random.default_rng(42)
                t_amb = np.linspace(0.0, 24.0, n_amb, endpoint=False, dtype=np.float32)
                noise = rng.normal(0.0, 1.0, n_amb).astype(np.float32)
                # Smooth low-pass moving average for gentle city breeze
                k = np.ones(180, dtype=np.float32) / 180.0
                breeze = np.convolve(noise, k, mode="same")
                mod = 0.65 + 0.35 * np.sin(2.0 * np.pi * 0.14 * t_amb)
                arr = np.clip(breeze * mod * 4200.0, -32767, 32767).astype(np.int16)
            else:
                safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in d.m_Name)
                wav_path = voices_dir / f"{safe}.wav"
                if not wav_path.exists():
                    continue
                arr = _read_wav_pcm16_22050(wav_path)
                pk = float(np.max(np.abs(arr))) if len(arr) else 0.0
                if pk > 100.0:
                    arr = np.clip(arr.astype(np.float32) * (29490.0 / pk), -32767, 32767).astype(np.int16)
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
        print(f"[Audio] Build4 replaced {replaced} AudioClips (LoadType=0 Preload=True + clean Ambient) -> {len(buf):,} bytes")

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
            # Wardrobe Suits & Holk Alternates
            (260, (32, 54, 124)),   # Suit Black Premium -> Deep Midnight-Sapphire
            (313, (28, 118, 146)),  # Suit Maroon Velvet -> Ocean Velvet
            (462, (24, 138, 108)),  # Suit White Classic -> Emerald-White Classic
            (306, (48, 132, 198)),  # Suit Iron -> Cyber Titanium Blue
            (270, (148, 38, 112)),  # Holk Maroon Velvet -> Royal Berry
            (366, (34, 142, 116)),  # Holk White Classic -> Jade Trim
            (467, (44, 72, 156)),   # Holk Black Premium -> Indigo Steel
            (474, (24, 112, 142)),  # Holk White Gold -> Sapphire-Teal Gold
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
                    im = _recolor_dark_suit(d.image, rgb, v_min=0.05, v_max=0.65, s_max=0.35)
                    _save_tex(obj, im)
                    dirty.add("resources.assets")
                    res_ok += 1
        print(f"[Characters] Build4 redesigned {res_ok} NPC/Suit/Holk/Police textures in resources.assets!")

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
                    _save_tex(obj, _transform_hsv(d.image, hue_shift=hs, sat_mul=sm, val_mul=vm))
                    dirty.add("sharedassets1.assets")
                    tex_ok += 1
        print(f"[WorldTex] Overhauled {tex_ok + 1} world/road/venue/vehicle textures cleanly")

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
        for mpid in (14, 10, 29, 21, 30, 25):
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

        def _sub_bounds(mpid: int, fs: int, sc: int) -> tuple[float, float, float] | None:
            mc = mesh_cache.get(mpid)
            if not mc or sc <= 0:
                return None
            subs = mc["tt"].get("m_SubMeshes", [])
            off0, stride = mc["off"], mc["stride"]
            xs, ys, zs = [], [], []
            for si in range(fs, fs + sc):
                fv, vc = subs[si]["firstVertex"], subs[si]["vertexCount"]
                step = max(1, vc // 40)
                for vi in range(fv, fv + vc, step):
                    vx, vy, vz = struct.unpack_from("<fff", ress_buf, off0 + vi * stride)
                    xs.append(vx); ys.append(vy); zs.append(vz)
            if not xs:
                return None
            return ((min(xs) + max(xs)) * 0.5, min(ys), (min(zs) + max(zs)) * 0.5)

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

        # 6b. BUILD 5 MANSION RELOCATION: Move Sheru Bhai Mansion (17041) -> North-West Park Estate (740.0, 6.45, 145.0)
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

        # Shift Player + ALL external Mansion characters, cars, spots & Chhotu Route P00..P25 by MANSION_DELTA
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
            2947,   # HouseCarSpot SVZ
            8352,   # HouseCarSpot LaFerano
            12484,  # HomeBikeSpawnPoint
            1062,   # Chhotu Royal Rolls
            6562,   # Car Sparkle
        )
        ext_shifted = 0
        for egid in mansion_ext_gos:
            if _shift_transform(egid, mdx, mdy, mdz):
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
                tt["m_LocalRotation"] = {"x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0}
                tfo.save_typetree(tt)
        print(f"[MansionMove] Relocated Sheru Mansion + Mesh[29,21,30] + {ext_shifted} linked spots/chars/routes -> (740.0, 6.45, 145.0), Spawn @ {GATE_SPAWN_WORLD}")

        # 6c. Move Police Station (6006, 100% standalone sb=0!) onto Old Mansion Lot (1062.77, 4.47, -12.78)
        if 6006 in go_to_tf:
            tt = go_to_tf[6006].read_typetree()
            tt["m_LocalPosition"] = {"x": 1062.77, "y": 4.47, "z": -12.78}
            tt["m_LocalRotation"] = _yaw_quat(0.0)
            go_to_tf[6006].save_typetree(tt)
            print("[CitySwap] Relocated Police Station (6006) onto Old Mansion Plot (1062.77, 4.47, -12.78)!")

        # 6d. Swap 10 Pairs (= 20 Skyscrapers!) of disjoint Mesh[14] & Mesh[10] City Buildings via level1.resS + localAABB + Transform
        swap_pairs = [
            (11266, 10790),  # City Building OB9 C <-> OB9 B
            (9055, 5454),    # City Building OB8 (tall) <-> Classic Building F (wide)
            (1668, 7066),    # City Building L2 K <-> City Building L1 G
            (3216, 7202),    # City Building L1 M 1 (tower) <-> City Building L1 F 1 (low)
            (6951, 7690),    # City Building L1 L <-> City Building I
            (8194, 3954),    # City Building L1 M 3 <-> City Building L1 N
            (2374, 9219),    # City Building L2 I 2 (1) <-> City Building L1 R
            (5010, 10439),   # Curved Building 1 <-> Classic Building A (Mesh[10])
            (4248, 4953),    # Curved Building 2 <-> City Building OB9 D (Mesh[10])
            (6878, 2012),    # Curved Building 4 <-> City Building OB6 2 (Mesh[10])
        ]
        swapped_cnt = 0
        for ga, gb in swap_pairs:
            ma, fsa, sca = _get_mr_mf(ga)
            mb, fsb, scb = _get_mr_mf(gb)
            ra = _sub_vert_range_disjoint(ma, fsa, sca)
            rb = _sub_vert_range_disjoint(mb, fsb, scb)
            ba = _sub_bounds(ma, fsa, sca)
            bb = _sub_bounds(mb, fsb, scb)
            if not (ra and rb and ba and bb):
                continue
            dx, dy, dz = bb[0] - ba[0], bb[1] - ba[1], bb[2] - ba[2]
            _shift_verts_range(ma, ra[0], ra[1], fsa, sca, dx, dy, dz)
            _shift_transform(ga, dx, dy, dz)
            _shift_verts_range(mb, rb[0], rb[1], fsb, scb, -dx, -dy, -dz)
            _shift_transform(gb, -dx, -dy, -dz)
            swapped_cnt += 2
        # Move City Building OB4 (10633) onto Old Police Station Plot (544.6, 8.0, -247.7)
        ma4, fs4, sc4 = _get_mr_mf(10633)
        r4 = _sub_vert_range_disjoint(ma4, fs4, sc4)
        b4 = _sub_bounds(ma4, fs4, sc4)
        if r4 and b4:
            dx4, dy4, dz4 = 544.6 - b4[0], 7.87 - b4[1], -247.7 - b4[2]
            _shift_verts_range(ma4, r4[0], r4[1], fs4, sc4, dx4, dy4, dz4)
            _shift_transform(10633, dx4, dy4, dz4)
            swapped_cnt += 1
        print(f"[CitySwap] Swapped/relocated {swapped_cnt} City Buildings via synchronized resS + localAABB + Collider Transform")

        # 6e. Clear 6 Downtown Skyscrapers for X Auto & Air Showcase Plaza (zero ghost colliders!)
        cleared_gos = 0
        for bgid in (1818, 1256, 3234, 6649, 5175, 8107):
            cleared_gos += _set_active_recursive(bgid, False, disable_render_col=True)
        print(f"[CityLayout] Cleared {cleared_gos} objects across 6 Downtown skyscrapers for X Auto Plaza & Boulevard")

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

        # 6g. Activate 2 Gun-Wielding NPCs flanking NEW Mansion Gate (Rhino 12587 + Black Panther 13304)
        if 9627 in go_to_tf:
            tt = go_to_tf[9627].read_typetree()
            tt["m_LocalPosition"] = {"x": 740.0, "y": 6.45, "z": 100.28}
            go_to_tf[9627].save_typetree(tt)
        for gid_pair, lx in [((3914, 12587), -6.5), ((3182, 13304), 6.5)]:
            for gid in gid_pair:
                tfo = go_to_tf.get(gid)
                if tfo:
                    tt = tfo.read_typetree()
                    tt["m_LocalPosition"] = {"x": lx, "y": 0.0, "z": 0.0}
                    tt["m_LocalRotation"] = _yaw_quat(180.0)
                    tfo.save_typetree(tt)
            _set_active_recursive(gid_pair[1], True, disable_render_col=False)
        print("[Bodyguards] Enabled 2 armed Gun NPCs (Rhino + Black Panther) flanking NEW Mansion Gate @ (740.0, 6.45, 100.3)")

        # 6h. Relocate Petrol Pump (4627), 18 Terraced Houses (178), 3 Mystery Zones & Downtown Parked Vehicle Showcase Row
        moved_cnt = 0
        if 4627 in go_to_tf:  # Petrol Pump right inside Downtown X Plaza
            tt = go_to_tf[4627].read_typetree()
            tt["m_LocalPosition"] = {"x": 976.0, "y": 4.5, "z": -188.0}
            tt["m_LocalRotation"] = _yaw_quat(90.0)
            go_to_tf[4627].save_typetree(tt)
            moved_cnt += 1

        vehicle_spots = [
            (5124, (259.93, -3.16, -484.0), 180.0),   # Show SUV -> world (960.0, 4.6, -148.0)
            (15549, (938.0, 5.2, -152.0), 180.0),     # Helicopter (1)
            (15828, (914.0, 5.5, -152.0), 180.0),     # Aircraft Rocket (F22)
            (16643, (892.0, 5.5, -152.0), 180.0),     # Aircraft BX-2
            (16654, (870.0, 5.3, -152.0), 180.0),     # Aircraft ArcadePropelled (1)
            (15829, (986.0, 5.5, -122.0), 210.0),     # Aircraft Rocket (1)
            (18386, (-810.0, 11.5, -618.0), 90.0),    # Red Plane at Mystery Airport Outpost
        ]
        for vgid, vpos, vyaw in vehicle_spots:
            tfo = go_to_tf.get(vgid)
            if tfo:
                tt = tfo.read_typetree()
                tt["m_LocalPosition"] = {"x": vpos[0], "y": vpos[1], "z": vpos[2]}
                tt["m_LocalRotation"] = _yaw_quat(vyaw)
                tfo.save_typetree(tt)
                moved_cnt += 1

        house_placements = [
            # 5 Downtown X Plaza Shops & Villas
            ((865.0, 5.5, -198.0), (1.35, 2.25, 1.35), 0.0),
            ((895.0, 5.5, -198.0), (1.30, 1.95, 1.30), 0.0),
            ((925.0, 5.5, -198.0), (1.35, 2.40, 1.35), 0.0),
            ((955.0, 5.5, -198.0), (1.25, 1.85, 1.25), 0.0),
            ((890.0, 5.5, -35.0), (1.35, 2.15, 1.35), 90.0),
            # 4 Coastal X-Beachfront & New Mansion Avenue Villas
            ((1135.0, 3.8, -42.0), (1.25, 1.80, 1.25), -90.0),
            ((1160.0, 3.8, -15.0), (1.30, 2.05, 1.30), -90.0),
            ((1340.0, 2.2, -195.0), (1.35, 2.20, 1.35), 180.0),
            ((670.0, 6.4, 105.0), (1.30, 2.00, 1.30), 90.0),
            # 3 Mystery Zone 1: Secret Cave Lab Outpost near Cave Entry (-344.8, 13.9, 88.8)
            ((-322.0, 13.5, 76.0), (1.35, 2.10, 1.35), -90.0),
            ((-368.0, 13.5, 74.0), (1.35, 1.85, 1.35), 90.0),
            ((-345.0, 13.5, 114.0), (1.40, 2.40, 1.40), 180.0),
            # 3 Mystery Zone 2: West Desert Ghost Outpost (575, 8.0, -215)
            ((575.0, 8.0, -215.0), (1.25, 1.75, 1.25), 45.0),
            ((602.0, 7.6, -215.0), (1.30, 2.00, 1.30), 135.0),
            ((588.0, 7.8, -190.0), (1.25, 1.65, 1.25), 0.0),
            # 3 Mystery Zone 3: Secret Airport Hangar Village (-810, 11.5, -590)
            ((-785.0, 11.5, -590.0), (1.30, 1.90, 1.30), -90.0),
            ((-835.0, 11.5, -590.0), (1.30, 2.15, 1.30), 90.0),
            ((-810.0, 11.5, -565.0), (1.35, 2.30, 1.35), 180.0),
        ]
        if 178 in go_to_tf:
            t178 = _read_safe(go_to_tf[178])
            for idx, cp in enumerate(getattr(t178, "m_Children", [])):
                tfo = tf_by_pid.get(getattr(cp, "path_id", 0))
                if not tfo:
                    continue
                tt = tfo.read_typetree()
                pos, scl, vyaw = house_placements[idx % len(house_placements)]
                tt["m_LocalPosition"] = {"x": pos[0], "y": pos[1], "z": pos[2]}
                tt["m_LocalScale"] = {"x": scl[0], "y": scl[1], "z": scl[2]}
                tt["m_LocalRotation"] = _yaw_quat(vyaw)
                tfo.save_typetree(tt)
                moved_cnt += 1
        print(f"[WorldLayout] Relocated {moved_cnt} PetrolPump/ShowcaseVehicles/TerracedHouses/MysteryZones")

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
    ap.add_argument("--dialogue-pack", required=True)
    args = ap.parse_args()

    data_dir = Path(args.data_dir)
    dialogue_pack = json.loads(Path(args.dialogue_pack).read_text(encoding="utf-8"))

    patch_metadata_v39(Path(args.meta))
    patch_data_unity3d(data_dir / "data.unity3d", Path(args.branding_dir), dialogue_pack)
    patch_datapack_unity3d(data_dir / "datapack.unity3d", data_dir, Path(args.voices_dir), Path(args.branding_dir), dialogue_pack)


if __name__ == "__main__":
    main()
