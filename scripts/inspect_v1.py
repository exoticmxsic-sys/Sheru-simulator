#!/usr/bin/env python3
"""Audit exact Mesh VertexData format (stream0 stride/channels) for CombinedMesh vertex shifting,
ALL Mesh[21] & Mesh[25] users, ALL Mansion-region Scripts/Spots (Sit/Sleep/Suit/NavMesh),
and sample exact ground Y elevations across the map so every relocated Mansion/Building sits flush!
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
    for pid, td in tfs.items():
        if not td:
            continue
        gp = getattr(getattr(td, "m_GameObject", None), "path_id", 0)
        if gp:
            go_to_tf[gp] = pid
        tf_parent[pid] = getattr(getattr(td, "m_Father", None), "path_id", 0)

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

    # 1. Inspect Mesh[14], [10], [29], [21], [25] VertexData channels, streams & byte sizes
    out.append("=== MESH VERTEXDATA LAYOUTS ===")
    for mpid in (14, 10, 9, 26, 29, 21, 25, 30):
        mo = l1.objects.get(mpid)
        if not mo:
            continue
        tt = mo.read_typetree()
        vd = tt.get("m_VertexData", {})
        vc = vd.get("m_VertexCount", 0)
        ch = vd.get("m_Channels", [])
        ds = vd.get("m_DataSize", b"")
        out.append(f"  Mesh[{mpid}] verts={vc} data_len={len(ds)} channels={[(c.get('stream'),c.get('offset'),c.get('format'),c.get('dimension')) for c in ch[:6]]}")
        subs = tt.get("m_SubMeshes", [])
        if subs:
            s0 = subs[0]
            out.append(f"    sub[0]: keys={list(s0.keys())} aabb={s0.get('localAABB')}")

    # 2. Check ALL users of Mesh[21] and Mesh[25]
    out.append("\n=== ALL USERS OF MESH[21] (Furniture) & MESH[25] (Ground Edge) ===")
    for mtarget in (21, 25, 29, 30):
        users = []
        for pid, o in l1.objects.items():
            if o.type.name == "MeshFilter":
                mft = o.read_typetree()
                mp = mft.get("m_Mesh", {})
                if mp.get("m_FileID", 0) == 0 and mp.get("m_PathID", 0) == mtarget:
                    gpid = mft.get("m_GameObject", {}).get("m_PathID", 0)
                    nm = getattr(gos.get(gpid), "m_Name", "?")
                    # parent name
                    ptf = tf_parent.get(go_to_tf.get(gpid, 0), 0)
                    pgo = getattr(getattr(tfs.get(ptf), "m_GameObject", None), "path_id", 0) if ptf in tfs else 0
                    pnm = getattr(gos.get(pgo), "m_Name", "ROOT")
                    users.append(f"{gpid}:'{nm}'(par={pnm})@{wpos(go_to_tf.get(gpid,0))}")
        out.append(f"  Mesh[{mtarget}] ({len(users)} users): non-Mansion={[u for u in users if not any(k in u for k in ('Furniture_','Rug_','Light_','Pool_Water','Fountain_Water','Mansion_Static','Ground Edge'))][:10]}")
        out.append(f"    all sample={users[:6]}")

    # 3. Check ALL GameObjects near original Mansion box x=[1010..1120], z=[-70..30]
    out.append("\n=== ALL ROOT OR NON-MANSION GOs NEAR ORIGINAL MANSION x=[1005..1120], z=[-70..30] ===")
    # collect mansion subtree ids
    mansion_set = set()
    q = [17041]
    tf_ch = {}
    for pid, td in tfs.items():
        if td:
            tf_ch[pid] = [getattr(c, "path_id", 0) for c in getattr(td, "m_Children", [])]
    while q:
        g = q.pop(0)
        if g in mansion_set:
            continue
        mansion_set.add(g)
        for cp in tf_ch.get(go_to_tf.get(g, 0), []):
            cg = getattr(getattr(tfs.get(cp), "m_GameObject", None), "path_id", 0) if cp in tfs else 0
            if cg:
                q.append(cg)

    for gid, g in gos.items():
        if not g or gid in mansion_set:
            continue
        wp = wpos(go_to_tf.get(gid, 0))
        if 1005 <= wp[0] <= 1120 and -70 <= wp[2] <= 30 and abs(wp[0]) + abs(wp[2]) > 1:
            ptf = tf_parent.get(go_to_tf.get(gid, 0), 0)
            pgo = getattr(getattr(tfs.get(ptf), "m_GameObject", None), "path_id", 0) if ptf in tfs else 0
            out.append(f"  go={gid} '{g.m_Name}' par='{getattr(gos.get(pgo),'m_Name','ROOT')}' act={g.m_IsActive} w={wp}")

    # 4. Sample ground heights (Y) at grid points from Far Ground Mesh[26] / Mesh[12] / Mesh[3] / Mesh[19]
    out.append("\n=== GROUND Y HEIGHT SAMPLES ACROSS MAP ===")
    # Read stream0 vertices of Mesh[12] and Mesh[26]
    pts = []
    for mpid in (12, 26, 3, 19):
        mo = l1.objects.get(mpid)
        if not mo:
            continue
        tt = mo.read_typetree()
        vd = tt.get("m_VertexData", {})
        vc = vd.get("m_VertexCount", 0)
        ds = bytes(vd.get("m_DataSize", b""))
        ch = vd.get("m_Channels", [])
        if not vc or not ds or not ch:
            continue
        # stream0 stride = sum of dim*fmt_bytes for stream 0 (or len of stream0 = vc * stride)
        # Check channel offsets for stream==0
        s0_chs = [c for c in ch if c.get("stream", 0) == 0 and c.get("dimension", 0) > 0]
        # Unity formats: 0=float32(4), 1=float16(2), 2=unorm8(1), 11=snorm16(2) etc. compute max offset+bytes
        fmt_sz = {0: 4, 1: 2, 2: 1, 3: 1, 4: 2, 5: 2, 6: 1, 7: 1, 8: 2, 9: 2, 10: 4, 11: 4}
        stride0 = max((c["offset"] + c["dimension"] * fmt_sz.get(c["format"], 4)) for c in s0_chs)
        # Align stride to 4 bytes
        stride0 = (stride0 + 3) & ~3
        out.append(f"  Ground Mesh[{mpid}] verts={vc} stride0={stride0} expected_s0_end={vc*stride0} total={len(ds)}")
        if vc * stride0 <= len(ds):
            for vi in range(0, vc, 25):
                x, y, z = struct.unpack_from("<fff", ds, vi * stride0)
                if -1200 <= x <= 1800 and -1200 <= z <= 1800 and -5 <= y <= 40:
                    pts.append((x, y, z))

    # Query target flat zones across X City
    zones = [
        ("Old Mansion (1063,-13)", 1063, -13),
        ("Downtown Plaza (920,-160)", 920, -160),
        ("North City Park (880,140)", 880, 140),
        ("North Mansion Coast (1160,160)", 1160, 160),
        ("East Beachfront (1420,-80)", 1420, -80),
        ("East Beach South (1420,-280)", 1420, -280),
        ("Beach Club Island (1580,120)", 1580, 120),
        ("West City Heights (580,-120)", 580, -120),
        ("West Green Hill (520,160)", 520, 160),
        ("North-East Lake View (980,450)", 980, 450),
        ("South Coast Plaza (1220,-520)", 1220, -520),
        ("Showroom (1172,-600)", 1172, -600),
        ("Police Stn (545,-248)", 545, -248),
        ("School (1073,-241)", 1073, -241),
        ("Stadium (928,-755)", 928, -755),
    ]
    for nm, zx, zz in zones:
        near = [y for x, y, z in pts if abs(x - zx) <= 65 and abs(z - zz) <= 65]
        if near:
            near.sort()
            med = near[len(near)//2]
            out.append(f"  Zone {nm:34s}: n={len(near):3d} y=[{min(near):.2f} .. med={med:.2f} .. {max(near):.2f}]")
        else:
            out.append(f"  Zone {nm:34s}: n=0")

    (out_dir / "b5_mesh_and_ground.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote b5_mesh_and_ground.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
