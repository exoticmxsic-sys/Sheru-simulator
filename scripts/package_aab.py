#!/usr/bin/env python3
"""Repackage a proto-format APK into a bundletool module ZIP with uncompressed Unity data and native libs."""

import argparse
import re
import zipfile
from pathlib import Path

SIG_FILES = {"stamp-cert-sha256"}


def is_signature_entry(name: str) -> bool:
    if name in SIG_FILES:
        return True
    if name.startswith("META-INF/"):
        upper = name.upper()
        if upper.endswith((".SF", ".RSA", ".DSA", ".EC")) or upper == "META-INF/MANIFEST.MF":
            return True
    return False


def map_entry_path(name: str) -> str:
    if name == "AndroidManifest.xml":
        return "manifest/AndroidManifest.xml"
    if name == "resources.pb":
        return "resources.pb"
    if re.fullmatch(r"classes\d*\.dex", name):
        return f"dex/{name}"
    if name.startswith(("res/", "assets/", "lib/")):
        return name
    return f"root/{name}"


def should_store_uncompressed(name: str) -> bool:
    return name.startswith("assets/bin/Data/") or name.endswith(".so")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--proto-apk", required=True)
    parser.add_argument("--out-module", required=True)
    args = parser.parse_args()

    proto_path = Path(args.proto_apk)
    out_path = Path(args.out_module)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    count = 0
    with zipfile.ZipFile(proto_path, "r") as zin, zipfile.ZipFile(
        out_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6
    ) as zout:
        for info in zin.infolist():
            if info.is_dir() or is_signature_entry(info.filename):
                continue
            target = map_entry_path(info.filename)
            data = zin.read(info.filename)
            ctype = zipfile.ZIP_STORED if should_store_uncompressed(info.filename) else zipfile.ZIP_DEFLATED
            zinfo = zipfile.ZipInfo(target)
            zinfo.compress_type = ctype
            zout.writestr(zinfo, data, compress_type=ctype)
            count += 1
    print(f"[package_aab] Wrote {count} entries to {out_path}")


if __name__ == "__main__":
    main()
