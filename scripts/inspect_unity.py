#!/usr/bin/env python3
"""Inspect Lion_Man_Body bone-to-UV mapping and level2 HUD Canvas sprites/components."""

from pathlib import Path
import struct
import traceback
from PIL import Image, ImageDraw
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


def inspect_lion_mesh_uvs(env, out, out_dir: Path):
    out.append("=== LION_MAN_BODY MESH & BONE-UV MAPPING ===")
    af = env.file.files.get("level2")
    if not af:
        out.append("level2 not found")
        return

    gos = {}
    tfs = {}
    for pid, obj in af.objects.items():
        if obj.type.name == "GameObject":
            d = read_safe(obj)
            if d:
                gos[pid] = d
        elif obj.type.name in ("Transform", "RectTransform"):
            d = read_safe(obj)
            if d:
                tfs[pid] = d

    # Grab Suit White Gold texture for visual overlay
    res_af = env.file.files.get("resources.assets")
    suit_img = None
    if res_af and 96 in res_af.objects:
        td = read_safe(res_af.objects[96])
        if td:
            suit_img = td.image.convert("RGBA")
            out.append(f"Suit White Gold: {td.m_Width}x{td.m_Height} format={td.m_TextureFormat}")

    seen_meshes = set()
    for pid, obj in af.objects.items():
        if obj.type.name != "SkinnedMeshRenderer":
            continue
        smr = read_safe(obj)
        if not smr:
            continue
        gpid = getattr(getattr(smr, "m_GameObject", None), "path_id", 0)
        go = gos.get(gpid)
        gname = getattr(go, "m_Name", "?") if go else "?"
        if not any(k in gname.lower() for k in ("lion", "sheru", "sherni", "chhot", "suit", "body")):
            continue

        mp = getattr(smr, "m_Mesh", None)
        mesh_pid = getattr(mp, "path_id", 0) if mp else 0
        mesh_af = getattr(mp, "assets_file", None) if mp else None
        mesh_key = (getattr(mesh_af, "name", "?"), mesh_pid)
        mats = []
        for matp in getattr(smr, "m_Materials", []):
            if matp and matp.path_id and matp.assets_file:
                mobj = matp.assets_file.objects.get(matp.path_id)
                md = read_safe(mobj) if mobj else None
                mats.append(f"{getattr(md, 'm_Name', '?')}[{matp.path_id}]")

        bones = []
        for bp in getattr(smr, "m_Bones", []):
            if bp and bp.path_id and bp.assets_file:
                bo = bp.assets_file.objects.get(bp.path_id)
                btf = read_safe(bo) if bo else None
                bgid = getattr(getattr(btf, "m_GameObject", None), "path_id", 0) if btf else 0
                bgo = gos.get(bgid)
                bones.append(getattr(bgo, "m_Name", f"tf_{bp.path_id}"))
            else:
                bones.append("NONE")

        out.append(
            f"SMR go={gname!r}(pid={gpid}) mesh={mesh_key} mats={mats} bones={len(bones)}"
        )
        if not mesh_af or not mesh_pid or mesh_key in seen_meshes:
            continue
        seen_meshes.add(mesh_key)
        if bones:
            out.append(f"  bone names: {bones}")

        mobj = mesh_af.objects.get(mesh_pid)
        mesh = read_safe(mobj) if mobj else None
        if not mesh:
            continue

        try:
            from UnityPy.helpers.MeshHelper import MeshHandler

            mh = MeshHandler(mesh)
            mh.process()
            verts_cnt = getattr(mh, "m_VertexCount", 0)
            uvs = getattr(mh, "m_UV0", None) or getattr(mh, "m_UVs", [None])[0]
            indices = mh.get_triangles(0) if hasattr(mh, "get_triangles") else None
            # Check available attributes on mh
            mh_attrs = [a for a in dir(mh) if not a.startswith("__") and not callable(getattr(mh, a))]
            out.append(f"  Mesh {mesh.m_Name!r}: submeshes={len(getattr(mesh, 'm_SubMeshes', []))} mh_verts={verts_cnt} attrs={mh_attrs}")
            for sm_i, sm in enumerate(getattr(mesh, "m_SubMeshes", [])):
                out.append(f"    submesh[{sm_i}]: firstByte={getattr(sm, 'firstByte', '?')} idxCount={getattr(sm, 'indexCount', '?')} topo={getattr(sm, 'topology', '?')}")

            # Inspect UV / skin attributes
            v_skin = getattr(mh, "m_Skin", None) or getattr(mesh, "m_Skin", None)
            b_weights = getattr(mh, "m_BoneWeights", None) or getattr(mh, "m_Weights", None)
            b_indices = getattr(mh, "m_BoneIndices", None)
            out.append(
                f"  uv0={len(uvs) if uvs is not None else None} m_Skin={len(v_skin) if v_skin else None} "
                f"b_weights={len(b_weights) if b_weights is not None else None} "
                f"b_indices={len(b_indices) if b_indices is not None else None}"
            )
            if v_skin and len(v_skin) > 0:
                s0 = v_skin[0]
                out.append(f"  m_Skin[0] dir={[x for x in dir(s0) if not x.startswith('_')]} val={s0}")

            if "lion_man_body" in gname.lower() or "Suit White Gold" in str(mats):
                # Render bone-classified UV map!
                W, H = 1024, 1024
                if suit_img is not None:
                    overlay = suit_img.resize((W, H), Image.BILINEAR).copy()
                else:
                    overlay = Image.new("RGBA", (W, H), (30, 30, 30, 255))
                draw_ov = ImageDraw.Draw(overlay, "RGBA")
                suit_mask = Image.new("L", (W, H), 0)
                draw_sm = ImageDraw.Draw(suit_mask)
                skin_mask = Image.new("L", (W, H), 0)
                draw_sk = ImageDraw.Draw(skin_mask)

                # Classify each bone index into head/fur, hands/fur, or suit/body
                bone_zone = []
                for bi, bname in enumerate(bones):
                    bn = bname.lower()
                    if any(k in bn for k in ("head", "neck", "jaw", "eye", "ear", "nose", "mouth", "mane", "whisker", "brow")):
                        bone_zone.append("HEAD_FUR")
                    elif any(k in bn for k in ("hand", "thumb", "index", "middle", "ring", "pinky", "finger", "wrist")):
                        bone_zone.append("HAND_FUR")
                    else:
                        bone_zone.append("SUIT_BODY")

                # Collect triangles across all submeshes
                all_tris = []
                if hasattr(mh, "get_triangles"):
                    for sm_i in range(len(getattr(mesh, "m_SubMeshes", []))):
                        ts = mh.get_triangles(sm_i)
                        if ts:
                            all_tris.extend(ts)
                elif getattr(mh, "m_Indices", None):
                    idxs = mh.m_Indices
                    all_tris = [(idxs[i], idxs[i + 1], idxs[i + 2]) for i in range(0, len(idxs) - 2, 3)]

                out.append(f"  Total triangles collected: {len(all_tris)}")

                # Determine dominant zone per vertex
                vert_zone = ["SUIT_BODY"] * verts_cnt
                if b_indices is not None and b_weights is not None and len(b_indices) >= verts_cnt:
                    for vi in range(verts_cnt):
                        bi_row = b_indices[vi]
                        bw_row = b_weights[vi]
                        best_z = "SUIT_BODY"
                        best_w = -1.0
                        for k in range(len(bi_row)):
                            bidx = int(bi_row[k])
                            w = float(bw_row[k])
                            if w > best_w and 0 <= bidx < len(bone_zone):
                                best_w = w
                                best_z = bone_zone[bidx]
                        vert_zone[vi] = best_z
                elif v_skin and len(v_skin) >= verts_cnt:
                    for vi in range(verts_cnt):
                        inf = v_skin[vi]
                        bi0 = int(getattr(inf, "boneIndex[0]", 0))
                        # Also check weights list/tuple if present
                        if hasattr(inf, "boneIndex") and hasattr(inf, "weight"):
                            bi_list = inf.boneIndex
                            bw_list = inf.weight
                            best_k = max(range(len(bw_list)), key=lambda k: bw_list[k])
                            bi0 = int(bi_list[best_k])
                        vert_zone[vi] = bone_zone[bi0] if 0 <= bi0 < len(bone_zone) else "SUIT_BODY"
                else:
                    out.append("  WARNING: Could not map vertex bone weights!")

                # Unity UV v=0 is bottom, PIL y=0 is top!
                def uv_to_px(u, v):
                    # Wrap into [0,1] if slight tiling
                    u_w = u % 1.0 if (u < -0.05 or u > 1.05) else u
                    v_w = v % 1.0 if (v < -0.05 or v > 1.05) else v
                    return (u_w * (W - 1), (1.0 - v_w) * (H - 1))

                # Also check both v-flip orientations just in case UnityPy PNG vs UV!
                counts = {"HEAD_FUR": 0, "HAND_FUR": 0, "SUIT_BODY": 0}
                for tri in all_tris:
                    if isinstance(tri, (int,)):
                        continue
                    v0, v1, v2 = int(tri[0]), int(tri[1]), int(tri[2])
                    zs = [vert_zone[v0], vert_zone[v1], vert_zone[v2]]
                    if "HEAD_FUR" in zs:
                        z = "HEAD_FUR"
                    elif "HAND_FUR" in zs:
                        z = "HAND_FUR"
                    else:
                        z = "SUIT_BODY"
                    counts[z] += 1
                    pts = [
                        uv_to_px(float(uvs[v0][0]), float(uvs[v0][1])),
                        uv_to_px(float(uvs[v1][0]), float(uvs[v1][1])),
                        uv_to_px(float(uvs[v2][0]), float(uvs[v2][1])),
                    ]
                    if z == "HEAD_FUR":
                        draw_ov.polygon(pts, fill=(255, 60, 60, 95), outline=(255, 100, 100, 180))
                        draw_sk.polygon(pts, fill=255)
                    elif z == "HAND_FUR":
                        draw_ov.polygon(pts, fill=(60, 140, 255, 95), outline=(100, 180, 255, 180))
                        draw_sk.polygon(pts, fill=255)
                    else:
                        draw_ov.polygon(pts, fill=(40, 220, 90, 80), outline=(80, 255, 120, 160))
                        draw_sm.polygon(pts, fill=255)

                out.append(f"  Triangle zone counts: {counts}")
                overlay.save(out_dir / "lion_man_uv_overlay.png")
                suit_mask.save(out_dir / "sheru_suit_uv_mask.png")
                skin_mask.save(out_dir / "sheru_head_hands_uv_mask.png")
        except Exception as e:
            out.append(f"  Mesh decode error: {e}\n{traceback.format_exc()}")


def inspect_level2_hud(env, out, out_dir: Path):
    out.append("\n=== LEVEL2 UI / HUD SPRITES & BUTTONS ===")
    af = env.file.files.get("level2")
    if not af:
        return

    gos, tfs = {}, {}
    tf_children = {}
    go_to_tf = {}
    for pid, obj in af.objects.items():
        if obj.type.name == "GameObject":
            d = read_safe(obj)
            if d:
                gos[pid] = d
        elif obj.type.name in ("Transform", "RectTransform"):
            d = read_safe(obj)
            if d:
                tfs[pid] = d

    for tpid, tf in tfs.items():
        gpid = getattr(getattr(tf, "m_GameObject", None), "path_id", 0)
        if gpid:
            go_to_tf[gpid] = tpid
        par = getattr(getattr(tf, "m_Father", None), "path_id", 0)
        if par:
            tf_children.setdefault(par, []).append(tpid)

    def resolve_sprite(pptr):
        if not pptr or not getattr(pptr, "path_id", 0) or not getattr(pptr, "assets_file", None):
            return None
        sobj = pptr.assets_file.objects.get(pptr.path_id)
        sd = read_safe(sobj) if sobj else None
        if not sd:
            return f"Sprite[{pptr.assets_file.name}:{pptr.path_id}]"
        rd = getattr(sd, "m_RD", None)
        tp = getattr(rd, "texture", None) if rd else None
        tex_desc = "?"
        if tp and getattr(tp, "path_id", 0) and getattr(tp, "assets_file", None):
            tobj = tp.assets_file.objects.get(tp.path_id)
            td = read_safe(tobj) if tobj else None
            tex_desc = f"{getattr(td, 'm_Name', '?')}({tp.assets_file.name}[{tp.path_id}])"
        return f"Sprite({sd.m_Name!r} -> {tex_desc})"

    def resolve_tex(pptr):
        if not pptr or not getattr(pptr, "path_id", 0) or not getattr(pptr, "assets_file", None):
            return None
        tobj = pptr.assets_file.objects.get(pptr.path_id)
        td = read_safe(tobj) if tobj else None
        return f"Tex({getattr(td, 'm_Name', '?')} {pptr.assets_file.name}[{pptr.path_id}])"

    # Find Canvas roots
    canvas_gos = []
    for gpid, go in gos.items():
        for cobj in get_comp_objs(go):
            if cobj.type.name == "Canvas":
                canvas_gos.append(gpid)
                break
    out.append(f"Found {len(canvas_gos)} Canvas roots in level2")

    def walk_ui(tpid, depth=0, max_depth=7):
        if depth > max_depth:
            return
        tf = tfs.get(tpid)
        if not tf:
            return
        gpid = getattr(getattr(tf, "m_GameObject", None), "path_id", 0)
        go = gos.get(gpid)
        if not go:
            return
        parts = []
        for cobj in get_comp_objs(go):
            tn = cobj.type.name
            if tn == "MonoBehaviour":
                cd = read_safe(cobj)
                if not cd:
                    continue
                sp = getattr(cd, "m_Sprite", None)
                tex = getattr(cd, "m_Texture", None)
                col = getattr(cd, "m_Color", None)
                txt = getattr(cd, "m_Text", None) or getattr(cd, "m_text", None)
                ss = getattr(cd, "m_SpriteState", None)
                if sp is not None:
                    cstr = f"rgba({col.r:.2f},{col.g:.2f},{col.b:.2f},{col.a:.2f})" if col else ""
                    parts.append(f"Image({resolve_sprite(sp)}, {cstr})")
                elif tex is not None:
                    parts.append(f"RawImage({resolve_tex(tex)})")
                if ss is not None:
                    hi = resolve_sprite(getattr(ss, "m_HighlightedSprite", None))
                    pr = resolve_sprite(getattr(ss, "m_PressedSprite", None))
                    sel = resolve_sprite(getattr(ss, "m_SelectedSprite", None))
                    dis = resolve_sprite(getattr(ss, "m_DisabledSprite", None))
                    parts.append(f"Button(hi={hi}, pr={pr}, sel={sel}, dis={dis})")
                if txt is not None:
                    parts.append(f"Text={str(txt)[:40]!r}")
        if parts or depth <= 2:
            # size from RectTransform
            sd = getattr(tf, "m_SizeDelta", None)
            ap = getattr(tf, "m_AnchoredPosition", None)
            sz = f"pos=({ap.x:.0f},{ap.y:.0f}) sz=({sd.x:.0f}x{sd.y:.0f})" if (sd and ap) else ""
            out.append("  " * depth + f"- {go.m_Name!r}(act={go.m_IsActive}) {sz} :: " + " | ".join(parts))
        for ch in tf_children.get(tpid, []):
            walk_ui(ch, depth + 1, max_depth)

    for cg in canvas_gos:
        tpid = go_to_tf.get(cg)
        if tpid:
            out.append(f"\n[CANVAS {gos[cg].m_Name!r} go={cg}]")
            walk_ui(tpid, 0, 7)

    # Save any extra HUD textures (Pause, StoneLiftIcon, StoneThrowIcon, paused-bg_, Unity UI sprites)
    extra_hud = out_dir / "hud_extra"
    extra_hud.mkdir(parents=True, exist_ok=True)
    for fname in ("resources.assets", "sharedassets2.assets"):
        faf = env.file.files.get(fname)
        if not faf:
            continue
        for pid, obj in faf.objects.items():
            if obj.type.name == "Texture2D":
                d = read_safe(obj)
                if not d:
                    continue
                nl = (d.m_Name or "").lower()
                if any(k in nl for k in ("pause", "stone", "smash", "empty", "tank", "camera", "map", "jump", "run", "talk", "joystick")):
                    try:
                        safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in (d.m_Name or "x"))[:45]
                        d.image.save(extra_hud / f"{fname}_{pid}_{safe}.png")
                    except Exception:
                        pass


def main():
    out_dir = Path("inspect_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    out = []
    env = UnityPy.load("input_data/data.unity3d")
    inspect_lion_mesh_uvs(env, out, out_dir)
    inspect_level2_hud(env, out, out_dir)
    txt = "\n".join(out)
    (out_dir / "uv_hud_inspect.txt").write_text(txt, encoding="utf-8")
    print(f"Wrote uv_hud_inspect.txt ({len(txt)} bytes, {len(out)} lines)")


if __name__ == "__main__":
    main()
