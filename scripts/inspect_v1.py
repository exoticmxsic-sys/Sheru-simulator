#!/usr/bin/env python3
"""Verify Collider mesh coordinate space, CombinedMesh vertex disjointness, Mansion meshes, Terrain flat spots, and UI PNGs (Chat, GunShop, Wallpaper, OrderFrame)."""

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


def get_comp_objs(go):
    res = []
    for cpptr in getattr(go, "m_Component", []):
        p = getattr(cpptr, "component", cpptr)
        cobj = deref_pptr(p)
        if cobj:
            res.append(cobj)
    return res


def mesh_bbox(env, mobj):
    md = mobj.read()
    raw_vd = getattr(md, "m_VertexData", None)
    sd = getattr(md, "m_StreamData", None)
    vcount = getattr(raw_vd, "m_VertexCount", 0)
    data = bytes(getattr(raw_vd, "m_DataSize", b"") or b"")
    if (not data) and sd:
        spath = getattr(sd, "path", "")
        soff = int(getattr(sd, "offset", 0))
        ssize = int(getattr(sd, "size", 0))
        sname = spath.split("/")[-1] if spath else ""
        sf = env.file.files.get(sname) or env.file.files.get(spath)
        if sf:
            if hasattr(sf, "read_bytes"):
                sf.Position = soff
                data = sf.read_bytes(ssize)
            elif hasattr(sf, "save"):
                data = sf.save()[soff : soff + ssize]
    if not data or vcount <= 0:
        return None
    chans = getattr(raw_vd, "m_Channels", [])
    offset = getattr(chans[0], "offset", 0)
    streams = getattr(raw_vd, "m_Streams", [])
    stride = getattr(streams[0], "stride", 24) if streams else 24
    mn = [1e9, 1e9, 1e9]
    mx = [-1e9, -1e9, -1e9]
    for vi in range(0, vcount, max(1, vcount // 300)):
        x, y, z = struct.unpack_from("<fff", data, vi * stride + offset)
        if x < mn[0]: mn[0] = x
        if y < mn[1]: mn[1] = y
        if z < mn[2]: mn[2] = z
        if x > mx[0]: mx[0] = x
        if y > mx[1]: mx[1] = y
        if z > mx[2]: mx[2] = z
    return mn, mx, vcount, len(getattr(md, "m_SubMeshes", []))


def main():
    out_dir = Path("inspect_v1_out")
    tex_dir = out_dir / "tex_check2"
    tex_dir.mkdir(parents=True, exist_ok=True)
    out = []

    env = UnityPy.load("v1_data/datapack.unity3d")
    l1 = env.file.files.get("level1")
    sa1 = env.file.files.get("sharedassets1.assets")

    # 1. Export remaining UI & GunShop & Chat & Wallpaper PNGs
    for pid in (349, 387, 443, 445, 467, 592, 750, 884, 961, 978):
        obj = sa1.objects.get(pid)
        if obj and obj.type.name == "Texture2D":
            d = read_safe(obj)
            if d:
                out.append(f"TEX sa1[{pid}] {d.m_Width}x{d.m_Height} fmt={d.m_TextureFormat} {d.m_Name!r}")
                safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in d.m_Name)[:40]
                d.image.save(tex_dir / f"sa1_{pid}_{safe}.png")

    gos = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name == "GameObject"}
    tfs = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name in ("Transform", "RectTransform")}
    go_to_tf = {getattr(getattr(tf, "m_GameObject", None), "path_id", 0): pid for pid, tf in tfs.items()}

    # 2. Check Collider mesh coordinate space for 3 City Buildings + Sheru Bhai Mansion mesh + Ground/Terrain height
    out.append("\n=== COLLIDER & MANSION MESH SPACE CHECK ===")
    for bpid in (6649, 5010, 10633, 17041):
        go = gos.get(bpid)
        tf = tfs.get(go_to_tf.get(bpid, 0))
        if not go or not tf:
            continue
        p = tf.m_LocalPosition
        out.append(f"GO {bpid} {go.m_Name!r} pos=({p.x:.1f},{p.y:.1f},{p.z:.1f})")
        for co in get_comp_objs(go):
            if co.type.name == "MeshFilter":
                mp = getattr(read_safe(co), "m_Mesh", None)
                mobj = deref_pptr(mp)
                if mobj:
                    out.append(f"  MeshFilter mesh={mobj.assets_file.name}[{mobj.path_id}] bbox={mesh_bbox(env, mobj)}")
            elif co.type.name == "MeshRenderer":
                sb = getattr(read_safe(co), "m_StaticBatchInfo", None)
                if sb:
                    out.append(f"  MeshRenderer sb=({getattr(sb,'firstSubMesh',0)}, {getattr(sb,'subMeshCount',0)})")
        for ch in getattr(tf, "m_Children", [])[:4]:
            ctf = tfs.get(getattr(ch, "path_id", 0))
            if not ctf:
                continue
            cgid = getattr(getattr(ctf, "m_GameObject", None), "path_id", 0)
            cgo = gos.get(cgid)
            cp = ctf.m_LocalPosition
            for co in get_comp_objs(cgo):
                if co.type.name == "MeshCollider":
                    mp = getattr(read_safe(co), "m_Mesh", None)
                    mobj = deref_pptr(mp)
                    if mobj:
                        out.append(f"  Child {cgo.m_Name!r} pos=({cp.x:.1f},{cp.y:.1f},{cp.z:.1f}) MeshCollider={mobj.assets_file.name}[{mobj.path_id}] bbox={mesh_bbox(env, mobj)}")

    # 3. Check Combined Mesh submesh vertex overlap & Mansion submesh refs
    out.append("\n=== COMBINED MESH VERTEX OVERLAP & MANSION REF CHECK ===")
    for mid in (7, 9, 10, 14, 26):
        mobj = l1.objects.get(mid)
        if not mobj:
            continue
        md = mobj.read()
        subs = getattr(md, "m_SubMeshes", [])
        ranges = [(getattr(s, "firstVertex", 0), getattr(s, "firstVertex", 0) + getattr(s, "vertexCount", 0)) for s in subs]
        overlaps = 0
        s_sorted = sorted(ranges)
        for i in range(len(s_sorted) - 1):
            if s_sorted[i][1] > s_sorted[i + 1][0]:
                overlaps += 1
        out.append(f"  Mesh {mid}: subs={len(subs)} vertex_overlaps={overlaps} m_IsReadable={getattr(md,'m_IsReadable',None)}")

    # 4. Find Sheru Bhai Map ground/terrain/island meshes & road heights near Lake / North / East / South
    out.append("\n=== SHERU BHAI MAP NON-ROAD OBJECTS ===")
    t1652 = tfs.get(go_to_tf.get(1652, 0))
    if t1652:
        for ch in getattr(t1652, "m_Children", []):
            ctf = tfs.get(getattr(ch, "path_id", 0))
            if ctf:
                cgid = getattr(getattr(ctf, "m_GameObject", None), "path_id", 0)
                cgo = gos.get(cgid)
                cp = ctf.m_LocalPosition
                if cgo and "road" not in (cgo.m_Name or "").lower():
                    out.append(f"  Map child go={cgid} {cgo.m_Name!r} pos=({cp.x:.1f},{cp.y:.1f},{cp.z:.1f}) comps={[c.type.name for c in get_comp_objs(cgo)]}")

    # 5. Check road coordinates around New Garage (700, 336), Lion Lake, East Island, and Airport for flat relocation spots
    out.append("\n=== ROAD BBOXES OUTSIDE DOWNTOWN FOR MANSION PLACEMENT ===")
    t12305 = tfs.get(go_to_tf.get(12305, 0))
    if t12305:
        for ch in getattr(t12305, "m_Children", []):
            ctf = tfs.get(getattr(ch, "path_id", 0))
            if ctf:
                cgid = getattr(getattr(ctf, "m_GameObject", None), "path_id", 0)
                cgo = gos.get(cgid)
                if cgo and any(k in cgo.m_Name.lower() for k in ("main", "highway", "street", "bridge")):
                    for co in get_comp_objs(cgo):
                        if co.type.name == "MeshFilter":
                            mobj = deref_pptr(getattr(read_safe(co), "m_Mesh", None))
                            if mobj:
                                bb = mesh_bbox(env, mobj)
                                if bb:
                                    mn, mx, vc, _ = bb
                                    out.append(f"  {cgo.m_Name!r}: x=[{mn[0]:.1f}..{mx[0]:.1f}] y=[{mn[1]:.1f}..{mx[1]:.1f}] z=[{mn[2]:.1f}..{mx[2]:.1f}]")

    # 6. Check Chat / Talk Sprite usages in level1 MonoBehaviours (raw search for pid 1964, 2128, 2200, 2251, 2257)
    out.append("\n=== GAMEOBJECTS USING TALK / CHAT / GUNSHOP SPRITES ===")
    watch_sp = {1964: "Talk Badge", 2128: "Chat", 2200: "Talk Strip", 2251: "Talk Strip Soft", 2257: "GunShop"}
    for pid, obj in l1.objects.items():
        if obj.type.name != "MonoBehaviour":
            continue
        raw = obj.get_raw_data()
        gpid = struct.unpack_from("<q", raw, 4)[0] if len(raw) >= 12 else 0  # m_GameObject fileID(4)+pathID(8) in 64-bit
        for spid, sname in watch_sp.items():
            if struct.pack("<q", spid) in raw:
                go = gos.get(gpid)
                out.append(f"  MB({pid}) go={gpid}({getattr(go,'m_Name','?')!r}) -> sa1.Sprite[{spid}] {sname!r}")

    (out_dir / "v1_deep4.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote v1_deep4.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
