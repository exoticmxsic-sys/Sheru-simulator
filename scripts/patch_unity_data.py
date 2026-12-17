#!/usr/bin/env python3
"""Inspect and patch Unity data.unity3d (PlayerSettings + UI Text) and IL2CPP global-metadata.dat."""

import argparse
import struct
from pathlib import Path


def patch_global_metadata(meta_path: Path, new_pkg: str, company_url_id: str = "X+LLC") -> int:
    """Safely patch IL2CPP global-metadata.dat string literals in-place without shifting offsets."""
    data = bytearray(meta_path.read_bytes())
    magic, ver, lit_off, lit_size, data_off, _ = struct.unpack_from("<6I", data, 0)
    if magic != 0xFAB11BAF:
        print(f"[metadata] Unexpected magic {hex(magic)}, skipping.")
        return 0

    replacements = {
        "Sheru Bhai": "SHERU X",
        "https://play.google.com/store/apps/details?id=com.peg.gangster.game.crime.game": (
            f"https://play.google.com/store/apps/details?id={new_pkg}"
        ),
        "https://play.google.com/store/apps/developer?id=PrimElite+Game": (
            f"https://play.google.com/store/apps/developer?id={company_url_id}"
        ),
        "https://primelitegamesofficial.blogspot.com/2023/03/primelite-game-operates-website-and.html": (
            f"https://play.google.com/store/apps/developer?id={company_url_id}"
        ),
    }

    count = lit_size // 8
    patched = 0
    for i in range(count):
        ln, idx = struct.unpack_from("<Ii", data, lit_off + i * 8)
        raw = bytes(data[data_off + idx : data_off + idx + ln])
        val = raw.decode("utf-8", errors="ignore")
        if val in replacements:
            new_val = replacements[val]
            new_b = new_val.encode("utf-8")
            if len(new_b) <= ln:
                struct.pack_into("<I", data, lit_off + i * 8, len(new_b))
                data[data_off + idx : data_off + idx + len(new_b)] = new_b
                if len(new_b) < ln:
                    data[data_off + idx + len(new_b) : data_off + idx + ln] = b"\x00" * (ln - len(new_b))
                print(f"[metadata] Patched literal[{i}]: {val!r} -> {new_val!r}")
                patched += 1
            else:
                print(f"[metadata] Skipped literal[{i}] (too long: {len(new_b)} > {ln})")

    if patched:
        meta_path.write_bytes(bytes(data))
    return patched


def patch_unity_aligned_string(raw: bytes, old_str: str, new_str: str) -> tuple[bytes, bool]:
    """Replace a 4-byte length-prefixed, 4-byte-padded Unity string inside raw MonoBehaviour bytes."""
    old_b = old_str.encode("utf-8")
    new_b = new_str.encode("utf-8")
    old_pad = (4 - (len(old_b) % 4)) % 4
    new_pad = (4 - (len(new_b) % 4)) % 4
    # Only replace in-place when total padded size matches or shrinks? No, shifting changes raw size,
    # which IS valid for standalone MonoBehaviour raw bytes if no outer offsets follow; to stay 100%
    # risk-free against trailing fields, keep total (4 + len + pad) identical by space-padding if shorter!
    old_total = 4 + len(old_b) + old_pad
    if len(new_b) > len(old_b) + old_pad:
        return raw, False
    padded_new = new_b + b" " * (len(old_b) + old_pad - len(new_b))
    # wait: if we use exact length of new_b, remaining bytes up to old_total are padding!
    new_len = len(new_b)
    new_pad_bytes = old_total - 4 - new_len
    old_pattern = struct.pack("<I", len(old_b)) + old_b + (b"\x00" * old_pad)
    new_pattern = struct.pack("<I", new_len) + new_b + (b"\x00" * new_pad_bytes)
    assert len(old_pattern) == len(new_pattern)
    if old_pattern in raw:
        return raw.replace(old_pattern, new_pattern), True
    return raw, False


def patch_unity_bundle(bundle_path: Path, app_name: str, company_name: str, new_pkg: str) -> int:
    """Inspect and patch PlayerSettings + UI text inside data.unity3d."""
    import UnityPy  # imported here so metadata-only calls work even without UnityPy

    env = UnityPy.load(str(bundle_path))
    modified = 0
    keywords = ("sheru", "primelite", "game life", "gangster", "splash", "logo", "title")

    for obj in env.objects:
        tname = obj.type.name
        if tname == "PlayerSettings":
            tree = obj.read_typetree()
            print(
                f"[UnityPy] PlayerSettings before: companyName={tree.get('companyName')!r}, "
                f"productName={tree.get('productName')!r}, appIds={tree.get('applicationIdentifier')!r}"
            )
            tree["companyName"] = company_name
            tree["productName"] = app_name
            app_ids = tree.get("applicationIdentifier")
            if isinstance(app_ids, dict) and new_pkg:
                app_ids["Android"] = new_pkg
            obj.save_typetree(tree)
            print(f"[UnityPy] PlayerSettings updated -> company={company_name!r}, product={app_name!r}")
            modified += 1
        elif tname in ("Texture2D", "Sprite"):
            try:
                data = obj.read()
                mname = getattr(data, "m_Name", "")
                if any(k in mname.lower() for k in keywords):
                    print(f"[UnityPy] {tname}: {mname!r} (path_id={obj.path_id})")
                if tname == "Texture2D" and mname in ("logo", "sheru-lion-crest", "Gangster_background_panel_2K_202607210925_"):
                    tex_dir = Path("backup/textures")
                    tex_dir.mkdir(parents=True, exist_ok=True)
                    data.image.save(tex_dir / f"{mname}_{obj.path_id}.png")
            except Exception:
                pass
        elif tname in ("MonoBehaviour", "TextAsset"):
            raw = obj.get_raw_data()
            low = raw.lower()
            for needle in (b"primelite", b"sheru bhai", b"game life simulator"):
                if needle in low:
                    idx = low.find(needle)
                    snippet = raw[max(0, idx - 24) : idx + 64]
                    print(f"[UnityPy] Found {needle!r} in {tname} path_id={obj.path_id}: {snippet!r}")
            changed_obj = False
            for old_s, new_s in (
                ("Sheru Bhai Game Life Simulator", app_name),
                ("Sheru Bhai", "SHERU"),
                ("PrimElite Game", company_name),
                ("PrimElite", company_name),
            ):
                raw, did = patch_unity_aligned_string(raw, old_s, new_s)
                if did:
                    print(f"[UnityPy] Patched raw {tname} string {old_s!r} -> {new_s!r} (path_id={obj.path_id})")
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
    parser.add_argument("--app-name", default="SHERU SIMULATOR by X")
    parser.add_argument("--company-name", default="X LLC")
    parser.add_argument("--new-package", default="com.xllc.sherusimulator")
    args = parser.parse_args()

    decoded = Path(args.decoded_dir)
    meta = decoded / "assets/bin/Data/Managed/Metadata/global-metadata.dat"
    if meta.exists():
        patch_global_metadata(meta, args.new_package)

    bundle = decoded / "assets/bin/Data/data.unity3d"
    if bundle.exists():
        patch_unity_bundle(bundle, args.app_name, args.company_name, args.new_package)


if __name__ == "__main__":
    main()
