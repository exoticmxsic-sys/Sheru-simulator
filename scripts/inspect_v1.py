#!/usr/bin/env python3
"""Verify UnityPy level1.resS write/reload roundtrip AND inspect vertex AABBs of Mansion (Mesh[29],[21],[30])
and City Buildings (Mesh[14],[10],[9],[26]) + Route/NavMesh objects around Old Mansion.
"""

from __future__ import annotations

import io
import struct
from pathlib import Path
import UnityPy


def main():
    out_dir = Path("inspect_v1_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    out = []

    env = UnityPy.load("v1_data/datapack.unity3d")
    l1 = env.file.files.get("level1")
    ress = env.file.files.get("level1.resS")
    out.append(f"ress type={type(ress)} attrs={[a for a in dir(ress) if not a.startswith('__')]}")
    if hasattr(ress, "stream"):
        out.append(f"ress.stream type={type(ress.stream)}")

    # Test how UnityPy reads & saves modified resS in memory
    if hasattr(ress, "Length"):
        ress.Position = 0
        raw_bytes = bytearray(ress.read_bytes(ress.Length))
    else:
        raw_bytes = bytearray(ress)
    orig_first4 = bytes(raw_bytes[:4])
    # Flip 1 byte in test copy, assign to env.file.files["level1.resS"], save tiny or check how save() handles it
    test_bytes = bytearray(raw_bytes)
    test_bytes[0] ^= 0xFF
    from UnityPy.streams import EndianBinaryReader
    env.file.files["level1.resS"] = EndianBinaryReader(bytes(test_bytes), endian="<")
    # Save l1/archive in memory to verify resS modification persists!
    saved = env.file.save(packer="lz4")
    env2 = UnityPy.load(saved)
    ress2 = env2.file.files.get("level1.resS")
    ress2.Position = 0
    b2 = ress2.read_bytes(4)
    out.append(f"resS roundtrip test: orig={orig_first4.hex()} modified_reloaded={b2.hex()} ok={b2[0] == (orig_first4[0] ^ 0xFF)}")

    # Reload clean env for inspections
    env = UnityPy.load("v1_data/datapack.unity3d")
    l1 = env.file.files.get("level1")
    ress = env.file.files.get("level1.resS")
    ress.Position = 0
    rb = ress.read_bytes(ress.Length)

    gos = {pid: o.read() for pid, o in l1.objects.items() if o.type.name == "GameObject"}
    tfs = {pid: o.read() for pid, o in l1.objects.items() if o.type.name in ("Transform", "RectTransform")}
    go_to_tf = {}
    tf_parent = {}
    for pid, td in tfs.items():
        gp = getattr(getattr(td, "m_GameObject", None), "path_id", 0)
        if gp: go_to_tf[gp] = pid
        tf_parent[pid] = getattr(getattr(td, "m_Father", None), "path_id", 0)

    def wpos(tfp):
        x = y = z = 0.0
        cur = tfp
        while cur and cur in tfs:
            lp = tfs[cur].m_LocalPosition
            x += lp.x; y += lp.y; z += lp.z
            cur = tf_parent.get(cur, 0)
        return (round(x, 2), round(y, 2), round(z, 2))

    # Inspect vertex ranges & centers for top 25 City Buildings in Mesh[14] & Mesh[10]
    for mpid in (14, 10):
        mo = l1.objects[mpid]
        tt = mo.read_typetree()
        vd = tt["m_VertexData"]
        sd = tt["m_StreamData"]
        vc = vd["m_VertexCount"]
        stride = sd["size"] // vc
        off0 = sd["offset"]
        subs = tt["m_SubMeshes"]
        out.append(f"\nMesh[{mpid}] stride={stride} subs={len(subs)} sample centers vs Transform:")
        # Map (firstSub, cnt) -> go
        for pid, o in l1.objects.items():
            if o.type.name != "MeshRenderer": continue
            mrt = o.read_typetree()
            gpid = mrt.get("m_GameObject", {}).get("m_PathID", 0)
            go = gos.get(gpid)
            if not go: continue
            # check MF
            m_ok = False
            for cp in go.m_Component:
                co = l1.objects.get(cp.component.path_id)
                if co and co.type.name == "MeshFilter":
                    mp = co.read_typetree().get("m_Mesh", {})
                    if mp.get("m_FileID") == 0 and mp.get("m_PathID") == mpid:
                        m_ok = True
            if not m_ok: continue
            sb = mrt.get("m_StaticBatchInfo", {})
            fs, sc = sb.get("firstSubMesh", 0), sb.get("subMeshCount", 0)
            if "City Building" in go.m_Name or "Curved Building" in go.m_Name or "Classic Building" in go.m_Name:
                xs, ys, zs = [], [], []
                for si in range(fs, fs + sc):
                    fv = subs[si]["firstVertex"]
                    cnt = subs[si]["vertexCount"]
                    for vi in range(fv, fv + cnt, max(1, cnt // 20)):
                        vx, vy, vz = struct.unpack_from("<fff", rb, off0 + vi * stride)
                        xs.append(vx); ys.append(vy); zs.append(vz)
                cx = (min(xs) + max(xs)) / 2
                cy = min(ys)
                cz = (min(zs) + max(zs)) / 2
                out.append(f"  go={gpid:5d} '{go.m_Name:25s}' w={wpos(go_to_tf.get(gpid,0))} v_center=({cx:.1f}, minY={cy:.1f}, {cz:.1f}) ext=({(max(xs)-min(xs))/2:.1f}, {(max(ys)-min(ys))/2:.1f}, {(max(zs)-min(zs))/2:.1f}) sb={fs}/{sc}")

    # Inspect Route / N4 / T7 parents near Old Mansion
    out.append("\n=== ROUTE / WAYPOINT PARENTS NEAR OLD MANSION ===")
    for nm in ("Route", "N4", "T7", "Giant Bodyguard", "Chhota Sheru", "Sherni", "Suit Machine", "Throne Sit", "Home TV", "Home Place"):
        for gid, g in gos.items():
            if g.m_Name == nm:
                ptf = tf_parent.get(go_to_tf.get(gid, 0), 0)
                pgo = getattr(getattr(tfs.get(ptf), "m_GameObject", None), "path_id", 0) if ptf in tfs else 0
                out.append(f"  go={gid} '{nm}' par='{getattr(gos.get(pgo),'m_Name','ROOT')}' w={wpos(go_to_tf.get(gid,0))}")

    (out_dir / "b5_resS_verify.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote b5_resS_verify.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
