#!/usr/bin/env python3
"""Comprehensive Build 6 Pre-Fix Audit:
1. Find 100% road-free, building-free flat green plots for Sheru Bhai Mansion (96x78m footprint) & all 18 Terraced Houses
2. Audit ALL City Buildings exact (cx, cz, minY, ext_x, ext_z) & check road distances for collision-free same-size swaps
3. Find SKORAX MOTORS texture in sa1 + Building City lower-half SALE windows + Showroom/Petrol textures
4. Inspect ALL Chat/Talk/Dialogue/Subtitle RectTransforms & Car/Convoy/HouseCarSpot configs in level1
5. Inspect ggma + sa0 (data.unity3d) textures/scenes for Opening Screen & Splash + sa0[22] layout
6. List ALL AudioClips in sa0, sa1, and resources.assets (to map ALL Fish Audio clips from both packs!)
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


def main():
    out_dir = Path("inspect_v1_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    tex_dir = out_dir / "b6_textures"
    tex_dir.mkdir(parents=True, exist_ok=True)
    out = []

    # 1. Audit data.unity3d (Opening, Splash, Audio, Suit White Gold)
    env_d = UnityPy.load("v1_data/data.unity3d")
    out.append(f"=== DATA.UNITY3D FILES: {list(env_d.file.files.keys())} ===")
    for fname, sf in env_d.file.files.items():
        if not hasattr(sf, "objects"):
            continue
        texs = []
        clips = []
        gos = []
        for pid, o in sf.objects.items():
            if o.type.name == "Texture2D":
                d = read_safe(o)
                if d:
                    texs.append((pid, d.m_Name, d.m_Width, d.m_Height))
                    if any(k in (d.m_Name or "").lower() for k in ("splash", "logo", "home", "load", "skorax", "suit", "banner", "title", "open", "intro")):
                        try:
                            d.image.save(tex_dir / f"{fname}_{pid}_{d.m_Name.replace('/', '_')}.png")
                        except Exception:
                            pass
            elif o.type.name == "AudioClip":
                d = read_safe(o)
                if d:
                    clips.append((pid, d.m_Name, round(getattr(d, "m_Length", 0), 2)))
            elif o.type.name == "GameObject" and fname != "globalgamemanagers":
                d = read_safe(o)
                if d and any(k in (d.m_Name or "").lower() for k in ("splash", "intro", "logo", "open", "home", "title", "chat", "talk", "dialog", "bubble", "subtit")):
                    gos.append((pid, d.m_Name, d.m_IsActive))
        if texs or clips or gos:
            out.append(f"  [{fname}] texs={len(texs)} clips={len(clips)} match_gos={gos[:25]}")
            for t in texs:
                if t[2] >= 64 or t[3] >= 64:
                    out.append(f"    TEX {t}")
            for c in clips:
                out.append(f"    CLIP {c}")

    # 2. Audit datapack.unity3d (sa1 textures + AudioClips + level1 Roads/Buildings/ChatUI/Vehicles)
    env = UnityPy.load("v1_data/datapack.unity3d")
    sa1 = env.file.files.get("sharedassets1.assets")
    res = env.file.files.get("resources.assets")
    l1 = env.file.files.get("level1")

    out.append("\n=== SA1 SHOWROOM / PETROL / SIGN / CHAT / BILLBOARD TEXTURES ===")
    for pid, o in sa1.objects.items():
        if o.type.name == "Texture2D":
            d = read_safe(o)
            if not d: continue
            nl = (d.m_Name or "").lower()
            if any(k in nl for k in ("showroom", "motor", "skorax", "petrol", "fuel", "sign", "poster", "board", "chat", "talk", "bubble", "dialog", "building city", "splash", "logo")):
                out.append(f"  sa1[{pid}] {d.m_Width}x{d.m_Height} '{d.m_Name}'")
                try:
                    d.image.save(tex_dir / f"sa1_{pid}_{d.m_Name.replace('/', '_')}.png")
                except Exception:
                    pass

    out.append("\n=== ALL AUDIOCLIPS IN SA1 & RESOURCES.ASSETS ===")
    for lbl, sf in [("sa1", sa1), ("res", res)]:
        for pid, o in sf.objects.items():
            if o.type.name == "AudioClip":
                d = read_safe(o)
                if d:
                    out.append(f"  {lbl}[{pid}] '{d.m_Name}' len={getattr(d,'m_Length',0):.2f}s ch={getattr(d,'m_Channels',0)} hz={getattr(d,'m_Frequency',0)}")

    # 3. Inspect level1 Chat / Talk / Dialogue / Subtitle / Story UI RectTransforms + Car/HomeSpots
    gos = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name == "GameObject"}
    tfs = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name in ("Transform", "RectTransform")}
    go_to_tf = {}
    tf_parent = {}
    for pid, td in tfs.items():
        if not td: continue
        gp = getattr(getattr(td, "m_GameObject", None), "path_id", 0)
        if gp: go_to_tf[gp] = pid
        tf_parent[pid] = getattr(getattr(td, "m_Father", None), "path_id", 0)

    def path_of(gid):
        parts = []
        cur = go_to_tf.get(gid, 0)
        seen = set()
        while cur and cur in tfs and cur not in seen:
            seen.add(cur)
            g = getattr(getattr(tfs[cur], "m_GameObject", None), "path_id", 0)
            if g in gos: parts.append(gos[g].m_Name)
            cur = tf_parent.get(cur, 0)
        return "/".join(reversed(parts))

    out.append("\n=== LEVEL1 CHAT / TALK / SUBTITLE / DIALOGUE / CONVERSATION UI ===")
    for gid, g in gos.items():
        if not g: continue
        nl = g.m_Name.lower()
        if any(k in nl for k in ("chat", "talk", "bubble", "subtit", "dialog", "convo", "speech", "story", "prompt", "caption", "speaker")):
            tfp = go_to_tf.get(gid, 0)
            tfo = l1.objects.get(tfp)
            rt_info = ""
            if tfo and tfo.type.name == "RectTransform":
                rt = tfo.read_typetree()
                rt_info = f"amin=({rt['m_AnchorMin']['x']:.2f},{rt['m_AnchorMin']['y']:.2f}) amax=({rt['m_AnchorMax']['x']:.2f},{rt['m_AnchorMax']['y']:.2f}) apos=({rt['m_AnchoredPosition']['x']:.1f},{rt['m_AnchoredPosition']['y']:.1f}) size=({rt['m_SizeDelta']['x']:.1f},{rt['m_SizeDelta']['y']:.1f}) piv=({rt['m_Pivot']['x']:.2f},{rt['m_Pivot']['y']:.2f}) scl=({rt['m_LocalScale']['x']:.2f},{rt['m_LocalScale']['y']:.2f})"
            elif tfo:
                tt = tfo.read_typetree()
                lp = tt.get("m_LocalPosition", {})
                rt_info = f"Transform lp=({lp.get('x',0):.1f},{lp.get('y',0):.1f},{lp.get('z',0):.1f})"
            out.append(f"  go={gid} act={g.m_IsActive} path='{path_of(gid)}' {rt_info}")

    # 4. Scan ALL Road vertices from Mesh[12], [26], [23], [15] + ALL City Building boxes to find 100% road-free plots!
    ress = env.file.files.get("level1.resS")
    ress.Position = 0
    rb = ress.read_bytes(ress.Length)

    road_pts = []  # (x, y, z) from road submeshes
    for mpid in (12, 26, 23):
        mo = l1.objects.get(mpid)
        if not mo: continue
        tt = mo.read_typetree()
        vd = tt["m_VertexData"]
        sd = tt["m_StreamData"]
        stride = sd["size"] // vd["m_VertexCount"]
        off0 = sd["offset"]
        subs = tt["m_SubMeshes"]
        # Collect road & ground submeshes belonging to Road/XING/Rail/R1
        road_subs = set()
        for pid, o in l1.objects.items():
            if o.type.name != "MeshRenderer": continue
            mrt = o.read_typetree()
            gpid = mrt.get("m_GameObject", {}).get("m_PathID", 0)
            go = gos.get(gpid)
            if not go: continue
            nm = go.m_Name
            if any(k in nm for k in ("Road", "XING", "R1 ", "DRB_", "Median", "E1 ", "E2 ")):
                for cp in go.m_Component:
                    co = l1.objects.get(cp.component.path_id)
                    if co and co.type.name == "MeshFilter":
                        mp = co.read_typetree().get("m_Mesh", {})
                        if mp.get("m_FileID") == 0 and mp.get("m_PathID") == mpid:
                            sb = mrt.get("m_StaticBatchInfo", {})
                            for si in range(sb.get("firstSubMesh", 0), sb.get("firstSubMesh", 0) + sb.get("subMeshCount", 0)):
                                road_subs.add(si)
        for si in road_subs:
            fv, cnt = subs[si]["firstVertex"], subs[si]["vertexCount"]
            for vi in range(fv, fv + cnt, max(1, cnt // 40)):
                vx, vy, vz = struct.unpack_from("<fff", rb, off0 + vi * stride)
                road_pts.append((vx, vy, vz))

    # Also collect ground Y pts (all Mesh[12]/[26]) + all building footprints
    ground_pts = []
    for mpid in (12, 26):
        tt = l1.objects[mpid].read_typetree()
        vc = tt["m_VertexData"]["m_VertexCount"]
        sd = tt["m_StreamData"]
        stride = sd["size"] // vc
        off0 = sd["offset"]
        for vi in range(0, vc, 15):
            vx, vy, vz = struct.unpack_from("<fff", rb, off0 + vi * stride)
            if -1200 <= vx <= 1700 and -1200 <= vz <= 1700 and -2 <= vy <= 30:
                ground_pts.append((vx, vy, vz))

    bld_boxes = []
    for mpid in (14, 10, 9, 26):
        tt = l1.objects[mpid].read_typetree()
        vc = tt["m_VertexData"]["m_VertexCount"]
        sd = tt["m_StreamData"]
        stride = sd["size"] // vc
        off0 = sd["offset"]
        subs = tt["m_SubMeshes"]
        for pid, o in l1.objects.items():
            if o.type.name != "MeshRenderer": continue
            mrt = o.read_typetree()
            gpid = mrt.get("m_GameObject", {}).get("m_PathID", 0)
            go = gos.get(gpid)
            if not go: continue
            if not any(k in go.m_Name for k in ("Building", "Parliament", "Factory", "Showroom", "Police", "School", "Stadium", "Beach Club", "New Garage")):
                continue
            m_ok = False
            for cp in go.m_Component:
                co = l1.objects.get(cp.component.path_id)
                if co and co.type.name == "MeshFilter":
                    mp = co.read_typetree().get("m_Mesh", {})
                    if mp.get("m_FileID") == 0 and mp.get("m_PathID") == mpid: m_ok = True
            if not m_ok: continue
            sb = mrt.get("m_StaticBatchInfo", {})
            xs, zs = [], []
            for si in range(sb.get("firstSubMesh", 0), sb.get("firstSubMesh", 0) + sb.get("subMeshCount", 0)):
                fv, cnt = subs[si]["firstVertex"], subs[si]["vertexCount"]
                for vi in range(fv, fv + cnt, max(1, cnt // 15)):
                    vx, vy, vz = struct.unpack_from("<fff", rb, off0 + vi * stride)
                    xs.append(vx); zs.append(vz)
            if xs:
                bld_boxes.append((go.m_Name, min(xs), max(xs), min(zs), max(zs)))

    out.append(f"\n=== ROAD-FREE FLAT CANDIDATE PLOTS FOR NEW MANSION (needs >=95x80m clear) ===")
    out.append(f"Total road sample pts: {len(road_pts)}, building boxes: {len(bld_boxes)}")
    good_plots = []
    for cx in range(-400, 1500, 40):
        for cz in range(-800, 800, 40):
            # Must stay away from roads by 55m box & buildings by 60m & map ocean
            r_near = sum(1 for rx, _, rz in road_pts if abs(rx - cx) < 58 and abs(rz - cz) < 52)
            if r_near > 0:
                continue
            b_near = sum(1 for _, x0, x1, z0, z1 in bld_boxes if not (x1 < cx - 55 or x0 > cx + 55 or z1 < cz - 50 or z0 > cz + 50))
            if b_near > 0:
                continue
            g_near = [gy for gx, gy, gz in ground_pts if abs(gx - cx) < 45 and abs(gz - cz) < 45]
            if len(g_near) < 4:
                continue
            yspan = max(g_near) - min(g_near)
            med_y = sorted(g_near)[len(g_near)//2]
            if yspan <= 1.8 and 1.5 <= med_y <= 15.0:
                # Score closeness to city (600..1150, -500..250)
                dist_city = abs(cx - 880) + abs(cz + 100)
                good_plots.append((dist_city, cx, med_y, cz, yspan, len(g_near)))
    good_plots.sort()
    for p in good_plots[:25]:
        out.append(f"  PLOT dist={p[0]:4.0f} center=({p[1]}, y={p[2]:.2f}, {p[3]}) yspan={p[4]:.2f} groundPts={p[5]}")

    (out_dir / "b6_audit.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote b6_audit.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
