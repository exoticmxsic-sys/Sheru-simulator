#!/usr/bin/env python3
"""Replace all mipmap app_icon, app_icon_round, and Android TV app_banner PNGs from a 1024x1024 source logo."""

import argparse
from pathlib import Path
from PIL import Image, ImageDraw

MIPMAP_DENSITIES = {
    "ldpi": 36,
    "mdpi": 48,
    "hdpi": 72,
    "xhdpi": 96,
    "xxhdpi": 144,
    "xxxhdpi": 192,
}


def make_circle_icon(img: Image.Image, size: int) -> Image.Image:
    resized = img.resize((size, size), Image.Resampling.LANCZOS).convert("RGBA")
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((0, 0, size - 1, size - 1), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(resized, (0, 0), mask)
    return out


def make_banner(img: Image.Image, width: int = 320, height: int = 180) -> Image.Image:
    src = img.convert("RGBA")
    w, h = src.size
    crop_h = int(w * height / width)
    top = max(0, (h - crop_h) // 2)
    cropped = src.crop((0, top, w, top + crop_h))
    return cropped.resize((width, height), Image.Resampling.LANCZOS)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--decoded-dir", required=True)
    parser.add_argument("--icon-path", required=True)
    args = parser.parse_args()

    src_path = Path(args.icon_path)
    if not src_path.exists():
        print(f"[icons] Source icon not found at {src_path}, skipping.")
        return

    decoded = Path(args.decoded_dir)
    src = Image.open(src_path).convert("RGBA")
    updated = 0

    for d in sorted(decoded.glob("res/mipmap-*")):
        if not d.is_dir():
            continue
        px = next((sz for dens, sz in MIPMAP_DENSITIES.items() if dens in d.name), None)
        # Ensure xxxhdpi doesn't match xxhdpi or hdpi substring
        for dens in ("xxxhdpi", "xxhdpi", "xhdpi", "hdpi", "mdpi", "ldpi"):
            if f"-{dens}" in d.name:
                px = MIPMAP_DENSITIES[dens]
                break
        if px is None:
            continue
        sq_path = d / "app_icon.png"
        if sq_path.exists():
            src.resize((px, px), Image.Resampling.LANCZOS).save(sq_path, "PNG")
            updated += 1
        rnd_path = d / "app_icon_round.png"
        if rnd_path.exists():
            make_circle_icon(src, px).save(rnd_path, "PNG")
            updated += 1

    # Replace any app_banner.png found in drawable-*
    for banner_path in decoded.glob("res/drawable*/app_banner.png"):
        with Image.open(banner_path) as existing:
            bw, bh = existing.size
        make_banner(src, bw, bh).save(banner_path, "PNG")
        updated += 1
        print(f"[icons] Replaced banner {banner_path} ({bw}x{bh})")

    print(f"[icons] Replaced {updated} icon/banner assets cleanly.")


if __name__ == "__main__":
    main()
