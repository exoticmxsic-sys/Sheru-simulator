#!/usr/bin/env python3
"""Inspect Unity data.unity3d scenes, UI textures, loading screens, buttons, and tips."""

import json
import struct
from pathlib import Path
import UnityPy


def read_unity_str(raw: bytes, off: int) -> tuple[str, int]:
    if off + 4 > len(raw):
        return "", off
    ln = struct.unpack_from("<I", raw, off)[0]
    off += 4
    if ln > 10000 or off + ln > len(raw):
        return "", off
    s = raw[off : off + ln].decode("utf-8", errors="replace")
    pad = (4 - (ln % 4)) % 4
    return s, off + ln + pad


def main() -> None:
    bundle_path = Path("input_data/data.unity3d")
    out_dir = Path("inspect_out")
    tex_dir = out_dir / "textures"
    tex_dir.mkdir(parents=True, exist_ok=True)

    env = UnityPy.load(str(bundle_path))
    print("UnityFS files in bundle:", list(env.file.files.keys()))

    textures = []
    scenes_info = []

    for obj in env.objects:
        tname = obj.type.name
        if tname == "BuildSettings":
            tree = obj.read_typetree()
            scenes_info = tree.get("scenes", [])
            print("BuildSettings scenes:", scenes_info)
        elif tname == "Texture2D":
            try:
                data = obj.read()
                w, h = int(data.m_Width), int(data.m_Height)
                name = data.m_Name
                textures.append((w * h, w, h, obj.path_id, name))
                # Export large backgrounds (>= 800x400) and UI button/bar/icon textures
                nl = name.lower()
                is_ui = any(
                    k in nl
                    for k in (
                        "load", "splash", "menu", "sheru", "mansion", "gangster",
                        "btn", "button", "bar", "fill", "slider", "more", "rate",
                        "privacy", "setting", "what", "new", "panel", "bg", "tip",
                        "title", "logo", "play", "lion", "boss", "diamond", "frame",
                    )
                )
                if (w >= 700 and h >= 350) or (is_ui and w >= 64 and h >= 64):
                    safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in name)[:60]
                    data.image.save(tex_dir / f"{obj.path_id}_{w}x{h}_{safe}.png")
            except Exception as e:
                pass
        elif tname == "MonoBehaviour":
            raw = obj.get_raw_data()
            # Check for TIP strings or SceneLoader / Splash_Script / MainMenu_GCG data
            if b"TIP:" in raw or b"ASSETS LOADING" in raw or b"Sheru" in raw or b"Gameplay" in raw or b"GamePlay" in raw or b"MainMenu" in raw:
                strings = []
                # extract plausible length-prefixed UTF-8 strings
                i = 0
                while i + 8 <= len(raw):
                    ln = struct.unpack_from("<I", raw, i)[0]
                    if 3 <= ln <= 300 and i + 4 + ln <= len(raw):
                        chunk = raw[i + 4 : i + 4 + ln]
                        if all(32 <= b < 127 or b in (9, 10, 13) for b in chunk):
                            strings.append(chunk.decode("ascii"))
                            pad = (4 - (ln % 4)) % 4
                            i += 4 + ln + pad
                            continue
                    i += 4
                if strings:
                    print(f"MonoBehaviour path_id={obj.path_id} len={len(raw)} strings={strings[:25]}")

    textures.sort(reverse=True)
    summary = [{"path_id": pid, "w": w, "h": h, "name": n} for _, w, h, pid, n in textures[:200]]
    (out_dir / "textures_top200.json").write_text(json.dumps(summary, indent=2))
    print(f"Total Texture2D: {len(textures)}, exported {len(list(tex_dir.glob('*.png')))} PNGs")


if __name__ == "__main__":
    main()
