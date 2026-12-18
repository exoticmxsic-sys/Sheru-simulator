#!/usr/bin/env python3
"""Build 6 Pre-Fix Deep Audit v2:
1. Full UI/Canvas/Chat/Talk/Bubble/Subtitle hierarchy in level1 & level0 (fix top-right clipping!)
2. Exact search for SKORAX MOTORS, SALE 70%/25%, SHARAN in level1/sa1/res + export ALL key sa1 textures
3. Inspect Mansion (17041) exact footprint (gate orientation!), HouseCarSpots, Convoy, Car Prefabs
4. Audit City Buildings exact (ext_x, ext_z, cx, cz) & road proximity for collision-free same-size swaps
5. Inspect level0 (data.unity3d) Opening/Splash UI + list ALL AudioClips across sa0/sa1/res
"""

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


def main():
    out_dir = Path("inspect_v1_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    tex_dir = out_dir / "b6_textures"
    tex_dir.mkdir(parents=True, exist_ok=True)
    out = []

    # --- 1. DATA.UNITY3D (level0 Opening/Splash + sa0 AudioClips/Textures) ---
    env_d = UnityPy.load("v1_data/data.unity3d")
    out.append(f"=== DATA.UNITY3D FILES: {list(env_d.file.files.keys())} ===")
    for fname in ("globalgamemanagers.assets", "sharedassets0.assets", "level0"):
        sf = env_d.file.files.get(fname)
        if not sf or not hasattr(sf, "objects"):
            continue
        out.append(f"\n--- [{fname}] ---")
        if fname in ("globalgamemanagers.assets", "sharedassets0.assets"):
            for pid, o in sf.objects.items():
                if o.type.name == "Texture2D":
                    d = read_safe(o)
                    if d and (d.m_Width >= 64 or d.m_Height >= 64):
                        out.append(f"  TEX[{pid}] {d.m_Width}x{d.m_Height} '{d.m_Name}'")
                elif o.type.name == "AudioClip":
                    d = read_safe(o)
                    if d:
                        out.append(f"  CLIP[{pid}] '{d.m_Name}' len={getattr(d,'m_Length',0):.2f}s")
        else:
            gos = {pid: read_safe(o) for pid, o in sf.objects.items() if o.type.name == "GameObject"}
            tfs = {pid: read_safe(o) for pid, o in sf.objects.items() if o.type.name in ("Transform", "RectTransform")}
            g2t, tp = {}, {}
            for pid, td in tfs.items():
                if not td: continue
                gp = getattr(getattr(td, "m_GameObject", None), "path_id", 0)
                if gp: g2t[gp] = pid
                tp[pid] = getattr(getattr(td, "m_Father", None), "path_id", 0)
            def l0_path(gid):
                parts, cur, seen = [], g2t.get(gid, 0), set()
                while cur and cur in tfs and cur not in seen:
                    seen.add(cur)
                    g = getattr(getattr(tfs[cur], "m_GameObject", None), "path_id", 0)
                    if g in gos: parts.append(gos[g].m_Name)
                    cur = tp.get(cur, 0)
                return "/".join(reversed(parts))
            for gid, g in gos.items():
                if not g: continue
                rt_s = ""
                tfo = sf.objects.get(g2t.get(gid, 0))
                if tfo and tfo.type.name == "RectTransform":
                    rt = tfo.read_typetree()
                    rt_s = f"amin=({rt['m_AnchorMin']['x']:.2f},{rt['m_AnchorMin']['y']:.2f}) amax=({rt['m_AnchorMax']['x']:.2f},{rt['m_AnchorMax']['y']:.2f}) apos=({rt['m_AnchoredPosition']['x']:.1f},{rt['m_AnchoredPosition']['y']:.1f}) sz=({rt['m_SizeDelta']['x']:.1f},{rt['m_SizeDelta']['y']:.1f}) scl=({rt['m_LocalScale']['x']:.2f},{rt['m_LocalScale']['y']:.2f})"
                out.append(f"  L0 go={gid} act={g.m_IsActive} '{l0_path(gid)}' {rt_s}")

    # --- 2. DATAPACK.UNITY3D ---
    env = UnityPy.load("v1_data/datapack.unity3d")
    sa1 = env.file.files.get("sharedassets1.assets")
    res = env.file.files.get("resources.assets")
    l1 = env.file.files.get("level1")

    # 2a. ALL sa1 Texture2Ds >=128px + export likely signs/buildings/shops/showrooms/posters
    out.append("\n=== SA1 TEXTURES (>=128px) ===")
    for pid, o in sa1.objects.items():
        if o.type.name == "Texture2D":
            d = read_safe(o)
            if not d: continue
            nm = d.m_Name or ""
            nl = nm.lower()
            if d.m_Width >= 128 or d.m_Height >= 128 or any(k in nl for k in ("chat", "talk", "bubble", "sign", "poster", "board", "skorax", "sharan", "motor", "sale")):
                out.append(f"  sa1[{pid}] {d.m_Width}x{d.m_Height} '{nm}'")
                if any(k in nl for k in (
                    "building", "city", "classic", "town", "colour", "house",
                    "showroom", "motor", "skorax", "petrol", "pump", "mall", "shop", "store",
                    "sign", "poster", "board", "banner", "billboard", "glass", "neon",
                    "chat", "talk", "bubble", "dialog", "sharan", "saran", "mall", "facade"
                )) and not any(k in nl for k in ("normal", "rough", "metal", "ao", "mask", "height", "bump")):
                    try:
                        d.image.save(tex_dir / f"sa1_{pid}_{nm.replace('/', '_')}.png")
                    except Exception:
                        pass

    # 2b. Search ALL objects in l1, sa1, res for SKORAX, SALE, SHARAN, MOTOR
    out.append("\n=== RAW STRING SEARCH (skorax / sharan / sale 70 / motors / chat bubble) ===")
    pats = [b"skorax", b"SKORAX", b"Skorax", b"sharan", b"SHARAN", b"Sharan", b"SALE 70", b"Sale 70", b"70%"]
    for lbl, sf in [("l1", l1), ("sa1", sa1), ("res", res)]:
        hits = []
        for pid, o in sf.objects.items():
            if o.type.name not in ("GameObject", "MonoBehaviour", "Material", "MeshRenderer", "Mesh"):
                continue
            try:
                raw = o.get_raw_data()
            except Exception:
                continue
            for p in pats:
                if p.lower() in raw.lower():
                    d = read_safe(o)
                    nm = getattr(d, "m_Name", "") if d else ""
                    txt = ""
                    if o.type.name == "MonoBehaviour":
                        try:
                            tt = o.read_typetree()
                            txt = str({k: v for k, v in tt.items() if isinstance(v, (str, int, float, bool))})[:220]
                        except Exception:
                            txt = re.findall(rb"[ -~]{4,40}", raw)[:6]
                    hits.append(f"  [{lbl}] {o.type.name}[{pid}] name='{nm}' pat={p!r} info={txt}")
                    break
        out.extend(hits[:60])

    # 2c. Full level1 UI hierarchy under UI / Canvas / Neelami / Mobile / Chat
    gos = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name == "GameObject"}
    tfs = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name in ("Transform", "RectTransform")}
    g2t, tp = {}, {}
    for pid, td in tfs.items():
        if not td: continue
        gp = getattr(getattr(td, "m_GameObject", None), "path_id", 0)
        if gp: g2t[gp] = pid
        tp[pid] = getattr(getattr(td, "m_Father", None), "path_id", 0)

    def path_of(gid):
        parts, cur, seen = [], g2t.get(gid, 0), set()
        while cur and cur in tfs and cur not in seen:
            seen.add(cur)
            g = getattr(getattr(tfs[cur], "m_GameObject", None), "path_id", 0)
            if g in gos: parts.append(gos[g].m_Name)
            cur = tp.get(cur, 0)
        return "/".join(reversed(parts))

    out.append("\n=== FULL UI HIERARCHY (all GOs under UI/ or with RectTransform near top/right or Talk/Chat/Bubble/TMP) ===")
    ui_lines = []
    for gid, g in gos.items():
        if not g: continue
        p = path_of(gid)
        pl = p.lower()
        tfo = l1.objects.get(g2t.get(gid, 0))
        is_rt = bool(tfo and tfo.type.name == "RectTransform")
        if not (p.startswith("UI/") or p == "UI" or any(k in pl for k in ("chat", "talk", "bubble", "subtit", "dialog", "speech", "caption", "convo", "message", "speaker", "overlay"))):
            continue
        comps = []
        mb_sample = ""
        for cp in g.m_Component:
            co = l1.objects.get(cp.component.path_id)
            if not co: continue
            comps.append(co.type.name)
            if co.type.name == "MonoBehaviour":
                try:
                    raw = co.get_raw_data()
                    if len(raw) < 4096:
                        strs = [s.decode("ascii", "ignore") for s in re.findall(rb"[A-Za-z0-9_ .,!?'\":-]{3,50}", raw)]
                        if any(k in " ".join(strs).lower() for k in ("chat", "talk", "bubble", "sheru", "sahaj", "sherni", "text", "tmp", "sprite")):
                            mb_sample += " MB[" + ",".join(strs[:5]) + "]"
                except Exception:
                    pass
        rt_s = ""
        if is_rt:
            rt = tfo.read_typetree()
            rt_s = (
                f"amin=({rt['m_AnchorMin']['x']:.2f},{rt['m_AnchorMin']['y']:.2f}) "
                f"amax=({rt['m_AnchorMax']['x']:.2f},{rt['m_AnchorMax']['y']:.2f}) "
                f"apos=({rt['m_AnchoredPosition']['x']:.1f},{rt['m_AnchoredPosition']['y']:.1f}) "
                f"sz=({rt['m_SizeDelta']['x']:.1f},{rt['m_SizeDelta']['y']:.1f}) "
                f"piv=({rt['m_Pivot']['x']:.2f},{rt['m_Pivot']['y']:.2f}) "
                f"scl=({rt['m_LocalScale']['x']:.2f},{rt['m_LocalScale']['y']:.2f})"
            )
        ui_lines.append((p, f"  go={gid} act={g.m_IsActive} '{p}' comps={comps} {rt_s}{mb_sample}"))
    ui_lines.sort(key=lambda x: x[0])
    for _, ln in ui_lines[:220]:
        out.append(ln)

    # Also find MonoBehaviours referencing Sprite pid for Chat/Talk Strip in sa1 or l1!
    out.append("\n=== SPRITES / MONOBEHAVIOURS REFERENCING CHAT / TALK / BUBBLE SPRITES ===")
    talk_sprite_pids = []
    for pid, o in sa1.objects.items():
        if o.type.name == "Sprite":
            d = read_safe(o)
            if d and any(k in (d.m_Name or "").lower() for k in ("chat", "talk", "bubble", "strip", "badge")):
                talk_sprite_pids.append((pid, d.m_Name))
    out.append(f"  sa1 Talk/Chat Sprites: {talk_sprite_pids}")
    for pid, o in l1.objects.items():
        if o.type.name == "MonoBehaviour":
            raw = o.get_raw_data()
            for spid, snm in talk_sprite_pids:
                if struct.pack("<q", spid) in raw:
                    tt_go = 0
                    try:
                        tt = o.read_typetree()
                        tt_go = tt.get("m_GameObject", {}).get("m_PathID", 0)
                    except Exception:
                        pass
                    out.append(f"  l1 MB[{pid}] refs sa1 Sprite[{spid}] '{snm}' -> go={tt_go} path='{path_of(tt_go)}'")

    # --- 3. Mansion (17041) Exact Bounds + Gate Orientation + Car Spots + Convoy ---
    out.append("\n=== MANSION (17041) FOOTPRINT, CHILDREN & VEHICLE SPOTS ===")
    watch_keys = ("housecarspot", "homebike", "chhotu royal", "convoy", "show suv", "parked", "mansion/gate", "mansion/garag", "mansion/car", "sheru bhai mansion")
    for gid, g in gos.items():
        if not g: continue
        p = path_of(gid)
        pl = p.lower()
        if any(k in pl for k in watch_keys) or gid in (17041, 2947, 8352, 12484, 1062, 5124, 9627, 14026, 14027, 14028, 14029, 14030, 14031):
            tfo = l1.objects.get(g2t.get(gid, 0))
            pos_s = ""
            if tfo:
                tt = tfo.read_typetree()
                lp = tt.get("m_LocalPosition", {})
                lr = tt.get("m_LocalRotation", {})
                pos_s = f"lp=({lp.get('x',0):.2f},{lp.get('y',0):.2f},{lp.get('z',0):.2f}) rot=({lr.get('x',0):.2f},{lr.get('y',0):.2f},{lr.get('z',0):.2f},{lr.get('w',1):.2f})"
            if p.count("/") <= 3 or gid in (2947, 8352, 12484, 1062, 5124, 14026):
                out.append(f"  go={gid} act={g.m_IsActive} '{p}' {pos_s}")
                for cp in g.m_Component:
                    co = l1.objects.get(cp.component.path_id)
                    if co and co.type.name == "MonoBehaviour":
                        try:
                            tt = co.read_typetree()
                            small = {k: v for k, v in tt.items() if k not in ("m_GameObject", "m_Script", "m_Enabled")}
                            out.append(f"    MB[{co.path_id}] {str(small)[:200]}")
                        except Exception:
                            raw = co.get_raw_data()
                            strs = [s.decode("ascii", "ignore") for s in re.findall(rb"[A-Za-z0-9_ .:/-]{4,50}", raw)]
                            out.append(f"    MB_RAW[{co.path_id}] len={len(raw)} strs={strs[:8]}")

    # Compute exact Mansion static batch bounds relative to (1062.80, 4.47, -12.78)
    ress = env.file.files.get("level1.resS")
    ress.Position = 0
    rb = ress.read_bytes(ress.Length)

    def get_go_world_bounds(target_prefixes):
        xs, ys, zs = [], [], []
        gate_xs, gate_zs = [], []
        m_cache = {}
        for pid, o in l1.objects.items():
            if o.type.name != "MeshRenderer": continue
            mrt = o.read_typetree()
            gpid = mrt.get("m_GameObject", {}).get("m_PathID", 0)
            p = path_of(gpid)
            if not any(p.startswith(px) for px in target_prefixes):
                continue
            sb = mrt.get("m_StaticBatchInfo", {})
            if sb.get("subMeshCount", 0) <= 0:
                continue
            mpid = 0
            for cp in gos[gpid].m_Component:
                co = l1.objects.get(cp.component.path_id)
                if co and co.type.name == "MeshFilter":
                    mp = co.read_typetree().get("m_Mesh", {})
                    if mp.get("m_FileID") == 0:
                        mpid = mp.get("m_PathID", 0)
            if not mpid or mpid not in l1.objects: continue
            if mpid not in m_cache:
                mtt = l1.objects[mpid].read_typetree()
                vc = mtt["m_VertexData"]["m_VertexCount"]
                sd = mtt["m_StreamData"]
                m_cache[mpid] = (sd["offset"], sd["size"] // vc, mtt["m_SubMeshes"])
            off0, stride, subs = m_cache[mpid]
            for si in range(sb["firstSubMesh"], sb["firstSubMesh"] + sb["subMeshCount"]):
                fv, cnt = subs[si]["firstVertex"], subs[si]["vertexCount"]
                for vi in range(fv, fv + cnt, max(1, cnt // 25)):
                    vx, vy, vz = struct.unpack_from("<fff", rb, off0 + vi * stride)
                    xs.append(vx); ys.append(vy); zs.append(vz)
                    if "gate" in p.lower():
                        gate_xs.append(vx); gate_zs.append(vz)
        return xs, ys, zs, gate_xs, gate_zs

    mxs, mys, mzs, gxs, gzs = get_go_world_bounds(("Sheru Bhai Mansion",))
    if mxs:
        out.append(
            f"Mansion Orig World Bounds: X=[{min(mxs):.2f},{max(mxs):.2f}] (w={max(mxs)-min(mxs):.2f}) "
            f"Y=[{min(mys):.2f},{max(mys):.2f}] Z=[{min(mzs):.2f},{max(mzs):.2f}] (d={max(mzs)-min(mzs):.2f}) "
            f"center=({(min(mxs)+max(mxs))/2:.2f}, {(min(mzs)+max(mzs))/2:.2f})"
        )
    if gxs:
        out.append(f"Mansion Gate Bounds: X=[{min(gxs):.2f},{max(gxs):.2f}] Z=[{min(gzs):.2f},{max(gzs):.2f}]")

    # --- 4. Exact City Buildings List (sorted by footprint size for collision-free matching) ---
    road_pts = []
    for mpid in (12, 26, 23):
        tt = l1.objects[mpid].read_typetree()
        stride = tt["m_StreamData"]["size"] // tt["m_VertexData"]["m_VertexCount"]
        off0, subs = tt["m_StreamData"]["offset"], tt["m_SubMeshes"]
        for pid, o in l1.objects.items():
            if o.type.name != "MeshRenderer": continue
            mrt = o.read_typetree()
            gpid = mrt.get("m_GameObject", {}).get("m_PathID", 0)
            go = gos.get(gpid)
            if not go or not any(k in go.m_Name for k in ("Road", "XING", "R1 ", "DRB_", "Median", "E1 ", "E2 ")):
                continue
            m_ok = any(l1.objects.get(cp.component.path_id).type.name == "MeshFilter" and l1.objects.get(cp.component.path_id).read_typetree().get("m_Mesh", {}).get("m_PathID") == mpid for cp in go.m_Component if l1.objects.get(cp.component.path_id))
            if not m_ok: continue
            sb = mrt.get("m_StaticBatchInfo", {})
            for si in range(sb.get("firstSubMesh", 0), sb.get("firstSubMesh", 0) + sb.get("subMeshCount", 0)):
                fv, cnt = subs[si]["firstVertex"], subs[si]["vertexCount"]
                for vi in range(fv, fv + cnt, max(1, cnt // 30)):
                    vx, vy, vz = struct.unpack_from("<fff", rb, off0 + vi * stride)
                    road_pts.append((vx, vz))

    out.append("\n=== MESH[14] & MESH[10] CITY BUILDINGS EXACT SIZES ===")
    blds = []
    for mpid in (14, 10):
        tt = l1.objects[mpid].read_typetree()
        stride = tt["m_StreamData"]["size"] // tt["m_VertexData"]["m_VertexCount"]
        off0, subs = tt["m_StreamData"]["offset"], tt["m_SubMeshes"]
        for pid, o in l1.objects.items():
            if o.type.name != "MeshRenderer": continue
            mrt = o.read_typetree()
            gpid = mrt.get("m_GameObject", {}).get("m_PathID", 0)
            go = gos.get(gpid)
            if not go: continue
            m_ok = any(l1.objects.get(cp.component.path_id).type.name == "MeshFilter" and l1.objects.get(cp.component.path_id).read_typetree().get("m_Mesh", {}).get("m_PathID") == mpid for cp in go.m_Component if l1.objects.get(cp.component.path_id))
            if not m_ok: continue
            sb = mrt.get("m_StaticBatchInfo", {})
            xs, ys, zs = [], [], []
            for si in range(sb.get("firstSubMesh", 0), sb.get("firstSubMesh", 0) + sb.get("subMeshCount", 0)):
                fv, cnt = subs[si]["firstVertex"], subs[si]["vertexCount"]
                for vi in range(fv, fv + cnt, max(1, cnt // 20)):
                    vx, vy, vz = struct.unpack_from("<fff", rb, off0 + vi * stride)
                    xs.append(vx); ys.append(vy); zs.append(vz)
            if xs:
                wx, wz, hy = max(xs) - min(xs), max(zs) - min(zs), max(ys) - min(ys)
                cx, cz = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
                # Compute min distance to nearest road vertex
                md_road = min(((rx - cx) ** 2 + (rz - cz) ** 2) ** 0.5 for rx, rz in road_pts if abs(rx - cx) < 120 and abs(rz - cz) < 120) if road_pts else 999
                blds.append((mpid, wx * wz, gpid, go.m_Name, wx, wz, hy, cx, min(ys), cz, md_road))
    blds.sort(key=lambda b: (b[0], -b[1]))
    for b in blds:
        out.append(f"  mesh={b[0]} go={b[2]:5d} '{b[3][:35]:35s}' w={b[4]:5.1f}x{b[5]:5.1f} h={b[6]:5.1f} c=({b[7]:7.1f}, y={b[8]:5.2f}, {b[9]:7.1f}) roadDist={b[10]:4.1f}")

    # --- 5. Candidate Mansion Plots Check (exact box vs road_pts) ---
    # Mansion offset from root (1062.80, -12.78): calculate exact relative bounds!
    if mxs:
        rel_x0, rel_x1 = min(mxs) - 1062.80, max(mxs) - 1062.80
        rel_z0, rel_z1 = min(mzs) - (-12.78), max(mzs) - (-12.78)
        out.append(f"\nMansion Rel Bounds from root: dx=[{rel_x0:.1f},{rel_x1:.1f}] dz=[{rel_z0:.1f},{rel_z1:.1f}]")
        out.append("=== CHECKING MANSION PLOTS AT TEST ROOTS (0-deg) ===")
        for tx, ty, tz in [(400, 11.25, -120), (360, 11.25, -120), (440, 11.68, -240), (400, 11.25, -240), (320, 11.25, -120), (740, 6.45, 145)]:
            bx0, bx1 = tx + rel_x0 - 4, tx + rel_x1 + 4
            bz0, bz1 = tz + rel_z0 - 4, tz + rel_z1 + 4
            hits = [(rx, rz) for rx, rz in road_pts if bx0 <= rx <= bx1 and bz0 <= rz <= bz1]
            # Find nearest roads N/S/E/W
            near_r = [((rx - tx) ** 2 + (rz - tz) ** 2, rx, rz) for rx, rz in road_pts if abs(rx - tx) < 160 and abs(rz - tz) < 160]
            near_r.sort()
            nr_s = f"nearest_road=({near_r[0][1]:.1f},{near_r[0][2]:.1f}) d={near_r[0][0]**0.5:.1f}" if near_r else "none"
            out.append(f"  Root=({tx},{ty},{tz}) box=[{bx0:.0f}..{bx1:.0f}]x[{bz0:.0f}..{bz1:.0f}] road_hits={len(hits)} {nr_s}")

    # --- 6. ALL AudioClips in sa1 & resources.assets ---
    out.append("\n=== ALL AUDIOCLIPS IN SA1 & RESOURCES.ASSETS ===")
    for lbl, sf in [("sa1", sa1), ("res", res)]:
        for pid, o in sf.objects.items():
            if o.type.name == "AudioClip":
                d = read_safe(o)
                if d:
                    out.append(f"  {lbl}[{pid}] '{d.m_Name}' len={getattr(d,'m_Length',0):.2f}s ch={getattr(d,'m_Channels',0)} hz={getattr(d,'m_Frequency',0)}")

    (out_dir / "b6_audit2.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote b6_audit2.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
