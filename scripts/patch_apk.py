#!/usr/bin/env python3
"""Patch decoded APK resources, manifest, SDK configs, GUIDs, and version metadata."""

import argparse
import json
import re
import uuid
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


def patch_strings_xml(decoded_dir: Path, cfg: dict) -> int:
    app_name = cfg["app_name"]
    company_name = cfg["company_name"]
    fb = cfg["firebase"]
    replacements = [
        ("Sheru Bhai Game Life Simulator", app_name),
        ("Sheru Bhai", app_name),
        ("PrimElite Games", company_name),
        ("PrimElite Game", company_name),
        ("PrimElite", company_name),
    ]
    string_tag_overrides = {
        "app_name": app_name,
        "project_id": fb["project_id"],
        "google_storage_bucket": fb["storage_bucket"],
        "gcm_defaultSenderId": fb["project_number"],
        "google_app_id": fb["mobilesdk_app_id"],
        "google_api_key": fb["api_key"],
        "google_crash_reporting_api_key": fb["api_key"],
    }

    changed = 0
    for xml_path in sorted(decoded_dir.glob("res/values*/strings.xml")):
        text = xml_path.read_text(encoding="utf-8", errors="replace")
        orig = text
        for old, new in replacements:
            text = text.replace(old, new)
        if xml_path.parent.name == "values":
            for key, val in string_tag_overrides.items():
                text = re.sub(
                    rf'(<string\s+name="{re.escape(key)}"[^>]*>)([^<]*)(</string>)',
                    rf"\g<1>{val}\g<3>",
                    text,
                )
        if text != orig:
            xml_path.write_text(text, encoding="utf-8")
            print(f"[strings] Updated {xml_path}")
            changed += 1
    return changed


def absolutize_component_names(app_elem: ET.Element, old_pkg: str) -> None:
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
    cfg: dict,
    new_package: str = "",
    version_code: str = "",
    version_name: str = "",
) -> str:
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

    if version_code and f"{{{ANDROID_NS}}}versionCode" in root.attrib:
        root.set(f"{{{ANDROID_NS}}}versionCode", version_code)
    if version_name and f"{{{ANDROID_NS}}}versionName" in root.attrib:
        root.set(f"{{{ANDROID_NS}}}versionName", version_name)

    app_elem = root.find("application")
    if app_elem is not None:
        split_attr = f"{{{ANDROID_NS}}}isSplitRequired"
        if split_attr in app_elem.attrib:
            del app_elem.attrib[split_attr]

        name_attr = f"{{{ANDROID_NS}}}name"
        val_attr = f"{{{ANDROID_NS}}}value"
        for meta in list(app_elem.findall("meta-data")):
            mname = meta.get(name_attr, "")
            if mname in SPLIT_META_NAMES:
                app_elem.remove(meta)
            elif mname == "com.google.android.gms.ads.APPLICATION_ID":
                meta.set(val_attr, cfg["admob"]["app_id"])
                print(f"[manifest] Updated AdMob APPLICATION_ID -> {cfg['admob']['app_id']}")

        if new_package and new_package != old_pkg:
            absolutize_component_names(app_elem, old_pkg)
            auth_attr = f"{{{ANDROID_NS}}}authorities"
            for prov in app_elem.findall("provider"):
                auth = prov.get(auth_attr)
                if auth and old_pkg in auth:
                    prov.set(auth_attr, auth.replace(old_pkg, new_package))
            for tag in ("permission", "uses-permission"):
                for perm in root.findall(tag):
                    pname = perm.get(name_attr)
                    if pname and pname.startswith(old_pkg + "."):
                        perm.set(name_attr, pname.replace(old_pkg, new_package, 1))

            root.set("package", new_package)
            print(f"[manifest] Updated package -> {new_package}")

    tree.write(manifest_path, encoding="utf-8", xml_declaration=True)
    return root.get("package", old_pkg)


def patch_apktool_yml(yml_path: Path, version_code: str, version_name: str) -> None:
    if not yml_path.exists() or (not version_code and not version_name):
        return
    text = yml_path.read_text(encoding="utf-8")
    if version_code:
        text = re.sub(r"versionCode:\s*['\"]?\d+['\"]?", f"versionCode: {version_code}", text)
    if version_name:
        text = re.sub(r"versionName:\s*.*", f"versionName: {version_name}", text)
    yml_path.write_text(text, encoding="utf-8")
    print(f"[apktool.yml] Set versionCode={version_code}, versionName={version_name}")


def patch_sdk_files(decoded: Path, cfg: dict, final_pkg: str) -> None:
    # 1. Firebase google-services-desktop.json
    gs = decoded / "assets/google-services-desktop.json"
    if gs.exists():
        fb = cfg["firebase"]
        doc = {
            "project_info": {
                "project_number": fb["project_number"],
                "project_id": fb["project_id"],
                "storage_bucket": fb["storage_bucket"],
            },
            "client": [
                {
                    "client_info": {
                        "mobilesdk_app_id": fb["mobilesdk_app_id"],
                        "android_client_info": {"package_name": final_pkg},
                    },
                    "oauth_client": [],
                    "api_key": [{"current_key": fb["api_key"]}],
                    "services": {"appinvite_service": {"other_platform_oauth_client": []}},
                }
            ],
            "configuration_version": "1",
        }
        gs.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        print(f"[sdk] Rewrote {gs}")

    # 2. AppLovin settings
    al = decoded / "res/raw/applovin_settings.json"
    if al.exists():
        al_doc = json.loads(al.read_text(encoding="utf-8"))
        al_doc["sdk_key"] = cfg["applovin"]["sdk_key"]
        if isinstance(al_doc.get("consent_flow_settings"), dict):
            al_doc["consent_flow_settings"]["consent_flow_privacy_policy"] = cfg["privacy_policy_url"]
        al.write_text(json.dumps(al_doc, separators=(",", ":")), encoding="utf-8")
        print(f"[sdk] Updated {al} (privacy={cfg['privacy_policy_url']})")

    # 3. Regenerate Unity app & build GUIDs
    app_guid = decoded / "assets/bin/Data/unity_app_guid"
    if app_guid.exists():
        new_guid = str(uuid.uuid4())
        app_guid.write_text(new_guid, encoding="utf-8")
        print(f"[guid] Regenerated unity_app_guid -> {new_guid}")

    boot_cfg = decoded / "assets/bin/Data/boot.config"
    if boot_cfg.exists():
        new_bguid = uuid.uuid4().hex
        btxt = boot_cfg.read_text(encoding="utf-8")
        btxt = re.sub(r"build-guid=[0-9a-fA-F]+", f"build-guid={new_bguid}", btxt)
        boot_cfg.write_text(btxt, encoding="utf-8")
        print(f"[guid] Regenerated boot.config build-guid -> {new_bguid}")

    # 4. Remove 0-byte leftover assets
    fav = decoded / "assets/favicon.ico"
    if fav.exists() and fav.stat().st_size == 0:
        fav.unlink()
        print("[clean] Removed 0-byte assets/favicon.ico")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--decoded-dir", required=True)
    parser.add_argument("--config", default="config/sdk_config.json")
    parser.add_argument("--app-name", default="")
    parser.add_argument("--company-name", default="")
    parser.add_argument("--new-package", default="")
    parser.add_argument("--version-code", default="")
    parser.add_argument("--version-name", default="")
    args = parser.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    if args.app_name.strip():
        cfg["app_name"] = args.app_name.strip()
    if args.company_name.strip():
        cfg["company_name"] = args.company_name.strip()
    new_pkg = args.new_package.strip() or cfg["package_name"]
    ver_code = args.version_code.strip() or cfg["version_code"]
    ver_name = args.version_name.strip() or cfg["version_name"]

    decoded = Path(args.decoded_dir)
    patch_strings_xml(decoded, cfg)
    final_pkg = patch_manifest(
        decoded / "AndroidManifest.xml",
        cfg,
        new_package=new_pkg,
        version_code=ver_code,
        version_name=ver_name,
    )
    patch_apktool_yml(decoded / "apktool.yml", ver_code, ver_name)
    patch_sdk_files(decoded, cfg, final_pkg)
    print(f"[done] package={final_pkg}, v{ver_name} ({ver_code}), app={cfg['app_name']}, company={cfg['company_name']}")


if __name__ == "__main__":
    main()
