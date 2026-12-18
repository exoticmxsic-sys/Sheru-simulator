#!/usr/bin/env python3
"""Replace mipmap icons, adaptive icons, TV banner, and Android 12+ dark obsidian splash theme."""

import argparse
import re
from pathlib import Path
from PIL import Image, ImageDraw

MIPMAP_DENSITIES = {
    "ldpi": (36, 81),
    "mdpi": (48, 108),
    "hdpi": (72, 162),
    "xhdpi": (96, 216),
    "xxhdpi": (144, 324),
    "xxxhdpi": (192, 432),
}

SPLASH_BG_HEX = "#0E3BC2"


def make_circle_icon(img: Image.Image, size: int) -> Image.Image:
    resized = img.resize((size, size), Image.Resampling.LANCZOS).convert("RGBA")
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((0, 0, size - 1, size - 1), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(resized, (0, 0), mask)
    return out


def make_adaptive_foreground(img: Image.Image, fg_size: int) -> Image.Image:
    """Place the icon artwork in a safe-zone circular badge on transparent canvas for Android adaptive icons."""
    canvas = Image.new("RGBA", (fg_size, fg_size), (0, 0, 0, 0))
    # 72% fills the adaptive safe-zone + inner splash circle seamlessly without clipping
    inner = int(fg_size * 0.72)
    badge = make_circle_icon(img, inner)
    off = (fg_size - inner) // 2
    canvas.paste(badge, (off, off), badge)
    return canvas


def make_banner(img: Image.Image, width: int = 320, height: int = 180) -> Image.Image:
    src = img.convert("RGBA")
    w, h = src.size
    crop_h = int(w * height / width)
    top = max(0, (h - crop_h) // 2)
    cropped = src.crop((0, top, w, top + crop_h))
    return cropped.resize((width, height), Image.Resampling.LANCZOS)


def patch_splash_theme(decoded: Path) -> None:
    # 1. Update res/values/colors.xml (staticSplashScreenBackgroundColor + ic_launcher_background)
    colors_path = decoded / "res/values/colors.xml"
    if colors_path.exists():
        ctxt = colors_path.read_text(encoding="utf-8", errors="replace")
        ctxt = re.sub(
            r'(<color\s+name="staticSplashScreenBackgroundColor">)[^<]*(</color>)',
            rf"\g<1>{SPLASH_BG_HEX}\g<2>",
            ctxt,
        )
        if 'name="ic_launcher_background"' in ctxt:
            ctxt = re.sub(
                r'(<color\s+name="ic_launcher_background">)[^<]*(</color>)',
                rf"\g<1>{SPLASH_BG_HEX}\g<2>",
                ctxt,
            )
        else:
            ctxt = ctxt.replace(
                "</resources>",
                f'    <color name="ic_launcher_background">{SPLASH_BG_HEX}</color>\n</resources>',
            )
        colors_path.write_text(ctxt, encoding="utf-8")
        print(f"[splash] Updated {colors_path} -> {SPLASH_BG_HEX}")

    # 2. Update res/values-v31/styles.xml so Android 12+ splash uses @mipmap/app_icon on dark obsidian background
    v31_dir = decoded / "res/values-v31"
    v31_dir.mkdir(parents=True, exist_ok=True)
    v31_styles = v31_dir / "styles.xml"
    v31_styles.write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        "<resources>\n"
        '    <style name="BaseUnityTheme" parent="@android:style/Theme.Holo.Light.NoActionBar.Fullscreen">\n'
        f'        <item name="android:windowSplashScreenBackground">@color/staticSplashScreenBackgroundColor</item>\n'
        '        <item name="android:windowSplashScreenAnimatedIcon">@mipmap/app_icon</item>\n'
        '        <item name="android:windowSplashScreenAnimationDuration">0</item>\n'
        f'        <item name="android:windowSplashScreenIconBackgroundColor">@color/staticSplashScreenBackgroundColor</item>\n'
        "    </style>\n"
        "</resources>\n",
        encoding="utf-8",
    )
    print(f"[splash] Updated {v31_styles}")

    # 3. Create adaptive icon XMLs in res/mipmap-anydpi-v26/
    anydpi_dir = decoded / "res/mipmap-anydpi-v26"
    anydpi_dir.mkdir(parents=True, exist_ok=True)
    adaptive_xml = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <background android:drawable="@color/ic_launcher_background" />\n'
        '    <foreground android:drawable="@mipmap/app_icon_foreground" />\n'
        "</adaptive-icon>\n"
    )
    (anydpi_dir / "app_icon.xml").write_text(adaptive_xml, encoding="utf-8")
    (anydpi_dir / "app_icon_round.xml").write_text(adaptive_xml, encoding="utf-8")
    print("[icons] Created adaptive icon XMLs in res/mipmap-anydpi-v26/")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--decoded-dir", required=True)
    parser.add_argument("--icon-path", required=True)
    parser.add_argument("--banner-path", default="")
    args = parser.parse_args()

    src_path = Path(args.icon_path)
    if not src_path.exists():
        print(f"[icons] Source icon not found at {src_path}, skipping.")
        return

    decoded = Path(args.decoded_dir)
    src = Image.open(src_path).convert("RGBA")
    updated = 0

    for d in sorted(decoded.glob("res/mipmap-*")):
        if not d.is_dir() or "anydpi" in d.name:
            continue
        pair = None
        for dens in ("xxxhdpi", "xxhdpi", "xhdpi", "hdpi", "mdpi", "ldpi"):
            if f"-{dens}" in d.name:
                pair = MIPMAP_DENSITIES[dens]
                break
        if pair is None:
            continue
        px, fg_px = pair
        sq_path = d / "app_icon.png"
        if sq_path.exists():
            src.resize((px, px), Image.Resampling.LANCZOS).save(sq_path, "PNG")
            updated += 1
        rnd_path = d / "app_icon_round.png"
        if rnd_path.exists():
            make_circle_icon(src, px).save(rnd_path, "PNG")
            updated += 1
        fg_path = d / "app_icon_foreground.png"
        make_adaptive_foreground(src, fg_px).save(fg_path, "PNG")
        updated += 1

    banner_src = Image.open(args.banner_path).convert("RGBA") if (args.banner_path and Path(args.banner_path).exists()) else src
    for banner_path in decoded.glob("res/drawable*/app_banner.png"):
        with Image.open(banner_path) as existing:
            bw, bh = existing.size
        make_banner(banner_src, bw, bh).save(banner_path, "PNG")
        updated += 1

    patch_splash_theme(decoded)
    print(f"[icons] Updated {updated} icon/foreground/banner assets and adaptive splash theme.")


if __name__ == "__main__":
    main()
