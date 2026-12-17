#!/usr/bin/env python3
"""Inspect v1 level0/level1 UI strings, HomeBackground/Splash sprites, Bodyguard squad, CityMap, and sb=0 Mesh/Material templates."""

from pathlib import Path
import re
import struct
import UnityPy


def read_safe(obj):
    try:
        return obj.read()
    except Exception:
        return None


def deref_pptr(p):
    if not p or not getattr(p, "path_id", 0):
        return None
    try:
        return p.deref()
    except Exception:
        return None


def main():
    out_dir = Path("inspect_v1_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    out = []

    # 1. Inspect data.unity3d (level0 + sharedassets0 + globalgamemanagers)
    env0 = UnityPy.load("v1_data/data.unity3d")
    out.append("=== DATA.UNITY3D TEXTURES & SPRITES ===")
    for fn in ("globalgamemanagers.assets", "sharedassets0.assets"):
        af = env0.file.files.get(fn)
        if not af:
            continue
        for pid, obj in af.objects.items():
            if obj.type.name in ("Texture2D", "Sprite"):
                d = read_safe(obj)
                if d:
                    nm = d.m_Name or ""
                    if obj.type.name == "Texture2D":
                        out.append(f"  {fn}[{pid}] Tex {d.m_Width}x{d.m_Height} fmt={d.m_TextureFormat} {nm!r}")
                        if any(k in nm.lower() for k in ("splash", "homebackground", "loadingbackground", "city next", "homesheet")):
                            try:
                                d.image.save(out_dir / f"{fn}_{pid}_{nm.replace(' ', '_')}.png")
                            except Exception:
                                pass
                    else:
                        tp = getattr(getattr(d, "m_RD", None), "texture", None)
                        td = read_safe(deref_pptr(tp)) if tp else None
                        r = d.m_Rect
                        out.append(f"  {fn}[{pid}] Sprite {nm!r} rect=({r.x:.0f},{r.y:.0f},{r.width:.0f}x{r.height:.0f}) -> {getattr(td, 'm_Name', '?')}({getattr(tp, 'path_id', 0)})")

    # Scan level0 MonoBehaviours for printable UTF-8 UI strings
    l0 = env0.file.files.get("level0")
    out.append("\n=== LEVEL0 UI TEXT STRINGS (length >= 4) ===")
    l0_strs = set()
    for pid, obj in l0.objects.items():
        if obj.type.name != "MonoBehaviour":
            continue
        raw = obj.get_raw_data()
        # Unity aligned string: int32 len, bytes, pad4
        pos = 28
        while pos + 8 <= len(raw):
            ln = struct.unpack_from("<I", raw, pos)[0]
            if 3 <= ln <= 180 and pos + 4 + ln <= len(raw):
                seg = raw[pos + 4 : pos + 4 + ln]
                if all(32 <= b < 127 or b in (10, 13) for b in seg):
                    s = seg.decode("ascii", errors="ignore")
                    sl = s.lower()
                    if any(k in sl for k in ("sheru", "skorax", "chhot", "sherni", "play", "guard", "auction", "neelami", "loading", "city", "bhai", "welcome", "version")):
                        l0_strs.add(s)
                    pos += 4 + ((ln + 3) & ~3)
                    continue
            pos += 4
    for s in sorted(l0_strs)[:120]:
        out.append("  " + repr(s))

    # 2. Inspect datapack.unity3d (CityMap, Bodyguard template, level1 UI texts, sb=0 Mesh/Material)
    env1 = UnityPy.load("v1_data/datapack.unity3d")
    sa1 = env1.file.files.get("sharedassets1.assets")
    out.append("\n=== DATAPACK KEY MAPS & HUD PREVIEWS ===")
    for pid in (345, 753, 491, 432, 435, 511, 525, 568):
        obj = sa1.objects.get(pid)
        if obj and obj.type.name == "Texture2D":
            d = read_safe(obj)
            if d:
                out.append(f"  sa1[{pid}] {d.m_Width}x{d.m_Height} fmt={d.m_TextureFormat} {d.m_Name!r}")
                try:
                    im = d.image
                    if max(im.size) > 512:
                        im.thumbnail((512, 512))
                    im.save(out_dir / f"sa1_{pid}_{d.m_Name.replace(' ', '_')}.png")
                except Exception:
                    pass

    l1 = env1.file.files.get("level1")
    gos = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name == "GameObject"}
    tfs = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name in ("Transform", "RectTransform")}

    # Check Bodyguard / Sherni / Chhota Sheru / Terraced House / Police Station materials & meshes
    out.append("\n=== LEVEL1 CHARACTERS & DYNAMIC MESH TEMPLATES ===")
    for pid, obj in l1.objects.items():
        if obj.type.name == "MeshRenderer":
            mr = read_safe(obj)
            if not mr:
                continue
            sb = getattr(mr, "m_StaticBatchInfo", None)
            sc = getattr(sb, "subMeshCount", 0) if sb else 0
            if sc != 0:
                continue
            gpid = getattr(getattr(mr, "m_GameObject", None), "path_id", 0)
            gname = getattr(gos.get(gpid), "m_Name", "?")
            if any(k in gname.lower() for k in ("big parts", "building", "tower", "airport", "police", "wall", "pillar", "ramp", "mansion", "garage", "house")):
                mats = [getattr(read_safe(deref_pptr(mp)), "m_Name", "?") for mp in getattr(mr, "m_Materials", [])]
                out.append(f"  dynMR go={gpid} {gname!r} mats={mats[:3]}")
                if len(out) > 420:
                    break

    # Scan level1 MonoBehaviour text strings for Chhotu/Sherni/Bodyguard/Sheru/Neelami
    out.append("\n=== LEVEL1 UI/MONOBEHAVIOUR DIALOGUE & NAME STRINGS ===")
    l1_strs = set()
    for pid, obj in l1.objects.items():
        if obj.type.name != "MonoBehaviour":
            continue
        raw = obj.get_raw_data()
        for m in re.finditer(rb"[\x20-\x7e]{4,180}", raw):
            s = m.group().decode("ascii", errors="ignore")
            sl = s.lower()
            if any(k in sl for k in ("chhotu", "sherni", "sheru bhai", "skorax", "bodyguard", "gorilla", "neelami", "panda", "rival")):
                l1_strs.add(s)
    for s in sorted(l1_strs)[:180]:
        out.append("  " + repr(s))

    # Dump Bodyguard children (go=2752, 7344, 9627, 4240)
    out.append("\n=== BODYGUARD OBJECTS IN LEVEL1 ===")
    go_to_tf = {getattr(getattr(tf, "m_GameObject", None), "path_id", 0): pid for pid, tf in tfs.items()}
    def dump_tree(gpid, depth=0, max_d=3):
        if depth > max_d or gpid not in gos:
            return
        go = gos[gpid]
        out.append("  " * depth + f"- {go.m_Name!r}(go={gpid}, act={go.m_IsActive})")
        tpid = go_to_tf.get(gpid)
        if tpid:
            for ch in getattr(tfs[tpid], "m_Children", [])[:15]:
                ctf = tfs.get(getattr(ch, "path_id", 0))
                if ctf:
                    cgid = getattr(getattr(ctf, "m_GameObject", None), "path_id", 0)
                    dump_tree(cgid, depth + 1, max_d)
    for root_id in (2752, 4240, 7344, 9627, 7288):
        dump_tree(root_id, 0, 3)

    (out_dir / "v1_details.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote v1_details.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
