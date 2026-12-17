#!/usr/bin/env python3
"""Patch Unity data.unity3d (PlayerSettings, UI strings, legacy logo textures) and IL2CPP global-metadata.dat."""

import argparse
import json
import re
import struct
from pathlib import Path


def patch_global_metadata(meta_path: Path, cfg: dict) -> int:
    """Safely patch IL2CPP global-metadata.dat string literals in-place without shifting offsets."""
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
        # Neutralize legacy hardcoded 32-char hex SDK/ad-unit IDs if present in metadata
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
    old_total = 4 + len(old_b) + old_pad
    if len(new_b) > len(old_b) + old_pad:
        return raw, False
    new_len = len(new_b)
    new_pad_bytes = old_total - 4 - new_len
    old_pattern = struct.pack("<I", len(old_b)) + old_b + (b"\x00" * old_pad)
    new_pattern = struct.pack("<I", new_len) + new_b + (b"\x00" * new_pad_bytes)
    if old_pattern in raw:
        return raw.replace(old_pattern, new_pattern), True
    return raw, False


def replace_texture(obj, logo_img) -> bool:
    from PIL import Image

    data = obj.read()
    w, h = int(getattr(data, "m_Width", 0)), int(getattr(data, "m_Height", 0))
    if w <= 0 or h <= 0:
        return False
    resized = logo_img.convert("RGBA").resize((w, h), Image.Resampling.LANCZOS)
    data.image = resized
    data.save()
    print(f"[UnityPy] Replaced Texture2D {data.m_Name!r} (path_id={obj.path_id}, {w}x{h})")
    return True


def patch_unity_bundle(bundle_path: Path, cfg: dict, icon_path: Path | None) -> int:
    import UnityPy
    from PIL import Image

    env = UnityPy.load(str(bundle_path))
    modified = 0
    app_name = cfg["app_name"]
    company_name = cfg["company_name"]
    new_pkg = cfg["package_name"]

    logo_img = Image.open(icon_path).convert("RGBA") if (icon_path and icon_path.exists()) else None

    string_pairs = [
        ("Sheru Bhai Game Life Simulator", app_name),
        ("Sheru Bhai Royal Bank", "SHERU X Royal Bank"),
        ("Sheru Bhai", "SHERU"),
        ("PrimElite Game", company_name),
        ("PrimElite", company_name),
        ("ca-app-pub-1444356712897671", "ca-app-pub-3940256099942544"),
    ]
    # Also scrub any serialized old 32-hex / AdMob IDs found in MonoBehaviours
    hex_id_scrub = {
        "0d58e99045904672b3ef34b8797d23cb": cfg["solarengine"]["app_key"],
        "53546641df1347bc8aa315278a603586": cfg["solarengine"]["app_key"],
        "548716b2534a45369ab0c9323fc8b4a8": cfg["solarengine"]["app_key"],
        "b9fe706dfc854d7ca109a5e38d7db730": cfg["solarengine"]["app_key"],
        "e5e299b2d9e44255b8990bb71af8922d": cfg["solarengine"]["app_key"],
        "fccfec2b7369466d88502a9dd38505f4": cfg["solarengine"]["app_key"],
        "fcd9651ded40425995dfa6aeb78f1f1c": cfg["solarengine"]["app_key"],
    }

    for obj in env.objects:
        tname = obj.type.name
        if tname == "PlayerSettings":
            tree = obj.read_typetree()
            tree["companyName"] = company_name
            tree["productName"] = app_name
            app_ids = tree.get("applicationIdentifier")
            if isinstance(app_ids, dict) and new_pkg:
                app_ids["Android"] = new_pkg
            obj.save_typetree(tree)
            print(f"[UnityPy] PlayerSettings -> company={company_name!r}, product={app_name!r}")
            modified += 1
        elif tname == "Texture2D" and logo_img is not None:
            try:
                data = obj.read()
                if getattr(data, "m_Name", "") == "logo" and obj.path_id in (25, 511):
                    if replace_texture(obj, logo_img):
                        modified += 1
            except Exception as exc:
                print(f"[UnityPy] Warning replacing texture path_id={obj.path_id}: {exc}")
        elif tname in ("MonoBehaviour", "TextAsset"):
            raw = obj.get_raw_data()
            changed_obj = False
            for old_s, new_s in string_pairs:
                raw, did = patch_unity_aligned_string(raw, old_s, new_s)
                if did:
                    print(f"[UnityPy] Patched {tname} string {old_s!r} -> {new_s!r} (path_id={obj.path_id})")
                    changed_obj = True
            for old_id, new_id in hex_id_scrub.items():
                raw, did = patch_unity_aligned_string(raw, old_id, new_id)
                if did:
                    print(f"[UnityPy] Scrubbed ID {old_id} in {tname} path_id={obj.path_id}")
                    changed_obj = True
            # Replace any serialized ca-app-pub-1444356712897671/<digits> AdMob unit strings cleanly
            for m in re.finditer(rb"ca-app-pub-1444356712897671/\d{10}", raw):
                old_unit = m.group(0).decode("ascii")
                raw, did = patch_unity_aligned_string(raw, old_unit, cfg["admob"]["interstitial_id"])
                if did:
                    print(f"[UnityPy] Replaced AdMob unit {old_unit} in {tname} path_id={obj.path_id}")
                    changed_obj = True
            if changed_obj:
                obj.set_raw_data(raw)
                modified += 1

    if modified:
        out_bytes = env.file.save(packer="lz4")
        bundle_path.write_bytes(out_bytes)
        print(f"[UnityPy] Saved {bundle_path} ({len(out_bytes)} bytes, {modified} object updates)")
    return modified


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--decoded-dir", required=True)
    parser.add_argument("--config", default="config/sdk_config.json")
    parser.add_argument("--icon-path", default="assets_branding/app_icon_1024.jpg")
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

    decoded = Path(args.decoded_dir)
    meta = decoded / "assets/bin/Data/Managed/Metadata/global-metadata.dat"
    if meta.exists():
        patch_global_metadata(meta, cfg)

    bundle = decoded / "assets/bin/Data/data.unity3d"
    if bundle.exists():
        patch_unity_bundle(bundle, cfg, Path(args.icon_path))


if __name__ == "__main__":
    main()
