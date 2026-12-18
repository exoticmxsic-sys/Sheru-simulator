#!/usr/bin/env python3
"""Deep Geometry & Relocation Audit for Build 5 Planning:
1. Full Sheru Bhai Mansion (17041) & surrounding Home spots/characters/terrain compatibility check
2. Every major landmark & City Building: static batching status, submesh vertex ranges, MeshCollider mesh, world position, AABB bounds
3. Check whether Combined Mesh submeshes have disjoint vertex ranges & how road/terrain meshes sit underneath (y heights across city grid)
"""

from __future__ import annotations

import struct
from pathlib import Path
import UnityPy


def read_safe(obj):
    try:
        return obj.read()
    except Exception:
        return None


def deref(p):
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

    env = UnityPy.load("v1_data/datapack.unity3d")
    l1 = env.file.files.get("level1")

    gos = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name == "GameObject"}
    tfs = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name in ("Transform", "RectTransform")}
    go_to_tf = {}
    tf_parent = {}
    tf_children = {}
    for pid, td in tfs.items():
        if not td:
            continue
        gp = getattr(getattr(td, "m_GameObject", None), "path_id", 0)
        if gp:
            go_to_tf[gp] = pid
        tf_parent[pid] = getattr(getattr(td, "m_Father", None), "path_id", 0)
        tf_children[pid] = [getattr(c, "path_id", 0) for c in getattr(td, "m_Children", [])]

    def wpos(tfp):
        x = y = z = 0.0
        cur = tfp
        seen = set()
        while cur and cur in tfs and cur not in seen:
            seen.add(cur)
            lp = getattr(tfs[cur], "m_LocalPosition", None)
            if lp:
                x += float(getattr(lp, "x", 0.0))
                y += float(getattr(lp, "y", 0.0))
                z += float(getattr(lp, "z", 0.0))
            cur = tf_parent.get(cur, 0)
        return (round(x, 2), round(y, 2), round(z, 2))

    # 1. Inspect ALL Combined Meshes (level1[pid]) & how submeshes/vertex ranges map
    out.append("=== LEVEL1 EMBEDDED MESHES (Combined Mesh + Standalone in level1) ===")
    mesh_users: dict[int, list] = {}
    for pid, o in l1.objects.items():
        if o.type.name == "MeshRenderer":
            tt = o.read_typetree()
            gpid = tt.get("m_GameObject", {}).get("m_PathID", 0)
            go = gos.get(gpid)
            sb = tt.get("m_StaticBatchInfo", {})
            sb_root = tt.get("m_StaticBatchRoot", {}).get("m_PathID", 0)
            # Find MeshFilter
            mf_mesh = (0, 0)
            if go:
                for cp in getattr(go, "m_Component", []):
                    co = deref(getattr(cp, "component", cp))
                    if co and co.type.name == "MeshFilter":
                        mft = co.read_typetree()
                        mp = mft.get("m_Mesh", {})
                        mf_mesh = (mp.get("m_FileID", 0), mp.get("m_PathID", 0))
            if mf_mesh[0] == 0 and mf_mesh[1] != 0:
                mesh_users.setdefault(mf_mesh[1], []).append((gpid, getattr(go, "m_Name", "?"), sb.get("firstSubMesh", 0), sb.get("subMeshCount", 0), sb_root))

    for mpid, users in sorted(mesh_users.items()):
        mo = l1.objects.get(mpid)
        md = read_safe(mo) if mo else None
        subs = getattr(md, "m_SubMeshes", []) if md else []
        aabb = getattr(md, "m_LocalAABB", None) if md else None
        c = getattr(aabb, "m_Center", None) if aabb else None
        e = getattr(aabb, "m_Extent", None) if aabb else None
        cs = f"({c.x:.1f},{c.y:.1f},{c.z:.1f})" if c else "?"
        es = f"({e.x:.1f},{e.y:.1f},{e.z:.1f})" if e else "?"
        out.append(f"  level1.Mesh[{mpid}] name='{getattr(md,'m_Name','?')}' subs={len(subs)} users={len(users)} c={cs} ext={es} rdb={getattr(md,'m_IsReadable',None)}")
        for gpid, gnm, fs, sc, sbr in users[:15]:
            out.append(f"    user go={gpid} '{gnm}' w={wpos(go_to_tf.get(gpid,0))} firstSub={fs} cnt={sc} sbRoot={sbr}")
        if len(users) > 15:
            out.append(f"    ... +{len(users)-15} more users")

    # 2. Check Mansion (17041), Showroom (17619), New Garage (5795), Police Station (6006), Gun Shop (12404), Neelami (7288)
    out.append("\n=== MAJOR COMPLEXES RENDERER & COLLIDER DETAILS ===")
    def inspect_complex(root_gid, label):
        out.append(f"--- {label} (go={root_gid}) w={wpos(go_to_tf.get(root_gid,0))} ---")
        q = [root_gid]
        seen = set()
        while q:
            gid = q.pop(0)
            if gid in seen or gid not in gos:
                continue
            seen.add(gid)
            g = gos[gid]
            nm = g.m_Name
            if not nm.startswith(("Furniture_", "Block Furniture_")):
                tfp = go_to_tf.get(gid, 0)
                info = []
                for cp in getattr(g, "m_Component", []):
                    co = deref(getattr(cp, "component", cp))
                    if not co:
                        continue
                    if co.type.name == "MeshRenderer":
                        tt = co.read_typetree()
                        sb = tt.get("m_StaticBatchInfo", {})
                        info.append(f"MR(sb={sb.get('firstSubMesh',0)}/{sb.get('subMeshCount',0)},root={tt.get('m_StaticBatchRoot',{}).get('m_PathID',0)})")
                    elif co.type.name == "MeshFilter":
                        tt = co.read_typetree()
                        mp = tt.get("m_Mesh", {})
                        info.append(f"MF(fid={mp.get('m_FileID',0)},pid={mp.get('m_PathID',0)})")
                    elif co.type.name == "MeshCollider":
                        tt = co.read_typetree()
                        mp = tt.get("m_Mesh", {})
                        info.append(f"MC(fid={mp.get('m_FileID',0)},pid={mp.get('m_PathID',0)})")
                    elif co.type.name == "BoxCollider":
                        info.append("BC")
                    elif co.type.name == "MonoBehaviour":
                        info.append(f"MB({co.path_id})")
                if info or nm in ("Mansion_Static", "Ground Edge", "Sliding Gate", "Gate Bars", "Home Place", "Home Spot", "HouseCarSpot SVZ", "HomeBikeSpawnPoint", "Showroom_Static", "Car Shop", "Turntable", "Delivery Spot"):
                    out.append(f"  go={gid} '{nm}' act={g.m_IsActive} w={wpos(tfp)} {info}")
            tfp = go_to_tf.get(gid, 0)
            for cp in tf_children.get(tfp, []):
                if cp in tfs:
                    cg = getattr(getattr(tfs[cp], "m_GameObject", None), "path_id", 0)
                    if cg:
                        q.append(cg)

    for rgid, lbl in [(17041, "MANSION"), (17619, "SHOWROOM"), (5795, "NEW GARAGE"), (6006, "POLICE STATION"), (12404, "GUN SHOP"), (7288, "NEELAMI")]:
        inspect_complex(rgid, lbl)

    # 3. Inspect ALL City Buildings (parent go) & check whether every submesh vertex range is disjoint & local/world
    out.append("\n=== CITY BUILDINGS ALL CHILDREN & LANDMARKS UNDER WORLD (8695) & MAP (2552) ===")
    for pnm_id, lbl in [(8695, "World"), (2552, "Map")]:
        tfp = go_to_tf.get(pnm_id, 0)
        out.append(f"Parent {lbl} (go={pnm_id}) direct children:")
        for cp in tf_children.get(tfp, []):
            cg = getattr(getattr(tfs.get(cp), "m_GameObject", None), "path_id", 0)
            if cg in gos:
                out.append(f"  go={cg} '{gos[cg].m_Name}' act={gos[cg].m_IsActive} w={wpos(cp)} ch={len(tf_children.get(cp, []))}")

    # Find City Buildings group ID
    for gid, g in gos.items():
        if g and g.m_Name in ("City Buildings", "Beach Club", "School", "Stadium", "Airport", "Roads and rail", "Far Ground Parts"):
            tfp = go_to_tf.get(gid, 0)
            ch = tf_children.get(tfp, [])
            out.append(f"\nGroup '{g.m_Name}' (go={gid}, act={g.m_IsActive}, w={wpos(tfp)}, children={len(ch)}):")
            for cp in ch[:65]:
                cg = getattr(getattr(tfs.get(cp), "m_GameObject", None), "path_id", 0)
                if cg in gos:
                    # get MR/MF
                    mr_s = ""
                    for comp in getattr(gos[cg], "m_Component", []):
                        co = deref(getattr(comp, "component", comp))
                        if co and co.type.name == "MeshFilter":
                            mp = co.read_typetree().get("m_Mesh", {})
                            mr_s += f"MF({mp.get('m_FileID')},{mp.get('m_PathID')}) "
                        elif co and co.type.name == "MeshRenderer":
                            sb = co.read_typetree().get("m_StaticBatchInfo", {})
                            mr_s += f"sb={sb.get('firstSubMesh')}/{sb.get('subMeshCount')} "
                    out.append(f"  go={cg} '{gos[cg].m_Name}' act={gos[cg].m_IsActive} w={wpos(cp)} {mr_s}")

    # 4. Check level1[14] submesh vertex ranges disjointness!
    out.append("\n=== COMBINED MESH [14] & [10] & [9] & [26] DISJOINT SUBMESH CHECK ===")
    for mpid in (14, 10, 9, 26, 7, 11, 28, 29, 30):
        mo = l1.objects.get(mpid)
        if not mo:
            continue
        md = read_safe(mo)
        if not md:
            continue
        subs = getattr(md, "m_SubMeshes", [])
        ranges = [(i, s.firstVertex, s.firstVertex + s.vertexCount) for i, s in enumerate(subs)]
        # check overlaps
        overlaps = 0
        for i in range(len(ranges)):
            for j in range(i + 1, len(ranges)):
                if ranges[i][1] < ranges[j][2] and ranges[j][1] < ranges[i][2]:
                    overlaps += 1
        out.append(f"  Mesh[{mpid}] '{md.m_Name}' totalVerts={getattr(md.m_VertexData,'m_VertexCount',0)} subMeshes={len(subs)} overlaps={overlaps} sample={ranges[:5]}")

    (out_dir / "b5_relocation_audit.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote b5_relocation_audit.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
