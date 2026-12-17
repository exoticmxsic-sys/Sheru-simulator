#!/usr/bin/env python3
"""Targeted deep inspection of v1-next-apks (3D GAME.zip): metadata v39 strings, level1 buildings/static-batching, fly/vehicles, characters & audio refs."""

from pathlib import Path
import re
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


def inspect_metadata_v39_raw(meta_path: Path, out: list[str]):
    out.append("=== GLOBAL-METADATA.DAT V39 HEADER & PLAINTEXT ANALYSIS ===")
    data = meta_path.read_bytes()
    out.append(f"size={len(data):,} magic=0x{struct.unpack_from('<I', data, 0)[0]:08x} ver={struct.unpack_from('<I', data, 4)[0]}")

    # Print all uint32 header pairs (offset, size) in first 0x180 bytes
    for off in range(8, 0x150, 8):
        v0, v1 = struct.unpack_from("<II", data, off)
        if v0 or v1:
            out.append(f"  hdr+0x{off:03x}: 0x{v0:08x} ({v0:,}), 0x{v1:08x} ({v1:,})")

    # Locate known literal "com.Skorax.SheruBhaiGame" or "Sheru Bhai" in raw bytes to identify stringLiteralData!
    for probe in (b"com.Skorax.SheruBhaiGame", b"Sheru Bhai", b"ca-app-pub", b"sheru-bhai"):
        pos = data.find(probe)
        out.append(f"  probe {probe!r} first offset = {hex(pos) if pos >= 0 else 'NOT FOUND'}")

    # Collect interesting printable strings in metadata
    hits = []
    for m in re.finditer(rb"[\x20-\x7e]{4,180}", data):
        s = m.group().decode("ascii", errors="ignore")
        sl = s.lower()
        if any(k in sl for k in ("skorax", "ca-app-pub", "sheru", "sherni", "chhot", "rani", "veer", "neelami", "fly", "carfly", "car_fly", "bikefly", "firebase", "google", "admob", "http", "com.unity", "cheat", "phone")):
            hits.append((m.start(), s))
    out.append(f"Raw ASCII interesting hits: {len(hits)}")
    for off, s in hits[:220]:
        out.append(f"  0x{off:06x}: {s!r}")


def inspect_level1_scene(env, out: list[str]):
    out.append("\n=== LEVEL1 SCENE: BUILDINGS, VEHICLES/FLY, CHARACTERS, AUDIO ===")
    af = env.file.files.get("level1")
    if not af:
        out.append("level1 not found")
        return

    gos, tfs = {}, {}
    tf_children = {}
    go_to_tf = {}
    tf_roots = []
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
        else:
            tf_roots.append(tpid)

    out.append(f"Root Transforms in level1: {len(tf_roots)}")
    for rt in tf_roots:
        tf = tfs[rt]
        gpid = getattr(getattr(tf, "m_GameObject", None), "path_id", 0)
        go = gos.get(gpid)
        p = tf.m_LocalPosition
        ch = tf_children.get(rt, [])
        out.append(f"  ROOT go={gpid} {getattr(go, 'm_Name', '?')!r} act={getattr(go, 'm_IsActive', '?')} pos=({p.x:.1f},{p.y:.1f},{p.z:.1f}) children={len(ch)}")

    # Check building & city groups (depth 1-3 under city/env/buildings/map)
    out.append("\n[BUILDING / CITY GROUPS & STATIC BATCHING CHECK]")
    for gpid, go in gos.items():
        nl = (go.m_Name or "").lower()
        if any(k in nl for k in ("building", "city", "env", "house", "mansion", "airport", "police", "shop", "showroom", "school", "stadium", "mall", "tower", "road", "park", "ramp")):
            tpid = go_to_tf.get(gpid)
            if not tpid:
                continue
            ch = tf_children.get(tpid, [])
            if len(ch) >= 3 or any(k in nl for k in ("buildings", "city", "env", "mansion", "airport", "police", "showroom", "school", "stadium")):
                p = tfs[tpid].m_LocalPosition
                # Count static-batched vs dynamic MeshRenderers among direct children
                sb_cnt, dyn_cnt, col_cnt = 0, 0, 0
                sample_ch = []
                for c in ch[:12]:
                    cgid = getattr(getattr(tfs[c], "m_GameObject", None), "path_id", 0)
                    cgo = gos.get(cgid)
                    cp = tfs[c].m_LocalPosition
                    sub_info = ""
                    if cgo:
                        for co in get_comp_objs(cgo):
                            if co.type.name == "MeshRenderer":
                                mr = read_safe(co)
                                sb = getattr(mr, "m_StaticBatchInfo", None) if mr else None
                                sc = getattr(sb, "subMeshCount", 0) if sb else 0
                                if sc > 0:
                                    sb_cnt += 1
                                else:
                                    dyn_cnt += 1
                                sub_info = f"(sb={sc})"
                            elif co.type.name in ("BoxCollider", "MeshCollider"):
                                col_cnt += 1
                        sample_ch.append(f"{cgo.m_Name!r}@({cp.x:.1f},{cp.y:.1f},{cp.z:.1f}){sub_info}")
                out.append(f"  GRP go={gpid} {go.m_Name!r} act={go.m_IsActive} pos=({p.x:.1f},{p.y:.1f},{p.z:.1f}) ch={len(ch)} sb={sb_cnt} dyn={dyn_cnt} col={col_cnt} sample={sample_ch[:5]}")

    # Check AudioClips used by AudioSources and MonoBehaviours
    out.append("\n[AUDIOSOURCE & CHARACTER OBJECTS]")
    for gpid, go in gos.items():
        nl = (go.m_Name or "").lower()
        if any(k in nl for k in ("sherni", "chhot", "sheru", "guard", "car fly", "bike fly", "suit fly", "flying", "neelami")):
            comps = [c.type.name for c in get_comp_objs(go)]
            tpid = go_to_tf.get(gpid)
            p = tfs[tpid].m_LocalPosition if tpid else None
            ps = f"({p.x:.1f},{p.y:.1f},{p.z:.1f})" if p else ""
            out.append(f"  go={gpid} {go.m_Name!r} act={go.m_IsActive} pos={ps} comps={comps}")


def main():
    out_dir = Path("inspect_v1_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    out = []

    meta = Path("v1_data/global-metadata.dat")
    if meta.exists():
        inspect_metadata_v39_raw(meta, out)

    dp = Path("v1_data/datapack.unity3d")
    if dp.exists():
        env = UnityPy.load(str(dp))
        inspect_level1_scene(env, out)

    txt = "\n".join(out)
    (out_dir / "v1_deep2.txt").write_text(txt, encoding="utf-8")
    print(f"Wrote v1_deep2.txt ({len(txt):,} bytes, {len(out)} lines)")


if __name__ == "__main__":
    main()
