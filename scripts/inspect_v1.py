#!/usr/bin/env python3
"""Inspect Mansion estate cluster, AudioSources, all 55 City Buildings bboxes, and Phone/Talk Image sprites."""

from __future__ import annotations

import re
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


def read_mesh_stream_bounds(env, mobj):
    md = mobj.read()
    raw_vd = getattr(md, "m_VertexData", None)
    sd = getattr(md, "m_StreamData", None)
    subs = getattr(md, "m_SubMeshes", [])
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
    chans = getattr(raw_vd, "m_Channels", [])
    c0 = chans[0]
    offset = getattr(c0, "offset", 0)
    streams = getattr(raw_vd, "m_Streams", [])
    stride = getattr(streams[0], "stride", 0) if streams else 24
    res = []
    for sm in subs:
        fv = getattr(sm, "firstVertex", 0)
        vc = getattr(sm, "vertexCount", 0)
        mn = [1e9, 1e9, 1e9]
        mx = [-1e9, -1e9, -1e9]
        step = max(1, vc // 120)
        for vi in range(fv, min(vcount, fv + vc), step):
            x, y, z = struct.unpack_from("<fff", data, vi * stride + offset)
            if x < mn[0]: mn[0] = x
            if y < mn[1]: mn[1] = y
            if z < mn[2]: mn[2] = z
            if x > mx[0]: mx[0] = x
            if y > mx[1]: mx[1] = y
            if z > mx[2]: mx[2] = z
        if mn[0] > 1e8:
            mn, mx = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
        res.append((mn, mx, fv, vc))
    return res


def main():
    out_dir = Path("inspect_v1_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    out = []

    env = UnityPy.load("v1_data/datapack.unity3d")
    l1 = env.file.files.get("level1")
    sa1 = env.file.files.get("sharedassets1.assets")

    gos = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name == "GameObject"}
    tfs = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name in ("Transform", "RectTransform")}
    go_to_tf = {getattr(getattr(tf, "m_GameObject", None), "path_id", 0): pid for pid, tf in tfs.items()}
    tf_parent = {pid: getattr(getattr(tf, "m_Father", None), "path_id", 0) for pid, tf in tfs.items() if tf}

    def world_pos(gpid):
        tpid = go_to_tf.get(gpid, 0)
        x = y = z = 0.0
        seen = set()
        while tpid and tpid not in seen:
            seen.add(tpid)
            tf = tfs.get(tpid)
            if not tf:
                break
            p = getattr(tf, "m_LocalPosition", None)
            if p:
                x += p.x; y += p.y; z += p.z
            tpid = tf_parent.get(tpid, 0)
        return (x, y, z)

    def path_of_go(gpid):
        parts = []
        tpid = go_to_tf.get(gpid, 0)
        seen = set()
        while tpid and tpid not in seen:
            seen.add(tpid)
            tf = tfs.get(tpid)
            if not tf:
                break
            g = gos.get(getattr(getattr(tf, "m_GameObject", None), "path_id", 0))
            parts.append(getattr(g, "m_Name", "?") if g else "?")
            tpid = tf_parent.get(tpid, 0)
        return "/".join(reversed(parts))

    # 1. All GameObjects near Mansion (world x in 1015..1125, z in -70..40) or top-level in World / Map
    out.append("=== WORLD & MAP TOP CHILDREN ===")
    for root_name in ("World", "Map", "Neelami", "Bodyguards", "Managers"):
        for gid, go in gos.items():
            if go and go.m_Name == root_name:
                tf = tfs.get(go_to_tf.get(gid, 0))
                if tf:
                    out.append(f"ROOT {root_name}({gid}) pos=({tf.m_LocalPosition.x:.1f},{tf.m_LocalPosition.y:.1f},{tf.m_LocalPosition.z:.1f}):")
                    for ch in getattr(tf, "m_Children", []):
                        ctf = tfs.get(getattr(ch, "path_id", 0))
                        if ctf:
                            cgid = getattr(getattr(ctf, "m_GameObject", None), "path_id", 0)
                            cgo = gos.get(cgid)
                            cp = ctf.m_LocalPosition
                            out.append(f"  - {getattr(cgo,'m_Name','?')!r}(go={cgid},act={getattr(cgo,'m_IsActive',None)}) ({cp.x:.1f},{cp.y:.1f},{cp.z:.1f})")

    out.append("\n=== ALL OBJECTS NEAR MANSION (x:1010..1130, z:-80..50) ===")
    for gid, go in gos.items():
        if not go:
            continue
        tpid = go_to_tf.get(gid, 0)
        if tf_parent.get(tpid, 0) == 0 or (gos.get(getattr(getattr(tfs.get(tf_parent.get(tpid, 0)), "m_GameObject", None), "path_id", 0)) and gos.get(getattr(getattr(tfs.get(tf_parent.get(tpid, 0)), "m_GameObject", None), "path_id", 0)).m_Name in ("World", "Map", "Bodyguards", "Neelami", "Chhota Sheru Spots", "Sherni Spots", "Chhotu School Trip")):
            wx, wy, wz = world_pos(gid)
            if 1005.0 <= wx <= 1135.0 and -95.0 <= wz <= 55.0:
                out.append(f"  go={gid} act={go.m_IsActive} world=({wx:.1f},{wy:.1f},{wz:.1f}) path={path_of_go(gid)!r}")

    # 2. All 55 City Buildings with exact combined mesh bbox
    out.append("\n=== ALL 55 CITY BUILDINGS WITH WORLD BBOX ===")
    cm = {mid: read_mesh_stream_bounds(env, l1.objects[mid]) for mid in (7, 9, 10, 14, 26) if mid in l1.objects}
    t1092 = tfs.get(go_to_tf.get(1092, 0))
    if t1092:
        for chp in getattr(t1092, "m_Children", []):
            ctf = tfs.get(getattr(chp, "path_id", 0))
            if not ctf:
                continue
            cgid = getattr(getattr(ctf, "m_GameObject", None), "path_id", 0)
            cgo = gos.get(cgid)
            p = ctf.m_LocalPosition
            mesh_pid = first_sm = cnt_sm = 0
            for co in get_comp_objs(cgo):
                if co.type.name == "MeshFilter":
                    mesh_pid = getattr(getattr(read_safe(co), "m_Mesh", None), "path_id", 0)
                elif co.type.name == "MeshRenderer":
                    sb = getattr(read_safe(co), "m_StaticBatchInfo", None)
                    if sb:
                        first_sm = getattr(sb, "firstSubMesh", 0)
                        cnt_sm = getattr(sb, "subMeshCount", 0)
            bstr = ""
            if mesh_pid in cm and cnt_sm > 0 and first_sm + cnt_sm <= len(cm[mesh_pid]):
                subs = cm[mesh_pid][first_sm : first_sm + cnt_sm]
                mn = [min(s[0][k] for s in subs) for k in range(3)]
                mx = [max(s[1][k] for s in subs) for k in range(3)]
                bstr = f"x=[{mn[0]:.1f}..{mx[0]:.1f}] y=[{mn[1]:.1f}..{mx[1]:.1f}] z=[{mn[2]:.1f}..{mx[2]:.1f}]"
            out.append(f"  BLD {cgid} {cgo.m_Name!r} pos=({p.x:.1f},{p.y:.1f},{p.z:.1f}) m={mesh_pid} sb=({first_sm},{cnt_sm}) {bstr}")

    # 3. AudioSources in level1 (clip pid, playOnAwake, loop)
    out.append("\n=== AUDIO SOURCES IN LEVEL1 ===")
    for pid, obj in l1.objects.items():
        if obj.type.name != "AudioSource":
            continue
        d = read_safe(obj)
        if not d:
            continue
        gpid = getattr(getattr(d, "m_GameObject", None), "path_id", 0)
        cp = getattr(d, "m_audioClip", None)
        cpid = getattr(cp, "path_id", 0) if cp else 0
        cname = None
        if cpid and cpid in sa1.objects:
            cd = read_safe(sa1.objects[cpid])
            cname = getattr(cd, "m_Name", None)
        out.append(f"  AS({pid}) go={gpid} path={path_of_go(gpid)!r} playOnAwake={getattr(d,'m_PlayOnAwake',None)} loop={getattr(d,'Loop',None)} clip={cpid}({cname!r})")

    # 4. Phone & Talk & GunShop Sprites lookup (which sa1 Sprites correspond to target Texture2Ds)
    out.append("\n=== SPRITES FOR PHONE / TALK / GUNSHOP / UI ===")
    target_tex = {341, 357, 467, 490, 499, 515, 545, 576, 584, 605, 679, 694, 717, 772, 859, 873, 875}
    for pid, obj in sa1.objects.items():
        if obj.type.name == "Sprite":
            d = read_safe(obj)
            if not d:
                continue
            rd = getattr(d, "m_RD", None)
            tpid = getattr(getattr(rd, "texture", None), "path_id", 0) if rd else 0
            if tpid in target_tex or any(k in (d.m_Name or "").lower() for k in ("talk", "chat", "gold", "tile", "gunshop", "order")):
                out.append(f"  sa1.Sprite[{pid}] {d.m_Name!r} -> tex={tpid}")

    # 5. All metadata v39 identifiers/strings for Talk / Npc / Intro / Gun / Shop / Story
    out.append("\n=== METADATA CLASS & STRING HITS (TALK/NPC/INTRO/GUN/STORY) ===")
    meta = Path("v1_data/global-metadata.dat").read_bytes()
    lit_off, lit_bytes, str_count, data_off, data_size = struct.unpack_from("<5I", meta, 8)
    region = meta[data_off : data_off + data_size]
    pat = re.compile(r"(FamilyDialogue|Talk|Chat|NpcTalk|NPCTalk|PedNPC|Intro|Cutscene|GunShop|WeaponShop|SpawnPlayer|PlayerSpawn|HomeCamera)", re.I)
    seen = set()
    for m in re.finditer(rb"[A-Za-z0-9_ .:'!?-]{5,140}", region):
        s = m.group(0).decode("ascii", "ignore")
        if pat.search(s) and s not in seen:
            seen.add(s)
            out.append(f"  {s!r}")
            if len(seen) >= 180:
                break

    (out_dir / "v1_deep3.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote v1_deep3.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
