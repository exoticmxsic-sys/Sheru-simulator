#!/usr/bin/env python3
"""Targeted inspection of character materials, HUD sprites, audio/dialogue strings, and level2 building bounds."""

from pathlib import Path
import UnityPy


def read_safe(obj):
    try:
        return obj.read()
    except Exception:
        return None


def get_comp_objs(go):
    res = []
    for cpptr in getattr(go, "m_Component", []):
        p = getattr(cpptr, "component", cpptr)
        if not p or not getattr(p, "path_id", 0) or not getattr(p, "assets_file", None):
            continue
        cobj = p.assets_file.objects.get(p.path_id)
        if cobj:
            res.append(cobj)
    return res


def mat_textures(mat_obj):
    md = read_safe(mat_obj)
    if not md:
        return getattr(mat_obj, "name", "?"), []
    texs = []
    se = getattr(md, "m_SavedProperties", None)
    if se:
        for k, v in getattr(se, "m_TexEnvs", []):
            tp = getattr(v, "m_Texture", None)
            if tp and getattr(tp, "path_id", 0) and getattr(tp, "assets_file", None):
                tobj = tp.assets_file.objects.get(tp.path_id)
                td = read_safe(tobj) if tobj else None
                texs.append(f"{k}:{getattr(td, 'm_Name', '?')}({tp.assets_file.name}[{tp.path_id}])")
    return md.m_Name, texs


def inspect_scene(env, sname, out, preview_dir):
    af = env.file.files.get(sname)
    if not af:
        return
    out.append(f"=== {sname} TARGETED INSPECTION ===")
    gos, tfs, tf_children, tf_roots = {}, {}, {}, []
    for pid, obj in af.objects.items():
        if obj.type.name == "GameObject":
            d = read_safe(obj)
            if d:
                gos[pid] = d
        elif obj.type.name in ("Transform", "RectTransform"):
            d = read_safe(obj)
            if d:
                tfs[pid] = d
    go_to_tf = {}
    for tpid, tf in tfs.items():
        gpid = getattr(getattr(tf, "m_GameObject", None), "path_id", 0)
        if gpid:
            go_to_tf[gpid] = tpid
        par = getattr(getattr(tf, "m_Father", None), "path_id", 0)
        if par:
            tf_children.setdefault(par, []).append(tpid)
        else:
            tf_roots.append(tpid)

    def dump_mat_tree(tpid, depth=0, max_depth=4, limit=80, cnt=None):
        if cnt is None:
            cnt = [0]
        if depth > max_depth or cnt[0] >= limit:
            return
        tf = tfs.get(tpid)
        if not tf:
            return
        gpid = getattr(getattr(tf, "m_GameObject", None), "path_id", 0)
        go = gos.get(gpid)
        if not go:
            return
        pos = getattr(tf, "m_LocalPosition", None)
        ps = f"({pos.x:.1f},{pos.y:.1f},{pos.z:.1f})" if pos else ""
        details = []
        for cobj in get_comp_objs(go):
            tn = cobj.type.name
            if tn in ("MeshRenderer", "SkinnedMeshRenderer"):
                cd = read_safe(cobj)
                if cd:
                    sb = getattr(cd, "m_StaticBatchInfo", None)
                    subcnt = getattr(sb, "subMeshCount", 0) if sb else 0
                    mats_info = []
                    for mp in getattr(cd, "m_Materials", []):
                        if mp and mp.path_id and mp.assets_file:
                            mobj = mp.assets_file.objects.get(mp.path_id)
                            if mobj:
                                mn, tx = mat_textures(mobj)
                                mats_info.append(f"{mn}{tx[:2]}")
                    details.append(f"{tn}(en={getattr(cd,'m_Enabled',1)},sub={subcnt},mats={mats_info})")
            elif tn in ("BoxCollider", "MeshCollider"):
                details.append(tn)
        ds = " | ".join(details)
        if ds or depth <= 1 or any(k in (go.m_Name or "").lower() for k in ("eye", "patch", "lion", "tripo", "sherni", "chhot", "monkey", "glass", "mask", "cap", "crown")):
            out.append("  " * depth + f"- {go.m_Name!r} go={gpid} tf={tpid} act={go.m_IsActive} pos={ps} {ds}")
            cnt[0] += 1
        for ch in tf_children.get(tpid, []):
            dump_mat_tree(ch, depth + 1, max_depth, limit, cnt)

    # Characters
    for gpid, go in gos.items():
        nl = (go.m_Name or "").lower()
        if nl in ("monkeys preview", "sherni begum", "chhota sheru (family)") or (
            sname == "level2" and gpid in (2599, 5883, 6124)
        ) or "eye patch" in nl:
            tpid = go_to_tf.get(gpid)
            if tpid:
                out.append(f"  [CHAR TREE {go.m_Name!r} go={gpid}]")
                dump_mat_tree(tpid, depth=1, max_depth=4, limit=40)

    if sname == "level2":
        # Inspect building containers & children inside Environment Gangster -> Env
        bld_names = {
            "buildings", "buildings 2", "buildings (1)", "buildings atlas 2", "building atlas 3",
            "shops", "shops (1)", "shop", "high floor4", "factor building 2", "police station",
            "airport building", "bus terminal", "bus terminals", "power plant (1)",
            "helicopter building 1", "tower park (2)", "park props", "stunt ramp", "raod map (1)"
        }
        out.append("  [BUILDING GROUPS & STATIC BATCH CHECK]")
        for gpid, go in gos.items():
            if (go.m_Name or "").lower() in bld_names:
                tpid = go_to_tf.get(gpid)
                if not tpid:
                    continue
                pos = tfs[tpid].m_LocalPosition
                children = tf_children.get(tpid, [])
                out.append(f"    GROUP {go.m_Name!r} go={gpid} tf={tpid} pos=({pos.x:.1f},{pos.y:.1f},{pos.z:.1f}) direct_children={len(children)}")
                dump_mat_tree(tpid, depth=3, max_depth=4, limit=25)

        # Traffic waypoints & Mission triggers positions
        for special in ("TrafficWaypointsHolder", "AllMission_Triggers", "AllSpawnPositions", "House Centre"):
            for gpid, go in gos.items():
                if go.m_Name == special:
                    tpid = go_to_tf.get(gpid)
                    ch = tf_children.get(tpid, [])
                    pts = []
                    for c in ch[:15]:
                        cgid = getattr(getattr(tfs[c], "m_GameObject", None), "path_id", 0)
                        cname = getattr(gos.get(cgid), "m_Name", "?")
                        p = tfs[c].m_LocalPosition
                        pts.append(f"{cname}@({p.x:.0f},{p.y:.0f},{p.z:.0f})")
                    p0 = tfs[tpid].m_LocalPosition
                    out.append(f"    ANCHOR {special!r} pos=({p0.x:.1f},{p0.y:.1f},{p0.z:.1f}) children={len(ch)} sample={pts[:8]}")


def inspect_hud_sprites_and_extra_tex(env, out, preview_dir: Path):
    preview_dir.mkdir(parents=True, exist_ok=True)
    out.append("=== HUD SPRITE MAPPING & EXTRA PREVIEWS ===")
    for fname in ("resources.assets", "sharedassets1.assets", "sharedassets2.assets"):
        af = env.file.files.get(fname)
        if not af:
            continue
        # Map texture pid -> list of sprites
        tex_to_sprites = {}
        for pid, obj in af.objects.items():
            if obj.type.name == "Sprite":
                d = read_safe(obj)
                if not d:
                    continue
                rd = getattr(d, "m_RD", None)
                tp = getattr(getattr(rd, "texture", None), "path_id", 0) if rd else 0
                rect = getattr(d, "m_Rect", None)
                rs = f"{rect.x:.0f},{rect.y:.0f},{rect.width:.0f}x{rect.height:.0f}" if rect else ""
                tex_to_sprites.setdefault(tp, []).append((d.m_Name, rs))

        for pid, obj in af.objects.items():
            if obj.type.name == "Texture2D":
                d = read_safe(obj)
                if not d:
                    continue
                nl = (d.m_Name or "").lower()
                if any(k in nl for k in ("tripo_", "001.city", "01.city", "skyscrapers", "buildings-atlas-2", "shop-texture", "house 1", "body", "joystick", "empty btn", "fireb", "jump", "punch", "pickup", "throw", "talk_button", "fly_car", "map shape", "mapborder")):
                    sprites = tex_to_sprites.get(pid, [])
                    out.append(f"  [{fname}] Tex pid={pid} {d.m_Width}x{d.m_Height} name={d.m_Name!r} sprites({len(sprites)})={sprites[:4]}")
                    if d.m_Width <= 2048 and d.m_Height <= 2048:
                        try:
                            safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in (d.m_Name or "x"))[:45]
                            img = d.image
                            if max(img.size) > 512:
                                img.thumbnail((512, 512))
                            img.save(preview_dir / f"{fname}_{pid}_{safe}.png")
                        except Exception:
                            pass


def main():
    out = []
    env = UnityPy.load("input_data/data.unity3d")
    inspect_hud_sprites_and_extra_tex(env, out, Path("inspect_out/extra_previews"))
    inspect_scene(env, "level1", out, Path("inspect_out/extra_previews"))
    inspect_scene(env, "level2", out, Path("inspect_out/extra_previews"))
    txt = "\n".join(out)
    Path("inspect_out/plan_details.txt").write_text(txt, encoding="utf-8")
    print(f"Wrote plan_details.txt ({len(txt)} bytes, {len(out)} lines)")


if __name__ == "__main__":
    main()
