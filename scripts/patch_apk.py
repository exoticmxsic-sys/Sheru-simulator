#!/usr/bin/env python3
"""Patch decoded apktool output: update branding, strip split metadata, and optionally rename package."""

import argparse
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ANDROID_NS = "http://schemas.android.com/apk/res/android"
ET.register_namespace("android", ANDROID_NS)

SPLIT_META_NAMES = {
    "com.android.vending.splits",
    "com.android.vending.splits.required",
    "com.android.vending.derived.apk.id",
    "com.android.stamp.source",
    "com.android.stamp.type",
}


def patch_strings_xml(decoded_dir: Path, app_name: str, company_name: str) -> int:
    """Update app name and company branding in res/values*/strings.xml."""
    replacements = [
        ("Sheru Bhai Game Life Simulator", app_name),
        ("Sheru Bhai", app_name),
        ("PrimElite Games", company_name),
        ("PrimElite Game", company_name),
        ("PrimElite", company_name),
    ]
    changed = 0
    for xml_path in sorted(decoded_dir.glob("res/values*/strings.xml")):
        text = xml_path.read_text(encoding="utf-8", errors="replace")
        orig = text
        for old, new in replacements:
            text = text.replace(old, new)
        # Also ensure <string name="app_name"> is explicitly set in default strings.xml
        if xml_path.parent.name == "values":
            text = re.sub(
                r'(<string\s+name="app_name"[^>]*>)([^<]*)(</string>)',
                rf"\g<1>{app_name}\g<3>",
                text,
            )
        if text != orig:
            xml_path.write_text(text, encoding="utf-8")
            print(f"[strings] Updated {xml_path}")
            changed += 1
    return changed


def absolutize_component_names(app_elem: ET.Element, old_pkg: str) -> None:
    """Ensure relative component names ('.Foo' or 'Foo') stay valid if package attribute changes."""
    name_attr = f"{{{ANDROID_NS}}}name"
    for tag in ("activity", "activity-alias", "service", "receiver", "provider"):
        for elem in app_elem.findall(tag):
            val = elem.get(name_attr)
            if not val:
                continue
            if val.startswith("."):
                elem.set(name_attr, f"{old_pkg}{val}")
            elif "." not in val:
                elem.set(name_attr, f"{old_pkg}.{val}")


def patch_manifest(
    manifest_path: Path,
    new_package: str = "",
    version_code: str = "",
    version_name: str = "",
) -> str:
    """Strip split-APK flags, optionally rename package + authorities, and return final package."""
    tree = ET.parse(manifest_path)
    root = tree.getroot()
    old_pkg = root.get("package", "")
    print(f"[manifest] Original package: {old_pkg}")

    for split_root_attr in (
        f"{{{ANDROID_NS}}}requiredSplitTypes",
        f"{{{ANDROID_NS}}}splitTypes",
    ):
        if split_root_attr in root.attrib:
            del root.attrib[split_root_attr]
            print(f"[manifest] Removed manifest attr: {split_root_attr}")

    if version_code and f"{{{ANDROID_NS}}}versionCode" in root.attrib:
        root.set(f"{{{ANDROID_NS}}}versionCode", version_code)
    if version_name and f"{{{ANDROID_NS}}}versionName" in root.attrib:
        root.set(f"{{{ANDROID_NS}}}versionName", version_name)

    app_elem = root.find("application")
    if app_elem is not None:
        split_attr = f"{{{ANDROID_NS}}}isSplitRequired"
        if split_attr in app_elem.attrib:
            del app_elem.attrib[split_attr]
            print("[manifest] Removed android:isSplitRequired")

        # Remove Play Store split/stamp meta-data tags so standalone bundle works cleanly
        for meta in list(app_elem.findall("meta-data")):
            mname = meta.get(f"{{{ANDROID_NS}}}name", "")
            if mname in SPLIT_META_NAMES:
                app_elem.remove(meta)
                print(f"[manifest] Removed meta-data: {mname}")

        if new_package and new_package != old_pkg:
            absolutize_component_names(app_elem, old_pkg)
            auth_attr = f"{{{ANDROID_NS}}}authorities"
            for prov in app_elem.findall("provider"):
                auth = prov.get(auth_attr)
                if auth and old_pkg in auth:
                    prov.set(auth_attr, auth.replace(old_pkg, new_package))
            # Also update custom permissions/uses-permission tied to old_pkg
            for tag in ("permission", "uses-permission"):
                for perm in root.findall(tag):
                    pname = perm.get(f"{{{ANDROID_NS}}}name")
                    if pname and pname.startswith(old_pkg + "."):
                        perm.set(f"{{{ANDROID_NS}}}name", pname.replace(old_pkg, new_package, 1))

            root.set("package", new_package)
            print(f"[manifest] Updated package to: {new_package}")

    tree.write(manifest_path, encoding="utf-8", xml_declaration=True)
    return root.get("package", old_pkg)


def patch_apktool_yml(yml_path: Path, version_code: str, version_name: str) -> None:
    """Update versionCode/versionName in apktool.yml when overrides are specified."""
    if not yml_path.exists() or (not version_code and not version_name):
        return
    text = yml_path.read_text(encoding="utf-8")
    if version_code:
        text = re.sub(r"versionCode:\s*['\"]?\d+['\"]?", f"versionCode: '{version_code}'", text)
        print(f"[apktool.yml] Set versionCode={version_code}")
    if version_name:
        text = re.sub(r"versionName:\s*.*", f"versionName: '{version_name}'", text)
        print(f"[apktool.yml] Set versionName={version_name}")
    yml_path.write_text(text, encoding="utf-8")


def patch_google_services(decoded: Path, new_package: str) -> None:
    gs = decoded / "assets/google-services-desktop.json"
    if gs.exists() and new_package:
        text = gs.read_text(encoding="utf-8")
        new_text = text.replace("com.peg.gangster.game.crime.game", new_package)
        if new_text != text:
            gs.write_text(new_text, encoding="utf-8")
            print(f"[google-services] Updated package_name -> {new_package}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--decoded-dir", required=True)
    parser.add_argument("--app-name", default="SHERU SIMULATOR by X")
    parser.add_argument("--company-name", default="X LLC")
    parser.add_argument("--new-package", default="")
    parser.add_argument("--version-code", default="")
    parser.add_argument("--version-name", default="")
    args = parser.parse_args()

    decoded = Path(args.decoded_dir)
    patch_strings_xml(decoded, args.app_name, args.company_name)
    final_pkg = patch_manifest(
        decoded / "AndroidManifest.xml",
        new_package=args.new_package.strip(),
        version_code=args.version_code.strip(),
        version_name=args.version_name.strip(),
    )
    patch_apktool_yml(decoded / "apktool.yml", args.version_code.strip(), args.version_name.strip())
    patch_google_services(decoded, final_pkg)
    print(f"[done] Final package={final_pkg}, app_name={args.app_name}, company={args.company_name}")


if __name__ == "__main__":
    main()
