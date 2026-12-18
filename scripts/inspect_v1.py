#!/usr/bin/env python3
"""Build 6 Probe v5 (30s surgical):
1. Scan ALL l1/sa1/res objects for ASCII/UTF-16 'SKORAX'/'MOTORS'/'SHARAN' (ignoring 'Skorax.' C# namespace)
2. Check TextMesh / MeshFilter / MonoBehaviour children or siblings near Showroom (1172, -600) & Petrol Pump (176, -592)
3. Inspect NPC Talk (4008), Dialogues (4258), Chhotu Talk (8888), HouseCarSpot (2947, 8352), HomeBike (12484), Convoy (14029)
4. Also check Showroom Mesh[10]/Mesh[14] submeshes or any non-Static Showroom sign GO near (1172, -600)
"""

import re
import struct
from pathlib import Path
import UnityPy


def main():
    out_dir = Path("inspect_v1_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    tex_dir = out_dir / "b6_tex5"
    tex_dir.mkdir(parents=True, exist_ok=True)
    out = []

    env = UnityPy.load("v1_data/datapack.unity3d")
    sa1 = env.file.files.get("sharedassets1.assets")
    res = env.file.files.get("resources.assets")
    l1 = env.file.files.get("level1")

    gos = {pid: o.read() for pid, o in l1.objects.items() if o.type.name == "GameObject"}
    tfs = {pid: o.read() for pid, o in l1.objects.items() if o.type.name in ("Transform", "RectTransform")}
    g2t, tp = {}, {}
    for pid, td in tfs.items():
        gp = getattr(getattr(td, "m_GameObject", None), "path_id", 0)
        if gp: g2t[gp] = pid
        tp[pid] = getattr(getattr(td, "m_Father", None), "path_id", 0)

    def path_of(gid):
        parts, cur, seen = [], g2t.get(gid, 0), set()
        while cur and cur in tfs and cur not in seen:
            seen.add(cur)
            g = getattr(getattr(tfs[cur], "m_GameObject", None), "path_id", 0)
            if g in gos: parts.append(gos[g].m_Name)
            cur = tp.get(cur, 0)
        return "/".join(reversed(parts))

    # 1. Raw byte scan in l1/sa1/res for skorax (excluding Skorax.), sharan, motors
    out.append("=== SURGICAL RAW SCAN (skorax excl Skorax., motors, sharan, tmp) ===")
    for lbl, sf in [("l1", l1), ("sa1", sa1), ("res", res)]:
        for pid, o in sf.objects.items():
            if o.type.name in ("Shader", "Font"):
                continue
            try:
                raw = o.get_raw_data()
            except Exception:
                continue
            # strip C# namespace 'Skorax.'
            cleaned = raw.replace(b"Skorax.", b"______. ")
            low = cleaned.lower()
            for kw in (b"skorax", b"sharan", b"saran", b"motors"):
                if kw in low:
                    gpid = struct.unpack_from("<q", raw, 4)[0] if o.type.name == "MonoBehaviour" and len(raw) >= 12 else 0
                    strs = [s.decode("ascii", "ignore") for s in re.findall(rb"[ -~]{4,80}", cleaned)]
                    interesting = [s for s in strs if any(k in s.lower() for k in ("skorax", "sharan", "saran", "motor", "showroom", "empire"))]
                    if o.type.name == "Texture2D":
                        d = o.read()
                        d.image.save(tex_dir / f"{lbl}_{pid}_{d.m_Name.replace('/','_')}.png")
                    out.append(f"  [{lbl}] {o.type.name}[{pid}] go={gpid} '{path_of(gpid)}' strs={interesting[:6]}")
                    break

    # 2. Any l1 objects (TextMesh, MeshRenderer, Transform) spatially near Showroom (1172, -600) within 60m!
    out.append("\n=== OBJECTS NEAR SHOWROOM (1140..1210, -640..-550) ===")
    for gid, g in gos.items():
        if gid not in g2t: continue
        tfo = l1.objects[g2t[gid]]
        if tfo.type.name != "Transform": continue
        tt = tfo.read_typetree()
        lp = tt.get("m_LocalPosition", {})
        x, y, z = lp.get("x", 0), lp.get("y", 0), lp.get("z", 0)
        if 1135 <= x <= 1215 and -645 <= z <= -545:
            p = path_of(gid)
            comps = [l1.objects[cp.component.path_id].type.name for cp in g.m_Component if cp.component.path_id in l1.objects]
            out.append(f"  go={gid} act={g.m_IsActive} ({x:.1f},{y:.1f},{z:.1f}) '{p}' comps={comps}")

    # 3. Check ALL ShowRoom Materials textures directly via raw bytes PPtr scan in sa1/l1
    out.append("\n=== SA1 MATERIALS SR_* RAW TEXTURES ===")
    for pid, o in sa1.objects.items():
        if o.type.name == "Material":
            d = o.read()
            if "sr_" in (d.m_Name or "").lower() or "showroom" in (d.m_Name or "").lower() or "petrol" in (d.m_Name or "").lower():
                raw = o.get_raw_data()
                # Also check typetree m_SavedProperties.m_TexEnvs (can be dict or list of pairs)
                tt = o.read_typetree()
                texs = tt.get("m_SavedProperties", {}).get("m_TexEnvs", [])
                out.append(f"  sa1 Mat[{pid}] '{d.m_Name}' texEnvs={str(texs)[:260]}")

    # 4. Inspect NPC Talk (4008), Dialogues (4258), Chhotu Talk (8888), HouseCarSpot (2947, 8352), HomeBike (12484), Show SUV (5124)
    out.append("\n=== KEY SCRIPT OBJECTS (NPC Talk, Dialogues, Chhotu Talk, Spots) ===")
    for gid in (4008, 4258, 8888, 9986, 6425, 2947, 8352, 12484, 1062, 5124, 9627):
        g = gos.get(gid)
        if not g: continue
        out.append(f"GO {gid} '{path_of(gid)}' act={g.m_IsActive}")
        for cp in g.m_Component:
            co = l1.objects.get(cp.component.path_id)
            if not co: continue
            if co.type.name == "MonoBehaviour":
                raw = co.get_raw_data()
                strs = [s.decode("ascii", "ignore") for s in re.findall(rb"[A-Za-z0-9_ .,!?'\":/+()-]{3,60}", raw)]
                out.append(f"  MB[{co.path_id}] len={len(raw)} strs={strs[:15]}")

    # 5. Also dump ALL Mesh[10] / Mesh[14] MeshRenderers under World/Showroom (if static-batched, inspect materials!)
    out.append("\n=== CHECK World/Showroom* & *Sign* & World root GOs ===")
    for gid, g in gos.items():
        p = path_of(gid)
        if any(k in p.lower() for k in ("skorax", "motors", "showroom", "sign", "hoarding", "billboard", "poster")) and "Car Custom" not in p and "Furniture" not in p:
            if p.count("/") <= 3:
                out.append(f"  go={gid} act={g.m_IsActive} '{p}' comps={[l1.objects[cp.component.path_id].type.name for cp in g.m_Component if cp.component.path_id in l1.objects]}")

    (out_dir / "b6_audit5.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote b6_audit5.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
