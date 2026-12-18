#!/usr/bin/env python3
"""Build 6 Probe v3 (focused):
1. Pure UI/ hierarchy in level1 + MonoBehaviour m_GameObject + m_Script names for Chat/Talk/Bubble/Subtitle/HUD
2. World/Sheru Bhai Mansion exact bounds + gate bounds + 0/90/180/270 deg checks at clear plots
3. Export ALL remaining sa1/res textures that could contain SKORAX MOTORS or SHARAN or SALE
4. Dump CarSpots / Convoy / Show SUV / Mansion gate children & script names
"""

from __future__ import annotations

import math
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
    tex_dir = out_dir / "b6_tex3"
    tex_dir.mkdir(parents=True, exist_ok=True)
    out = []

    env = UnityPy.load("v1_data/datapack.unity3d")
    sa1 = env.file.files.get("sharedassets1.assets")
    res = env.file.files.get("resources.assets")
    l1 = env.file.files.get("level1")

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

    # MonoScript resolver across l1 externals (not needed if m_ClassName is cached or in raw)
    def mb_go_and_script(mo):
        raw = mo.get_raw_data()
        # Standard MonoBehaviour layout: m_GameObject (fileID i4, pathID i8) -> offset 0..12
        # m_Enabled u1+3pad -> 12..16; m_Script (fileID i4, pathID i8) -> 16..28
        gpid = struct.unpack_from("<q", raw, 4)[0] if len(raw) >= 28 else 0
        sfid, spid = struct.unpack_from("<iq", raw, 16) if len(raw) >= 28 else (0, 0)
        return gpid, sfid, spid

    # --- 1. Pure UI/ hierarchy in level1 (NO Convoy noise!) ---
    out.append("=== LEVEL1 PURE UI/ & CHAT/TALK/SUBTITLE/DIALOGUE HIERARCHY ===")
    ui_lines = []
    for gid, g in gos.items():
        if not g: continue
        p = path_of(gid)
        pl = p.lower()
        if "convoy/" in pl:
            continue
        is_ui = (p == "UI" or p.startswith("UI/") or "canvas" in pl or "hud" in pl or any(k in pl for k in ("chat", "talk", "bubble", "subtit", "dialog", "caption", "convo", "speech", "story")))
        if not is_ui:
            continue
        # Skip deep furniture/button leaves unless talk/chat/bubble/text/panel
        depth = p.count("/")
        if depth > 4 and not any(k in pl for k in ("chat", "talk", "bubble", "subtit", "dialog", "caption", "convo", "speech", "story", "text", "tmp", "label", "panel", "box", "name")):
            continue
        tfo = l1.objects.get(g2t.get(gid, 0))
        rt_s = ""
        if tfo and tfo.type.name == "RectTransform":
            rt = tfo.read_typetree()
            rt_s = (
                f"amin=({rt['m_AnchorMin']['x']:.2f},{rt['m_AnchorMin']['y']:.2f}) "
                f"amax=({rt['m_AnchorMax']['x']:.2f},{rt['m_AnchorMax']['y']:.2f}) "
                f"apos=({rt['m_AnchoredPosition']['x']:.1f},{rt['m_AnchoredPosition']['y']:.1f}) "
                f"sz=({rt['m_SizeDelta']['x']:.1f},{rt['m_SizeDelta']['y']:.1f}) "
                f"piv=({rt['m_Pivot']['x']:.2f},{rt['m_Pivot']['y']:.2f}) "
                f"scl=({rt['m_LocalScale']['x']:.2f},{rt['m_LocalScale']['y']:.2f})"
            )
        ui_lines.append((p, f"  go={gid} act={g.m_IsActive} '{p}' {rt_s}"))
    ui_lines.sort(key=lambda x: x[0])
    out.extend(x[1] for x in ui_lines[:450])

    # Resolve Chat / Talk Sprite refs using binary MonoBehaviour header
    out.append("\n=== RESOLVED OBJECTS USING CHAT / TALK SPRITES (2128, 2200, 2251, 1964) ===")
    for spid, snm in [(1964, "Talk Badge"), (2128, "Chat"), (2200, "Talk Strip"), (2251, "Talk Strip Soft")]:
        needle = struct.pack("<iq", 2, spid)  # try any fileID + spid
        for pid, o in l1.objects.items():
            if o.type.name != "MonoBehaviour": continue
            raw = o.get_raw_data()
            if struct.pack("<q", spid) in raw:
                gpid, sfid, scpid = mb_go_and_script(o)
                out.append(f"  Sprite[{spid}] '{snm}' used in MB[{pid}] go={gpid} path='{path_of(gpid)}' script=({sfid},{scpid}) len={len(raw)}")

    # --- 2. Export ALL remaining textures in sa1 & res >= 256px (excluding tyres/vehicle thumbs/trees/ground) ---
    out.append("\n=== RES TEXTURES (>=256px) + REMAINING SA1 SIGN/BUILDING/BRAND TEXTURES ===")
    skip_kw = ("tyre", "trees_", "blood", "smoke", "trail", "water_tex", "hud_v3_tex", "livery_tex", "npc ", "phone_ui_tex", "dress up", "gun skin", "fire pods")
    for lbl, sf in [("sa1", sa1), ("res", res)]:
        for pid, o in sf.objects.items():
            if o.type.name != "Texture2D": continue
            d = read_safe(o)
            if not d: continue
            nm = d.m_Name or ""
            nl = nm.lower()
            if d.m_Width >= 256 or d.m_Height >= 256 or any(k in nl for k in ("motor", "skorax", "sharan", "sign", "poster", "board", "banner", "logo", "atlas", "showroom", "facade", "shop", "market", "store", "home")):
                if lbl == "res":
                    out.append(f"  res[{pid}] {d.m_Width}x{d.m_Height} '{nm}'")
                if any(s in nl for s in skip_kw):
                    continue
                if any(k in nl for k in (
                    "texture_", "atlas", "gt5_tex", "airport", "beach", "houses", "Facade".lower(),
                    "showroom", "motor", "skorax", "sharan", "saran", "market", "store", "shop",
                    "sign", "poster", "board", "banner", "billboard", "home", "bank", "clad", "wall", "interior", "police", "school", "stadium"
                )):
                    if not any(b in nl for b in ("normal", "rough", "metal", "smooth", "mask", "ao")):
                        try:
                            d.image.save(tex_dir / f"{lbl}_{pid}_{nm.replace('/', '_')}.png")
                        except Exception:
                            pass

    # --- 3. World/Sheru Bhai Mansion exact bounds + Gate bounds + Clear Plots ---
    ress = env.file.files.get("level1.resS")
    ress.Position = 0
    rb = ress.read_bytes(ress.Length)

    m_cache = {}
    mxs, mys, mzs, gxs, gzs = [], [], [], [], []
    # Also find nearest submeshes/parts of World/Sheru Bhai Mansion
    part_boxes = {}
    for pid, o in l1.objects.items():
        if o.type.name != "MeshRenderer": continue
        mrt = o.read_typetree()
        gpid = mrt.get("m_GameObject", {}).get("m_PathID", 0)
        p = path_of(gpid)
        if not p.startswith("World/Sheru Bhai Mansion"): continue
        sb = mrt.get("m_StaticBatchInfo", {})
        if sb.get("subMeshCount", 0) <= 0: continue
        mpid = 0
        for cp in gos[gpid].m_Component:
            co = l1.objects.get(cp.component.path_id)
            if co and co.type.name == "MeshFilter":
                mp = co.read_typetree().get("m_Mesh", {})
                if mp.get("m_FileID") == 0: mpid = mp.get("m_PathID", 0)
        if not mpid or mpid not in l1.objects: continue
        if mpid not in m_cache:
            mtt = l1.objects[mpid].read_typetree()
            vc = mtt["m_VertexData"]["m_VertexCount"]
            sd = mtt["m_StreamData"]
            m_cache[mpid] = (sd["offset"], sd["size"] // vc, mtt["m_SubMeshes"])
        off0, stride, subs = m_cache[mpid]
        pxs, pys, pzs = [], [], []
        for si in range(sb["firstSubMesh"], sb["firstSubMesh"] + sb["subMeshCount"]):
            fv, cnt = subs[si]["firstVertex"], subs[si]["vertexCount"]
            for vi in range(fv, fv + cnt, max(1, cnt // 20)):
                vx, vy, vz = struct.unpack_from("<fff", rb, off0 + vi * stride)
                mxs.append(vx); mys.append(vy); mzs.append(vz)
                pxs.append(vx); pys.append(vy); pzs.append(vz)
                if "gate" in p.lower() or "entrance" in p.lower() or "portico" in p.lower():
                    gxs.append(vx); gzs.append(vz)
        top_part = p.split("/")[2] if p.count("/") >= 2 else p
        pb = part_boxes.setdefault(top_part, [1e9, -1e9, 1e9, -1e9])
        if pxs:
            pb[0] = min(pb[0], min(pxs)); pb[1] = max(pb[1], max(pxs))
            pb[2] = min(pb[2], min(pzs)); pb[3] = max(pb[3], max(pzs))

    out.append("\n=== WORLD/SHERU BHAI MANSION EXACT BOUNDS ===")
    if mxs:
        out.append(f"Total static bounds: X=[{min(mxs):.2f},{max(mxs):.2f}] (w={max(mxs)-min(mxs):.2f}) Y=[{min(mys):.2f},{max(mys):.2f}] Z=[{min(mzs):.2f},{max(mzs):.2f}] (d={max(mzs)-min(mzs):.2f})")
        out.append(f"Relative to root (1062.80, 4.47, -12.78): dX=[{min(mxs)-1062.80:.2f},{max(mxs)-1062.80:.2f}] dZ=[{min(mzs)+12.78:.2f},{max(mzs)+12.78:.2f}]")
        if gxs:
            out.append(f"Gate/Entrance static bounds: X=[{min(gxs):.2f},{max(gxs):.2f}] Z=[{min(gzs):.2f},{max(gzs):.2f}]")
        for nm, pb in sorted(part_boxes.items())[:30]:
            if any(k in nm.lower() for k in ("gate", "wall", "floor", "compound", "fount", "villa", "mansion", "pool", "drive", "garag", "pillar", "arch", "sign")):
                out.append(f"  part '{nm}': X=[{pb[0]:.1f},{pb[1]:.1f}] Z=[{pb[2]:.1f},{pb[3]:.1f}]")

    # Collect road_pts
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

    out.append("\n=== EXACT MANSION PLOT + ROAD ALIGNMENT CHECKS ===")
    if mxs:
        dx0, dx1 = min(mxs) - 1062.80, max(mxs) - 1062.80
        dz0, dz1 = min(mzs) - (-12.78), max(mzs) - (-12.78)
        # Test plots across 0, 90, 180, 270 deg rotations about Mansion root
        for tx, ty, tz in [(400, 11.25, -120), (360, 11.25, -120), (440, 11.68, -240), (400, 11.25, -240), (400, 11.25, -80), (420, 11.25, -160), (400, 11.25, -200), (740, 6.45, 145)]:
            for deg in (0, 90, 180, 270):
                rad = math.radians(deg)
                c, s = round(math.cos(rad)), round(math.sin(rad))
                corners = [(x * c + z * s, -x * s + z * c) for x in (dx0, dx1) for z in (dz0, dz1)]
                rx0, rx1 = tx + min(p[0] for p in corners) - 4, tx + max(p[0] for p in corners) + 4
                rz0, rz1 = tz + min(p[1] for p in corners) - 4, tz + max(p[1] for p in corners) + 4
                hits = sum(1 for rx, rz in road_pts if rx0 <= rx <= rx1 and rz0 <= rz <= rz1)
                # Gate world position after rotation (orig gate at dx=0, dz=-41)
                gx, gz = tx + (-41.0 * s), tz + (-41.0 * c)
                # Min road distance from gate outside (-41.. -50)
                gate_road_d = min(((rx - gx) ** 2 + (rz - gz) ** 2) ** 0.5 for rx, rz in road_pts if abs(rx - gx) < 200 and abs(rz - gz) < 200)
                out.append(f"  Root=({tx},{ty},{tz}) rot={deg:3d} box=[{rx0:.0f}..{rx1:.0f}]x[{rz0:.0f}..{rz1:.0f}] roadHits={hits:3d} gate=({gx:.1f},{gz:.1f}) dGateToRoad={gate_road_d:.1f}")

    # --- 4. List Showroom + Petrol Pump GameObjects/Materials ---
    out.append("\n=== SHOWROOM / PETROL PUMP MATERIALS & CHILDREN ===")
    for gid, g in gos.items():
        if not g: continue
        p = path_of(gid)
        if any(k in p.lower() for k in ("showroom", "petrol", "pump", "chhotu royal", "housecarspot", "homebike", "show suv")):
            if p.count("/") <= 3:
                mats = []
                for cp in g.m_Component:
                    co = l1.objects.get(cp.component.path_id)
                    if co and co.type.name == "MeshRenderer":
                        mrt = co.read_typetree()
                        for mp in mrt.get("m_Materials", []):
                            mobj = l1.objects.get(mp.get("m_PathID", 0))
                            if mobj:
                                md = read_safe(mobj)
                                if md: mats.append(md.m_Name)
                out.append(f"  go={gid} act={g.m_IsActive} '{p}' mats={mats}")

    (out_dir / "b6_audit3.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote b6_audit3.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
