#!/usr/bin/env python3
"""Final pre-Build-4 verification probe:
1. Check every MeshFilter+MeshRenderer in level1 whose Transform is non-zero or local-centered (movable/clonable buildings, shops, hangars, vehicles, guns, guards)
2. Check Mesh bbox & VertexCount for Convoy G-Vagon, Show Car Red, Show SUV, Chhotu Royal Rolls, Village Houses, Hangars, Petrol Pump, New Garage, Big cave
3. Check Cameras (OcclusionCulling flag) & AudioSources & NavMesh/Colliders around Mansion Fountain/Door_01
4. Check which Gun/Bodyguard GameObjects can be spawned at Gate & Plaza as '2 gun NPCs'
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


def mesh_local_bbox(env, mobj):
    md = read_safe(mobj)
    if not md:
        return None
    aabb = getattr(md, "m_LocalAABB", None)
    if aabb:
        c = getattr(aabb, "m_Center", None)
        e = getattr(aabb, "m_Extent", None)
        if c and e:
            return (
                round(c.x, 1), round(c.y, 1), round(c.z, 1),
                round(e.x, 1), round(e.y, 1), round(e.z, 1),
                int(getattr(md.m_VertexData, "m_VertexCount", 0)) if getattr(md, "m_VertexData", None) else 0,
                getattr(md, "m_IsReadable", None),
            )
    return None


def main():
    out_dir = Path("inspect_v1_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    out = []

    env = UnityPy.load("v1_data/datapack.unity3d")
    l1 = env.file.files.get("level1")
    sa1 = env.file.files.get("sharedassets1.assets")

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

    # 1. Check all root & World/Map structural objects whose meshes are locally centered (extent < 120, center near 0,0,0 -> 100% movable/clonable!)
    out.append("=== MOVABLE LOCAL-CENTERED MESHES (sb=0, non-CombinedMesh, non-Furniture, non-Door) ===")
    for pid, o in l1.objects.items():
        if o.type.name != "MeshRenderer":
            continue
        mr = read_safe(o)
        if not mr or getattr(mr, "m_StaticBatchIndex", 0) != 0:
            continue
        go_o = deref_pptr(getattr(mr, "m_GameObject", None))
        go = read_safe(go_o) if go_o else None
        if not go:
            continue
        nm = getattr(go, "m_Name", "")
        if nm.startswith(("Furniture_", "Door_", "Block ", "Light_", "Rug_", "GR_", "Road ", "Rail ", "Far", "Pine ", "Fern ", "Leafy", "Skirt", "Class", "Library", "ScienceLab", "ComputerLab", "Bed_Plant", "Office_")):
            continue
        mf = None
        for cpptr in (getattr(go, "m_Component", None) or []):
            co = deref_pptr(getattr(cpptr, "component", cpptr))
            if co and co.type.name == "MeshFilter":
                mf = read_safe(co)
                break
        if not mf:
            continue
        mobj = deref_pptr(getattr(mf, "m_Mesh", None))
        if not mobj:
            continue
        bb = mesh_local_bbox(env, mobj)
        tfp = go_to_tf.get(go_o.path_id, 0)
        par_go = 0
        par_tf = tf_parent.get(tfp, 0)
        if par_tf in tfs:
            par_go = getattr(getattr(tfs[par_tf], "m_GameObject", None), "path_id", 0)
        pnm = getattr(gos.get(par_go), "m_Name", "ROOT") if par_go else "ROOT"
        if bb:
            cx, cy, cz, ex, ey, ez, vc, rdb = bb
            if ex > 1.2 or ey > 1.2 or ez > 1.2:
                out.append(f"  go={go_o.path_id} '{nm}' par='{pnm}' w={world_pos(tfp)} c=({cx},{cy},{cz}) ext=({ex},{ey},{ez}) mesh_fid={mobj.assets_file.name if hasattr(mobj,'assets_file') else '?'}[{mobj.path_id}] act={go.m_IsActive}")

    # 2. Check Cameras & OcclusionCullingSettings in level1
    out.append("\n=== CAMERAS & OCCLUSION IN LEVEL1 ===")
    for pid, o in l1.objects.items():
        if o.type.name in ("Camera", "OcclusionCullingSettings"):
            try:
                tt = o.read_typetree()
                if o.type.name == "Camera":
                    gpid = tt.get("m_GameObject", {}).get("m_PathID", 0)
                    out.append(f"  Cam pid={pid} go='{getattr(gos.get(gpid),'m_Name','?')}' occ={tt.get('m_OcclusionCulling')}")
                else:
                    out.append(f"  OccSettings pid={pid} pvs={len(tt.get('m_PVSData', []))} static={len(tt.get('m_StaticRenderers', []))}")
            except Exception as e:
                out.append(f"  {o.type.name} pid={pid} err={e}")

    # 3. Inspect Village Houses (178), Gun Shop (12404), Convoy G-Vagon 1 (14029), Bodyguard Post (9627), Show Car Red (10604), Show SUV (5124), Chhotu Royal Rolls (1062)
    out.append("\n=== DETAILED SUBTREES: Village(178), GunShop(12404), Petrol/Market/School/Stadium roots, ConvoyVagon1(14029) ===")
    def dump_sub(gid, depth=0, maxd=2):
        if depth > maxd or gid not in gos:
            return
        g = gos[gid]
        tfp = go_to_tf.get(gid, 0)
        lp = getattr(tfs[tfp], "m_LocalPosition", None)
        ls = getattr(tfs[tfp], "m_LocalScale", None)
        comps = [co.type.name for cp in (getattr(g, "m_Component", None) or []) if (co := deref_pptr(getattr(cp, "component", cp))) and co.type.name != "Transform"]
        out.append(f"{'  '*depth}- go={gid} '{g.m_Name}' act={g.m_IsActive} lp=({lp.x:.1f},{lp.y:.1f},{lp.z:.1f}) scl=({ls.x:.2f},{ls.y:.2f},{ls.z:.2f}) w={world_pos(tfp)} comps={comps}")
        for cp in tf_children.get(tfp, [])[:40]:
            if cp in tfs:
                cg = getattr(getattr(tfs[cp], "m_GameObject", None), "path_id", 0)
                if cg:
                    dump_sub(cg, depth + 1, maxd)

    for gid in [178, 12404, 14029, 10604, 5124, 1062, 16099, 15549, 15828, 16643, 16653]:
        dump_sub(gid, maxd=2)

    # Also find all root GameObjects or World/ children containing Station / Market / Stadium / School / Petrol / Beach / Ferris / House
    out.append("\n=== ALL LANDMARK GROUPS ===")
    for gid, g in gos.items():
        if not g:
            continue
        nm = g.m_Name
        if any(k in nm.lower() for k in ("petrol", "fuel", "stadium", "school", "beach", "market", "ferris", "mall", "hospital", "hotel", "house", "mansion", "bunker", "village", "garage", "showroom", "tower", "hangar")):
            if not nm.startswith(("Furniture_", "Door_", "Block ", "Class", "Library", "ScienceLab", "ComputerLab", "Bed_Plant", "Office_")):
                tfp = go_to_tf.get(gid, 0)
                out.append(f"  go={gid} '{nm}' act={g.m_IsActive} w={world_pos(tfp)} ch={len(tf_children.get(tfp, []))}")

    # 4. Inspect sa1[1790] 'Ambient' audio clip properties & all AudioSources with m_Loop or m_PlayOnAwake
    out.append("\n=== ALL AUDIOSOURCES WITH PLAY_ON_AWAKE OR LOOP IN LEVEL1 ===")
    for pid, o in l1.objects.items():
        if o.type.name == "AudioSource":
            try:
                att = o.read_typetree()
                if att.get("m_PlayOnAwake") or att.get("Loop"):
                    gpid = att.get("m_GameObject", {}).get("m_PathID", 0)
                    clip_p = att.get("m_audioClip", {})
                    out.append(f"  AS pid={pid} go={gpid} '{getattr(gos.get(gpid),'m_Name','?')}' awake={att.get('m_PlayOnAwake')} loop={att.get('Loop')} vol={att.get('m_Volume')} clip={clip_p}")
            except Exception:
                pass

    (out_dir / "b4_movable_buildings.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote b4_movable_buildings.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
