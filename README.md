# Sheru Simulator — Cloud Rebuild & Backup Pipeline

Automated GitHub Actions pipeline for **SHERU SIMULATOR by X** (**X LLC**) to:
- Extract & back up IL2CPP metadata (`Il2CppDumper`) and decoded APK resources (`apktool`).
- Merge base + `arm64-v8a` split native libraries (`libil2cpp.so`, `libunity.so`, etc.).
- Update app branding (`SHERU SIMULATOR by X`, `X LLC`) and strip split-APK requirements.
- Package and sign a release **Android App Bundle (`.aab`)** and verification universal **`.apk`** via `aapt2` + `bundletool`.

## Security Notice
- This repository is **public**.
- Keystores, passwords, and tokens are **never** committed to git; signing credentials live strictly in GitHub Actions Repository Secrets (`KEYSTORE_BASE64`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`, `KEY_PASSWORD`) and `GH_PAT_TOKEN`.
