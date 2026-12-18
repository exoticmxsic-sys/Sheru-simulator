#!/usr/bin/env python3
"""Precision audit for Build 4:
1. Scan raw MonoBehaviour bytes in level1 for every AudioClip PPtr (PathID) reference (fixes Talk/Story/Car audio)
2. Inspect Building City (sa1[568]) billboard UV clusters on City Building meshes
3. Inspect all walls/doors/objects near Mansion center & yard (finds 'beech me dwara sa h')
4. Inspect all Bodyguards, StandPolice/SitPolice, GuardSpots, Car Spawn List, HouseCarSpot, Show Car & Big cave / Stunts sb=0 sub-objects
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

    # Build AudioClip PathID lookup
    sa1_clips = {}
    for pid, o in sa1.objects.items():
        if o.type.name == "AudioClip":
            d = read_safe(o)
            sa1_clips[pid] = getattr(d, "m_Name", f"?{pid}") if d else f"?{pid}"

    # 1. Raw scan ALL MonoBehaviours & AudioSources in level1 for sa1_clips PathIDs (int64 LE)
    out.append("=== RAW AUDIOCLIP PPTR SCAN IN LEVEL1 MONOBEHAVIOURS ===")
    clip_bytes = {pid: struct.pack("<q", pid) for pid in sa1_clips}
    mb_hits = {}
    for pid, o in l1.objects.items():
        if o.type.name not in ("MonoBehaviour", "AudioSource"):
            continue
        try:
            raw = o.get_raw_data()
        except Exception:
            continue
        found = []
        for cpid, cbytes in clip_bytes.items():
            idx = 0
            while True:
                pos = raw.find(cbytes, idx)
                if pos < 0:
                    break
                # Unity PPtr is int32 fileID followed by int64 pathID (aligned)
                if pos >= 4:
                    fid = struct.unpack_from("<i", raw, pos - 4)[0]
                    if 0 <= fid <= 10:
                        found.append((fid, cpid, sa1_clips[cpid]))
                idx = pos + 4
        if found:
            d = read_safe(o)
            gpid = getattr(getattr(d, "m_GameObject", None), "path_id", 0) if d else 0
            gnm = getattr(gos.get(gpid), "m_Name", f"?{gpid}")
            scr_nm = ""
            if o.type.name == "MonoBehaviour" and d:
                scr = deref_pptr(getattr(d, "m_Script", None))
                scr_nm = getattr(read_safe(scr), "m_Name", "?") if scr else "?"
            mb_hits.setdefault((gpid, gnm, o.type.name, scr_nm), []).extend(found)

    for (gpid, gnm, ctype, snm), items in sorted(mb_hits.items(), key=lambda x: x[0][1]):
        uniq = sorted(set(items))
        out.append(f"  go={gpid} '{gnm}' [{ctype}:{snm}] -> {[(cpid, nm) for _, cpid, nm in uniq]}")

    # 2. Check City Ambient Sound, Car, Talk, Story, Bodyguard, GuardSpots raw strings / ints / active flags
    out.append("\n=== SPECIFIC GAMEOBJECTS DETAILED INSPECT ===")
    targets = [3754, 4008, 2327, 8888, 12306, 12451, 3630, 3670, 6048, 11023, 12587, 13304, 15806, 17303, 9627, 6245, 2752, 1062, 17682, 17619, 10560, 5795, 8447, 14929, 17923, 12404, 3610]
    for gid in targets:
        g = gos.get(gid)
        if not g:
            continue
        tfp = go_to_tf.get(gid, 0)
        out.append(f"  go={gid} '{g.m_Name}' act={g.m_IsActive} w={world_pos(tfp)}")
        for cpptr in getattr(g, "m_Component", []):
            cobj = deref_pptr(getattr(cpptr, "component", cpptr))
            if not cobj:
                continue
            if cobj.type.name == "MonoBehaviour":
                d = read_safe(cobj)
                scr = deref_pptr(getattr(d, "m_Script", None)) if d else None
                snm = getattr(read_safe(scr), "m_Name", "?") if scr else "?"
                raw = b""
                try:
                    raw = cobj.get_raw_data()
                except Exception:
                    pass
                import re as _re
                strs = [s.decode("ascii", "ignore") for s in _re.findall(rb"[A-Za-z0-9_ ./:\-]{4,60}", raw[28:])]
                out.append(f"    MB pid={cobj.path_id} script='{snm}' len={len(raw)} strs={strs[:15]}")
            elif cobj.type.name == "AudioSource":
                att = cobj.read_typetree()
                out.append(f"    AudioSource clip={att.get('m_audioClip')} awake={att.get('m_PlayOnAwake')} loop={att.get('m_Loop')} vol={att.get('m_Volume')} maxD={att.get('MaxDistance')} blend={att.get('Pan2D')}")

    # 3. Inspect ALL objects in Mansion yard/interior bounding box (x: 1030..1095, y: 0..16, z: -56..15) NOT starting with Furniture_/Door_/Trunk
    out.append("\n=== MANSION NON-FURNITURE OBJECTS (x:1025..1100, z:-58..20) ===")
    for gid, g in gos.items():
        if not g:
            continue
        nm = getattr(g, "m_Name", "")
        if nm.startswith(("Furniture_", "Door_", "Trunk ", "Block Furniture_")):
            continue
        tfp = go_to_tf.get(gid, 0)
        wx, wy, wz = world_pos(tfp)
        if 1025 <= wx <= 1100 and -58 <= wz <= 20:
            ctypes = [cobj.type.name for cpptr in getattr(g, "m_Component", []) if (cobj := deref_pptr(getattr(cpptr, "component", cpptr))) and cobj.type.name != "Transform"]
            out.append(f"  go={gid} '{nm}' act={g.m_IsActive} w=({wx},{wy},{wz}) comps={ctypes}")

    # 4. Inspect Vehicle & Mystery objects children (Big cave, Stunts, Showroom, New Garage, GuardSpots, Car Spawn List, Police)
    out.append("\n=== SUBTREES: Showroom(17619), New Garage(5795), Big cave(12309), Police Station(6006), GuardSpots(6245), Bodyguards(2752), Car Spawn List(17682), Living World(10988) ===")
    def dump_brief(gid, depth=0, maxd=3):
        if depth > maxd or gid not in gos:
            return
        g = gos[gid]
        tfp = go_to_tf.get(gid, 0)
        ctypes = [cobj.type.name for cpptr in getattr(g, "m_Component", []) if (cobj := deref_pptr(getattr(cpptr, "component", cpptr))) and cobj.type.name != "Transform"]
        out.append(f"{'  '*depth}- go={gid} '{g.m_Name}' act={g.m_IsActive} w={world_pos(tfp)} comps={ctypes}")
        for cp in tf_children.get(tfp, [])[:30]:
            if cp in tfs:
                cg = getattr(getattr(tfs[cp], "m_GameObject", None), "path_id", 0)
                if cg:
                    dump_brief(cg, depth + 1, maxd)

    for root_id in [17619, 5795, 12309, 6006, 6245, 2752, 17682]:
        dump_brief(root_id, maxd=3)

    # 5. Inspect World/ and Map/ children to find all standalone sb=0 landmarks & vehicles
    out.append("\n=== TOP-LEVEL ROOTS WITH SPATIAL COORDS OR LANDMARKS ===")
    for gid, g in gos.items():
        if not g:
            continue
        tfp = go_to_tf.get(gid, 0)
        if tf_parent.get(tfp, 0) == 0:
            c_cnt = len(tf_children.get(tfp, []))
            out.append(f"  ROOT go={gid} '{g.m_Name}' act={g.m_IsActive} w={world_pos(tfp)} children={c_cnt}")

    (out_dir / "b4_precision_audit.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote b4_precision_audit.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
