#!/usr/bin/env python3
"""Inspect SceneLoader/Splash/MainMenu objects, UI sprites/textures, and SceneLoader native calls."""

import json
import re
import struct
import subprocess
from pathlib import Path
import UnityPy


def extract_ascii_strings(raw: bytes) -> list[str]:
    out = []
    i = 0
    while i + 8 <= len(raw):
        ln = struct.unpack_from("<I", raw, i)[0]
        if 2 <= ln <= 400 and i + 4 + ln <= len(raw):
            chunk = raw[i + 4 : i + 4 + ln]
            if all(32 <= b < 127 or b in (9, 10, 13) for b in chunk):
                out.append(chunk.decode("ascii"))
                pad = (4 - (ln % 4)) % 4
                i += 4 + ln + pad
                continue
        i += 4
    return out


def inspect_bundle():
    bundle_path = Path("input_data/data.unity3d")
    out_dir = Path("inspect_out")
    tex_dir = out_dir / "ui_textures"
    tex_dir.mkdir(parents=True, exist_ok=True)

    env = UnityPy.load(str(bundle_path))
    # Inspect textures referenced by level0, level1, level3 (Splash, MainMenu, Loading)
    target_files = {"level0", "sharedassets0.assets", "level1", "sharedassets1.assets", "level3", "sharedassets3.assets"}
    ui_tex_ids = set()

    for fname, af in env.file.files.items():
        if fname not in target_files:
            continue
        print(f"=== ASSET FILE: {fname} (objects={len(af.objects)}) ===")
        for pid, obj in af.objects.items():
            tname = obj.type.name
            if tname == "Texture2D":
                try:
                    d = obj.read()
                    print(f"  [{fname}] Texture2D pid={pid} {d.m_Width}x{d.m_Height} name={d.m_Name!r}")
                    safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in d.m_Name)[:50]
                    d.image.save(tex_dir / f"{fname}_{pid}_{d.m_Width}x{d.m_Height}_{safe}.png")
                    ui_tex_ids.add(pid)
                except Exception as e:
                    print(f"  [{fname}] Texture2D pid={pid} err={e}")
            elif tname == "Sprite":
                try:
                    d = obj.read()
                    rd = getattr(d, "m_RD", None)
                    tex_pid = getattr(getattr(rd, "texture", None), "path_id", None) if rd else None
                    print(f"  [{fname}] Sprite pid={pid} name={d.m_Name!r} tex_pid={tex_pid}")
                except Exception:
                    pass
            elif tname == "MonoBehaviour":
                raw = obj.get_raw_data()
                strs = extract_ascii_strings(raw)
                if strs:
                    joined = " | ".join(strs[:20])
                    if any(k in joined.lower() for k in ("tip:", "loading", "2.unity", "mainmenu", "more", "rate", "privacy", "play", "splash", "assets")):
                        print(f"  [{fname}] MB pid={pid} len={len(raw)} strs={strs[:25]}")
                        if b"TIP:" in raw or len(raw) < 600:
                            print(f"    raw_hex={raw[:160].hex()}")

    # Also check globalgamemanagers / resources.assets for TIP: or diamond/button textures
    for fname, af in env.file.files.items():
        if fname in target_files or not hasattr(af, "objects"):
            continue
        for pid, obj in af.objects.items():
            if obj.type.name == "Texture2D":
                try:
                    d = obj.read()
                    nl = d.m_Name.lower()
                    if any(k in nl for k in ("diamond", "rate", "more", "privacy", "star", "dice", "shield", "bar", "fill", "slider", "btn", "button", "close", "exit", "bg-1", "bg-2", "bg-3", "loading")):
                        print(f"  [{fname}] Texture2D pid={pid} {d.m_Width}x{d.m_Height} name={d.m_Name!r}")
                        safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in d.m_Name)[:50]
                        d.image.save(tex_dir / f"{fname}_{pid}_{d.m_Width}x{d.m_Height}_{safe}.png")
                except Exception:
                    pass


def inspect_il2cpp_loader():
    so_path = Path("input_data/libil2cpp.so")
    sj_path = Path("il2cpp_dump/script.json")
    if not so_path.exists() or not sj_path.exists():
        print("Missing libil2cpp.so or script.json")
        return

    sj = json.loads(sj_path.read_text(encoding="utf-8", errors="replace"))
    addr_to_name = {}
    for m in sj.get("ScriptMethod", []):
        addr_to_name[m["Address"]] = m["Name"]
    for s in sj.get("ScriptString", []):
        addr_to_name[s["Address"]] = f"STR:{s['Value']!r}"

    # Disassemble SceneLoader.<LoadGamePlayScene>d__13.MoveNext (0x17B20EC..0x17B23A0)
    # and Splash_Script.<LoadSceneWithDelay>d__6.MoveNext (find in script.json)
    targets = []
    for m in sj.get("ScriptMethod", []):
        if any(k in m["Name"] for k in (
            "SceneLoader.<LoadGamePlayScene>",
            "SceneLoader.<Start>",
            "Splash_Script.<LoadSceneWithDelay>",
            "MainMenu_GCG$$",
            "LoadingAD.<Run>",
        )):
            targets.append((m["Address"], m["Name"]))
    print("=== Relevant IL2CPP methods ===")
    for a, n in sorted(targets)[:40]:
        print(f"  0x{a:x}: {n}")

    # Run objdump on SceneLoader.<LoadGamePlayScene>d__13$$MoveNext
    cmd = ["aarch64-linux-gnu-objdump", "-d", "--start-address=0x17b20ec", "--stop-address=0x17b23a0", str(so_path)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        cmd[0] = "objdump"
        res = subprocess.run(cmd, capture_output=True, text=True)
    print("=== Disassembly SceneLoader.<LoadGamePlayScene>d__13$$MoveNext ===")
    for line in res.stdout.splitlines():
        m = re.search(r"\bbl\s+([0-9a-fA-F]+)", line)
        if m:
            target_addr = int(m.group(1), 16)
            sym = addr_to_name.get(target_addr, "")
            if sym:
                line = f"{line}   ; {sym}"
        print(line)


if __name__ == "__main__":
    inspect_bundle()
    inspect_il2cpp_loader()
