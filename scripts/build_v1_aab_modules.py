#!/usr/bin/env python3
"""Assemble bundletool AAB modules for Unity 6 Play Asset Delivery build (base + 3 install-time asset packs)."""

import argparse
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

SIG_FILES = {"stamp-cert-sha256"}


def is_signature_entry(name: str) -> bool:
    if name in SIG_FILES:
        return True
    if name.startswith("META-INF/"):
        up = name.upper()
        if up.endswith((".SF", ".RSA", ".DSA", ".EC")) or up == "META-INF/MANIFEST.MF":
            return True
    return False


def map_base_entry(name: str) -> str:
    if name == "AndroidManifest.xml":
        return "manifest/AndroidManifest.xml"
    if name == "resources.pb":
        return "resources.pb"
    if re.fullmatch(r"classes\d*\.dex", name):
        return f"dex/{name}"
    if name.startswith(("res/", "assets/", "lib/")):
        return name
    return f"root/{name}"


def compile_pack_manifest_proto(aapt2: str, android_jar: str, pkg: str, split_name: str, work: Path) -> bytes:
    xml_path = work / f"{split_name}_Manifest.xml"
    apk_path = work / f"{split_name}_manifest.apk"
    xml_path.write_text(
        f'<?xml version="1.0" encoding="utf-8"?>\n'
        f'<manifest xmlns:android="http://schemas.android.com/apk/res/android"\n'
        f'    xmlns:dist="http://schemas.android.com/apk/distribution"\n'
        f'    package="{pkg}"\n'
        f'    split="{split_name}">\n'
        f'  <application android:hasCode="false" />\n'
        f'  <dist:module dist:type="asset-pack">\n'
        f'    <dist:fusing dist:include="true" />\n'
        f'    <dist:delivery>\n'
        f'      <dist:install-time />\n'
        f'    </dist:delivery>\n'
        f'  </dist:module>\n'
        f'</manifest>\n',
        encoding="utf-8",
    )
    subprocess.check_call([
        aapt2, "link", "--proto-format",
        "-I", android_jar,
        "--manifest", str(xml_path),
        "-o", str(apk_path),
    ])
    with zipfile.ZipFile(apk_path, "r") as zf:
        return zf.read("AndroidManifest.xml")


def build_base_module(proto_apk: Path, out_zip: Path) -> None:
    cnt = 0
    with zipfile.ZipFile(proto_apk, "r") as zin, zipfile.ZipFile(
        out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6
    ) as zout:
        for info in zin.infolist():
            if info.is_dir() or is_signature_entry(info.filename):
                continue
            target = map_base_entry(info.filename)
            data = zin.read(info.filename)
            # Store native libs & Unity data uncompressed; deflate other entries
            store = info.filename.startswith("assets/bin/Data/")
            ctype = zipfile.ZIP_STORED if store else zipfile.ZIP_DEFLATED
            zinfo = zipfile.ZipInfo(target)
            zinfo.compress_type = ctype
            zout.writestr(zinfo, data, compress_type=ctype)
            cnt += 1
    print(f"[AAB-Mod] base.zip -> {cnt} entries")


def build_asset_pack_module(manifest_proto: bytes, files: list[tuple[Path, str, bool]], out_zip: Path) -> None:
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zout:
        mi = zipfile.ZipInfo("manifest/AndroidManifest.xml")
        mi.compress_type = zipfile.ZIP_DEFLATED
        zout.writestr(mi, manifest_proto, compress_type=zipfile.ZIP_DEFLATED)
        for src, arc_name, store in files:
            ctype = zipfile.ZIP_STORED if store else zipfile.ZIP_DEFLATED
            zi = zipfile.ZipInfo(arc_name)
            zi.compress_type = ctype
            zout.writestr(zi, src.read_bytes(), compress_type=ctype)
    print(f"[AAB-Mod] {out_zip.name} -> {len(files) + 1} entries")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--aapt2", required=True)
    ap.add_argument("--android-jar", required=True)
    ap.add_argument("--package-name", required=True)
    ap.add_argument("--proto-apk", required=True)
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--streaming-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    data_dir = Path(args.data_dir)
    streaming_dir = Path(args.streaming_dir)

    build_base_module(Path(args.proto_apk), out_dir / "base.zip")

    with tempfile.TemporaryDirectory() as td:
        work = Path(td)

        # 1. UnityDataAssetPack (datapack.unity3d + resources.resource + sharedassets1.resource)
        m1 = compile_pack_manifest_proto(args.aapt2, args.android_jar, args.package_name, "UnityDataAssetPack", work)
        f1 = []
        for fn in ("datapack.unity3d", "resources.resource", "sharedassets1.resource"):
            p = data_dir / fn
            if p.exists():
                f1.append((p, f"assets/bin/Data/{fn}", True))
        build_asset_pack_module(m1, f1, out_dir / "UnityDataAssetPack.zip")

        # 2. UnityTextureCompressionsAssetPack (data.unity3d)
        m2 = compile_pack_manifest_proto(args.aapt2, args.android_jar, args.package_name, "UnityTextureCompressionsAssetPack", work)
        f2 = [(data_dir / "data.unity3d", "assets/bin/Data/data.unity3d", True)]
        build_asset_pack_module(m2, f2, out_dir / "UnityTextureCompressionsAssetPack.zip")

        # 3. UnityStreamingAssetsPack (google-services-desktop.json)
        m3 = compile_pack_manifest_proto(args.aapt2, args.android_jar, args.package_name, "UnityStreamingAssetsPack", work)
        f3 = []
        gs = streaming_dir / "assets/google-services-desktop.json"
        if gs.exists():
            f3.append((gs, "assets/google-services-desktop.json", False))
        build_asset_pack_module(m3, f3, out_dir / "UnityStreamingAssetsPack.zip")


if __name__ == "__main__":
    main()
