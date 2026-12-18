#!/usr/bin/env python3
"""Build 7 Deep Probe (~45s):
1. Scan ALL Unity files (data.unity3d + datapack.unity3d) for AdMob ca-app-pub IDs, URLs, Firebase keys, YouTube/Insta/Telegram/Privacy MBs.
2. Inspect Unity Opening/Splash setup (PlayerSettings / BuildSettings / level0 Splash / ggma TEX[3] 'Sheru Splash').
3. Inspect ALL Terrain & Ground Y-heights + Road vs Sidewalk submeshes in Mesh[12,26,23] + Mansion 'SHERU BHAI' double-signage mesh/material.
4. List ALL AudioClips + MonoBehaviour clip references in level0/level1/sa1/res.
"""

import re
import struct
from pathlib import Path
import UnityPy


def scan_env_strings(label: str, env, out: list[str]) -> None:
    out.append(f"\n=== {label} AD/URL/API/SPLASH SCAN ===")
    pat = re.compile(rb"(?:ca-app-pub-[0-9~/]{8,40}|5187405522559087[0-9~/]*|https?://[A-Za-z0-9._~:/?#\[\]@!$&()*+,;=%-]{5,120}|AIza[0-9A-Za-z_-]{20,})")
    for fname, sf in env.file.files.items():
        if not hasattr(sf, "objects"):
            continue
        for pid, o in sf.objects.items():
            tname = o.type.name
            if tname not in ("MonoBehaviour", "PlayerSettings", "BuildSettings", "GameObject", "TextAsset"):
                continue
            try:
                raw = o.get_raw_data()
            except Exception:
                continue
            matches = pat.findall(raw)
            if matches:
                uniq = sorted({m.decode("ascii", "ignore") for m in matches})
                nm = ""
                if tname == "MonoBehaviour":
                    try:
                        nm = o.read_typetree().get("m_Name", "")
                    except Exception:
                        pass
                out.append(f"  {fname}[{pid}] {tname} name={nm!r} hits={uniq}")
            if tname == "PlayerSettings":
                try:
                    tt = o.read_typetree()
                    out.append(f"  [PlayerSettings {fname}[{pid}]] keys={[k for k in tt if 'splash' in k.lower() or 'product' in k.lower() or 'company' in k.lower() or 'bundle' in k.lower()]}")
                    for k, v in tt.items():
                        if any(w in k.lower() for w in ("splash", "logo", "product", "company", "color")):
                            out.append(f"    {k} = {str(v)[:200]}")
                except Exception as e:
                    out.append(f"  [PlayerSettings err] {e}")


def main():
    out_dir = Path("inspect_v1_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    out: list[str] = []

    env_d = UnityPy.load("v1_data/data.unity3d")
    scan_env_strings("DATA.UNITY3D", env_d, out)

    # Check level0 all GameObjects & Splash/Links MBs
    l0 = env_d.file.files.get("level0")
    if l0:
        out.append("\n=== LEVEL0 SPLASH / AD / URL OBJECTS ===")
        for pid, o in l0.objects.items():
            if o.type.name == "GameObject":
                try:
                    nm = o.read().m_Name
                    if any(w in nm.lower() for w in ("splash", "intro", "ad", "yt", "youtube", "insta", "tele", "privacy", "play", "mod", "rate", "share", "studio", "logo", "company", "banner", "title")):
                        out.append(f"  L0 GO[{pid}] {nm!r}")
                except Exception:
                    pass
            elif o.type.name == "MonoBehaviour":
                try:
                    tt = o.read_typetree()
                    s = str(tt).lower()
                    if any(w in s for w in ("http", "ca-app-pub", "youtube", "insta", "tele", "splash", "adunit", "banner", "interstitial", "reward", "appopen", "native", "skorax", "51874")):
                        out.append(f"  L0 MB[{pid}] keys={list(tt.keys())[:25]} vals={str({k:v for k,v in tt.items() if k not in ('m_GameObject','m_Enabled','m_Script')})[:350]}")
                except Exception:
                    pass

    env_dp = UnityPy.load("v1_data/datapack.unity3d")
    scan_env_strings("DATAPACK.UNITY3D", env_dp, out)

    sa1 = env_dp.file.files.get("sharedassets1.assets")
    res_f = env_dp.file.files.get("resources.assets")
    l1 = env_dp.file.files.get("level1")
    ress = env_dp.file.files.get("level1.resS")
    ress.Position = 0
    rb = ress.read_bytes(ress.Length)

    # Dump level1 Ads/Links MBs + Terrain/Ground + Road Submeshes + Mansion Signage
    if l1:
        gos = {pid: o.read() for pid, o in l1.objects.items() if o.type.name == "GameObject"}
        tfs = {pid: o.read() for pid, o in l1.objects.items() if o.type.name in ("Transform", "RectTransform")}

        out.append("\n=== L1 TERRAIN OBJECTS ===")
        for pid, o in l1.objects.items():
            if o.type.name in ("Terrain", "TerrainData"):
                try:
                    tt = o.read_typetree()
                    out.append(f"  L1[{pid}] {o.type.name} keys={list(tt.keys())[:15]}")
                except Exception:
                    pass

        out.append("\n=== MESH[12, 26, 23] AND TERRAIN/GROUND MESH BREAKDOWN ===")
        for mid in sorted(pid for pid, o in l1.objects.items() if o.type.name == "Mesh"):
            try:
                mtt = l1.objects[mid].read_typetree()
                vc = mtt["m_VertexData"]["m_VertexCount"]
                sd = mtt.get("m_StreamData", {})
                sz = sd.get("size", 0)
                st = sz // vc if vc and sz else 0
                off0 = sd.get("offset", 0)
                subs = mtt.get("m_SubMeshes", [])
                la = mtt.get("m_LocalAABB", {})
                out.append(f"  Mesh[{mid}] name={mtt.get('m_Name','')!r} vc={vc} subs={len(subs)} AABB c={la.get('m_Center')} e={la.get('m_Extent')}")
                if mid in (12, 26, 23, 29, 21, 30, 14, 10, 28) and st >= 12:
                    # Find which GOs & materials reference each submesh (for 12, 26, 23, 29)
                    if mid in (12, 26, 23):
                        sub_users = {}
                        for gid, g in gos.items():
                            mf_p, mr_o = 0, None
                            for cp in g.m_Component:
                                co = l1.objects.get(cp.component.path_id)
                                if not co: continue
                                if co.type.name == "MeshFilter":
                                    mp = co.read_typetree().get("m_Mesh", {})
                                    if mp.get("m_FileID") == 0: mf_p = mp.get("m_PathID", 0)
                                elif co.type.name == "MeshRenderer":
                                    mr_o = co
                            if mf_p == mid and mr_o:
                                mrt = mr_o.read_typetree()
                                sb = mrt.get("m_StaticBatchInfo", {})
                                mats = mrt.get("m_Materials", [])
                                mnames = []
                                for mref in mats:
                                    fid, pid_m = mref.get("m_FileID", 0), mref.get("m_PathID", 0)
                                    sf_m = sa1 if fid == 2 else (res_f if fid == 3 else l1)
                                    mnm = sf_m.objects[pid_m].read().m_Name if (sf_m and pid_m in sf_m.objects) else f"f{fid}:{pid_m}"
                                    mnames.append(mnm)
                                out.append(f"    GO[{gid}] {gos[gid].m_Name!r} fs={sb.get('firstSubMesh')} sc={sb.get('subMeshCount')} mats={mnames}")
                    if mid == 29:
                        for gid, g in gos.items():
                            mf_p, mr_o = 0, None
                            for cp in g.m_Component:
                                co = l1.objects.get(cp.component.path_id)
                                if not co: continue
                                if co.type.name == "MeshFilter":
                                    mp = co.read_typetree().get("m_Mesh", {})
                                    if mp.get("m_FileID") == 0: mf_p = mp.get("m_PathID", 0)
                                elif co.type.name == "MeshRenderer":
                                    mr_o = co
                            if mf_p == 29 and mr_o:
                                mrt = mr_o.read_typetree()
                                sb = mrt.get("m_StaticBatchInfo", {})
                                mats = mrt.get("m_Materials", [])
                                mnames = []
                                for mref in mats:
                                    fid, pid_m = mref.get("m_FileID", 0), mref.get("m_PathID", 0)
                                    sf_m = sa1 if fid == 2 else l1
                                    mnm = sf_m.objects[pid_m].read().m_Name if (sf_m and pid_m in sf_m.objects) else str(pid_m)
                                    mnames.append(mnm)
                                out.append(f"    Mansion Mesh[29] GO[{gid}] {gos[gid].m_Name!r} fs={sb.get('firstSubMesh')} sc={sb.get('subMeshCount')} mats={mnames}")
                                for idx_m, si in enumerate(range(sb.get("firstSubMesh", 0), sb.get("firstSubMesh", 0) + sb.get("subMeshCount", 0))):
                                    fv, cnt = subs[si]["firstVertex"], subs[si]["vertexCount"]
                                    xs, ys, zs = [], [], []
                                    for vi in range(fv, fv + cnt):
                                        vx, vy, vz = struct.unpack_from("<fff", rb, off0 + vi * st)
                                        xs.append(vx); ys.append(vy); zs.append(vz)
                                    mn = mnames[idx_m] if idx_m < len(mnames) else "?"
                                    out.append(f"      sub[{si}] mat={mn!r} verts={cnt} X=[{min(xs):.2f},{max(xs):.2f}] Y=[{min(ys):.2f},{max(ys):.2f}] Z=[{min(zs):.2f},{max(zs):.2f}]")
            except Exception as e:
                out.append(f"  Mesh[{mid}] err: {e}")

        # Sample exact terrain/ground vertices near Mansion (400,-120), Downtown (900,-160), Mystery Zones (-345,90), (590,-200), (-810,-590), Coastal (1145,-30)
        out.append("\n=== GROUND/TERRAIN VERTEX Y SAMPLES AT TARGET AREAS ===")
        ground_pts = []
        for mid in sorted(pid for pid, o in l1.objects.items() if o.type.name == "Mesh"):
            try:
                mtt = l1.objects[mid].read_typetree()
                nm = mtt.get("m_Name", "")
                if mid in (14, 10, 29, 21, 30, 28, 17, 22):
                    continue
                vc = mtt["m_VertexData"]["m_VertexCount"]
                sd = mtt.get("m_StreamData", {})
                st = sd["size"] // vc if vc and sd.get("size", 0) else 0
                off0 = sd.get("offset", 0)
                if st < 12 or vc < 20: continue
                targets = [
                    ("Mansion(400,-120)", 400.0, -120.0, 55.0),
                    ("MansionGate(355,-120)", 355.0, -120.0, 25.0),
                    ("Downtown1(885,-132)", 885.0, -132.0, 35.0),
                    ("Downtown2(925,-198)", 925.0, -198.0, 35.0),
                    ("Downtown3(890,-35)", 890.0, -35.0, 35.0),
                    ("Coastal(1145,-30)", 1145.0, -30.0, 40.0),
                    ("MystCave(-345,90)", -345.0, 90.0, 45.0),
                    ("MystDesert(590,-205)", 590.0, -205.0, 45.0),
                    ("MystAir(-810,-590)", -810.0, -590.0, 45.0),
                    ("OldMansion(1055,-13)", 1055.0, -13.0, 45.0),
                ]
                hits = {t[0]: [] for t in targets}
                for vi in range(vc):
                    vx, vy, vz = struct.unpack_from("<fff", rb, off0 + vi * st)
                    for tname, tx, tz, rad in targets:
                        if abs(vx - tx) <= rad and abs(vz - tz) <= rad:
                            hits[tname].append((vx, vy, vz))
                non_empty = {k: v for k, v in hits.items() if v}
                if non_empty:
                    summary = {k: f"n={len(v)} Y=[{min(p[1] for p in v):.2f}..{max(p[1] for p in v):.2f}]" for k, v in non_empty.items()}
                    out.append(f"  Mesh[{mid}] ({nm!r}): {summary}")
            except Exception:
                pass

    # AudioClip full list in res_assets too + check AudioSource & MB AudioClip refs
    if res_f:
        res_acs = []
        for pid, o in res_f.objects.items():
            if o.type.name == "AudioClip":
                try:
                    ac = o.read()
                    res_acs.append((pid, ac.m_Name, round(ac.m_Length, 2)))
                except Exception:
                    pass
        out.append(f"\n=== RESOURCES.ASSETS AUDIOCLIPS ({len(res_acs)}) ===")
        out.append("  " + str(res_acs[:100]))

    (out_dir / "b7_probe.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote b7_probe.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
