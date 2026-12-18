#!/usr/bin/env python3
"""Inspect v1 City Buildings meshes/materials/combined-mesh, Phone UI textures, Posters, Cast & NPC Talk triggers."""

from pathlib import Path
import struct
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


def main():
    out_dir = Path("inspect_v1_out")
    tex_dir = out_dir / "tex_check"
    tex_dir.mkdir(parents=True, exist_ok=True)
    out = []

    env = UnityPy.load("v1_data/datapack.unity3d")
    sa1 = env.file.files.get("sharedassets1.assets")
    l1 = env.file.files.get("level1")

    # 1. Inspect Phone & Poster textures in sharedassets1.assets and resources.assets
    out.append("=== PHONE & POSTER & SKYSCRAPER TEXTURES ===")
    for fn in ("sharedassets1.assets", "resources.assets"):
        af = env.file.files.get(fn)
        if not af:
            continue
        for pid, obj in af.objects.items():
            if obj.type.name != "Texture2D":
                continue
            d = read_safe(obj)
            if not d:
                continue
            nl = (d.m_Name or "").lower()
            if any(k in nl for k in ("phone", "tile", "order", "bank", "building", "poster", "tv", "showroom", "facade", "glass", "neelami", "screen", "insta")):
                out.append(f"  {fn}[{pid}] {d.m_Width}x{d.m_Height} fmt={d.m_TextureFormat} {d.m_Name!r}")
                if any(k in nl for k in ("phone_ui", "hand phone", "building_town", "building town", "building_classic", "building classic", "atlas", "facade", "gunshop screen")):
                    try:
                        im = d.image
                        if max(im.size) > 512:
                            im.thumbnail((512, 512))
                        safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in d.m_Name)[:40]
                        im.save(tex_dir / f"{fn}_{pid}_{safe}.png")
                    except Exception:
                        pass

    # 2. Check City Buildings (go=1092) MeshFilters, Materials, Textures, StaticBatchInfo, Colliders
    gos = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name == "GameObject"}
    tfs = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name in ("Transform", "RectTransform")}
    go_to_tf = {getattr(getattr(tf, "m_GameObject", None), "path_id", 0): pid for pid, tf in tfs.items()}

    out.append("\n=== CITY BUILDINGS (go=1092) MESHES, MATERIALS & COLLIDERS ===")
    t1092 = tfs.get(go_to_tf.get(1092, 0))
    mat_tex_seen = set()
    if t1092:
        for chp in getattr(t1092, "m_Children", [])[:25]:
            ctf = tfs.get(getattr(chp, "path_id", 0))
            if not ctf:
                continue
            cgid = getattr(getattr(ctf, "m_GameObject", None), "path_id", 0)
            cgo = gos.get(cgid)
            p = ctf.m_LocalPosition
            mf_mesh, sb_info, mats_s = None, None, []
            for co in get_comp_objs(cgo):
                if co.type.name == "MeshFilter":
                    mf = read_safe(co)
                    mp = getattr(mf, "m_Mesh", None) if mf else None
                    mobj = deref_pptr(mp) if mp else None
                    md = read_safe(mobj) if mobj else None
                    mf_mesh = f"{getattr(md, 'm_Name', '?')}({getattr(mobj.assets_file, 'name', '?')}[{getattr(mobj, 'path_id', 0)}], sub={len(getattr(md, 'm_SubMeshes', []))})" if mobj else None
                elif co.type.name == "MeshRenderer":
                    mr = read_safe(co)
                    sb = getattr(mr, "m_StaticBatchInfo", None) if mr else None
                    if sb:
                        sb_info = f"first={getattr(sb, 'firstSubMesh', '?')} cnt={getattr(sb, 'subMeshCount', '?')}"
                    for mp in getattr(mr, "m_Materials", []):
                        mobj = deref_pptr(mp)
                        md = read_safe(mobj) if mobj else None
                        mn = getattr(md, "m_Name", "?") if md else "?"
                        mats_s.append(mn)
                        if md and mn not in mat_tex_seen:
                            mat_tex_seen.add(mn)
                            se = getattr(md, "m_SavedProperties", None)
                            texs = []
                            if se:
                                for k, v in getattr(se, "m_TexEnvs", []):
                                    tp = getattr(v, "m_Texture", None)
                                    to = deref_pptr(tp) if tp else None
                                    td = read_safe(to) if to else None
                                    if td:
                                        texs.append(f"{k}:{td.m_Name}({to.assets_file.name}[{to.path_id}])")
                            out.append(f"  [MAT] {mn!r} shader={getattr(read_safe(deref_pptr(getattr(md, 'm_Shader', None))), 'm_ParsedForm', None) and 'ok'} texs={texs[:4]}")
            # Also check Collider child bounds
            col_s = ""
            for cch in getattr(ctf, "m_Children", []):
                col_tf = tfs.get(getattr(cch, "path_id", 0))
                col_go = gos.get(getattr(getattr(col_tf, "m_GameObject", None), "path_id", 0)) if col_tf else None
                if col_go:
                    col_comps = [c.type.name for c in get_comp_objs(col_go)]
                    col_s = f"{col_go.m_Name!r}{col_comps}"
            out.append(f"  BLD go={cgid} {cgo.m_Name!r} pos=({p.x:.1f},{p.y:.1f},{p.z:.1f}) mesh={mf_mesh} sb=({sb_info}) mats={mats_s} col={col_s}")

    # 3. Inspect Casts (Boli Cast, Car Cast, Jet Cast, Crowd, NPC Talk, Sherni, Chhota Sheru, Friends)
    out.append("\n=== CAST / NPC / FRIEND HIERARCHY ===")
    def dump_tree(gpid, depth=0, max_d=4):
        if depth > max_d or gpid not in gos:
            return
        go = gos[gpid]
        comps = [c.type.name for c in get_comp_objs(go)]
        tpid = go_to_tf.get(gpid)
        tf = tfs.get(tpid) if tpid else None
        p = getattr(tf, "m_LocalPosition", None)
        ps = f"({p.x:.1f},{p.y:.1f},{p.z:.1f})" if p else ""
        out.append("  " * depth + f"- {go.m_Name!r}(go={gpid}, act={go.m_IsActive}) {ps} {comps}")
        if tf:
            for ch in getattr(tf, "m_Children", [])[:20]:
                ctf = tfs.get(getattr(ch, "path_id", 0))
                if ctf:
                    dump_tree(getattr(getattr(ctf, "m_GameObject", None), "path_id", 0), depth + 1, max_d)

    for root_id in (2293, 10580, 8569, 471, 4008, 12451, 12306, 185):
        dump_tree(root_id, 0, 3)

    (out_dir / "v1_map_phone_inspect.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote v1_map_phone_inspect.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
