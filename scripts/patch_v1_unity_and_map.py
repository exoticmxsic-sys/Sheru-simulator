#!/usr/bin/env python3
"""Patch v1 (Unity 6000.3.23f1) data.unity3d, datapack.unity3d (including CombinedMesh level1.resS vertex swap + Mansion relocation), sharedassets1.resource, and global-metadata.dat v39."""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import UnityPy


FREQ_IDX_22050 = 5

# Strict length-preserved UTF-8 replacements for global-metadata.dat v39 (new_len <= old_len)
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
    "Big new map, Auction, Dialogues, Sherni and much more.": "X City Edition: New Mansion, Deep Gun House & Malwain!",
    "Sheru Bhai's son is here! Call him, take him along or send him to school.": "Sahaj is here! Call him, take him on drives or explore X City!         ",
    "New clothes for Sheru Bhai, Chhotu and Sherni, and new cars and bikes.": "New styles for Sheru, Sahaj & Miss Sherni, plus X City rides & friends!",
    "Chhotu Sheru's school is coming soon.": "Sahaj's X City mission is ready!     ",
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
    "CHHOTU SHERU IS GOING HOME": "SAHAJ IS GOING TO MANSION ",
    "CHHOTU SHERU IS GOING TO SCHOOL": "SAHAJ IS GOING TO SCHOOL      ",
    "CHHOTU SHERU IS RUNNING TO YOU": "SAHAJ IS RUNNING TO YOU      ",
    "WAIT, CHHOTU SHERU IS COMING BY CAR": "WAIT, SAHAJ IS COMING BY CAR       ",
    "Tap the money button on foot to throw cash like Sheru Bhai.": "Money button dabao aur adban tadban gop gop dollar barsao! ",
    "Mubarak ho, Sheru Bhai! Aapka giant bodyguard bahar aapka intezaar kar raha hai.": "Mubarak ho! RAZ, Hardeep, Hammu, Deep Sran aur Sonak bahar wait kar rahe hain!",
    "SHERU BHAI KI NEELAMI": "X CITY GRAND AUCTION ",
    "SHERU BHAI KA HUA!": "SHERU & RAZ KA HUA",
    "SHERU BHAI ROYAL BANK": "X LLC ROYAL BANK     ",
    "Sheru Bhai Mansion": "X Mansion         ",
    "SKORAX MOTORS": "X LLC MOTORS ",
    "Gun Shop": "DeepGuns",
    "Sheru Bhai's palace. Entry is not free.": "X Lakefront Mansion. Gate kholo boss!  ",
    "Welcome to Insta, Sheru. Money is not followers. Catch me if you can.": "X Insta & POV App live! Malwain reel dalo, check POV on Google Play!   ",
    "Diamond wali luxury car? Aaj woh bhi hamari hogi. Chalo, Neelami Ghar chalte hain!": "X Supercar auction shuru! Deep Gun House aur X Hall chalo, aaj shahar apna!       ",
    "Golden private jet? Aaj woh Sheru Bhai ka hoga. Chalo, Neelami Ghar!": "Sonak Malwain show & X Jet auction! Chalo RAZ aur Hammu ke saath!   ",
    "Diamond car ghar aa gayi! ": "X Supercar ghar aa gayi!  ",
    "Ek... do... teen! Diamond car ab Sheru Bhai ki hui sai!": "Ek... do... teen! X Supercar ab Sheru & RAZ ki hui!   ",
    "Baithiye, Sheru Bhai! Diamond car ki neelami bas shuru hone wali hai.": "Baithiye X Boss! X Supercar ki grand auction bas shuru hone wali h!  ",
    "Baithiye, Sheru Bhai! Golden jet ki neelami bas shuru hone wali hai.": "Baithiye X Boss! X Jet ki grand auction bas shuru hone wali hai!    ",
    "Swagat hai, Sheru Bhai! Andar chaliye, aapki VIP seat taiyaar hai.": "Swagat hai X Boss! RAZ, Deep, Hammu, Hardeep & Sonak wait me h!  ",
    "Mubarak ho, Sheru Bhai! Sabse taqatwar bodyguard ab aapka hai.": "Mubarak ho Boss! RAZ, Hammu, Hardeep & Deep Squad ab saath h!  ",
    "Mubarak ho, Sheru Bhai! Aapki diamond car bahar khadi hai. Ise ghar le jaiye, aaram se!": "Mubarak ho Boss! X Supercar bahar khadi h. Lakefront X Mansion le chalo!               ",
    "Papa, I made you an Insta account! Post your first photo. Everyone will follow you!": "Papa Sahaj bol raha hu! Gate pe khade ho, andar Miss Sherni & RAZ wait kar rahe!    ",
    "Drive the Diamond Car to your garage": "Drive X Supercar to X Mansion garage",
    "Meet your Giant Bodyguard outside": "Meet RAZ & Squad at the gate!    ",
    "Go to the Neelami Ghar": "Go to X City Auction  ",
    "Sheru City": "X City    ",
    "{0} Bhai hi jeetega!": "{0} Squad jeetega!  ",
}

# 20 XZ-footprint-matched downtown building swap pairs (40 buildings completely reshuffled across X City)
CITY_BUILDING_SWAP_PAIRS = [
    ("City Building OB8", "City Building L1 D 1"),
    ("City Building L2 G 1", "City Building OB9 D"),
    ("City Building L2 G 2", "City Building L1 E"),
    ("City Building OB4", "City Building CC"),
    ("City Building OB9 A", "City Block B3"),
    ("City Building L2 K", "Parliament"),
    ("City Building L1 M 1", "Classic Building I 1"),
    ("City Building L1 M 2", "Classic Building I 2"),
    ("City Building L1 M 3", "Industrial Building A"),
    ("City Building OB9 C", "City Building L2 H"),
    ("City Building I (1)", "City Building L1 F 1"),
    ("City Building I", "Classic Building C 1"),
    ("Curved Building 1", "City Building L1 D 2"),
    ("Curved Building 2", "City Building L1 N"),
    ("Curved Building 3", "City Building L1 R"),
    ("Curved Building 4", "City Building L1 G"),
    ("Curved Building 5", "City Building OB1"),
    ("Classic Building E", "Classic Building F"),
    ("City Building L2 I 1", "City Building L2 I 2 (1)"),
    ("Factory E", "Classic Building A"),
]

# Relocate Sheru Mansion + entire estate from (1062.8, 4.5, -12.8) -> Lakefront Estate (795.0, 7.5, 330.0) beside New Garage
MANSION_DELTA = (-267.8, 3.0, 342.8)
MANSION_ESTATE_GO_IDS = [
    17041,  # World/Sheru Bhai Mansion (includes Sliding Gate & all 20 doors/interior)
    12303,  # World/Suit Machine
    7323,   # World/Throne Sit
    10170,  # Home TV
    1357,   # Neelami/News
    8807,   # Neelami/Neelami TV Spot
    12306,  # Chhota Sheru (Sahaj)
    1515,   # Chhotu School Trip/Home Place
    1062,   # Chhotu School Trip/Chhotu Royal Rolls
    6562,   # Chhotu School Trip/Car Sparkle
    12451,  # Sherni (Miss Sherni)
    2714,   # World/Sherni Spots
    6494,   # World/Chhota Sheru Spots
    9627,   # Bodyguards/Bodyguard Post
    12484,  # Map/HomeBikeSpawnPoint
    2947,   # Map/HouseCarSpot SVZ
    8352,   # Map/HouseCarSpot LaFerano
]
GATE_SPAWN_WORLD = (795.0, 7.8, 281.0)  # Right outside Sliding Gate (z=289.0) facing North (+Z) into X Mansion!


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
    rgb = arr[..., :3]
    alpha = arr[..., 3:4]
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
    cropped = im.crop((cx, cy, cx + tw, cy + th))
    canvas.paste(cropped, (x0, y0))


def _make_chat_badge_icon(w: int, h: int) -> Image.Image:
    """Classic old-game speech-bubble ('...') chat icon rendered crisp at 4x."""
    s = 4
    cw, ch = w * s, h * s
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    pad = int(min(cw, ch) * 0.05)
    # Ocean-cyan badge circle + crisp white border
    dr.ellipse([pad, pad, cw - pad - 1, ch - pad - 1], fill=(14, 165, 233, 255), outline=(255, 255, 255, 255), width=s * 2)
    # Rounded speech bubble inside
    bx0, by0, bx1, by1 = int(cw * 0.22), int(ch * 0.23), int(cw * 0.78), int(ch * 0.64)
    dr.rounded_rectangle([bx0, by0, bx1, by1], radius=int(cw * 0.12), fill=(255, 255, 255, 255))
    # Tail pointing bottom-left
    dr.polygon([(int(cw * 0.34), int(ch * 0.61)), (int(cw * 0.50), int(ch * 0.61)), (int(cw * 0.30), int(ch * 0.79))], fill=(255, 255, 255, 255))
    # 3 dots inside speech bubble
    r = max(s, int(cw * 0.055))
    cy_d = (by0 + by1) // 2
    for fx in (0.36, 0.50, 0.64):
        cx_d = int(cw * fx)
        dr.ellipse([cx_d - r, cy_d - r, cx_d + r, cy_d + r], fill=(14, 165, 233, 255))
    return im.resize((w, h), Image.Resampling.LANCZOS)


def _make_cobalt_tile(orig: Image.Image) -> Image.Image:
    """Turn GoldTile into a sleek normal cobalt-blue smartphone app icon tile preserving exact alpha mask."""
    rgba = orig.convert("RGBA")
    w, h = rgba.size
    a = np.asarray(rgba, dtype=np.uint8)[..., 3]
    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    # Sleek modern Android/iOS Ocean-Blue gradient (#38BDF8 top-left -> #1D4ED8 bottom-right)
    r = np.clip(56 * (1 - yy) + 29 * yy + 10 * (1 - xx), 0, 255).astype(np.uint8)
    g = np.clip(189 * (1 - yy) + 78 * yy + 14 * (1 - xx), 0, 255).astype(np.uint8)
    b = np.clip(248 * (1 - yy) + 216 * yy + 0 * xx, 0, 255).astype(np.uint8)
    out = np.stack([r, g, b, a], axis=-1)
    return Image.fromarray(out, "RGBA")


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
    print(f"[MetaV39] Patched {patched} literal strings in-place (exact byte-length).")
    return patched


def patch_scene_ui_strings(env, scene_name: str, ui_renames: dict[str, str], dirty_files: set[str]) -> int:
    af = env.file.files.get(scene_name)
    if not af or not hasattr(af, "objects"):
        return 0
    pairs = sorted(
        [(k, v) for k, v in ui_renames.items() if k and v and k != v],
        key=lambda kv: -len(kv[0]),
    )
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
            print("[v1-Data] Replaced Sheru Splash")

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

        # Convert golden Hand Phone preview (sa0[26]) & GoldCircle (sa0[17]) -> sleek Normal Dark/Blue Smartphone UI
        if 26 in sa0.objects:
            d = _read_safe(sa0.objects[26])
            if d and "hand phone" in (d.m_Name or "").lower():
                hp = _transform_hsv(
                    d.image, hue_shift=178.0, sat_mul=1.18, val_mul=0.92,
                    mask_fn=lambda h, s, v: (h >= 15.0) & (h <= 65.0) & (s > 0.14)
                )
                # Sleek dark matte outer bezel instead of warm cream
                arr = np.array(hp.convert("RGBA"), dtype=np.uint8, copy=True)
                rgb = arr[..., :3]
                is_cream = (rgb[..., 0] > 225) & (rgb[..., 1] > 218) & (rgb[..., 2] > 195) & (rgb[..., 2] < 245)
                arr[is_cream, 0] = 240
                arr[is_cream, 1] = 245
                arr[is_cream, 2] = 250
                _save_tex(sa0.objects[26], Image.fromarray(arr, "RGBA"))
                dirty.add("sharedassets0.assets")
                print("[Phone] Converted Hand Phone (sa0[26]) to normal cool slate/blue smartphone")
        if 17 in sa0.objects:
            d = _read_safe(sa0.objects[17])
            if d and "goldcircle" in (d.m_Name or "").lower():
                _save_tex(sa0.objects[17], _transform_hsv(d.image, hue_shift=180.0, sat_mul=1.15, val_mul=0.92))
                dirty.add("sharedassets0.assets")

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


def _shuffle_combined_meshes_and_colliders(env, l1, gos, go_to_tf, dirty: set[str]) -> tuple[int, tuple | None]:
    """Swap 40 downtown City Buildings directly inside CombinedMesh level1.resS AND swap their Collider Transform positions."""
    t1092 = _read_safe(go_to_tf.get(1092)) if 1092 in go_to_tf else None
    if not t1092:
        return 0, None

    # Map name -> building metadata
    blds = {}
    for cp in getattr(t1092, "m_Children", []):
        tpid = getattr(cp, "path_id", 0)
        tfo = l1.objects.get(tpid)
        tf = _read_safe(tfo) if tfo else None
        if not tf:
            continue
        gid = getattr(getattr(tf, "m_GameObject", None), "path_id", 0)
        go = gos.get(gid)
        if not go:
            continue
        mesh_pid = first_sm = cnt_sm = 0
        for comp in getattr(go, "m_Component", []):
            co = l1.objects.get(getattr(getattr(comp, "component", comp), "path_id", 0))
            if not co:
                continue
            if co.type.name == "MeshFilter":
                mp = getattr(_read_safe(co), "m_Mesh", None)
                mesh_pid = getattr(mp, "path_id", 0)
            elif co.type.name == "MeshRenderer":
                sb = getattr(_read_safe(co), "m_StaticBatchInfo", None)
                if sb:
                    first_sm = getattr(sb, "firstSubMesh", 0)
                    cnt_sm = getattr(sb, "subMeshCount", 0)
        p = tf.m_LocalPosition
        blds[go.m_Name] = {
            "gid": gid,
            "tfo": tfo,
            "pos": (float(p.x), float(p.y), float(p.z)),
            "mesh_pid": mesh_pid,
            "first_sm": int(first_sm),
            "cnt_sm": int(cnt_sm),
        }

    # Load level1.resS mutable buffer
    sf = env.file.files.get("level1.resS")
    if not sf:
        print("[MapShuffle] level1.resS not found in datapack!")
        return 0, None
    res_raw = sf.save() if hasattr(sf, "save") else bytes(getattr(sf, "bytes", b""))
    res_buf = bytearray(res_raw)

    # Pre-read mesh stream metadata for level1[7, 9, 10, 14, 26]
    mesh_meta = {}
    for mid in (7, 9, 10, 14, 26):
        mobj = l1.objects.get(mid)
        if not mobj:
            continue
        md = mobj.read()
        sd = getattr(md, "m_StreamData", None)
        vd = getattr(md, "m_VertexData", None)
        if not sd or not vd:
            continue
        chans = getattr(vd, "m_Channels", [])
        streams = getattr(vd, "m_Streams", [])
        mesh_meta[mid] = {
            "soff": int(getattr(sd, "offset", 0)),
            "vcount": int(getattr(vd, "m_VertexCount", 0)),
            "stride": int(getattr(streams[0], "stride", 24) if streams else 24),
            "pos_off": int(getattr(chans[0], "offset", 0) if chans else 0),
            "subs": getattr(md, "m_SubMeshes", []),
        }

    def shift_vertices(info: dict, delta: tuple[float, float, float]) -> int:
        mm = mesh_meta.get(info["mesh_pid"])
        if not mm or info["cnt_sm"] <= 0:
            return 0
        dx, dy, dz = delta
        first_sm, cnt_sm = info["first_sm"], info["cnt_sm"]
        if first_sm + cnt_sm > len(mm["subs"]):
            return 0
        moved_v = 0
        for si in range(first_sm, first_sm + cnt_sm):
            sm = mm["subs"][si]
            fv = int(getattr(sm, "firstVertex", 0))
            vc = int(getattr(sm, "vertexCount", 0))
            if vc <= 0 or fv + vc > mm["vcount"]:
                continue
            for vi in range(fv, fv + vc):
                off = mm["soff"] + vi * mm["stride"] + mm["pos_off"]
                x, y, z = struct.unpack_from("<fff", res_buf, off)
                struct.pack_into("<fff", res_buf, off, x + dx, y + dy, z + dz)
            moved_v += vc
        return moved_v

    swapped = 0
    sample_check = None
    for name_a, name_b in CITY_BUILDING_SWAP_PAIRS:
        a = blds.get(name_a)
        b = blds.get(name_b)
        if not a or not b:
            print(f"[MapShuffle] Skip missing pair ({name_a}, {name_b})")
            continue
        pa, pb = a["pos"], b["pos"]
        dab = (pb[0] - pa[0], pb[1] - pa[1], pb[2] - pa[2])
        dba = (-dab[0], -dab[1], -dab[2])
        va = shift_vertices(a, dab)
        vb = shift_vertices(b, dba)
        # Move Transforms (moves Collider children cleanly in lockstep!)
        tta = a["tfo"].read_typetree()
        tta["m_LocalPosition"] = {"x": pb[0], "y": pb[1], "z": pb[2]}
        a["tfo"].save_typetree(tta)
        ttb = b["tfo"].read_typetree()
        ttb["m_LocalPosition"] = {"x": pa[0], "y": pa[1], "z": pa[2]}
        b["tfo"].save_typetree(ttb)
        if sample_check is None and va > 0:
            mm = mesh_meta[a["mesh_pid"]]
            fv0 = int(mm["subs"][a["first_sm"]].firstVertex)
            off0 = mm["soff"] + fv0 * mm["stride"] + mm["pos_off"]
            sample_check = (off0, struct.unpack_from("<fff", res_buf, off0))
        swapped += 2
        print(f"  [Swap] {name_a!r} ({va}v) <-> {name_b!r} ({vb}v)")

    # Write mutated level1.resS back into UnityPy bundle container safely (preserving entry flags!)
    new_res_bytes = bytes(res_buf)
    from UnityPy.streams import EndianBinaryReader
    new_r = EndianBinaryReader(new_res_bytes, endian=getattr(sf, "endian", "<"))
    new_r.flags = getattr(sf, "flags", 0)
    env.file.files["level1.resS"] = new_r
    dirty.add("level1")
    return swapped, sample_check


def patch_datapack_unity3d(dp_path: Path, data_dir: Path, voices_dir: Path, branding_dir: Path, dialogue_pack: dict) -> None:
    print(f"[v1-Datapack] Loading {dp_path} (173 MB)...")
    env = UnityPy.load(str(dp_path))
    dirty: set[str] = set()

    # 1. Replace all 58 Hindi multi-voice dialogue / combat / gunshop / ambient-intro AudioClips
    sa1 = env.file.files.get("sharedassets1.assets")
    res_path = data_dir / "sharedassets1.resource"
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
            safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in d.m_Name)
            wav_path = voices_dir / f"{safe}.wav"
            if not wav_path.exists():
                print(f"[Audio] Missing WAV {wav_path.name} for {d.m_Name!r}")
                continue
            arr = _read_wav_pcm16_22050(wav_path)
            fsb_bytes, n_samples = _build_fsb5_pcm16(arr)
            while len(buf) % 16 != 0:
                buf.append(0)
            off = len(buf)
            buf.extend(fsb_bytes)
            if replaced == 0:
                import fsb5
                parsed = fsb5.FSB5(fsb_bytes)
                assert parsed.header.mode == 2 and len(parsed.samples) == 1
                print(f"[Audio] Verified sample FSB5 PCM16 ({d.m_Name!r}, n={n_samples})")

            tt = obj.read_typetree()
            tt["m_BitsPerSample"] = 16
            tt["m_Channels"] = 1
            tt["m_Frequency"] = 22050
            tt["m_Length"] = float(n_samples) / 22050.0
            tt["m_CompressionFormat"] = 0
            tt["m_Resource"] = {
                "m_Source": "sharedassets1.resource",
                "m_Offset": off,
                "m_Size": len(fsb_bytes),
            }
            obj.save_typetree(tt)
            dirty.add("sharedassets1.assets")
            replaced += 1
        res_path.write_bytes(bytes(buf))
        print(f"[Audio] Replaced {replaced} AudioClips into sharedassets1.resource ({len(buf):,} bytes)")

    if sa1:
        # 2A. Miss Sherni sari recolor (royal emerald-teal)
        if 494 in sa1.objects:
            d = _read_safe(sa1.objects[494])
            if d and "sherni" in (d.m_Name or "").lower():
                new_im = _transform_hsv(
                    d.image, hue_shift=162.0, sat_mul=1.15, val_mul=0.90,
                    mask_fn=lambda h, s, v: (s > 0.25) & (v > 0.22)
                )
                _save_tex(sa1.objects[494], new_im)
                dirty.add("sharedassets1.assets")

        # 2B. Normal Smartphone UI Overhaul (no golden phone look!)
        if 349 in sa1.objects:
            d = _read_safe(sa1.objects[349])
            if d and "homewallpaper" in (d.m_Name or "").lower():
                # Cool clean modern ice-slate phone wallpaper (#F1F5F9 -> #E2E8F0)
                w, h = int(d.m_Width), int(d.m_Height)
                yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
                r = np.broadcast_to((243 - 22 * yy).astype(np.uint8), (h, w))
                g = np.broadcast_to((247 - 16 * yy).astype(np.uint8), (h, w))
                b = np.broadcast_to((252 - 8 * yy).astype(np.uint8), (h, w))
                a = np.full((h, w), 255, dtype=np.uint8)
                _save_tex(sa1.objects[349], Image.fromarray(np.stack([r, g, b, a], axis=-1), "RGBA"))
                dirty.add("sharedassets1.assets")
                print("[Phone] Converted HomeWallpaper (sa1[349]) to clean cool white-slate")

        if 694 in sa1.objects:
            d = _read_safe(sa1.objects[694])
            if d and "goldtile" in (d.m_Name or "").lower():
                _save_tex(sa1.objects[694], _make_cobalt_tile(d.image))
                dirty.add("sharedassets1.assets")
                print("[Phone] Converted GoldTile (sa1[694]) to Cobalt-Blue tile")

        for pid, sub in [
            (515, "Order Gold"),
            (592, "Order Frame"),
            (499, "Shop Gold Button"),
            (882, "GoldRing"),
            (576, "Dress Up Navy Gold Card"),
            (605, "Dress Up Navy Gold"),
            (387, "Wardrobe Atlas"),
            (445, "Weapon Photos"),
        ]:
            obj = sa1.objects.get(pid)
            if obj and obj.type.name == "Texture2D":
                d = _read_safe(obj)
                if d:
                    _save_tex(
                        obj,
                        _transform_hsv(
                            d.image, hue_shift=178.0, sat_mul=1.18, val_mul=0.93,
                            mask_fn=lambda h, s, v: (h >= 15.0) & (h <= 65.0) & (s > 0.18),
                        ),
                    )
                    dirty.add("sharedassets1.assets")

        for pid in (341, 490, 545, 679, 717, 859, 873, 875):
            obj = sa1.objects.get(pid)
            if obj and obj.type.name == "Texture2D":
                d = _read_safe(obj)
                if d:
                    _save_tex(
                        obj,
                        _transform_hsv(
                            d.image, hue_shift=180.0, sat_mul=1.12, val_mul=0.95,
                            mask_fn=lambda h, s, v: (h >= 18.0) & (h <= 62.0) & (s > 0.22),
                        ),
                    )
                    dirty.add("sharedassets1.assets")
        print("[Phone] Converted Order Gold, Tiles & Icons to modern normal smartphone UI")

        # 2C. Classic Old-Game Chat Icon (Talk Badge sa1[467]) & Cyan Talk Strips (sa1[884, 978])
        if 467 in sa1.objects:
            d = _read_safe(sa1.objects[467])
            if d and "talk badge" in (d.m_Name or "").lower():
                _save_tex(sa1.objects[467], _make_chat_badge_icon(int(d.m_Width), int(d.m_Height)))
                dirty.add("sharedassets1.assets")
                print("[ChatIcon] Replaced Talk Badge (sa1[467]) with classic speech-bubble chat icon")
        for pid in (884, 978):
            obj = sa1.objects.get(pid)
            if obj and obj.type.name == "Texture2D":
                d = _read_safe(obj)
                if d:
                    _save_tex(
                        obj,
                        _transform_hsv(
                            d.image, hue_shift=165.0, sat_mul=1.35, val_mul=0.95,
                            mask_fn=lambda h, s, v: (h >= 18.0) & (h <= 65.0) & (s > 0.20),
                        ),
                    )
                    dirty.add("sharedassets1.assets")

        # 2D. Building City [568] Billboards + Posters (POV, Sonak Malwain, Deep Gun House, X Company) + Store TV Card [584]
        if 568 in sa1.objects:
            d = _read_safe(sa1.objects[568])
            if d and "building city" in (d.m_Name or "").lower():
                orig_im = d.image.convert("RGBA")
                # Shift concrete & brick strongly while preserving bottom-left Sheru+car photo
                recol = _transform_hsv(orig_im, hue_shift=115.0, sat_mul=1.22, val_mul=0.88)
                w, h = orig_im.size
                recol.paste(orig_im.crop((0, int(h * 0.54), int(w * 0.46), h)), (0, int(h * 0.54)))

                malwain_p = branding_dir / "malwain_poster.jpg"
                pov_p = branding_dir / "pov_billboard.jpg"
                gun_p = branding_dir / "deep_gun_house.jpg"
                x_p = branding_dir / "x_company_banner.jpg"

                # Replace all major billboards on top half
                _paste_cover(recol, malwain_p, (696, 226, 1040, 452))   # Burgers $2.95 -> Malwain (Sonak)
                _paste_cover(recol, malwain_p, (696, 648, 1040, 846))   # Love red coat -> Malwain
                _paste_cover(recol, malwain_p, (1524, 462, 1806, 740))  # Pop-art -> Malwain
                _paste_cover(recol, pov_p, (376, 0, 668, 314))          # Cola -> POV App
                _paste_cover(recol, pov_p, (668, 0, 1040, 226))         # Energy Drink -> POV App
                _paste_cover(recol, pov_p, (376, 512, 696, 724))        # Destination -> POV App
                _paste_cover(recol, pov_p, (1244, 462, 1524, 740))      # Sale 50% -> POV App
                _paste_cover(recol, gun_p, (376, 314, 696, 512))        # Power Crimson -> Deep Gun House
                _paste_cover(recol, gun_p, (1524, 740, 1806, 1044))     # Road/Coffee -> Deep Gun House
                _paste_cover(recol, x_p, (696, 452, 1040, 648))         # Casino Royal -> X LLC X City
                _paste_cover(recol, x_p, (1528, 0, 1806, 180))          # Conquer Ice -> X LLC X City

                # Replace top-left vertical street shop signs (x=0..376) with custom X-City shop signage
                recol.paste(_draw_sign_strip(376, 100, (15, 23, 42), (56, 189, 248), "DEEP GUN HOUSE", "DEEP SRAN • X CITY ARMORY"), (0, 0))
                recol.paste(_draw_sign_strip(376, 104, (63, 60, 168), (255, 255, 255), "POV APP", "POINT OF VIEW • PLAY STORE"), (0, 260))
                recol.paste(_draw_sign_strip(376, 184, (17, 24, 39), (245, 158, 11), "X COMPANY", "SHERU x RAZ • X LLC"), (0, 512))
                recol.paste(_draw_sign_strip(376, 164, (113, 63, 18), (253, 224, 71), "MALWAIN", "SONAK • NEW HIT SONG"), (0, 772))

                _save_tex(sa1.objects[568], recol)
                dirty.add("sharedassets1.assets")
                print("[Billboards] Composited POV, Sonak Malwain, Deep Gun House & X Company posters onto Building City")

        if 584 in sa1.objects:
            d = _read_safe(sa1.objects[584])
            x_p = branding_dir / "x_company_banner.jpg"
            if d and "store tv card" in (d.m_Name or "").lower() and x_p.exists():
                tv = _transform_hsv(
                    d.image, hue_shift=178.0, sat_mul=1.15, val_mul=0.92,
                    mask_fn=lambda h, s, v: (h >= 15.0) & (h <= 65.0) & (s > 0.16),
                )
                _paste_cover(tv, x_p, (158, 48, 530, 260))
                _save_tex(sa1.objects[584], tv)
                dirty.add("sharedassets1.assets")
                print("[Billboards] Updated Store TV Card (sa1[584]) with X Company banner")

        # 2E. Vivid Skyscraper Glass & City Architectural Overhaul
        # Building Town GPT [435]: boost saturation on pale blue-grey glass -> Rich Emerald & Warm Bronze!
        if 435 in sa1.objects:
            d = _read_safe(sa1.objects[435])
            if d:
                rgba = d.image.convert("RGBA")
                arr = np.asarray(rgba, dtype=np.float32) / 255.0
                rgb, alpha = arr[..., :3], arr[..., 3:4]
                h, s, v = _rgb_to_hsv_np(rgb)
                glass = (h >= 150.0) & (h <= 255.0) & (v > 0.15)
                h = np.where(glass, 162.0, (h + 32.0) % 360.0)
                s = np.where(glass, np.clip(s * 2.4 + 0.18, 0.0, 0.85), np.clip(s * 1.35 + 0.05, 0.0, 0.75))
                v = np.where(glass, np.clip(v * 0.92, 0.0, 1.0), np.clip(v * 0.88, 0.0, 1.0))
                out = np.concatenate([_hsv_to_rgb_np(h, s, v), alpha], axis=-1)
                _save_tex(sa1.objects[435], Image.fromarray(np.clip(out * 255.0, 0, 255).astype(np.uint8), "RGBA"))
                dirty.add("sharedassets1.assets")
                print("[CityTex] Rich Emerald & Bronze overhaul on Building Town GPT (sa1[435])")

        tex_shifts = [
            (432, "Building Classic", 155.0, 1.45, 0.92),
            (525, "Police Station Building", 195.0, 1.15, 0.88),
            (511, "Building Airport", -45.0, 1.25, 0.94),
            (491, "Building Colours", 125.0, 1.35, 0.95),
            (529, "Mansion Far", 135.0, 1.20, 0.96),
            (463, "Light Road Asphalt", 0.0, 0.80, 0.68),
            (391, "Light Ground Grass", -22.0, 1.25, 0.80),
            (345, "CityMapFull", 170.0, 1.18, 0.86),
            (753, "CityMap", 170.0, 1.18, 0.86),
        ]
        for pid, sub, hs, sm, vm in tex_shifts:
            obj = sa1.objects.get(pid)
            if obj and obj.type.name == "Texture2D":
                d = _read_safe(obj)
                if d and sub.lower() in (d.m_Name or "").lower():
                    _save_tex(obj, _transform_hsv(d.image, hue_shift=hs, sat_mul=sm, val_mul=vm))
                    dirty.add("sharedassets1.assets")

    # 3. Level1 Scene Layout: 40-Building CombinedMesh Shuffle + Mansion Relocation + Gate Spawn
    l1 = env.file.files.get("level1")
    sample_verify = None
    if l1:
        gos = {pid: _read_safe(o) for pid, o in l1.objects.items() if o.type.name == "GameObject"}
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

        # 3A. Swap 40 Downtown City Buildings (CombinedMesh level1.resS vertices + Collider Transforms)
        swapped_cnt, sample_verify = _shuffle_combined_meshes_and_colliders(env, l1, gos, go_to_tf, dirty)
        print(f"[MapShuffle] Swapped {swapped_cnt} downtown City Buildings across CombinedMesh + Colliders!")

        # 3B. Relocate Sheru Bhai Mansion + Entire Estate to Lakefront Estate (795.0, 7.5, 330.0)
        dx, dy, dz = MANSION_DELTA
        shifted_estate = 0
        for gid in MANSION_ESTATE_GO_IDS:
            tfo = go_to_tf.get(gid)
            if not tfo:
                continue
            tt = tfo.read_typetree()
            lp = tt.get("m_LocalPosition", {"x": 0.0, "y": 0.0, "z": 0.0})
            tt["m_LocalPosition"] = {
                "x": float(lp["x"]) + dx,
                "y": float(lp["y"]) + dy,
                "z": float(lp["z"]) + dz,
            }
            tfo.save_typetree(tt)
            shifted_estate += 1
        print(f"[MansionMove] Shifted {shifted_estate} Mansion Estate objects by {MANSION_DELTA} -> Lakefront (795.0, 7.5, 330.0)")

        # 3C. Spawn Player & Player Default Pos right outside Mansion Sliding Gate facing North (+Z)
        gx, gy, gz = GATE_SPAWN_WORLD
        for gid in (14887, 15572):
            tfo = go_to_tf.get(gid)
            if not tfo:
                continue
            tt = tfo.read_typetree()
            tt["m_LocalPosition"] = {"x": gx, "y": gy, "z": gz}
            tt["m_LocalRotation"] = {"x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0}
            tfo.save_typetree(tt)
        print(f"[GateSpawn] Positioned Player (14887) & DefaultPos (15572) at Mansion Gate {GATE_SPAWN_WORLD}")

        # 3D. Move Village Houses (go=178) into the vacated old Mansion lot (1040..1085, -35..+10) & Waterfront
        moved_v = 0
        new_placements = [
            ((1058.0, 4.5, -14.0), (1.35, 2.25, 1.35)),  # Old Mansion plot center tower
            ((1076.0, 4.5, -28.0), (1.20, 1.80, 1.20)),  # Old Mansion plot corner
            ((1042.0, 4.5, 4.0), (1.25, 1.95, 1.25)),    # Old Mansion plot north
            ((1340.0, 2.0, -210.0), (1.35, 2.25, 1.35)), # Waterfront East Boulevard
            ((1365.0, 2.0, -110.0), (1.30, 2.00, 1.30)), # Waterfront Promenade
            ((848.0, 5.5, -245.0), (1.20, 2.10, 1.20)),  # Central Plaza North
            ((710.0, 6.2, -165.0), (1.30, 2.20, 1.30)),  # West avenue tower
            ((575.0, 8.0, -215.0), (1.10, 1.45, 1.10)),  # Near Police Plaza
        ]
        if 18386 in go_to_tf:
            tfo = go_to_tf[18386]
            tt = tfo.read_typetree()
            tt["m_LocalPosition"] = {"x": -810.0, "y": 11.5, "z": -590.0}
            tfo.save_typetree(tt)
            moved_v += 1
        if 178 in go_to_tf:
            t178 = _read_safe(go_to_tf[178])
            for idx, cp in enumerate(getattr(t178, "m_Children", [])):
                tfo = tf_by_pid.get(getattr(cp, "path_id", 0))
                if not tfo:
                    continue
                tt = tfo.read_typetree()
                if idx < len(new_placements):
                    pos, scl = new_placements[idx]
                    tt["m_LocalPosition"] = {"x": pos[0], "y": pos[1], "z": pos[2]}
                    tt["m_LocalScale"] = {"x": scl[0], "y": scl[1], "z": scl[2]}
                else:
                    lp = tt.get("m_LocalPosition", {"x": 0.0, "y": 10.0, "z": 1500.0})
                    tt["m_LocalPosition"] = {"x": lp["x"] + (idx % 3 - 1) * 18.0, "y": lp["y"], "z": lp["z"] + 25.0}
                tfo.save_typetree(tt)
                moved_v += 1

        dirty.add("level1")
        print(f"[CityMap] Relocated {moved_v} Village/Airport objects (old Mansion plot replaced!)")

        # 3E. Update level1 UI text strings (Deep Gun House, Sahaj, Miss Sherni, RAZ Squad, etc.)
        patch_scene_ui_strings(env, "level1", dialogue_pack.get("ui_renames", {}), dirty)

    saved = env.file.save(packer="lz4")
    dp_path.write_bytes(saved)
    env2 = UnityPy.load(str(dp_path))
    assert "level1" in env2.file.files
    if sample_verify is not None:
        off0, expected_xyz = sample_verify
        sf2 = env2.file.files.get("level1.resS")
        b2 = sf2.save() if hasattr(sf2, "save") else bytes(getattr(sf2, "bytes", b""))
        got_xyz = struct.unpack_from("<fff", b2, off0)
        assert all(abs(a - b) < 1e-3 for a, b in zip(got_xyz, expected_xyz)), f"level1.resS roundtrip mismatch: {got_xyz} != {expected_xyz}"
        print(f"[Verify] level1.resS roundtrip vertex verified @ 0x{off0:x} -> {got_xyz}")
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
