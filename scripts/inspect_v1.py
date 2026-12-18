#!/usr/bin/env python3
"""Targeted Build 4 entity/texture/collider probe."""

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

    # 1. ALL Texture2D in sa1 & resources >= 128px (excluding UI / font / icons) so zero NPC/Building/Vehicle textures are missed!
    out.append("=== SA1 TEXTURES >= 128px ===")
    for pid, o in sorted(sa1.objects.items()):
        if o.type.name == "Texture2D":
            d = read_safe(o)
            if d and (int(d.m_Width) >= 128 or int(d.m_Height) >= 128):
                nm = getattr(d, "m_Name", "")
                if not nm.startswith(("HUD_", "Garage Icon", "Font", "Tyre ", "Livery_Tex", "Phone_Ui_")):
                    out.append(f"  sa1[{pid}] {d.m_Width}x{d.m_Height} fmt={d.m_TextureFormat} '{nm}'")

    out.append("\n=== RES TEXTURES >= 128px (NON-CAR-LOW / NON-PARTICLE) ===")
    for pid, o in sorted(res.objects.items()):
        if o.type.name == "Texture2D":
            d = read_safe(o)
            if d and (int(d.m_Width) >= 128 or int(d.m_Height) >= 128):
                nm = getattr(d, "m_Name", "")
                if not nm.startswith(("lodcars_", "Old_Cars_", "sactx")):
                    out.append(f"  res[{pid}] {d.m_Width}x{d.m_Height} fmt={d.m_TextureFormat} '{nm}'")

    # 2. Subtrees for Guard Spots, Bodyguards, Bodyguard Post, NPC List, NPC Manager_New, Living World, World/Sheru Bhai Map
    def dump_tree(gid, depth=0, maxd=3):
        if depth > maxd or gid not in gos:
            return
        g = gos[gid]
        nm = getattr(g, "m_Name", "")
        if nm.startswith(("mixamorig:", "Road ", "T", "Bridge ", "Canal ", "Rail", "Median ", "R1 ", "E1 ", "E2 ")):
            if depth > 1 and (nm.startswith(("Road ", "T", "Bridge", "Rail", "Median")) or nm.startswith("mixamorig")):
                return
        tfp = go_to_tf.get(gid, 0)
        ctypes = [cobj.type.name for cpptr in (getattr(g, "m_Component", None) or []) if (cobj := deref_pptr(getattr(cpptr, "component", cpptr))) and cobj.type.name != "Transform"]
        out.append(f"{'  '*depth}- go={gid} '{nm}' act={g.m_IsActive} w={world_pos(tfp)} comps={ctypes}")
        for cp in tf_children.get(tfp, [])[:60]:
            if cp in tfs:
                cg = getattr(getattr(tfs[cp], "m_GameObject", None), "path_id", 0)
                if cg:
                    dump_tree(cg, depth + 1, maxd)

    for label, gid in [
        ("Guard Spots", 6245), ("Bodyguards", 2752), ("Bodyguard Post", 9627),
        ("NPC Manager_New", 12558), ("NPC List", 2400), ("Living World", 10988),
        ("Sheru Bhai Map", 1652), ("Dummy Cars", 1905), ("Convoy Helicopters", 6960)
    ]:
        out.append(f"\n=== SUBTREE {label} ({gid}) ===")
        dump_tree(gid, maxd=3)

    # 3. Inspect SkinnedMeshRenderers in level1 & resources.assets -> which Materials & Textures they use (finds alligator / villager / NPC skins!)
    out.append("\n=== SKINNED MESH RENDERERS IN LEVEL1 ===")
    for pid, o in l1.objects.items():
        if o.type.name == "SkinnedMeshRenderer":
            smr = read_safe(o)
            go_o = deref_pptr(getattr(smr, "m_GameObject", None))
            go = read_safe(go_o) if go_o else None
            mats = [read_safe(deref_pptr(m)) for m in (getattr(smr, "m_Materials", None) or [])]
            mnms = [getattr(m, "m_Name", "?") for m in mats if m]
            out.append(f"  smr={pid} go='{getattr(go,'m_Name','?')}' mats={mnms}")

    # 4. Inspect resources.assets SkinnedMeshRenderers
    out.append("\n=== SKINNED MESH RENDERERS IN RESOURCES.ASSETS ===")
    for pid, o in res.objects.items():
        if o.type.name == "SkinnedMeshRenderer":
            smr = read_safe(o)
            go_o = deref_pptr(getattr(smr, "m_GameObject", None))
            go = read_safe(go_o) if go_o else None
            mats = [read_safe(deref_pptr(m)) for m in (getattr(smr, "m_Materials", None) or [])]
            mnms = [getattr(m, "m_Name", "?") for m in mats if m]
            out.append(f"  res_smr={pid} go='{getattr(go,'m_Name','?')}' mats={mnms}")

    # 5. Standalone non-Furniture non-CombinedMesh MeshRenderers in World / Root (places/buildings we can relocate or duplicate!)
    out.append("\n=== STANDALONE SB=0 MESHES IN LEVEL1 (CANDIDATES FOR BUILDINGS / MYSTERY / VEHICLES) ===")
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
        if nm.startswith(("Furniture_", "Door_", "Wheel", "Skirt", "Rug_", "Light_", "GR_", "Ground decals")):
            continue
        tfp = go_to_tf.get(go_o.path_id, 0)
        out.append(f"  go={go_o.path_id} '{nm}' act={go.m_IsActive} w={world_pos(tfp)}")

    (out_dir / "b4_npc_and_props.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote b4_npc_and_props.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
