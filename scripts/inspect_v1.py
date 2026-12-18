#!/usr/bin/env python3
"""Deep UV & Entity probe for Build 4:
1. Exact UV boxes in sa1[568] Building City from all meshes referencing Material 'Building City'
2. Exact MonoBehaviour raw dumps for NPC Talk (4008), Chhota Sheru (12306), Sherni (12451), Car Spawn List (17682), Bodyguard Post (9627), GuardSpots (6245), NPC List (2400), Spawn Game NPC (3151), NPC Manager_New (12558)
3. Mansion submeshes / Room partitions / doors / gates inside Mansion (17041) & surrounding walls
4. Find all vehicle prefabs / GameObjects in resources.assets & level1 for the X City Vehicle Lineup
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


def deref_pptr(p):
    if not p or not getattr(p, "path_id", 0):
        return None
    try:
        return p.deref()
    except Exception:
        return None


def get_mesh_uvs(env, mobj):
    md = read_safe(mobj)
    if not md:
        return None
    vd = getattr(md, "m_VertexData", None)
    sd = getattr(md, "m_StreamData", None)
    if not vd:
        return None
    vcount = int(getattr(vd, "m_VertexCount", 0))
    data = bytes(getattr(vd, "m_DataSize", b"") or b"")
    if (not data) and sd:
        spath = getattr(sd, "path", "")
        soff = int(getattr(sd, "offset", 0))
        ssize = int(getattr(sd, "size", 0))
        sf = env.file.files.get(spath.split("/")[-1]) or env.file.files.get(spath)
        if sf:
            if hasattr(sf, "read_bytes"):
                sf.Position = soff
                data = sf.read_bytes(ssize)
            elif hasattr(sf, "save"):
                data = sf.save()[soff : soff + ssize]
    ib = bytes(getattr(getattr(md, "m_IndexBuffer", None), "tobytes", lambda: getattr(md, "m_IndexBuffer", b""))() if not isinstance(getattr(md, "m_IndexBuffer", b""), (bytes, bytearray)) else getattr(md, "m_IndexBuffer", b""))
    chans = getattr(vd, "m_Channels", [])
    streams = getattr(vd, "m_Streams", [])
    stride = int(getattr(streams[0], "stride", 0)) if streams else 0
    if stride <= 0 and chans:
        fsz = {0: 4, 1: 2, 2: 1, 3: 1, 4: 2, 5: 2, 6: 1, 7: 1, 8: 2, 9: 2, 10: 4, 11: 4}
        stride = max(
            (getattr(c, "offset", 0) + (getattr(c, "dimension", 0) & 0xF) * fsz.get(getattr(c, "format", 0), 4))
            for c in chans
            if (getattr(c, "dimension", 0) & 0xF) > 0 and getattr(c, "stream", 0) == 0
        )
    uv_ch = chans[4] if len(chans) > 4 and (getattr(chans[4], "dimension", 0) & 0xF) >= 2 else None
    pos_off = getattr(chans[0], "offset", 0) if chans else 0
    return {
        "name": getattr(md, "m_Name", "?"),
        "vcount": vcount,
        "stride": stride,
        "data": data,
        "ib": ib,
        "idx_fmt": getattr(md, "m_IndexFormat", 0),
        "pos_off": pos_off,
        "uv_off": getattr(uv_ch, "offset", -1) if uv_ch else -1,
        "uv_fmt": getattr(uv_ch, "format", -1) if uv_ch else -1,
        "subs": getattr(md, "m_SubMeshes", []),
    }


def main():
    out_dir = Path("inspect_v1_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    out = []

    env = UnityPy.load("v1_data/datapack.unity3d")
    l1 = env.file.files.get("level1")
    sa1 = env.file.files.get("sharedassets1.assets")
    res = env.file.files.get("resources.assets")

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

    def world_pos(tf_pid):
        x, y, z = 0.0, 0.0, 0.0
        cur = tf_pid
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

    # 1. Inspect MeshRenderers using Material referencing Building City (sa1[568]) -> find exact UV islands (quad rects!)
    bc_mats = set()
    for pid, o in sa1.objects.items():
        if o.type.name == "Material":
            try:
                raw = o.get_raw_data()
                if struct.pack("<q", 568) in raw:
                    d = read_safe(o)
                    bc_mats.add(pid)
                    out.append(f"Material sa1[{pid}] '{getattr(d,'m_Name','')}' refs Building City(568)")
            except Exception:
                pass
    for pid, o in l1.objects.items():
        if o.type.name == "Material":
            try:
                raw = o.get_raw_data()
                if struct.pack("<q", 568) in raw:
                    d = read_safe(o)
                    bc_mats.add(pid)
                    out.append(f"Material l1[{pid}] '{getattr(d,'m_Name','')}' refs Building City(568)")
            except Exception:
                pass

    # Find MeshRenderers referencing bc_mats and cluster billboard UV rectangles!
    uv_rects = {}
    for pid, o in l1.objects.items():
        if o.type.name != "MeshRenderer":
            continue
        mr = read_safe(o)
        if not mr:
            continue
        mats = [getattr(m, "path_id", 0) for m in getattr(mr, "m_Materials", [])]
        matching_sb = [i for i, m in enumerate(mats) if m in bc_mats]
        if not matching_sb:
            continue
        go_obj = deref_pptr(getattr(mr, "m_GameObject", None))
        go = read_safe(go_obj) if go_obj else None
        gnm = getattr(go, "m_Name", f"?{pid}") if go else f"?{pid}"
        # Find sibling MeshFilter
        mf_obj = None
        if go:
            for cpptr in (getattr(go, "m_Component", None) or []):
                cobj = deref_pptr(getattr(cpptr, "component", cpptr))
                if cobj and cobj.type.name == "MeshFilter":
                    mf_obj = cobj
                    break
        if not mf_obj:
            continue
        mf = read_safe(mf_obj)
        mobj = deref_pptr(getattr(mf, "m_Mesh", None))
        if not mobj:
            continue
        info = get_mesh_uvs(env, mobj)
        if not info or not info["data"] or info["uv_off"] < 0:
            continue
        s0 = getattr(mr, "m_SubMeshStartIndex", 0)
        ib = info["ib"]
        is_u32 = info["idx_fmt"] == 1
        step = 4 if is_u32 else 2
        if len(uv_rects) < 60:
            out.append(f"MR '{gnm}' mesh='{info['name']}' mf_mesh_pid={mobj.path_id} s0={s0} matching_sb={matching_sb}")
        for sb_local in matching_sb:
            sb_idx = s0 + sb_local
            if sb_idx >= len(info["subs"]):
                continue
            sm = info["subs"][sb_idx]
            first_byte = int(getattr(sm, "firstByte", 0))
            icnt = int(getattr(sm, "indexCount", 0))
            # Check each 6 indices / triangles for UV bounding box inside upper billboard half (v > 0.45 in Unity bottom-up, i.e. top half of image)
            verts_uv = []
            for ii in range(0, min(icnt, 12000), 3):
                off = first_byte + ii * step
                if off + 3 * step > len(ib):
                    break
                idxs = struct.unpack_from("<III" if is_u32 else "<HHH", ib, off)
                tri_uv = []
                for vi in idxs:
                    pos = vi * info["stride"] + info["uv_off"]
                    if pos + (8 if info["uv_fmt"] == 0 else 4) <= len(info["data"]):
                        u, v = struct.unpack_from("<ff" if info["uv_fmt"] == 0 else "<ee", info["data"], pos)
                        # Image pixel y = (1 - v) * 2048
                        tri_uv.append((u * 2048.0, (1.0 - v) * 2048.0))
                if len(tri_uv) == 3:
                    verts_uv.append(tri_uv)
            # Group connected / close triangles into coarse 32px grid boxes
            # Actually just quantize quad bounding boxes in pixel coords!
            for i in range(0, len(verts_uv) - 1, 2):
                pts = verts_uv[i] + verts_uv[i + 1]
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                x0, x1 = round(min(xs)), round(max(xs))
                y0, y1 = round(min(ys)), round(max(ys))
                if 20 < (x1 - x0) < 900 and 20 < (y1 - y0) < 900 and y0 < 1100:
                    key = (x0 // 8 * 8, y0 // 8 * 8, x1 // 8 * 8, y1 // 8 * 8)
                    uv_rects[key] = uv_rects.get(key, set())
                    uv_rects[key].add(gnm[:24])

    out.append(f"\n=== ALL BILLBOARD UV ISLANDS IN BUILDING CITY (sa1[568]) ({len(uv_rects)}) ===")
    for (x0, y0, x1, y1), names in sorted(uv_rects.items()):
        out.append(f"  px=({x0:4d}, {y0:4d}, {x1:4d}, {y1:4d}) size={x1-x0}x{y1-y0} on={sorted(names)[:3]}")

    # 2. Check Mansion submeshes and objects around Lobby / Yard / Gate ("beech me dwara sa h")
    out.append("\n=== MANSION SUBMESHES & WALLS NEAR GATE/LOBBY ===")
    if 17041 in go_to_tf:
        def dump_mansion_struct(gid, depth=0):
            if depth > 3 or gid not in gos:
                return
            nm = gos[gid].m_Name
            if nm.startswith(("Furniture_", "Block Furniture_", "Trunk ", "Coastal Palm")):
                return
            tfp = go_to_tf.get(gid, 0)
            out.append(f"{'  '*depth}- go={gid} '{nm}' act={gos[gid].m_IsActive} w={world_pos(tfp)}")
            for cp in tf_children.get(tfp, []):
                if cp in tfs:
                    cg = getattr(getattr(tfs[cp], "m_GameObject", None), "path_id", 0)
                    if cg:
                        dump_mansion_struct(cg, depth + 1)
        dump_mansion_struct(17041)

    # Check objects inside/near Mansion from x=1040..1085, z=-56..-5 regardless of name (to see if an extra wall/fence/door object exists)
    out.append("\n=== ALL GAMEOBJECTS INSIDE x=1050..1076, z=-56..-10 ===")
    for gid, g in gos.items():
        if not g:
            continue
        nm = g.m_Name
        if nm.startswith(("mixamorig:", "Block Furniture_")):
            continue
        tfp = go_to_tf.get(gid, 0)
        wx, wy, wz = world_pos(tfp)
        if 1050 <= wx <= 1076 and -56 <= wz <= -10:
            out.append(f"  go={gid} '{nm}' act={g.m_IsActive} w=({wx},{wy},{wz})")

    # 3. Inspect Vehicle Prefabs in resources.assets (Car, Bike, Truck, Auto, etc.)
    out.append("\n=== VEHICLE PREFABS / MODELS IN RESOURCES.ASSETS ===")
    for pid, o in res.objects.items():
        if o.type.name == "GameObject":
            d = read_safe(o)
            if d and not getattr(getattr(d, "m_Name", ""), "startswith", lambda *_: False)("mixamorig"):
                nm = d.m_Name
                if any(k in nm.lower() for k in ("rolls", "svz", "jesco", "agira", "hurakan", "terzio", "bugazzi", "porsha", "mclaron", "ferano", "police", "amx", "royal", "hayabuza", "ducatta", "splend", "ktx", "f1 ")):
                    # Check if root GameObject (transform has father path_id == 0)
                    tpid = 0
                    for cpptr in getattr(d, "m_Component", []):
                        co = deref_pptr(getattr(cpptr, "component", cpptr))
                        if co and co.type.name == "Transform":
                            tf = read_safe(co)
                            if tf and getattr(getattr(tf, "m_Father", None), "path_id", 0) == 0:
                                tpid = co.path_id
                    if tpid:
                        out.append(f"  RES ROOT PREFAB go={pid} '{nm}'")

    # 4. Inspect Level1 standalone vehicles / planes / helicopters / NPCs / Police / Bodyguards
    out.append("\n=== LEVEL1 POLICE / BODYGUARD / NPC / CAR SPAWNER RAW INFO ===")
    for gid in [4008, 2400, 3151, 12558, 9627, 6245, 2752, 12306, 12451, 3754, 17682, 1062]:
        g = gos.get(gid)
        if not g:
            continue
        out.append(f"  GO {gid} '{g.m_Name}' act={g.m_IsActive}")
        for cpptr in getattr(g, "m_Component", []):
            co = deref_pptr(getattr(cpptr, "component", cpptr))
            if co and co.type.name == "MonoBehaviour":
                raw = co.get_raw_data()
                # Dump readable float/int chunks and string tokens
                import re
                toks = [m.decode("ascii", "ignore") for m in re.findall(rb"[ -~]{4,60}", raw[28:])]
                out.append(f"    MB pid={co.path_id} len={len(raw)} toks={toks[:20]}")

    (out_dir / "b4_uv_and_entity.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote b4_uv_and_entity.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
