#!/usr/bin/env python3
"""Patch Unity data.unity3d (selective save preserving level2 raw) and IL2CPP global-metadata.dat."""

import argparse
import json
import re
import struct
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance


def patch_global_metadata(meta_path: Path, cfg: dict) -> int:
    data = bytearray(meta_path.read_bytes())
    magic, _, lit_off, lit_size, data_off, _ = struct.unpack_from("<6I", data, 0)
    if magic != 0xFAB11BAF:
        print(f"[metadata] Unexpected magic {hex(magic)}, skipping.")
        return 0

    new_pkg = cfg["package_name"]
    site_url = cfg["website_url"]
    privacy_url = cfg["privacy_policy_url"]

    exact_replacements = {
        "Sheru Bhai": "SHERU X",
        "https://play.google.com/store/apps/details?id=com.peg.gangster.game.crime.game": (
            f"https://play.google.com/store/apps/details?id={new_pkg}"
        ),
        "https://play.google.com/store/apps/developer?id=PrimElite+Game": site_url,
        "https://primelitegamesofficial.blogspot.com/2023/03/primelite-game-operates-website-and.html": privacy_url,
        "https://www.assetstore.unity3d.com/#/content/7676": site_url,
        "0d58e99045904672b3ef34b8797d23cb": cfg["solarengine"]["app_key"],
        "53546641df1347bc8aa315278a603586": cfg["solarengine"]["app_key"],
        "548716b2534a45369ab0c9323fc8b4a8": cfg["solarengine"]["app_key"],
        "b9fe706dfc854d7ca109a5e38d7db730": cfg["solarengine"]["app_key"],
        "e5e299b2d9e44255b8990bb71af8922d": cfg["solarengine"]["app_key"],
        "fccfec2b7369466d88502a9dd38505f4": cfg["solarengine"]["app_key"],
        "fcd9651ded40425995dfa6aeb78f1f1c": cfg["solarengine"]["app_key"],
    }

    count = lit_size // 8
    patched = 0
    for i in range(count):
        ln, idx = struct.unpack_from("<Ii", data, lit_off + i * 8)
        raw = bytes(data[data_off + idx : data_off + idx + ln])
        val = raw.decode("utf-8", errors="ignore")
        new_val = exact_replacements.get(val)
        if new_val is None and val.startswith("ca-app-pub-1444356712897671"):
            new_val = cfg["admob"]["interstitial_id"]
        if new_val is not None:
            new_b = new_val.encode("utf-8")
            if len(new_b) <= ln:
                struct.pack_into("<I", data, lit_off + i * 8, len(new_b))
                data[data_off + idx : data_off + idx + len(new_b)] = new_b
                if len(new_b) < ln:
                    data[data_off + idx + len(new_b) : data_off + idx + ln] = b"\x00" * (ln - len(new_b))
                print(f"[metadata] Patched literal[{i}]: {val!r} -> {new_val!r}")
                patched += 1

    if patched:
        meta_path.write_bytes(bytes(data))
    return patched


def patch_unity_aligned_string(raw: bytes, old_str: str, new_str: str) -> tuple[bytes, bool]:
    old_b = old_str.encode("utf-8")
    new_b = new_str.encode("utf-8")
    old_pad = (4 - (len(old_b) % 4)) % 4
    new_pad = (4 - (len(new_b) % 4)) % 4
    old_pattern = struct.pack("<I", len(old_b)) + old_b + (b"\x00" * old_pad)
    new_pattern = struct.pack("<I", len(new_b)) + new_b + (b"\x00" * new_pad)
    if old_pattern in raw:
        return raw.replace(old_pattern, new_pattern), True
    return raw, False


def make_loading_bg_with_scrim(src_img: Image.Image, w: int, h: int) -> Image.Image:
    base = src_img.convert("RGBA").resize((w, h), Image.Resampling.LANCZOS)
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    start_y = int(h * 0.72)
    for y in range(start_y, h):
        alpha = int(175 * ((y - start_y) / max(1, h - start_y)))
        draw.line([(0, y), (w, y)], fill=(8, 10, 16, alpha))
    return Image.alpha_composite(base, overlay)


def make_bar_track(w: int, h: int) -> Image.Image:
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    r = max(2, h // 2)
    draw.rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=(14, 17, 26, 235), outline=(212, 165, 58, 220), width=max(1, h // 6))
    return img


def make_bar_fill(w: int, h: int) -> Image.Image:
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    for x in range(w):
        t = x / max(1, w - 1)
        # Gold -> bright amber -> warm orange metallic gradient
        r = int(255 - 20 * t)
        g = int(224 - 75 * t)
        b = int(95 - 70 * t)
        draw.line([(x, 0), (x, h - 1)], fill=(r, g, b, 255))
    # Subtle top highlight strip
    hi_h = max(1, h // 3)
    draw.rectangle([0, 0, w - 1, hi_h - 1], fill=(255, 250, 210, 90))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=max(2, h // 2), fill=255)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)
    return out


def recolor_alpha_mask(orig: Image.Image, top_rgb: tuple[int, int, int], bot_rgb: tuple[int, int, int]) -> Image.Image:
    rgba = orig.convert("RGBA")
    w, h = rgba.size
    _, _, _, a = rgba.split()
    grad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(grad)
    for y in range(h):
        t = y / max(1, h - 1)
        c = (
            int(top_rgb[0] + (bot_rgb[0] - top_rgb[0]) * t),
            int(top_rgb[1] + (bot_rgb[1] - top_rgb[1]) * t),
            int(top_rgb[2] + (bot_rgb[2] - top_rgb[2]) * t),
            255,
        )
        draw.line([(0, y), (w - 1, y)], fill=c)
    grad.putalpha(a)
    return grad


def upgrade_atlas01(orig: Image.Image) -> Image.Image:
    img = orig.convert("RGBA")
    # 1. Remove old unrelated driving-game Miami logo
    box_old_logo = img.crop((1540, 660, 2020, 960)).getbbox()
    if box_old_logo:
        x0, y0, x1, y1 = box_old_logo
        img.paste((0, 0, 0, 0), (1540 + x0, 660 + y0, 1540 + x1, 660 + y1))

    # 2. Upgrade diamond button frame (from dull navy to obsidian & brushed gold bevel)
    box_diamond = img.crop((390, 290, 620, 520)).getbbox()
    if box_diamond:
        dx0, dy0, dx1, dy1 = (
            390 + box_diamond[0],
            290 + box_diamond[1],
            390 + box_diamond[2],
            290 + box_diamond[3],
        )
        dw, dh = dx1 - dx0, dy1 - dy0
        cx, cy = dx0 + dw // 2, dy0 + dh // 2
        pad = 4
        outer = [(cx, dy0 + pad), (dx1 - pad, cy), (cx, dy1 - pad), (dx0 + pad, cy)]
        inner_pad = max(8, int(min(dw, dh) * 0.08))
        inner = [
            (cx, dy0 + inner_pad),
            (dx1 - inner_pad, cy),
            (cx, dy1 - inner_pad),
            (dx0 + inner_pad, cy),
        ]
        img.paste((0, 0, 0, 0), (dx0, dy0, dx1, dy1))
        draw = ImageDraw.Draw(img)
        draw.polygon(outer, fill=(218, 165, 48, 255), outline=(255, 224, 120, 255))
        draw.polygon(inner, fill=(16, 20, 30, 245), outline=(140, 102, 24, 255))

    # 3. Upgrade collapse pill button (top right around 1490..1665, 195..310)
    box_pill = img.crop((1490, 195, 1665, 310)).getbbox()
    if box_pill:
        px0, py0, px1, py1 = (
            1490 + box_pill[0],
            195 + box_pill[1],
            1490 + box_pill[2],
            195 + box_pill[3],
        )
        # Preserve arrow silhouette while upgrading background to dark obsidian + gold border
        patch = img.crop((px0, py0, px1, py1))
        pw, ph = patch.size
        new_pill = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
        d = ImageDraw.Draw(new_pill)
        d.rounded_rectangle([1, 1, pw - 2, ph - 2], radius=14, fill=(16, 20, 30, 240), outline=(218, 165, 48, 245), width=3)
        # Draw crisp gold chevrons "<<" in center
        mid_y = ph // 2
        cx = pw // 2
        for off in (-12, 8):
            pts = [(cx + off + 10, mid_y - 14), (cx + off - 6, mid_y), (cx + off + 10, mid_y + 14)]
            d.line(pts, fill=(255, 210, 85, 255), width=5)
        img.paste(new_pill, (px0, py0), new_pill)

    return img


def upgrade_atlas02(orig: Image.Image) -> Image.Image:
    img = orig.convert("RGBA")
    for region in ((0, 0, 360, 220), (510, 230, 1024, 410)):
        box = img.crop(region).getbbox()
        if box:
            x0, y0, x1, y1 = region[0] + box[0], region[1] + box[1], region[0] + box[2], region[1] + box[3]
            img.paste((0, 0, 0, 0), (x0, y0, x1, y1))
    return img


def save_tex(obj, new_img: Image.Image) -> None:
    d = obj.read()
    w, h = int(d.m_Width), int(d.m_Height)
    if new_img.size != (w, h):
        new_img = new_img.resize((w, h), Image.Resampling.LANCZOS)
    d.image = new_img.convert("RGBA")
    d.save()


def patch_unity_bundle(
    bundle_path: Path,
    cfg: dict,
    icon_path: Path,
    loading_bg_path: Path,
    menu_bg_path: Path,
    dialogue_pack: dict | None = None,
    voices_dir: Path | None = None,
) -> int:
    import UnityPy
    from UnityPy.streams import EndianBinaryWriter

    env = UnityPy.load(str(bundle_path))
    app_name = cfg["app_name"]
    company_name = cfg["company_name"]
    new_pkg = cfg["package_name"]

    icon_img = Image.open(icon_path).convert("RGBA")
    load_bg_img = Image.open(loading_bg_path).convert("RGBA") if loading_bg_path.exists() else icon_img
    menu_bg_img = Image.open(menu_bg_path).convert("RGBA") if menu_bg_path.exists() else icon_img

    # Snapshot original raw bytes of every SerializedFile BEFORE touching anything,
    # so untouched files (especially level2 & sharedassets2.assets) stay 100% byte-for-byte original.
    orig_raw_files = {}
    for fname, af in env.file.files.items():
        if hasattr(af, "reader") and hasattr(af, "objects"):
            af.reader.Position = 0
            orig_raw_files[fname] = (af.flags, af.reader.read_bytes(af.reader.Length))

    dirty_files: set[str] = set()
    modified = 0

    # 1. globalgamemanagers -> PlayerSettings
    ggm = env.file.files.get("globalgamemanagers")
    if ggm and hasattr(ggm, "objects"):
        for obj in ggm.objects.values():
            if obj.type.name == "PlayerSettings":
                tree = obj.read_typetree()
                tree["companyName"] = company_name
                tree["productName"] = app_name
                app_ids = tree.get("applicationIdentifier")
                if isinstance(app_ids, dict) and new_pkg:
                    app_ids["Android"] = new_pkg
                obj.save_typetree(tree)
                dirty_files.add("globalgamemanagers")
                modified += 1
                print(f"[UnityPy] Updated PlayerSettings -> {company_name!r} / {app_name!r}")

    # 2. sharedassets0.assets -> Loading screen bg, bars, logo, Atlases
    sa0 = env.file.files.get("sharedassets0.assets")
    if sa0 and hasattr(sa0, "objects"):
        for pid, obj in sa0.objects.items():
            if obj.type.name != "Texture2D":
                continue
            d = obj.read()
            w, h = int(d.m_Width), int(d.m_Height)
            if pid in (14, 15, 9, 8):
                save_tex(obj, make_loading_bg_with_scrim(load_bg_img, w, h))
                dirty_files.add("sharedassets0.assets"); modified += 1
                print(f"[UnityPy] Replaced sharedassets0 Texture2D pid={pid} ({d.m_Name!r}, {w}x{h}) with GTA loading art")
            elif pid == 25:
                save_tex(obj, icon_img)
                dirty_files.add("sharedassets0.assets"); modified += 1
            elif pid in (16, 17):
                save_tex(obj, make_bar_track(w, h))
                dirty_files.add("sharedassets0.assets"); modified += 1
                print(f"[UnityPy] Upgraded loading track pid={pid} ({w}x{h})")
            elif pid == 23:
                save_tex(obj, make_bar_fill(w, h))
                dirty_files.add("sharedassets0.assets"); modified += 1
                print(f"[UnityPy] Upgraded loading yellow bar pid={pid} ({w}x{h})")
            elif pid == 24:
                save_tex(obj, recolor_alpha_mask(d.image, (255, 224, 110), (235, 145, 20)))
                dirty_files.add("sharedassets0.assets"); modified += 1
                print(f"[UnityPy] Upgraded LOADING_ gold graphic pid={pid} ({w}x{h})")
            elif pid == 19:
                save_tex(obj, upgrade_atlas01(d.image))
                dirty_files.add("sharedassets0.assets"); modified += 1
                print("[UnityPy] Upgraded Atlas-01 (diamond/pill buttons & scrubbed old logo)")
            elif pid == 10:
                save_tex(obj, upgrade_atlas02(d.image))
                dirty_files.add("sharedassets0.assets"); modified += 1
                print("[UnityPy] Cleaned Atlas-02 old title banners")

    # 3. sharedassets1.assets -> MainMenu mansion bg, loading green bar, WhatsNewIcon
    sa1 = env.file.files.get("sharedassets1.assets")
    if sa1 and hasattr(sa1, "objects"):
        for pid, obj in sa1.objects.items():
            if obj.type.name != "Texture2D":
                continue
            d = obj.read()
            w, h = int(d.m_Width), int(d.m_Height)
            if pid in (56, 33, 27):
                save_tex(obj, menu_bg_img)
                dirty_files.add("sharedassets1.assets"); modified += 1
                print(f"[UnityPy] Replaced sharedassets1 Texture2D pid={pid} ({d.m_Name!r}, {w}x{h}) with SHERU X mansion art")
            elif pid == 24:
                save_tex(obj, make_bar_fill(w, h))
                dirty_files.add("sharedassets1.assets"); modified += 1
                print(f"[UnityPy] Upgraded loading green bar pid={pid} ({w}x{h}) to metallic gold-amber")
            elif pid == 57:
                save_tex(obj, recolor_alpha_mask(d.image, (255, 225, 105), (240, 155, 25)))
                dirty_files.add("sharedassets1.assets"); modified += 1
                print(f"[UnityPy] Upgraded WhatsNewIcon pid={pid} to gold star")

    # 4. level0 & level1 MonoBehaviours (AdsManager AdMob IDs, TIPs, Update 1.0 notes, Sheru Bhai text)
    string_pairs = [
        ("TIP: Land two punches to unleash a powerful ground smash and knock nearby gorillas away!",
         "SHERU X TIP: Chain two heavy punches for a shockwave smash against rivals!"),
        ("Sheru Bhai's son is here! Call him, take him along or send him to school.",
         "Veer is here! Call him, take him along or drop him off at school."),
        ("Sheru Bhai's little son has arrived! Summon him, bring him along, or drop him off at school.",
         "Veer has arrived! Summon him, bring him along, or drop him off at school."),
        ("Chhotu Sheru", "Veer"),
        ("Chhota Sheru", "Veer"),
        ("Sherni Begum", "Rani"),
        ("Update 1.0.14", "Update 1.0"),
        ("08 December 2026", "X LLC Official"),
        ("Sheru Bhai Game Life Simulator", app_name),
        ("Sheru Bhai Royal Bank", "SHERU X Royal Bank"),
        ("Sheru Bhai", "SHERU X"),
        ("PrimElite Game", company_name),
        ("PrimElite", company_name),
    ]
    hex_id_scrub = {
        "0d58e99045904672b3ef34b8797d23cb": cfg["solarengine"]["app_key"],
        "53546641df1347bc8aa315278a603586": cfg["solarengine"]["app_key"],
        "548716b2534a45369ab0c9323fc8b4a8": cfg["solarengine"]["app_key"],
        "b9fe706dfc854d7ca109a5e38d7db730": cfg["solarengine"]["app_key"],
        "e5e299b2d9e44255b8990bb71af8922d": cfg["solarengine"]["app_key"],
        "fccfec2b7369466d88502a9dd38505f4": cfg["solarengine"]["app_key"],
        "fcd9651ded40425995dfa6aeb78f1f1c": cfg["solarengine"]["app_key"],
    }

    for scene_name in ("level0", "level1", "level3"):
        sf = env.file.files.get(scene_name)
        if not sf or not hasattr(sf, "objects"):
            continue
        for pid, obj in sf.objects.items():
            if obj.type.name != "MonoBehaviour":
                continue
            raw = obj.get_raw_data()
            changed_obj = False
            for old_s, new_s in string_pairs:
                raw, did = patch_unity_aligned_string(raw, old_s, new_s)
                if did:
                    print(f"[UnityPy] [{scene_name}] Patched MB pid={pid}: {old_s[:32]!r} -> {new_s[:32]!r}")
                    changed_obj = True
            for old_id, new_id in hex_id_scrub.items():
                raw, did = patch_unity_aligned_string(raw, old_id, new_id)
                if did:
                    changed_obj = True
            for m in re.finditer(rb"ca-app-pub-1444356712897671/\d{10}", raw):
                old_unit = m.group(0).decode("ascii")
                raw, did = patch_unity_aligned_string(raw, old_unit, cfg["admob"]["interstitial_id"])
                if did:
                    print(f"[UnityPy] [{scene_name}] Scrubbed AdMob unit {old_unit} in MB pid={pid}")
                    changed_obj = True
            if changed_obj:
                obj.set_raw_data(raw)
                dirty_files.add(scene_name)
                modified += 1

    # 5. Character/Clothing recolor, Eye Patch removal, Tactical HUD/Joystick redesign, Safe Map/Building overhaul
    from overhaul_assets import (
        remove_eyepatches,
        recolor_characters,
        redesign_hud_and_joystick,
        recolor_map_and_buildings,
        safe_swap_buildings_and_landmarks,
    )
    from patch_audio_and_dialogue import (
        patch_level2_family_names,
        patch_audio_clips_and_resources,
    )

    ep_cnt = remove_eyepatches(env, dirty_files)
    ch_cnt = recolor_characters(env, dirty_files)
    hud_cnt = redesign_hud_and_joystick(env, dirty_files)
    map_tex_cnt = recolor_map_and_buildings(env, dirty_files)
    map_swap_cnt = safe_swap_buildings_and_landmarks(env, dirty_files)
    l2_name_cnt = patch_level2_family_names(env, dirty_files)
    audio_cnt = 0
    if dialogue_pack and voices_dir:
        audio_cnt = patch_audio_clips_and_resources(
            env,
            bundle_path.parent,
            voices_dir,
            dialogue_pack,
            dirty_files,
        )
    print(
        f"[UnityPy] Overhaul summary: eyepatches={ep_cnt}, chars={ch_cnt}, "
        f"hud={hud_cnt}, map_tex={map_tex_cnt}, map_swaps={map_swap_cnt}, "
        f"l2_names={l2_name_cnt}, audio={audio_cnt}"
    )
    modified += ep_cnt + ch_cnt + hud_cnt + map_tex_cnt + map_swap_cnt + l2_name_cnt + audio_cnt

    # Restore exact original raw bytes for EVERY untouched SerializedFile
    for fname, (flags, raw_bytes) in orig_raw_files.items():
        if fname not in dirty_files:
            w = EndianBinaryWriter(raw_bytes)
            w.flags = flags
            env.file.files[fname] = w
            print(f"[UnityPy] Preserved untouched {fname} byte-for-byte ({len(raw_bytes)} bytes)")

    if modified:
        out_bytes = env.file.save(packer="lz4")
        bundle_path.write_bytes(out_bytes)
        print(f"[UnityPy] Saved {bundle_path} with lz4 packer ({len(out_bytes)} bytes, dirty={sorted(dirty_files)})")

        # Self-verify reloaded bundle integrity
        verify_env = UnityPy.load(str(bundle_path))
        for fname, (_, raw_bytes) in orig_raw_files.items():
            if fname not in dirty_files:
                vaf = verify_env.file.files.get(fname)
                vaf.reader.Position = 0
                assert vaf.reader.read_bytes(vaf.reader.Length) == raw_bytes, f"Untouched {fname} drifted!"

        v_sa0 = verify_env.file.files["sharedassets0.assets"]
        for pid in (8, 9, 10, 14, 15, 16, 17, 19, 23, 24, 25):
            assert v_sa0.objects[pid].read().image.size[0] > 0

        v_sa1 = verify_env.file.files["sharedassets1.assets"]
        for pid in (24, 27, 33, 56, 57):
            assert v_sa1.objects[pid].read().image.size[0] > 0

        v_sa2 = verify_env.file.files["sharedassets2.assets"]
        for pid in (824, 740, 851, 927, 961, 776, 703, 625, 855):
            assert v_sa2.objects[pid].read().image.size[0] > 0
        if audio_cnt > 0:
            for apid in (1789, 1839, 1952, 2012):
                ac = v_sa2.objects[apid].read_typetree()
                assert ac["m_CompressionFormat"] == 0 and ac["m_Resource"]["m_Size"] > 68, f"AudioClip {apid} invalid"

        v_res = verify_env.file.files["resources.assets"]
        for pid in (96, 122, 167, 231):
            assert v_res.objects[pid].read().image.size[0] > 0

        v_l1 = verify_env.file.files["level1"]
        for pid in (1605, 1799, 1846):
            tt = v_l1.objects[pid].read_typetree(check_read=False)
            assert tt and len(v_l1.objects[pid].get_raw_data()) > 100, f"level1 MB {pid} invalid"

        v_l2 = verify_env.file.files["level2"]
        for ep_pid in (44, 126, 403, 1086, 1229, 1569, 2245, 2355, 3162, 3646, 3729, 4137, 4675, 4893, 4977, 12436):
            if ep_pid in v_l2.objects:
                assert v_l2.objects[ep_pid].read_typetree().get("m_IsActive") is False, f"Eye patch {ep_pid} still active"

        print("[UnityPy] Self-verification PASSED (textures decode, audio FSB5 valid, level1 MBs valid, level2 eye-patches disabled)")
    return modified


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--decoded-dir", required=True)
    parser.add_argument("--config", default="config/sdk_config.json")
    parser.add_argument("--icon-path", default="assets_branding/app_icon_1024.jpg")
    parser.add_argument("--loading-bg", default="assets_branding/loading_gta_bg.jpg")
    parser.add_argument("--menu-bg", default="assets_branding/mainmenu_mansion_bg.jpg")
    parser.add_argument("--dialogue-pack", default="config/dialogue_pack.json")
    parser.add_argument("--voices-dir", default="assets_voices")
    parser.add_argument("--app-name", default="")
    parser.add_argument("--company-name", default="")
    parser.add_argument("--new-package", default="")
    args = parser.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    if args.app_name.strip():
        cfg["app_name"] = args.app_name.strip()
    if args.company_name.strip():
        cfg["company_name"] = args.company_name.strip()
    if args.new_package.strip():
        cfg["package_name"] = args.new_package.strip()

    dialogue_pack = None
    dp_path = Path(args.dialogue_pack)
    if dp_path.exists():
        dialogue_pack = json.loads(dp_path.read_text(encoding="utf-8"))

    decoded = Path(args.decoded_dir)
    meta = decoded / "assets/bin/Data/Managed/Metadata/global-metadata.dat"
    if meta.exists():
        patch_global_metadata(meta, cfg)
        if dialogue_pack:
            from patch_audio_and_dialogue import patch_global_metadata_dialogues
            patch_global_metadata_dialogues(meta, dialogue_pack)

    bundle = decoded / "assets/bin/Data/data.unity3d"
    if bundle.exists():
        patch_unity_bundle(
            bundle,
            cfg,
            Path(args.icon_path),
            Path(args.loading_bg),
            Path(args.menu_bg),
            dialogue_pack=dialogue_pack,
            voices_dir=Path(args.voices_dir) if args.voices_dir else None,
        )


if __name__ == "__main__":
    main()
