#!/usr/bin/env python3
"""Build 6 Probe v6 (25s):
1. World/Showroom/Showroom_Static (go=12874) all submesh materials & world AABBs to pinpoint 3D SKORAX MOTORS letters
2. Inspect Car/Spawn Spots & existing static/parked cars across level1 + check resources.assets FileID table
3. Verify ALL City Building swap groups & check Police Station (6006) + Petrol Pump (4627) + 18 Terraced Houses exact bounds
"""

import struct
from pathlib import Path
import UnityPy


def main():
    out_dir = Path("inspect_v1_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    out = []

    env = UnityPy.load("v1_data/datapack.unity3d")
    sa1 = env.file.files.get("sharedassets1.assets")
    l1 = env.file.files.get("level1")
    ress = env.file.files.get("level1.resS")
    ress.Position = 0
    rb = ress.read_bytes(ress.Length)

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

    # 1. Showroom_Static (12874) submesh breakdown
    out.append("=== SHOWROOM_STATIC (12874) SUBMESHES ===")
    g12874 = gos[12874]
    mr = next(l1.objects[cp.component.path_id] for cp in g12874.m_Component if l1.objects[cp.component.path_id].type.name == "MeshRenderer")
    mf = next(l1.objects[cp.component.path_id] for cp in g12874.m_Component if l1.objects[cp.component.path_id].type.name == "MeshFilter")
    mrt = mr.read_typetree()
    mp = mf.read_typetree()["m_Mesh"]["m_PathID"]
    mtt = l1.objects[mp].read_typetree()
    vc = mtt["m_VertexData"]["m_VertexCount"]
    sd = mtt["m_StreamData"]
    stride = sd["size"] // vc
    off0 = sd["offset"]
    subs = mtt["m_SubMeshes"]
    sb = mrt["m_StaticBatchInfo"]
    mats = mrt["m_Materials"]
    out.append(f"Mesh[{mp}] firstSub={sb['firstSubMesh']} cnt={sb['subMeshCount']} mats={len(mats)}")
    for idx, si in enumerate(range(sb["firstSubMesh"], sb["firstSubMesh"] + sb["subMeshCount"])):
        fv, cnt = subs[si]["firstVertex"], subs[si]["vertexCount"]
        xs, ys, zs = [], [], []
        for vi in range(fv, fv + cnt):
            vx, vy, vz = struct.unpack_from("<fff", rb, off0 + vi * stride)
            xs.append(vx); ys.append(vy); zs.append(vz)
        m_p = mats[idx] if idx < len(mats) else {}
        msf = sa1 if m_p.get("m_FileID") == 2 else l1
        mnm = msf.objects[m_p["m_PathID"]].read().m_Name if m_p.get("m_PathID") in msf.objects else "?"
        out.append(f"  sub[{si}] mat='{mnm}' verts={cnt:5d} X=[{min(xs):.2f},{max(xs):.2f}] Y=[{min(ys):.2f},{max(ys):.2f}] Z=[{min(zs):.2f},{max(zs):.2f}]")

    # 2. Check l1 FileIdentifiers & Car Spots & Terraced Houses / Police Station bounds
    out.append("\n=== L1 EXTERNALS ===")
    for e in l1.externals:
        out.append(f"  ext name='{e.name}' path='{e.path}' type={e.type} guid={e.guid.hex()}")

    out.append("\n=== CAR SPOTS / VEHICLES / PARKED CARS IN L1 ===")
    for gid, g in gos.items():
        p = path_of(gid)
        pl = p.lower()
        if any(k in pl for k in ("housecarspot", "homebike", "chhotu royal", "show suv", "parked", "car spot", "spawnpoint")) and p.count("/") <= 3:
            tfo = l1.objects.get(g2t.get(gid, 0))
            lp = tfo.read_typetree().get("m_LocalPosition", {}) if tfo else {}
            out.append(f"  go={gid} act={g.m_IsActive} '{p}' lp=({lp.get('x',0):.2f},{lp.get('y',0):.2f},{lp.get('z',0):.2f})")

    out.append("\n=== TERRACED HOUSES & POLICE STATION & PETROL PUMP STATIC BOUNDS ===")
    mc = {}
    for gid, g in gos.items():
        p = path_of(gid)
        if not any(k in p for k in ("Terraced House", "Police Station", "Petrol Pump", "School", "New Garage", "Showroom")):
            continue
        if p.count("/") > 2 and "Terraced" not in p: continue
        mr_o = next((l1.objects[cp.component.path_id] for cp in g.m_Component if cp.component.path_id in l1.objects and l1.objects[cp.component.path_id].type.name == "MeshRenderer"), None)
        mf_o = next((l1.objects[cp.component.path_id] for cp in g.m_Component if cp.component.path_id in l1.objects and l1.objects[cp.component.path_id].type.name == "MeshFilter"), None)
        if not mr_o or not mf_o:
            tfo = l1.objects.get(g2t.get(gid, 0))
            lp = tfo.read_typetree().get("m_LocalPosition", {}) if tfo else {}
            out.append(f"  ROOT go={gid} '{p}' lp=({lp.get('x',0):.1f},{lp.get('y',0):.1f},{lp.get('z',0):.1f})")
            continue
        mrt = mr_o.read_typetree()
        sb = mrt.get("m_StaticBatchInfo", {})
        if sb.get("subMeshCount", 0) <= 0:
            tfo = l1.objects.get(g2t.get(gid, 0))
            lp = tfo.read_typetree().get("m_LocalPosition", {}) if tfo else {}
            out.append(f"  DYN  go={gid} '{p}' lp=({lp.get('x',0):.1f},{lp.get('y',0):.1f},{lp.get('z',0):.1f}) mesh={mf_o.read_typetree().get('m_Mesh')}")
            continue
        mp = mf_o.read_typetree().get("m_Mesh", {}).get("m_PathID", 0)
        if not mp: continue
        if mp not in mc:
            mt = l1.objects[mp].read_typetree()
            mc[mp] = (mt["m_StreamData"]["offset"], mt["m_StreamData"]["size"] // mt["m_VertexData"]["m_VertexCount"], mt["m_SubMeshes"])
        o0, st, sbs = mc[mp]
        xs, ys, zs = [], [], []
        for si in range(sb["firstSubMesh"], sb["firstSubMesh"] + sb["subMeshCount"]):
            fv, cnt = sbs[si]["firstVertex"], sbs[si]["vertexCount"]
            for vi in range(fv, fv + cnt, max(1, cnt // 12)):
                vx, vy, vz = struct.unpack_from("<fff", rb, o0 + vi * st)
                xs.append(vx); ys.append(vy); zs.append(vz)
        if xs:
            out.append(f"  STAT go={gid} mesh={mp} '{p}' X=[{min(xs):.1f},{max(xs):.1f}] Z=[{min(zs):.1f},{max(zs):.1f}] c=({(min(xs)+max(xs))/2:.1f},{min(ys):.2f},{(min(zs)+max(zs))/2:.1f})")

    (out_dir / "b6_audit6.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote b6_audit6.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
