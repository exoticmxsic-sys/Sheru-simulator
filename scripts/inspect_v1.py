#!/usr/bin/env python3
"""Inspect v1 level1 Bodyguards/Friends NPCs, AudioClip usage across components, City Buildings static batching, and Car/Traffic scripts."""

from pathlib import Path
import re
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
    out = []
    dp = Path("v1_data/datapack.unity3d")
    env = UnityPy.load(str(dp))
    af = env.file.files.get("level1")

    gos = {pid: read_safe(o) for pid, o in af.objects.items() if o.type.name == "GameObject"}
    tfs = {pid: read_safe(o) for pid, o in af.objects.items() if o.type.name in ("Transform", "RectTransform")}

    # Map AudioSource clips
    out.append("=== LEVEL1 AUDIOSOURCES ===")
    for pid, obj in af.objects.items():
        if obj.type.name == "AudioSource":
            d = read_safe(obj)
            if not d:
                continue
            gpid = getattr(getattr(d, "m_GameObject", None), "path_id", 0)
            gname = getattr(gos.get(gpid), "m_Name", "?")
            cp = getattr(d, "m_audioClip", None)
            co = deref_pptr(cp)
            cd = read_safe(co) if co else None
            if cd or any(k in gname.lower() for k in ("sherni", "chhot", "sheru", "neelami", "greet", "voice", "talk", "npc", "guard", "fight", "car", "music")):
                out.append(f"  AudioSource go={gpid} {gname!r} clip={getattr(cd, 'm_Name', None)!r} playOnAwake={getattr(d, 'm_PlayOnAwake', '?')}")

    # Map ALL AudioClips referenced in MonoBehaviour raw_data (via PPtr scan)
    out.append("\n=== MONOBEHAVIOUR -> AUDIOCLIP REFS IN LEVEL1 ===")
    import struct
    exts = getattr(af, "externals", []) or []
    clip_users = {}
    for pid, obj in af.objects.items():
        if obj.type.name != "MonoBehaviour":
            continue
        try:
            raw = obj.get_raw_data()
        except Exception:
            continue
        if len(raw) < 28:
            continue
        gpid = struct.unpack_from("<q", raw, 4)[0]
        gname = getattr(gos.get(gpid), "m_Name", f"go_{gpid}")
        for off in range(16, len(raw) - 11, 4):
            fid = struct.unpack_from("<i", raw, off)[0]
            if fid < 0 or fid > len(exts):
                continue
            cpid = struct.unpack_from("<q", raw, off + 4)[0]
            if cpid <= 0 or cpid > 300000:
                continue
            taf = af if fid == 0 else env.file.files.get(Path(exts[fid - 1].path).name)
            if not taf:
                continue
            tobj = taf.objects.get(cpid)
            if tobj and tobj.type.name == "AudioClip":
                cd = read_safe(tobj)
                cname = getattr(cd, "m_Name", "?") if cd else "?"
                clip_users.setdefault(f"{taf.name}[{cpid}] {cname!r}", []).append(f"{gname!r}(go={gpid})")
    for clip_k, users in sorted(clip_users.items()):
        out.append(f"  {clip_k} <- {users[:6]} (total={len(users)})")

    # Inspect all 55 children of 'City Buildings' (go=1092)
    out.append("\n=== CITY BUILDINGS CHILDREN (go=1092) ===")
    go1092 = gos.get(1092)
    if go1092:
        t1092 = None
        for pid, tf in tfs.items():
            if getattr(getattr(tf, "m_GameObject", None), "path_id", 0) == 1092:
                t1092 = pid
                break
        if t1092:
            for cpid in getattr(tfs[t1092], "m_Children", []):
                ctf = tfs.get(getattr(cpid, "path_id", 0))
                if not ctf:
                    continue
                cgid = getattr(getattr(ctf, "m_GameObject", None), "path_id", 0)
                cgo = gos.get(cgid)
                p = ctf.m_LocalPosition
                sbs = []
                for co in get_comp_objs(cgo):
                    if co.type.name == "MeshRenderer":
                        mr = read_safe(co)
                        sb = getattr(mr, "m_StaticBatchInfo", None) if mr else None
                        sbs.append(getattr(sb, "subMeshCount", 0) if sb else 0)
                out.append(f"  ch go={cgid} {getattr(cgo, 'm_Name', '?')!r} pos=({p.x:.1f},{p.y:.1f},{p.z:.1f}) mr_sb={sbs}")

    # Inspect metadata keywords for NPC / Car Steal / Talk / Bodyguard / Neelami
    meta = Path("v1_data/global-metadata.dat").read_bytes()
    out.append("\n=== METADATA CLASS/METHOD HITS (NPC, TRAFFIC, STEAL, BODYGUARD, NEELAMI) ===")
    hits = set()
    for m in re.finditer(rb"[A-Za-z0-9_]{4,80}", meta):
        s = m.group().decode("ascii", errors="ignore")
        sl = s.lower()
        if any(k in sl for k in ("neelami", "bodyguard", "pedestrian", "traffic", "hijack", "carsteal", "carjack", "vehicleenter", "npctalk", "chhotu", "sherni", "throwmoney", "throwcash", "moneythrow")):
            hits.add(s)
    for s in sorted(hits)[:200]:
        out.append("  " + s)

    Path("inspect_v1_out/v1_audio_city_map.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote v1_audio_city_map.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
