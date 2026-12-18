#!/usr/bin/env python3
"""Pre-Build-4 verification probe:
1. Inspect l1.externals vs resources.assets.externals + test UnityPy prefab clone & save round-trip
2. Inspect sa0[22] ('Suit White Gold') color zones so Hero outfit redesign hits 100% of jacket/pants without touching fur/skin
3. Inspect Downtown City Buildings colliders, Big cave (12309), Cave Entry (8447), Petrol Pump (4627), Show SUV (5124), Bodyguard Post (9627)
4. Inspect AudioSources & AudioClips used by Story Narration / NPC Talk / Radio / Ambient
"""

from __future__ import annotations

import copy
from pathlib import Path
import numpy as np
import UnityPy


def read_safe(obj):
    try:
        return obj.read()
    except Exception:
        return None


def main():
    out_dir = Path("inspect_v1_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    out = []

    env_d = UnityPy.load("v1_data/data.unity3d")
    sa0 = env_d.file.files.get("sharedassets0.assets")
    out.append("=== SA0[22] SUIT WHITE GOLD PIXEL STATS ===")
    if sa0 and 22 in sa0.objects:
        d22 = read_safe(sa0.objects[22])
        im = d22.image.convert("RGB")
        arr = np.asarray(im, dtype=np.float32) / 255.0
        mx = arr.max(axis=-1)
        mn = arr.min(axis=-1)
        df = mx - mn
        sat = np.where(mx > 1e-6, df / np.maximum(mx, 1e-6), 0.0)
        val = mx
        out.append(f"  size={im.size} v<0.25: {((val<0.25).mean()*100):.1f}% | low_sat(s<0.15 & v>0.60): {(((sat<0.15)&(val>0.60)).mean()*100):.1f}% | med_sat(0.15<=s<0.35): {(((sat>=0.15)&(sat<0.35)&(val>0.3)).mean()*100):.1f}% | warm_tan/gold(s>=0.25): {((sat>=0.25).mean()*100):.1f}%")
        # Check quadrants (UV quarters)
        h, w = val.shape
        for qy in range(2):
            for qx in range(2):
                sub_v = val[qy*h//2:(qy+1)*h//2, qx*w//2:(qx+1)*w//2]
                sub_s = sat[qy*h//2:(qy+1)*h//2, qx*w//2:(qx+1)*w//2]
                sub_c = arr[qy*h//2:(qy+1)*h//2, qx*w//2:(qx+1)*w//2]
                med = np.median(sub_c.reshape(-1, 3), axis=0) * 255
                out.append(f"  quad({qx},{qy}) medRGB=({med[0]:.0f},{med[1]:.0f},{med[2]:.0f}) white%={(((sub_s<0.18)&(sub_v>0.55)).mean()*100):.1f}% dark%={((sub_v<0.25).mean()*100):.1f}%")

    env = UnityPy.load("v1_data/datapack.unity3d")
    l1 = env.file.files.get("level1")
    res = env.file.files.get("resources.assets")
    sa1 = env.file.files.get("sharedassets1.assets")

    out.append("\n=== EXTERNALS COMPARISON ===")
    out.append("  level1.externals:")
    for i, e in enumerate(l1.externals, 1):
        out.append(f"    fid={i}: path={getattr(e,'path',None)!r} guid={getattr(e,'guid',None)}")
    out.append("  resources.assets.externals:")
    for i, e in enumerate(res.externals, 1):
        out.append(f"    fid={i}: path={getattr(e,'path',None)!r} guid={getattr(e,'guid',None)}")

    # Map GOs & transforms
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

    def dump_tree(gid, depth=0, maxd=3):
        if depth > maxd or gid not in gos:
            return
        g = gos[gid]
        tfp = go_to_tf.get(gid, 0)
        comps = []
        for cp in (getattr(g, "m_Component", None) or []):
            p = getattr(cp, "component", cp)
            co = l1.objects.get(getattr(p, "path_id", 0))
            if co and co.type.name != "Transform":
                comps.append(f"{co.type.name}({co.path_id})")
        lp = getattr(tfs[tfp], "m_LocalPosition", None) if tfp in tfs else None
        lps = f"({lp.x:.1f},{lp.y:.1f},{lp.z:.1f})" if lp else "?"
        out.append(f"{'  '*depth}- go={gid} '{g.m_Name}' act={g.m_IsActive} lp={lps} comps={comps}")
        for cp in tf_children.get(tfp, [])[:30]:
            if cp in tfs:
                cg = getattr(getattr(tfs[cp], "m_GameObject", None), "path_id", 0)
                if cg:
                    dump_tree(cg, depth + 1, maxd)

    out.append("\n=== DOWNTOWN BUILDINGS TO CLEAR & LANDMARKS ===")
    for gid in [1818, 1256, 3234, 6649, 5175, 7694, 10633, 8107, 4627, 12309, 8447, 5124, 9627, 14029]:
        dump_tree(gid, maxd=2)

    out.append("\n=== BODYGUARD MONOBEHAVIOURS (9627, 12587, 13304) & CAR SPAWN LIST (17682) ===")
    for gid in [9627, 12587, 13304, 17682]:
        g = gos.get(gid)
        if not g:
            continue
        out.append(f"GO {gid} '{g.m_Name}':")
        for cp in (getattr(g, "m_Component", None) or []):
            co = l1.objects.get(getattr(getattr(cp, "component", cp), "path_id", 0))
            if co and co.type.name == "MonoBehaviour":
                try:
                    tt = co.read_typetree()
                    out.append(f"  MB {co.path_id} keys={list(tt.keys())[:25]}")
                except Exception as e:
                    out.append(f"  MB {co.path_id} raw_len={len(co.get_raw_data())} err={e}")

    out.append("\n=== RESOURCES PREFAB INSPECTION (Bugazzi Chiro go=6950) ===")
    res_gos = {pid: read_safe(o) for pid, o in res.objects.items() if o.type.name == "GameObject"}
    res_tfs = {pid: read_safe(o) for pid, o in res.objects.items() if o.type.name in ("Transform", "RectTransform")}
    res_go_to_tf = {}
    for pid, td in res_tfs.items():
        if td:
            gp = getattr(getattr(td, "m_GameObject", None), "path_id", 0)
            if gp:
                res_go_to_tf[gp] = pid

    sub_gos = []
    q = [6950]
    while q:
        gid = q.pop(0)
        if gid not in res_gos or gid in sub_gos:
            continue
        sub_gos.append(gid)
        tfp = res_go_to_tf.get(gid, 0)
        if tfp in res_tfs:
            for cp in getattr(res_tfs[tfp], "m_Children", []):
                cg = getattr(getattr(res_tfs.get(cp.path_id), "m_GameObject", None), "path_id", 0)
                if cg:
                    q.append(cg)
    out.append(f"  Bugazzi Chiro subtree GOs: {len(sub_gos)}")
    # Check type_ids used by Bugazzi Chiro & whether l1 has matching SerializedType entries + MonoBehaviour scripts
    comp_types = {}
    fids_used = set()
    for gid in sub_gos:
        g = res_gos[gid]
        for cp in getattr(g, "m_Component", []):
            cid = getattr(getattr(cp, "component", cp), "path_id", 0)
            co = res.objects.get(cid)
            if co:
                comp_types[co.type.name] = comp_types.get(co.type.name, 0) + 1
                if co.type.name == "MonoBehaviour":
                    try:
                        tt = co.read_typetree()
                        sc = tt.get("m_Script", {})
                        fids_used.add((sc.get("m_FileID", 0), sc.get("m_PathID", 0)))
                    except Exception:
                        pass
    out.append(f"  Bugazzi Chiro comps={comp_types}")
    out.append(f"  Bugazzi MonoScripts (res fid, pid)={sorted(fids_used)}")
    out.append(f"  l1 UnityPy add_object methods: {[m for m in dir(l1) if 'obj' in m.lower() or 'add' in m.lower() or 'save' in m.lower() or 'type' in m.lower()]}")

    (out_dir / "b4_preflight.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote b4_preflight.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
