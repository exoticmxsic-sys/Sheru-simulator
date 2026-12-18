#!/usr/bin/env python3
"""Focused v1 inspection: Mansion cluster, Player UI/AllControls, Phone Image tints, CombinedMesh stream bounds, Terrain/Open plots, Metadata v39 strings."""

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


def extract_v39_all_strings(meta_bytes: bytes):
    magic, ver = struct.unpack_from("<II", meta_bytes, 0)
    lit_off, lit_bytes, str_count, data_off, data_size = struct.unpack_from("<5I", meta_bytes, 8)
    region = meta_bytes[data_off : data_off + data_size]
    # In v39, strings in stringLiteralData are null-terminated or packed UTF-8; also parse lit_off table if entry=8B
    # Try lit_off table entries (offset, length) or null-split region
    hits = []
    pat = re.compile(
        r"(sheru|sherni|chhotu|neelami|boli|auction|gun|weapon|wolf|tiger|bear|panda|fox|elephant|panther|rhino|"
        r"wife|son\b|papa|school|bodyguard|mansion|house|door|talk|chat|welcome|mission|story|skorax|update|motor|"
        r"bank|convoy|order|intro|gate|bhai|sahaj|raz|hammu|hardeep|deep|sonak|daku|money|cash|dollar|spawn|"
        r"canada|sunday|english|autograph|crorepati|chai|thief|police)",
        re.I,
    )
    # Scan printable UTF-8 runs inside data_off..data_off+data_size
    for m in re.finditer(rb"[\x20-\x7e\xc2-\xf4][\x20-\x7e\x80-\xbf]{3,220}", region):
        raw = m.group(0)
        try:
            s = raw.decode("utf-8")
        except Exception:
            continue
        if pat.search(s) and (" " in s or len(s) <= 36):
            off = data_off + m.start()
            hits.append((off, len(raw), s))
    return ver, data_off, data_size, hits


def read_mesh_stream_bounds(env, mobj):
    try:
        md = mobj.read()
        raw_vd = getattr(md, "m_VertexData", None)
        sd = getattr(md, "m_StreamData", None)
        subs = getattr(md, "m_SubMeshes", [])
        if raw_vd is None or not subs:
            return None, "no vd/subs"
        vcount = getattr(raw_vd, "m_VertexCount", 0)
        data = bytes(getattr(raw_vd, "m_DataSize", b"") or b"")
        if (not data) and sd:
            spath = getattr(sd, "path", "")
            soff = int(getattr(sd, "offset", 0))
            ssize = int(getattr(sd, "size", 0))
            sname = spath.split("/")[-1] if spath else ""
            sf = env.file.files.get(sname) or env.file.files.get(spath)
            if sf:
                raw_buf = sf.save() if hasattr(sf, "save") else getattr(sf, "bytes", b"")
                # UnityPy EndianBinaryReader
                if hasattr(sf, "Position") and hasattr(sf, "ReadBytes"):
                    sf.Position = soff
                    data = sf.ReadBytes(ssize)
                elif isinstance(raw_buf, (bytes, bytearray)):
                    data = raw_buf[soff : soff + ssize]
        if not data:
            return None, f"no stream data sd={getattr(sd, 'path', None)} off={getattr(sd, 'offset', 0)} sz={getattr(sd, 'size', 0)}"

        chans = getattr(raw_vd, "m_Channels", [])
        c0 = chans[0]
        stream = getattr(c0, "stream", 0)
        offset = getattr(c0, "offset", 0)
        fmt = getattr(c0, "format", 0)
        dim = getattr(c0, "dimension", 3) & 0xF
        streams = getattr(raw_vd, "m_Streams", [])
        if streams and stream < len(streams):
            stride = getattr(streams[stream], "stride", 0)
        else:
            fsz = {0: 4, 1: 2, 2: 1, 3: 1, 4: 2, 5: 2, 6: 1, 7: 1, 8: 2, 9: 2, 10: 4, 11: 4}
            stride = max(
                (getattr(ch, "offset", 0) + (getattr(ch, "dimension", 0) & 0xF) * fsz.get(getattr(ch, "format", 0), 4))
                for ch in chans
                if (getattr(ch, "dimension", 0) & 0xF) > 0 and getattr(ch, "stream", 0) == stream
            )
        if stride <= 0 or fmt != 0 or dim < 3 or stride * vcount > len(data):
            return None, f"fmt={fmt} dim={dim} stride={stride} vcount={vcount} len={len(data)}"

        res = []
        for sm in subs:
            fv = getattr(sm, "firstVertex", 0)
            vc = getattr(sm, "vertexCount", 0)
            mn = [1e9, 1e9, 1e9]
            mx = [-1e9, -1e9, -1e9]
            step = max(1, vc // 250)
            for vi in range(fv, min(vcount, fv + vc), step):
                x, y, z = struct.unpack_from("<fff", data, vi * stride + offset)
                if x < mn[0]: mn[0] = x
                if y < mn[1]: mn[1] = y
                if z < mn[2]: mn[2] = z
                if x > mx[0]: mx[0] = x
                if y > mx[1]: mx[1] = y
                if z > mx[2]: mx[2] = z
            if mn[0] > 1e8:
                mn = [0.0, 0.0, 0.0]
                mx = [0.0, 0.0, 0.0]
            res.append((mn, mx, fv, vc))
        return res, f"ok vcount={vcount} stride={stride} datalen={len(data)}"
    except Exception as e:
        return None, f"err={e}"


def main():
    out_dir = Path("inspect_v1_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    out = []

    env = UnityPy.load("v1_data/datapack.unity3d")
    l1 = env.file.files.get("level1")
    out.append(f"datapack internal files: {list(env.file.files.keys())}")

    gos = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name == "GameObject"}
    tfs = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name in ("Transform", "RectTransform")}
    go_to_tf = {getattr(getattr(tf, "m_GameObject", None), "path_id", 0): pid for pid, tf in tfs.items()}
    tf_parent = {pid: getattr(getattr(tf, "m_Father", None), "path_id", 0) for pid, tf in tfs.items() if tf}

    def dump_subtree(gpid, max_depth=3, max_lines=90):
        lines = []
        def rec(gid, d):
            if d > max_depth or len(lines) >= max_lines or gid not in gos:
                return
            go = gos[gid]
            tpid = go_to_tf.get(gid, 0)
            tf = tfs.get(tpid)
            p = getattr(tf, "m_LocalPosition", None)
            r = getattr(tf, "m_LocalRotation", None)
            ps = f"({p.x:.1f},{p.y:.1f},{p.z:.1f})" if p else ""
            comps = []
            extra = []
            for co in get_comp_objs(go):
                comps.append(co.type.name)
                if co.type.name in ("Image", "RawImage"):
                    cd = read_safe(co)
                    if cd:
                        c = getattr(cd, "m_Color", None)
                        sp = deref_pptr(getattr(cd, "m_Sprite", None))
                        spd = read_safe(sp) if sp else None
                        extra.append(f"Img({c.r:.2f},{c.g:.2f},{c.b:.2f},{c.a:.2f} sp={getattr(spd, 'm_Name', None)!r})")
                elif co.type.name == "MonoBehaviour":
                    try:
                        tt = co.read_typetree()
                        sp = deref_pptr(getattr(read_safe(co), "m_Script", None))
                        sd = read_safe(sp) if sp else None
                        sn = getattr(sd, "m_ClassName", None) or getattr(sd, "m_Name", None)
                        if sn and sn not in ("CanvasRenderer", "TextMeshProUGUI"):
                            extra.append(f"MB({sn})")
                        if "m_text" in tt:
                            extra.append(f"TMP={str(tt['m_text'])[:50]!r}")
                        if "m_Color" in tt and isinstance(tt["m_Color"], dict):
                            c = tt["m_Color"]
                            extra.append(f"col({c.get('r',1):.2f},{c.get('g',1):.2f},{c.get('b',1):.2f})")
                        if "m_Sprite" in tt and isinstance(tt["m_Sprite"], dict):
                            spid = tt["m_Sprite"].get("m_PathID", 0)
                            extra.append(f"sp_pid={spid}")
                    except Exception:
                        pass
            lines.append("  " * d + f"- {go.m_Name!r}(go={gid},act={go.m_IsActive}) {ps} {comps} {' '.join(extra)}")
            if tf:
                for ch in getattr(tf, "m_Children", []):
                    ctf = tfs.get(getattr(ch, "path_id", 0))
                    if ctf:
                        rec(getattr(getattr(ctf, "m_GameObject", None), "path_id", 0), d + 1)
        rec(gpid, 0)
        return lines

    # Find exact go IDs for World, Sheru Bhai Mansion, Phone Home, AllControls, Managers, Gun Shop, Terrain, Sherni, Chhota Sheru, Player
    targets = {}
    for gid, go in gos.items():
        if not go:
            continue
        n = go.m_Name or ""
        if n in ("World", "Sheru Bhai Mansion", "Sheru Bhai Map", "Managers", "Phone Home", "AllControls", "Player", "Sherni", "Chhota Sheru", "Gun Shop", "NPC Talk", "Talk to Papa", "Chhotu Talk", "UniversalCam", "Living World"):
            targets.setdefault(n, []).append(gid)

    for name, gids in sorted(targets.items()):
        for gid in gids[:2]:
            out.append(f"\n=== SUBTREE {name!r} (go={gid}) ===")
            out.extend(dump_subtree(gid, max_depth=3, max_lines=75))

    # Dump MonoBehaviour typetrees of NPC Talk (4008), Living World, FamilyDialogueUI / Chhotu Talk (8888), Sherni (12451), Gun Shop (12404), UniversalCam/Camera (1951)
    out.append("\n=== KEY MONOBEHAVIOUR DETAILS ===")
    for gid in (4008, 8888, 12451, 12306, 12404, 1951, 14887, 3610, 7635, 9627):
        go = gos.get(gid)
        if not go:
            continue
        out.append(f"GO {gid} {go.m_Name!r} act={go.m_IsActive}:")
        for co in get_comp_objs(go):
            if co.type.name == "MonoBehaviour":
                try:
                    tt = co.read_typetree()
                    sp = deref_pptr(getattr(read_safe(co), "m_Script", None))
                    sd = read_safe(sp) if sp else None
                    sn = getattr(sd, "m_ClassName", None) or getattr(sd, "m_Name", None)
                    keys = [f"{k}={repr(v)[:80]}" for k, v in tt.items() if not k.startswith("m_GameObject") and not k.startswith("m_Script") and k != "m_Enabled"]
                    out.append(f"  MB({sn}): " + " | ".join(keys[:18]))
                except Exception as e:
                    out.append(f"  MB err={e}")

    # Combined Mesh bounds with streamData
    out.append("\n=== COMBINED MESH STREAM BOUNDS ===")
    for mid in (7, 9, 10, 14, 26):
        mobj = l1.objects.get(mid)
        if mobj:
            bounds, status = read_mesh_stream_bounds(env, mobj)
            out.append(f"  Mesh level1[{mid}]: {status} subs={len(bounds) if bounds else 0}")
            if bounds:
                for si in range(min(5, len(bounds))):
                    mn, mx, fv, vc = bounds[si]
                    out.append(f"    sub[{si}] fv={fv} vc={vc} ({mn[0]:.1f},{mn[1]:.1f},{mn[2]:.1f})..({mx[0]:.1f},{mx[1]:.1f},{mx[2]:.1f})")

    # Metadata v39 strings
    out.append("\n=== GLOBAL-METADATA V39 STORY/UI STRINGS ===")
    ver, data_off, data_size, hits = extract_v39_all_strings(Path("v1_data/global-metadata.dat").read_bytes())
    out.append(f"  v39 ver={ver} dataOff=0x{data_off:x} dataSize=0x{data_size:x} matched_hits={len(hits)}")
    for off, slen, s in hits[:450]:
        out.append(f"  0x{off:x} ({slen}) {s!r}")

    (out_dir / "v1_deep2.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote v1_deep2.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
