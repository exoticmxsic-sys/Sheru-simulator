#!/usr/bin/env python3
"""Build 6 Probe v4 (exact targets):
1. All UI/ & Chat/Talk/Dialogue/Bubble/Subtitle RectTransforms (excluding Garage Canvas & MobileScreensHolder clutter)
2. Every MeshRenderer Material -> Texture2D & TMP_Text under World/Showroom and World/Petrol Pump + export unseen textures
3. World/Sheru Bhai Mansion Gate & Garage doors + CarSpot / Spawn / HouseCarSpot MonoBehaviour script names + Road-distance check for New Garage/Showroom/Mansion gate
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
    tex_dir = out_dir / "b6_tex4"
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

    # --- 1. UI/ & Talk/Chat/Bubble/Subtitle/HUD RectTransforms (filtered clean) ---
    out.append("=== LEVEL1 UI/ HIERARCHY (excl. Garage & MobileScreensHolder) ===")
    ui_lines = []
    for gid, g in gos.items():
        if not g: continue
        p = path_of(gid)
        pl = p.lower()
        if p.startswith("Garage Canvas") or "mobilescreensholder" in pl:
            continue
        is_hit = (
            p == "UI"
            or p.startswith("UI/")
            or "neelami hud" in pl
            or any(k in pl for k in ("chat", "talk", "bubble", "subtit", "dialog", "convo", "speech", "caption", "speaker", "caption", "message"))
        )
        if not is_hit:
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
        elif tfo:
            tt = tfo.read_typetree()
            lp = tt.get("m_LocalPosition", {})
            rt_s = f"lp=({lp.get('x',0):.1f},{lp.get('y',0):.1f},{lp.get('z',0):.1f})"
        # Check for TMP/Text/Image strings inside MBs
        mb_txts = []
        for cp in g.m_Component:
            co = l1.objects.get(cp.component.path_id)
            if co and co.type.name == "MonoBehaviour":
                try:
                    tt = co.read_typetree()
                    tval = tt.get("m_text") or tt.get("m_Text") or ""
                    if tval:
                        mb_txts.append(repr(tval[:60]))
                except Exception:
                    pass
        ui_lines.append((p, f"  go={gid} act={g.m_IsActive} '{p}' {rt_s}" + (f" txt={mb_txts}" if mb_txts else "")))
    ui_lines.sort(key=lambda x: x[0])
    out.extend(x[1] for x in ui_lines)

    # Also find ANY RectTransform with amin/amax near top-right (amin_x>=0.75 & amin_y>=0.65) or apos_x>400 & apos_y>200 across whole scene
    out.append("\n=== TOP-RIGHT OR BUBBLE/CHAT TEXTS ACROSS ENTIRE LEVEL1 ===")
    for pid, o in l1.objects.items():
        if o.type.name != "MonoBehaviour": continue
        try:
            tt = o.read_typetree()
        except Exception:
            continue
        tval = tt.get("m_text") or tt.get("m_Text") or ""
        gpid = tt.get("m_GameObject", {}).get("m_PathID", 0)
        p = path_of(gpid)
        if tval and any(k in tval.lower() for k in ("skorax", "sharan", "sheru", "sahaj", "sherni", "tap", "talk", "raz", "hammu", "motors", "sale")):
            out.append(f"  TEXT[{pid}] go={gpid} '{p}' text={tval!r}")

    # --- 2. World/Showroom & World/Petrol Pump ALL Materials + Textures + Signs ---
    out.append("\n=== SHOWROOM & PETROL PUMP FULL HIERARCHY, MATERIALS & TEXTURES ===")
    saved_tex = set()
    for gid, g in gos.items():
        if not g: continue
        p = path_of(gid)
        if not (p.startswith("World/Showroom") or p.startswith("World/Petrol Pump") or "showroom" in p.lower() or "petrol" in p.lower() or "billboard" in p.lower() or "poster" in p.lower() or "hoarding" in p.lower() or "sign" in p.lower()):
            continue
        if any(f in p for f in ("Furniture", "Chair", "Desk", "Plant", "Sofa", "Guest")):
            continue
        tex_refs = []
        mat_names = []
        for cp in g.m_Component:
            co = l1.objects.get(cp.component.path_id)
            if not co: continue
            if co.type.name == "MeshRenderer":
                mrt = co.read_typetree()
                for mp in mrt.get("m_Materials", []):
                    mfid, mpid = mp.get("m_FileID", 0), mp.get("m_PathID", 0)
                    msf = sa1 if mfid == 2 else (res if mfid == 1 else l1)
                    mo = msf.objects.get(mpid) if msf else None
                    if not mo: continue
                    try:
                        mtt = mo.read_typetree()
                        mat_names.append(f"{mfid}:{mpid}:{mtt.get('m_Name','')}")
                        for tname, tinfo in mtt.get("m_SavedProperties", {}).get("m_TexEnvs", []):
                            tpptr = tinfo.get("m_Texture", {})
                            tfid, tpid = tpptr.get("m_FileID", 0), tpptr.get("m_PathID", 0)
                            if tpid:
                                tsf = sa1 if tfid == 2 else (res if tfid == 1 else l1)
                                to = tsf.objects.get(tpid) if tsf else None
                                td = read_safe(to) if to else None
                                if td:
                                    tex_refs.append(f"{tname}->f{tfid}[{tpid}]'{td.m_Name}'({td.m_Width}x{td.m_Height})")
                                    if (tfid, tpid) not in saved_tex and td.m_Width >= 32 and td.m_Height >= 32:
                                        saved_tex.add((tfid, tpid))
                                        try:
                                            td.image.save(tex_dir / f"f{tfid}_{tpid}_{td.m_Name.replace('/', '_')}.png")
                                        except Exception:
                                            pass
                    except Exception:
                        pass
            elif co.type.name == "MonoBehaviour":
                try:
                    raw = co.get_raw_data()
                    strs = [s.decode("ascii", "ignore") for s in re.findall(rb"[A-Za-z0-9_ .&%!/:-]{4,60}", raw)]
                    if strs and any("skorax" in s.lower() or "motor" in s.lower() or "sharan" in s.lower() or "sale" in s.lower() for s in strs):
                        out.append(f"  HIT_MB '{p}' strs={strs[:10]}")
                except Exception:
                    pass
        tfo = l1.objects.get(g2t.get(gid, 0))
        lp_s = ""
        if tfo:
            lp = tfo.read_typetree().get("m_LocalPosition", {})
            lp_s = f"lp=({lp.get('x',0):.1f},{lp.get('y',0):.1f},{lp.get('z',0):.1f})"
        out.append(f"  go={gid} act={g.m_IsActive} '{p}' {lp_s} mats={mat_names} texs={tex_refs}")

    # Also dump ALL sa1 Texture2Ds matching any small/medium sign/tex sizes not saved yet (<256 or weird names)
    out.append("\n=== ALL REMAINING SA1 TEXTURE2DS (<256px & >=32px) ===")
    for pid, o in sa1.objects.items():
        if o.type.name == "Texture2D":
            d = read_safe(o)
            if d and ((d.m_Width < 256 and d.m_Height < 256 and d.m_Width >= 32 and d.m_Height >= 32) or "sign" in (d.m_Name or "").lower() or "way" in (d.m_Name or "").lower() or "banner" in (d.m_Name or "").lower()):
                out.append(f"  sa1[{pid}] {d.m_Width}x{d.m_Height} '{d.m_Name}'")

    # --- 3. Mansion Gates + Vehicles + Road pts check ---
    out.append("\n=== MANSION GATES, CARS, SPOTS ===")
    for gid in (17041, 18068, 2947, 8352, 12484, 1062, 5124, 9627, 14029):
        g = gos.get(gid)
        tfo = l1.objects.get(g2t.get(gid, 0))
        lp_s = ""
        if tfo:
            tt = tfo.read_typetree()
            lp = tt.get("m_LocalPosition", {})
            lr = tt.get("m_LocalRotation", {})
            lp_s = f"lp=({lp.get('x',0):.2f},{lp.get('y',0):.2f},{lp.get('z',0):.2f}) rot=({lr.get('x',0):.2f},{lr.get('y',0):.2f},{lr.get('z',0):.2f},{lr.get('w',1):.2f})"
        out.append(f"  go={gid} act={getattr(g,'m_IsActive',None)} '{path_of(gid)}' {lp_s}")
    # Also find all GOs under World/Sheru Bhai Mansion with depth <= 2 containing Gate, Garage, Door, Car, Spawn
    for gid, g in gos.items():
        if not g: continue
        p = path_of(gid)
        if p.startswith("World/Sheru Bhai Mansion/") and p.count("/") == 2:
            if any(k in p.lower() for k in ("gate", "wall", "fence", "drive", "garag", "park", "door_01", "lion", "pillar")):
                tfo = l1.objects.get(g2t.get(gid, 0))
                lp = tfo.read_typetree().get("m_LocalPosition", {}) if tfo else {}
                out.append(f"  MansionChild go={gid} act={g.m_IsActive} '{p}' lp=({lp.get('x',0):.1f},{lp.get('y',0):.1f},{lp.get('z',0):.1f})")

    (out_dir / "b6_audit4.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote b6_audit4.txt ({len(out)} lines), exported {len(saved_tex)} Showroom/Petrol/Sign textures")


if __name__ == "__main__":
    main()
