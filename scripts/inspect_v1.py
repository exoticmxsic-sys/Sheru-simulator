#!/usr/bin/env python3
"""Deep capability test: Map Ground/Terrain/Roads/TrafficWaypoints, all Character SkinnedMeshes/UVs/Textures, Lighting/Skybox, and untouched TV/Vehicle/Landmark textures."""

from __future__ import annotations

import struct
from pathlib import Path

from PIL import Image, ImageDraw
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


def read_mesh_info(env, mobj):
    """Read vertex positions + UVs cleanly from streamData or m_VertexData."""
    try:
        md = mobj.read()
        vd = getattr(md, "m_VertexData", None)
        sd = getattr(md, "m_StreamData", None)
        subs = getattr(md, "m_SubMeshes", [])
        if not vd:
            return None
        vcount = int(getattr(vd, "m_VertexCount", 0))
        data = bytes(getattr(vd, "m_DataSize", b"") or b"")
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
            return {"vcount": vcount, "subs": len(subs), "stream": False}

        chans = getattr(vd, "m_Channels", [])
        streams = getattr(vd, "m_Streams", [])
        stride = int(getattr(streams[0], "stride", 0)) if streams else 0
        if stride <= 0:
            fsz = {0: 4, 1: 2, 2: 1, 3: 1, 4: 2, 5: 2, 6: 1, 7: 1, 8: 2, 9: 2, 10: 4, 11: 4}
            stride = max(
                (getattr(c, "offset", 0) + (getattr(c, "dimension", 0) & 0xF) * fsz.get(getattr(c, "format", 0), 4))
                for c in chans
                if (getattr(c, "dimension", 0) & 0xF) > 0 and getattr(c, "stream", 0) == 0
            )
        pos_off = getattr(chans[0], "offset", 0) if chans else 0
        uv_ch = chans[4] if len(chans) > 4 and (getattr(chans[4], "dimension", 0) & 0xF) >= 2 else None
        mn = [1e9, 1e9, 1e9]
        mx = [-1e9, -1e9, -1e9]
        for vi in range(0, vcount, max(1, vcount // 200)):
            if vi * stride + pos_off + 12 <= len(data):
                x, y, z = struct.unpack_from("<fff", data, vi * stride + pos_off)
                if x < mn[0]: mn[0] = x
                if y < mn[1]: mn[1] = y
                if z < mn[2]: mn[2] = z
                if x > mx[0]: mx[0] = x
                if y > mx[1]: mx[1] = y
                if z > mx[2]: mx[2] = z
        uvs = []
        if uv_ch and getattr(uv_ch, "stream", 0) == 0:
            uoff = getattr(uv_ch, "offset", 0)
            ufmt = getattr(uv_ch, "format", 0)
            if ufmt == 0:
                for vi in range(0, vcount, max(1, vcount // 1200)):
                    if vi * stride + uoff + 8 <= len(data):
                        uvs.append(struct.unpack_from("<ff", data, vi * stride + uoff))
            elif ufmt == 1:
                for vi in range(0, vcount, max(1, vcount // 1200)):
                    if vi * stride + uoff + 4 <= len(data):
                        uvs.append(struct.unpack_from("<ee", data, vi * stride + uoff))
        return {"vcount": vcount, "subs": len(subs), "mn": mn, "mx": mx, "uvs": uvs, "stream": True}
    except Exception as e:
        return {"err": str(e)}


def main():
    out_dir = Path("inspect_v1_out")
    char_dir = out_dir / "chars_and_uv"
    extra_dir = out_dir / "extra_textures"
    char_dir.mkdir(parents=True, exist_ok=True)
    extra_dir.mkdir(parents=True, exist_ok=True)
    out = []

    env_d = UnityPy.load("v1_data/data.unity3d")
    sa0 = env_d.file.files.get("sharedassets0.assets")
    env = UnityPy.load("v1_data/datapack.unity3d")
    l1 = env.file.files.get("level1")
    sa1 = env.file.files.get("sharedassets1.assets")

    gos = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name == "GameObject"}
    tfs = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name in ("Transform", "RectTransform")}
    go_to_tf = {getattr(getattr(tf, "m_GameObject", None), "path_id", 0): pid for pid, tf in tfs.items()}
    tf_parent = {pid: getattr(getattr(tf, "m_Father", None), "path_id", 0) for pid, tf in tfs.items() if tf}

    def dump_children(gpid, label, limit=40):
        out.append(f"\n=== {label} (go={gpid}) ===")
        tf = tfs.get(go_to_tf.get(gpid, 0))
        if not tf:
            out.append("  not found")
            return
        for idx, ch in enumerate(getattr(tf, "m_Children", [])[:limit]):
            ctf = tfs.get(getattr(ch, "path_id", 0))
            if not ctf:
                continue
            cgid = getattr(getattr(ctf, "m_GameObject", None), "path_id", 0)
            cgo = gos.get(cgid)
            p = ctf.m_LocalPosition
            comps = [c.type.name for c in get_comp_objs(cgo)]
            extra = ""
            for co in get_comp_objs(cgo):
                if co.type.name == "MeshFilter":
                    mobj = deref_pptr(getattr(read_safe(co), "m_Mesh", None))
                    if mobj:
                        mi = read_mesh_info(env, mobj)
                        extra += f" mesh={mobj.assets_file.name}[{mobj.path_id}](vc={mi.get('vcount') if mi else '?'},mn={mi.get('mn') if mi else '?'})"
                elif co.type.name == "MeshRenderer":
                    sb = getattr(read_safe(co), "m_StaticBatchInfo", None)
                    if sb:
                        extra += f" sb=({getattr(sb,'firstSubMesh',0)},{getattr(sb,'subMeshCount',0)})"
                elif co.type.name == "Terrain":
                    td = deref_pptr(getattr(read_safe(co), "m_TerrainData", None))
                    extra += f" TERRAIN({getattr(read_safe(td),'m_Name','?')})"
            out.append(f"  [{idx}] go={cgid} {getattr(cgo,'m_Name','?')!r} act={getattr(cgo,'m_IsActive',None)} pos=({p.x:.1f},{p.y:.1f},{p.z:.1f}) comps={comps}{extra}")

    # 1. Ground, Water, Fences & buildings, Roads sample, Traffic, NPC Spawners, Minimap Places
    for gid, lbl, lim in [
        (12312, "MAP GROUND", 40),
        (12304, "MAP WATER", 20),
        (12310, "MAP FENCES & BUILDINGS", 40),
        (12305, "ROADS AND RAIL (first 25)", 25),
        (3995, "MINIMAP PLACES", 35),
        (16738, "AI CAR SPAWN TRAFFIC", 20),
        (12558, "NPC MANAGER NEW", 20),
        (7426, "CUSTOM NPC SPAWNER", 25),
        (9252, "MOD NPC SPAWNER", 25),
        (4464, "CUSTOM NPC TEMPLATES", 25),
        (10858, "MAP AI", 25),
        (8972, "TRAIN RAIL PATH", 20),
    ]:
        dump_children(gid, lbl, lim)

    # Check if ANY TerrainData object exists in level1 or sa1
    out.append("\n=== TERRAIN / SKYBOX / DIRECTIONAL LIGHT ===")
    for afn, af in [("level1", l1), ("sa1", sa1)]:
        for pid, o in af.objects.items():
            if o.type.name in ("TerrainData", "Terrain", "RenderSettings", "Light"):
                d = read_safe(o)
                if o.type.name == "Light":
                    gpid = getattr(getattr(d, "m_GameObject", None), "path_id", 0)
                    c = getattr(d, "m_Color", None)
                    cs = f"rgba({c.r:.2f},{c.g:.2f},{c.b:.2f},{c.a:.2f})" if c else ""
                    out.append(f"  {afn}[{pid}] Light go={gpid}({getattr(gos.get(gpid),'m_Name','?')}) col={cs} int={getattr(d,'m_Intensity',None)}")
                elif o.type.name == "RenderSettings":
                    sky = deref_pptr(getattr(d, "m_SkyboxMaterial", None))
                    sd = read_safe(sky) if sky else None
                    out.append(f"  {afn}[{pid}] RenderSettings skybox={getattr(sd,'m_Name',None)!r} ambientMode={getattr(d,'m_AmbientMode',None)} fog={getattr(d,'m_Fog',None)}")
                else:
                    out.append(f"  {afn}[{pid}] {o.type.name} {getattr(d,'m_Name',None)!r}")

    # 2. All SkinnedMeshRenderer characters & their Material -> Texture2D + UV overlay PNGs
    out.append("\n=== CHARACTER SKINNED MESHES, MATERIALS & TEXTURES ===")
    saved_tex = set()
    for pid, o in l1.objects.items():
        if o.type.name != "SkinnedMeshRenderer":
            continue
        d = read_safe(o)
        if not d:
            continue
        gpid = getattr(getattr(d, "m_GameObject", None), "path_id", 0)
        go = gos.get(gpid)
        gname = getattr(go, "m_Name", "?")
        mobj = deref_pptr(getattr(d, "m_Mesh", None))
        mi = read_mesh_info(env, mobj) if mobj else None
        mats_info = []
        for mp in getattr(d, "m_Materials", []):
            mo = deref_pptr(mp)
            md = read_safe(mo) if mo else None
            if not md:
                continue
            texs = []
            se = getattr(md, "m_SavedProperties", None)
            if se:
                for k, v in getattr(se, "m_TexEnvs", []):
                    to = deref_pptr(getattr(v, "m_Texture", None))
                    td = read_safe(to) if to else None
                    if td and td.type.name == "Texture2D" or (to and td):
                        tname = getattr(td, "m_Name", "?")
                        afname = to.assets_file.name
                        texs.append(f"{k}:{tname}({afname}[{to.path_id}],{getattr(td,'m_Width',0)}x{getattr(td,'m_Height',0)})")
                        if to.path_id not in saved_tex and getattr(td, "m_Width", 0) >= 64:
                            saved_tex.add(to.path_id)
                            try:
                                im = td.image.convert("RGBA")
                                safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in tname)[:35]
                                im.save(char_dir / f"{afname}_{to.path_id}_{safe}.png")
                                # Also save UV dots preview if UVs available
                                if mi and mi.get("uvs"):
                                    ov = im.copy()
                                    dr = ImageDraw.Draw(ov)
                                    w, h = ov.size
                                    for u, vv in mi["uvs"]:
                                        px = int((u % 1.0) * w)
                                        py = int((1.0 - (vv % 1.0)) * h)
                                        dr.ellipse([px - 1, py - 1, px + 1, py + 1], fill=(0, 255, 128, 220))
                                    ov.save(char_dir / f"UV_{afname}_{to.path_id}_{safe}.png")
                            except Exception:
                                pass
            mats_info.append(f"{md.m_Name!r}{texs[:3]}")
        # Parent name
        tpid = go_to_tf.get(gpid, 0)
        ptf = tfs.get(tf_parent.get(tpid, 0))
        pname = getattr(gos.get(getattr(getattr(ptf, "m_GameObject", None), "path_id", 0)), "m_Name", "") if ptf else ""
        out.append(f"  SMR go={gpid}({pname}/{gname}) mesh={getattr(read_safe(mobj),'m_Name','?') if mobj else '?'}(vc={mi.get('vcount') if mi else '?'},bones={len(getattr(d,'m_Bones',[]))}) mats={mats_info[:2]}")

    # 3. Export extra untouched world/TV/character/UI textures for Build 3 review
    out.append("\n=== OTHER CUSTOMIZABLE TEXTURES (TV / CARS / SHOWROOM / STADIUM / CHARS / BANK / ROAD) ===")
    for afn, af in [("sharedassets0.assets", sa0), ("sharedassets1.assets", sa1)]:
        if not af:
            continue
        for pid, o in af.objects.items():
            if o.type.name != "Texture2D":
                continue
            d = read_safe(o)
            if not d:
                continue
            nl = (d.m_Name or "").lower()
            if any(k in nl for k in ("neelami news", "bankcard", "chhotu", "panda", "tiger", "panther", "wolf", "fox", "elephant", "rhino", "sherni", "suit ", "dress up", "showroom", "stadium", "school_", "road", "jetski", "whats new", "car_", "g_wagon", "gwagon", "rolls")):
                out.append(f"  {afn}[{pid}] {d.m_Width}x{d.m_Height} fmt={d.m_TextureFormat} {d.m_Name!r}")
                if any(k in nl for k in ("suit white gold", "sherni_basecolor", "tiger_basecolor", "black panther", "panda", "chhotu sheru", "chhotu story 3", "bankcard", "neelami news - car", "neelami news - jet", "showroom_surfaces", "stadium_surfaces")):
                    try:
                        im = d.image.convert("RGBA")
                        if max(im.size) > 512:
                            im.thumbnail((512, 512))
                        safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in d.m_Name)[:40]
                        im.save(extra_dir / f"{afn}_{pid}_{safe}.png")
                    except Exception:
                        pass

    (out_dir / "v1_deep_capabilities.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote v1_deep_capabilities.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
