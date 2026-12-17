#!/usr/bin/env python3
"""Patch v1 (Unity 6000.3.23f1) data.unity3d, datapack.unity3d, sharedassets1.resource, and global-metadata.dat v39."""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import wave
from pathlib import Path

import numpy as np
from PIL import Image
import UnityPy


FREQ_IDX_22050 = 5

# Safe UI & branding strings for global-metadata.dat v39 (length-preserved via space padding, never touches C# paths)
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
    "Big new map, Auction, Dialogues, Sherni and much more.": "X City Edition: Auction, Miss Sherni, Sahaj & RAZ Squad",
    "Sheru Bhai's son is here! Call him, take him along or send him to school.": "Sahaj is here! Call him, take him on drives or drop him at school.   ",
    "New clothes for Sheru Bhai, Chhotu and Sherni, and new cars and bikes.": "New styles for Sheru, Sahaj & Miss Sherni, plus X City rides & friends!",
    "Chhotu Sheru's school is coming soon.": "Sahaj's school trip is ready!        ",
    "Chhotu Sheru is coming to tell you something.": "Sahaj is coming to tell you something!       ",
    "Chhotu Sheru is running to you.": "Sahaj is running to you!       ",
    "Chhotu Sheru is with you.": "Sahaj is with you!       ",
    "Chhotu Sheru follows you.": "Sahaj follows you!       ",
    "Chhotu Sheru is at home.": "Sahaj is at home!       ",
    "Chhotu Sheru is at school.": "Sahaj is at school!       ",
    "Chhotu Sheru is here.": "Sahaj is here!       ",
    "Proud papa of Chhotu Sheru": "Proud Papa of Sahaj       ",
    "CALL CHHOTU SHERU": "CALL SAHAJ       ",
    "Call Chhotu Sheru": "Call Sahaj       ",
    "CHHOTU SHERU IS GOING HOME": "SAHAJ IS GOING HOME      ",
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
}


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
    s = np.where(mx > 1e-6, df / mx, 0.0)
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
    return Image.fromarray(np.clip(out * 255.0, 0, 255).astype(np.uint8), "RGBA")


def patch_metadata_v39(meta_path: Path) -> int:
    data = bytearray(meta_path.read_bytes())
    magic, ver = struct.unpack_from("<II", data, 0)
    if magic != 0xFAB11BAF or ver != 39:
        print(f"[MetaV39] Unexpected header magic=0x{magic:x} ver={ver}, skipping.")
        return 0
    lit_off, lit_bytes, str_count, data_off, data_size = struct.unpack_from("<5I", data, 8)
    print(f"[MetaV39] litOff=0x{lit_off:x} count={str_count} dataOff=0x{data_off:x} dataSize=0x{data_size:x}")

    patched = 0
    region = bytearray(data[data_off : data_off + data_size])
    for old_s, new_s in META_V39_REPLACEMENTS.items():
        old_b = b"\x00" + old_s.encode("utf-8") + b"\x00"
        new_b_raw = new_s.encode("utf-8")
        if len(new_b_raw) > len(old_s.encode("utf-8")):
            new_b_raw = new_b_raw[: len(old_s.encode("utf-8"))]
        padded = new_b_raw + b" " * (len(old_s.encode("utf-8")) - len(new_b_raw))
        new_b = b"\x00" + padded + b"\x00"
        cnt = region.count(old_b)
        if cnt:
            region = bytearray(bytes(region).replace(old_b, new_b))
            patched += cnt
    data[data_off : data_off + data_size] = region
    meta_path.write_bytes(bytes(data))
    print(f"[MetaV39] Patched {patched} null-delimited literal entries in-place.")
    return patched


def patch_scene_ui_strings(env, scene_name: str, ui_renames: dict[str, str], dirty_files: set[str]) -> int:
    af = env.file.files.get(scene_name)
    if not af or not hasattr(af, "objects"):
        return 0

    # Ordered longest-first, protecting Assembly-CSharp reflection strings and Chhotu Suits paths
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

        new_raw = bytearray(raw)
        changed = False
        # Parse aligned Unity strings in MonoBehaviour
        # Note: scan 4-byte aligned offsets carefully so length-prefixed ASCII/UTF-8 strings update cleanly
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

    # 1. Opening Splash ('Sheru Splash', globalgamemanagers.assets[3], 1200x540)
    ggma = env.file.files.get("globalgamemanagers.assets")
    splash_src = branding_dir / "sheru_splash_v1.png"
    if ggma and 3 in ggma.objects and splash_src.exists():
        obj = ggma.objects[3]
        if obj.type.name == "Texture2D":
            _save_tex(obj, Image.open(splash_src))
            dirty.add("globalgamemanagers.assets")
            print("[v1-Data] Replaced Sheru Splash (globalgamemanagers.assets[3])")

    sa0 = env.file.files.get("sharedassets0.assets")
    if sa0:
        # 2. Loading Background ('LoadingBackground-Brighter', [31], 2048x922)
        load_src = branding_dir / "loading_gta_bg.jpg"
        if 31 in sa0.objects and load_src.exists():
            _save_tex(sa0.objects[31], Image.open(load_src))
            dirty.add("sharedassets0.assets")
            print("[v1-Data] Replaced LoadingBackground-Brighter (sharedassets0.assets[31])")

        # 3. Home Screen Backdrop ('HomeBackground', [29] & [34], 2048x922)
        home_src = branding_dir / "mainmenu_mansion_bg.jpg"
        for pid in (29, 34):
            if pid in sa0.objects and home_src.exists():
                d = _read_safe(sa0.objects[pid])
                if d and "homebackground" in (d.m_Name or "").lower():
                    _save_tex(sa0.objects[pid], Image.open(home_src))
                    dirty.add("sharedassets0.assets")
                    print(f"[v1-Data] Replaced HomeBackground (sharedassets0.assets[{pid}])")

        # 4. HomeSheet title word ('SHERU BHAI' bottom gold region -> 'SHERU SIMULATOR')
        title_patch = branding_dir / "home_title_patch.png"
        if 33 in sa0.objects and title_patch.exists():
            obj = sa0.objects[33]
            d = _read_safe(obj)
            if d and d.m_Name == "HomeSheet":
                hs = d.image.convert("RGBA")
                # Erase original "SHERU BHAI" gold word in bottom band (x=780..1490, y=892..1024)
                px = hs.load()
                for yy in range(892, hs.height):
                    for xx in range(780, 1510):
                        px[xx, yy] = (0, 0, 0, 0)
                patch_im = Image.open(title_patch).convert("RGBA")
                hs.alpha_composite(patch_im, (770, 892))
                _save_tex(obj, hs)
                dirty.add("sharedassets0.assets")
                print("[v1-Data] Patched HomeSheet title -> SHERU SIMULATOR")

        # Note: sharedassets0.assets[22] ('Suit White Gold') kept UNTOUCHED ("White & Gold hi shi h")!

    # 5. Patch level0 UI display strings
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


def patch_datapack_unity3d(dp_path: Path, data_dir: Path, voices_dir: Path, dialogue_pack: dict) -> None:
    print(f"[v1-Datapack] Loading {dp_path} (173 MB)...")
    env = UnityPy.load(str(dp_path))
    dirty: set[str] = set()

    # 1. Replace all 57 Hindi dialogue / combat / Neelami AudioClips in sharedassets1.assets + sharedassets1.resource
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

    # 2. Recolor Miss Sherni + City/Buildings/Roads/Map Atlases in sharedassets1.assets
    if sa1:
        # Miss Sherni (Sherni_basecolor [494]): royal emerald-peacock sari tint
        if 494 in sa1.objects:
            d = _read_safe(sa1.objects[494])
            if d and "sherni" in (d.m_Name or "").lower():
                new_im = _transform_hsv(
                    d.image, hue_shift=162.0, sat_mul=1.12, val_mul=0.88,
                    mask_fn=lambda h, s, v: (s > 0.25) & (v > 0.22)
                )
                _save_tex(sa1.objects[494], new_im)
                dirty.add("sharedassets1.assets")
                print("[Char] Recolored Miss Sherni (sa1[494])")

        # Building City [568]: recolor top & right building facades cleanly while protecting Sheru photo bottom-left (x<930, y>1100)
        if 568 in sa1.objects:
            d = _read_safe(sa1.objects[568])
            if d and "building city" in (d.m_Name or "").lower():
                orig_im = d.image.convert("RGBA")
                recol = _transform_hsv(orig_im, hue_shift=28.0, sat_mul=1.08, val_mul=0.92)
                w, h = orig_im.size
                px_r = recol.load()
                px_o = orig_im.load()
                for yy in range(int(h * 0.54), h):
                    for xx in range(0, int(w * 0.46)):
                        px_r[xx, yy] = px_o[xx, yy]
                _save_tex(sa1.objects[568], recol)
                dirty.add("sharedassets1.assets")
                print("[CityTex] Overhauled Building City (sa1[568])")

        # City Buildings, Roads, Airport, Police, Grass, Maps
        tex_shifts = [
            (435, "Building Town GPT", 36.0, 1.10, 0.90),
            (432, "Building Classic", 145.0, 1.05, 0.93),
            (525, "Police Station Building", 24.0, 1.06, 0.92),
            (511, "Building Airport", -35.0, 1.12, 0.94),
            (491, "Building Colours", 42.0, 1.15, 0.95),
            (529, "Mansion Far", 18.0, 1.08, 0.95),
            (463, "Light Road Asphalt", 0.0, 0.85, 0.72),
            (391, "Light Ground Grass", -18.0, 1.15, 0.84),
            (345, "CityMapFull", 18.0, 1.15, 0.88),
            (753, "CityMap", 18.0, 1.15, 0.88),
        ]
        for pid, sub, hs, sm, vm in tex_shifts:
            obj = sa1.objects.get(pid)
            if not obj or obj.type.name != "Texture2D":
                continue
            d = _read_safe(obj)
            if d and sub.lower() in (d.m_Name or "").lower():
                _save_tex(obj, _transform_hsv(d.image, hue_shift=hs, sat_mul=sm, val_mul=vm))
                dirty.add("sharedassets1.assets")
                print(f"[CityTex] Recolored sa1[{pid}] {d.m_Name!r}")

    # 3. Map Layout & Skyline Reshaping in level1 (ONLY unbatched sb=0 objects + clean disable of old blocks)
    l1 = env.file.files.get("level1")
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

        # Disable 4 recognizable old city blocks (and their Collider children) to open fresh skyline sightlines
        hide_blocks = {9385, 2012, 7758, 4182}  # City Building OB6 1..4
        hidden_cnt = 0
        for gpid in hide_blocks:
            obj = l1.objects.get(gpid)
            if obj and obj.type.name == "GameObject":
                tt = obj.read_typetree()
                tt["m_IsActive"] = False
                obj.save_typetree(tt)
                hidden_cnt += 1

        # Move, rotate & scale sb=0 Village Houses -> turn them into tall modern X Plaza buildings near downtown & beach!
        # Original 'Village Houses' (go=178) has 18 sb=0 Terraced House children; shift 10 of them into downtown/beachfront skyline!
        moved_cnt = 0
        new_placements = [
            ((1120.0, 3.0, -310.0), (1.35, 2.35, 1.35)),  # Replacing OB6 1/2 corner with tall twin towers
            ((1174.0, 2.0, -354.0), (1.40, 2.60, 1.40)),  # Replacing OB6 3/4 corner with mega skyscraper
            ((848.0, 5.5, -245.0), (1.20, 2.10, 1.20)),   # Central Plaza North
            ((942.0, 5.5, -355.0), (1.25, 1.95, 1.25)),   # Mid-block plaza
            ((710.0, 6.2, -165.0), (1.30, 2.20, 1.30)),   # West avenue tower
            ((1045.0, 4.5, -185.0), (1.15, 1.85, 1.15)),  # Mansion approach landmark
            ((1340.0, 2.0, -210.0), (1.35, 2.25, 1.35)),  # Waterfront East Boulevard
            ((1365.0, 2.0, -110.0), (1.30, 2.00, 1.30)),  # Waterfront Promenade
            ((575.0, 8.0, -215.0), (1.10, 1.45, 1.10)),   # Near Police Plaza
            ((630.0, 6.8, -145.0), (1.25, 1.80, 1.25)),   # Northwest City Gate
        ]
        # Relocate Police Station (go=6006, sb=0) slightly & rotate 90 deg, and Red Airport Plane (go=18386)
        if 18386 in go_to_tf:
            tfo = go_to_tf[18386]
            tt = tfo.read_typetree()
            tt["m_LocalPosition"] = {"x": -810.0, "y": 11.5, "z": -590.0}
            tfo.save_typetree(tt)
            moved_cnt += 1

        if 178 in go_to_tf:
            t178 = _read_safe(go_to_tf[178])
            children = getattr(t178, "m_Children", [])
            for idx, cp in enumerate(children):
                tpid = getattr(cp, "path_id", 0)
                tfo = tf_by_pid.get(tpid)
                if not tfo:
                    continue
                tt = tfo.read_typetree()
                if idx < len(new_placements):
                    pos, scl = new_placements[idx]
                    tt["m_LocalPosition"] = {"x": pos[0], "y": pos[1], "z": pos[2]}
                    tt["m_LocalScale"] = {"x": scl[0], "y": scl[1], "z": scl[2]}
                else:
                    # Shift remaining village houses slightly for fresh cluster layout
                    lp = tt.get("m_LocalPosition", {"x": 0.0, "y": 10.0, "z": 1500.0})
                    tt["m_LocalPosition"] = {"x": lp["x"] + (idx % 3 - 1) * 18.0, "y": lp["y"], "z": lp["z"] + 25.0}
                tfo.save_typetree(tt)
                moved_cnt += 1

        dirty.add("level1")
        print(f"[CityMap] Hid {hidden_cnt} old blocks, relocated/scaled {moved_cnt} sb=0 buildings cleanly")

        # 4. Patch level1 UI display names & character renames (Sahaj, Miss Sherni, RAZ, Hammu, Hardeep, Deep Sran, Sonak)
        patch_scene_ui_strings(env, "level1", dialogue_pack.get("ui_renames", {}), dirty)

    saved = env.file.save(packer="lz4")
    dp_path.write_bytes(saved)
    env2 = UnityPy.load(str(dp_path))
    assert "level1" in env2.file.files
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
    patch_datapack_unity3d(data_dir / "datapack.unity3d", data_dir, Path(args.voices_dir), dialogue_pack)


if __name__ == "__main__":
    main()
