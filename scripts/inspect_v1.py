#!/usr/bin/env python3
"""Deep read-only inspection of v1 Unity 6 bundles & global-metadata.dat v39."""

from __future__ import annotations

import re
import struct
from pathlib import Path

import numpy as np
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


def parse_v39_strings(meta_bytes: bytes):
    """Parse Unity metadata string literal table (offset 0x18..0x24)."""
    # global-metadata header: magic(4), version(4), stringLiteralOffset(4), stringLiteralSize(4),
    # stringLiteralDataOffset(4), stringLiteralDataSize(4)
    magic, ver, lit_off, lit_sz, data_off, data_sz = struct.unpack_from("<IIIIII", meta_bytes, 0)
    out = []
    count = lit_sz // 8
    for i in range(count):
        slen, soff = struct.unpack_from("<II", meta_bytes, lit_off + i * 8)
        start = data_off + soff
        raw = meta_bytes[start : start + slen]
        try:
            txt = raw.decode("utf-8")
        except Exception:
            continue
        out.append((i, start, slen, txt))
    return ver, out


def extract_combined_mesh_bounds(mobj):
    """Return list of (min_xyz, max_xyz) per submesh using UnityPy mesh reader / vertex channels."""
    try:
        md = mobj.read()
        # UnityPy >=1.10 exposes MeshHandler via ExportMesh / read_typetree / m_VertexData
        # Try numpy float32 decoding if vertices exist cleanly via export_obj or raw channels
        # Let's check what attributes md has in UnityPy
        raw_vd = getattr(md, "m_VertexData", None)
        ib = getattr(md, "m_IndexBuffer", b"")
        subs = getattr(md, "m_SubMeshes", [])
        if raw_vd is None or not subs:
            return None, f"no vd/subs"
        vcount = getattr(raw_vd, "m_VertexCount", 0)
        data = bytes(getattr(raw_vd, "m_DataSize", b"") or b"")
        chans = getattr(raw_vd, "m_Channels", [])
        if not chans or not data or vcount <= 0:
            return None, f"empty vd vcount={vcount} len={len(data)}"
        # Channel 0 is always Position
        c0 = chans[0]
        stream = getattr(c0, "stream", 0)
        offset = getattr(c0, "offset", 0)
        fmt = getattr(c0, "format", 0)
        dim = getattr(c0, "dimension", 3) & 0xF
        # Compute stream strides from channels
        streams = getattr(raw_vd, "m_Streams", [])
        stride = 0
        if streams and stream < len(streams):
            stride = getattr(streams[stream], "stride", 0)
            stream_off = getattr(streams[stream], "offset", 0)
        else:
            # Infer stride of stream 0 from channel offsets/formats
            # fmt sizes: 0=f32(4), 1=f16(2), 2=u8n(1), 3=i8n(1), 4=u16n(2), 5=i16n(2), 6=u8(1), 7=i8(1), 8=u16(2), 9=i16(2), 10=u32(4), 11=i32(4)
            fsz = {0: 4, 1: 2, 2: 1, 3: 1, 4: 2, 5: 2, 6: 1, 7: 1, 8: 2, 9: 2, 10: 4, 11: 4}
            max_end = 0
            for ch in chans:
                cdim = getattr(ch, "dimension", 0) & 0xF
                if cdim > 0 and getattr(ch, "stream", 0) == stream:
                    end = getattr(ch, "offset", 0) + cdim * fsz.get(getattr(ch, "format", 0), 4)
                    if end > max_end:
                        max_end = end
            stride = max_end
            stream_off = 0
        if stride <= 0 or fmt != 0 or dim < 3:
            return None, f"unsupported fmt={fmt} dim={dim} stride={stride}"
        # Extract xyz for all vertices in stream
        if stream_off == 0 and stride * vcount <= len(data):
            arr = np.frombuffer(data[: stride * vcount], dtype=np.uint8).reshape(vcount, stride)
            xyz = np.frombuffer(arr[:, offset : offset + 12].tobytes(), dtype="<f4").reshape(vcount, 3)
        else:
            return None, f"stream_off={stream_off} stride={stride} vcount={vcount} data={len(data)}"

        # Parse index buffer (16-bit vs 32-bit)
        idx_fmt = getattr(md, "m_IndexFormat", 0)
        ib_bytes = bytes(ib)
        idx_arr = np.frombuffer(ib_bytes, dtype="<u4" if idx_fmt == 1 else "<u2")

        res = []
        for sm in subs:
            first_byte = getattr(sm, "firstByte", 0)
            icount = getattr(sm, "indexCount", 0)
            fv = getattr(sm, "firstVertex", 0)
            vc = getattr(sm, "vertexCount", 0)
            if vc > 0 and fv + vc <= vcount:
                pts = xyz[fv : fv + vc]
            elif icount > 0:
                step = 4 if idx_fmt == 1 else 2
                sidx = first_byte // step
                inds = idx_arr[sidx : sidx + icount]
                inds = inds[inds < vcount]
                pts = xyz[inds] if len(inds) else np.zeros((1, 3), dtype=np.float32)
            else:
                pts = np.zeros((1, 3), dtype=np.float32)
            mn = pts.min(axis=0).tolist()
            mx = pts.max(axis=0).tolist()
            res.append((mn, mx, fv, vc, first_byte, icount))
        return res, f"ok vcount={vcount} stride={stride} idx_fmt={idx_fmt}"
    except Exception as e:
        return None, f"err={e}"


def main():
    out_dir = Path("inspect_v1_out")
    tex_dir = out_dir / "tex_check"
    tex_dir.mkdir(parents=True, exist_ok=True)
    out = []

    env_data = UnityPy.load("v1_data/data.unity3d")
    env = UnityPy.load("v1_data/datapack.unity3d")
    l1 = env.file.files.get("level1")
    sa1 = env.file.files.get("sharedassets1.assets")
    sa0 = env_data.file.files.get("sharedassets0.assets")

    # Export key PNGs for posters, phone, chat badge
    out.append("=== EXPORTING KEY TEXTURES ===")
    for af_name, af in [("sharedassets0.assets", sa0), ("sharedassets1.assets", sa1)]:
        if not af:
            continue
        for pid, obj in af.objects.items():
            if obj.type.name != "Texture2D":
                continue
            d = read_safe(obj)
            if not d:
                continue
            nl = (d.m_Name or "").lower()
            if any(k in nl for k in ("gold", "tile", "hand phone", "phone_ui", "gunshop screen", "neelami hall", "store tv", "talk badge", "citymap", "building city", "insta")):
                out.append(f"  {af_name}[{pid}] {d.m_Width}x{d.m_Height} fmt={d.m_TextureFormat} {d.m_Name!r}")
                try:
                    im = d.image
                    safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in d.m_Name)[:45]
                    im.save(tex_dir / f"{af_name}_{pid}_{safe}.png")
                except Exception as e:
                    out.append(f"    export err: {e}")

    gos = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name == "GameObject"}
    tfs = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name in ("Transform", "RectTransform")}
    go_to_tf = {getattr(getattr(tf, "m_GameObject", None), "path_id", 0): pid for pid, tf in tfs.items()}
    tf_parent = {}
    for pid, tf in tfs.items():
        if not tf:
            continue
        p = getattr(tf, "m_Father", None)
        tf_parent[pid] = getattr(p, "path_id", 0) if p else 0

    def path_of_go(gpid):
        parts = []
        tpid = go_to_tf.get(gpid, 0)
        seen = set()
        while tpid and tpid not in seen:
            seen.add(tpid)
            tf = tfs.get(tpid)
            if not tf:
                break
            g = gos.get(getattr(getattr(tf, "m_GameObject", None), "path_id", 0))
            parts.append(getattr(g, "m_Name", "?") if g else "?")
            tpid = tf_parent.get(tpid, 0)
        return "/".join(reversed(parts))

    # Root GameObjects in level1
    out.append("\n=== LEVEL1 ROOT GAMEOBJECTS ===")
    for tpid, tf in tfs.items():
        if tf and tf_parent.get(tpid, 0) == 0:
            gpid = getattr(getattr(tf, "m_GameObject", None), "path_id", 0)
            go = gos.get(gpid)
            if not go:
                continue
            p = getattr(tf, "m_LocalPosition", None)
            ps = f"({p.x:.1f},{p.y:.1f},{p.z:.1f})" if p else ""
            ch = len(getattr(tf, "m_Children", []))
            out.append(f"  ROOT go={gpid} {go.m_Name!r} act={go.m_IsActive} pos={ps} ch={ch}")

    # Key GameObjects & Trees (Mansion, Player, Garage, GunShop, Phone, Talk, Camera, Story, Light)
    out.append("\n=== MANSION / PLAYER / GUNSHOP / TALK / PHONE / LIGHT TREE ===")
    keywords = ("mansion", "sheru house", "sheru bhai", "player", "spawn", "gate", "garage", "gunshop", "gun shop",
                "talk", "chat", "phone", "goldtile", "order", "camera", "intro", "story", "timeline", "cutscene",
                "directional light", "sky", "bodyguard", "sherni", "chhotu", "chhota", "school", "boli", "neelami")
    matched = []
    for gpid, go in gos.items():
        if not go:
            continue
        nl = (go.m_Name or "").lower()
        if any(k in nl for k in keywords):
            matched.append((gpid, go))
    out.append(f"  Matched {len(matched)} GameObjects")
    for gpid, go in matched[:180]:
        tpid = go_to_tf.get(gpid, 0)
        tf = tfs.get(tpid)
        p = getattr(tf, "m_LocalPosition", None)
        ps = f"({p.x:.1f},{p.y:.1f},{p.z:.1f})" if p else ""
        comps = []
        extra = []
        for co in get_comp_objs(go):
            comps.append(co.type.name)
            if co.type.name in ("Image", "RawImage"):
                cd = read_safe(co)
                if cd:
                    c = getattr(cd, "m_Color", None)
                    cs = f"rgba({c.r:.2f},{c.g:.2f},{c.b:.2f},{c.a:.2f})" if c else ""
                    sp = deref_pptr(getattr(cd, "m_Sprite", None))
                    spd = read_safe(sp) if sp else None
                    extra.append(f"Img[{cs} sp={getattr(spd, 'm_Name', None)!r}]")
            elif co.type.name == "MonoBehaviour":
                try:
                    tt = co.read_typetree()
                    sn = None
                    sp = deref_pptr(getattr(read_safe(co), "m_Script", None))
                    if sp:
                        sd = read_safe(sp)
                        sn = getattr(sd, "m_ClassName", None) or getattr(sd, "m_Name", None)
                    tval = tt.get("m_text") or tt.get("m_Text")
                    if tval:
                        extra.append(f"TXT={str(tval)[:60]!r}")
                    elif sn and any(x in sn.lower() for x in ("talk", "story", "intro", "phone", "neelami", "mansion", "gun", "bodyguard", "chhotu", "sherni", "npc", "player", "spawn")):
                        extra.append(f"MB({sn})")
                except Exception:
                    pass
        out.append(f"  go={gpid} act={go.m_IsActive} pos={ps} path={path_of_go(gpid)!r} comps={comps} {' '.join(extra)}")

    # Combined Mesh bounds + all 55 City Buildings + Colliders
    out.append("\n=== COMBINED MESHES & ALL 55 CITY BUILDINGS ===")
    cm_cache = {}
    for mid in (9, 10, 14, 26):
        mobj = l1.objects.get(mid)
        if mobj:
            bounds, status = extract_combined_mesh_bounds(mobj)
            cm_cache[mid] = bounds
            out.append(f"  CombinedMesh level1[{mid}]: {status} submeshes={len(bounds) if bounds else 0}")

    t1092 = tfs.get(go_to_tf.get(1092, 0))
    if t1092:
        for chp in getattr(t1092, "m_Children", []):
            ctf = tfs.get(getattr(chp, "path_id", 0))
            if not ctf:
                continue
            cgid = getattr(getattr(ctf, "m_GameObject", None), "path_id", 0)
            cgo = gos.get(cgid)
            p = ctf.m_LocalPosition
            mesh_pid, first_sm, cnt_sm = 0, 0, 0
            for co in get_comp_objs(cgo):
                if co.type.name == "MeshFilter":
                    mf = read_safe(co)
                    mp = getattr(mf, "m_Mesh", None)
                    mesh_pid = getattr(mp, "path_id", 0)
                elif co.type.name == "MeshRenderer":
                    mr = read_safe(co)
                    sb = getattr(mr, "m_StaticBatchInfo", None)
                    if sb:
                        first_sm = getattr(sb, "firstSubMesh", 0)
                        cnt_sm = getattr(sb, "subMeshCount", 0)
            bstr = ""
            if mesh_pid in cm_cache and cm_cache[mesh_pid] and cnt_sm > 0 and first_sm + cnt_sm <= len(cm_cache[mesh_pid]):
                subs = cm_cache[mesh_pid][first_sm : first_sm + cnt_sm]
                mn = np.min([s[0] for s in subs], axis=0)
                mx = np.max([s[1] for s in subs], axis=0)
                bstr = f"bbox=[({mn[0]:.1f},{mn[1]:.1f},{mn[2]:.1f})..({mx[0]:.1f},{mx[1]:.1f},{mx[2]:.1f})]"
            col_s = ""
            for cch in getattr(ctf, "m_Children", []):
                col_tf = tfs.get(getattr(cch, "path_id", 0))
                if col_tf:
                    cp = col_tf.m_LocalPosition
                    col_go = gos.get(getattr(getattr(col_tf, "m_GameObject", None), "path_id", 0))
                    col_s += f"{getattr(col_go, 'm_Name', '?')!r}@({cp.x:.1f},{cp.y:.1f},{cp.z:.1f}) "
            out.append(f"  BLD go={cgid} {cgo.m_Name!r} pos=({p.x:.1f},{p.y:.1f},{p.z:.1f}) mesh={mesh_pid} sb=({first_sm},{cnt_sm}) {bstr} col=[{col_s.strip()}]")

    # AudioClips inventory with callers
    out.append("\n=== AUDIO CLIPS & CALLERS ===")
    clip_refs = {}
    for pid, obj in l1.objects.items():
        if obj.type.name not in ("AudioSource", "MonoBehaviour"):
            continue
        try:
            tt = obj.read_typetree()
        except Exception:
            continue
        # find any m_PathID referencing sa1 AudioClips
        stack = [tt]
        goid = tt.get("m_GameObject", {}).get("m_PathID", 0)
        gname = getattr(gos.get(goid), "m_Name", "?") if goid else obj.type.name
        while stack:
            cur = stack.pop()
            if isinstance(cur, dict):
                apid = cur.get("m_PathID", 0)
                if apid in sa1.objects and sa1.objects[apid].type.name == "AudioClip":
                    clip_refs.setdefault(apid, set()).add(f"{gname}({goid})")
                for v in cur.values():
                    if isinstance(v, (dict, list)):
                        stack.append(v)
            elif isinstance(cur, list):
                for v in cur:
                    if isinstance(v, (dict, list)):
                        stack.append(v)

    for pid, obj in sa1.objects.items():
        if obj.type.name == "AudioClip":
            d = read_safe(obj)
            if d:
                refs = sorted(clip_refs.get(pid, []))
                out.append(f"  sa1[{pid}] {d.m_Name!r} len={d.m_Length:.2f}s ch={d.m_Channels} hz={d.m_Frequency} refs={refs[:6]}")

    # global-metadata.dat v39 string scan
    out.append("\n=== GLOBAL-METADATA.DAT V39 RELEVANT STRINGS ===")
    meta_bytes = Path("v1_data/global-metadata.dat").read_bytes()
    ver, strs = parse_v39_strings(meta_bytes)
    out.append(f"  metadata version={ver}, total_strings={len(strs)}")
    pat = re.compile(r"(sheru|sherni|chhotu|neelami|boli|auction|gun|weapon|wolf|tiger|bear|panda|fox|elephant|panther|rhino|wife|son\b|papa|school|bodyguard|mansion|house|door|talk|chat|welcome|mission|story|skorax|update|motor|bank|convoy|order|intro|gate|bhai|sahaj|raz|hammu|hardeep|deep|sonak|daku|money|cash|dollar)", re.I)
    hits = 0
    for idx, off, slen, txt in strs:
        if 4 <= len(txt) <= 220 and pat.search(txt) and (" " in txt or len(txt) <= 32):
            out.append(f"  [{idx}] off=0x{off:x} len={slen} {txt!r}")
            hits += 1
            if hits >= 450:
                out.append("  ... (truncated at 450 hits)")
                break

    (out_dir / "v1_deep_inspect.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote v1_deep_inspect.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
