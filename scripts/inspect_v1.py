#!/usr/bin/env python3
"""Inspect Mesh m_StreamData (.resS) binary layout, exact vertex stride, Road/Ground AABBs & Y elevations,
and NavMeshData in level1 so Build 5 relocates Sheru Bhai Mansion + shuffles City Buildings 100% flush & crash-free!
"""

from __future__ import annotations

import struct
from pathlib import Path
import UnityPy


def main():
    out_dir = Path("inspect_v1_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    out = []

    env = UnityPy.load("v1_data/datapack.unity3d")
    l1 = env.file.files.get("level1")
    out.append(f"datapack internal files: {list(env.file.files.keys())}")

    # Inspect Mesh stream data
    for mpid in (14, 10, 9, 26, 29, 21, 25, 30, 12, 3):
        mo = l1.objects.get(mpid)
        if not mo:
            continue
        tt = mo.read_typetree()
        vd = tt.get("m_VertexData", {})
        sd = tt.get("m_StreamData", {})
        vc = vd.get("m_VertexCount", 0)
        sz = sd.get("size", 0)
        stride = sz // vc if vc and sz else 0
        out.append(f"Mesh[{mpid}] '{tt.get('m_Name')}' verts={vc} sd={sd} computed_stride={stride} rem={sz%vc if vc else -1}")
        # Read actual stream bytes via path
        spath = Path(sd.get("path", "")).name
        if spath in env.file.files and vc and stride >= 12:
            raw = env.file.files[spath]
            # Check EndianReader / bytes
            if hasattr(raw, "Length"):
                raw.Position = int(sd.get("offset", 0))
                chunk = raw.read_bytes(min(sz, stride * 5))
            else:
                off = int(sd.get("offset", 0))
                chunk = bytes(raw)[off:off + min(sz, stride * 5)]
            pts = [struct.unpack_from("<fff", chunk, i * stride) for i in range(min(3, len(chunk) // stride))]
            out.append(f"  sample_xyz(0..2)={[(round(x,2), round(y,2), round(z,2)) for x,y,z in pts]}")

    # Inspect Road & Ground submesh AABBs near flat city zones using Mesh[12], Mesh[26]
    out.append("\n=== ROAD / GROUND VERTEX HEIGHTS FROM .resS ===")
    pts = []
    for mpid in (12, 26, 3, 19):
        mo = l1.objects.get(mpid)
        if not mo: continue
        tt = mo.read_typetree()
        vc = tt.get("m_VertexData", {}).get("m_VertexCount", 0)
        sd = tt.get("m_StreamData", {})
        sz = sd.get("size", 0)
        stride = sz // vc if vc and sz else 0
        spath = Path(sd.get("path", "")).name
        if spath in env.file.files and vc and stride >= 12:
            raw = env.file.files[spath]
            if hasattr(raw, "Length"):
                raw.Position = int(sd.get("offset", 0))
                buf = raw.read_bytes(sz)
            else:
                off = int(sd.get("offset", 0))
                buf = bytes(raw)[off:off + sz]
            for vi in range(0, vc, 20):
                x, y, z = struct.unpack_from("<fff", buf, vi * stride)
                if -1200 <= x <= 1800 and -1200 <= z <= 1800 and -5 <= y <= 40:
                    pts.append((x, y, z))

    zones = [
        ("Old Mansion (1063,-13)", 1063, -13),
        ("Downtown Plaza (920,-160)", 920, -160),
        ("North City Park (880,140)", 880, 140),
        ("North Mansion Coast (1160,160)", 1160, 160),
        ("North-West Park (740,120)", 740, 120),
        ("East Beachfront (1420,-80)", 1420, -80),
        ("East Beach South (1420,-280)", 1420, -280),
        ("West City Heights (580,-120)", 580, -120),
        ("West Green Hill (520,160)", 520, 160),
        ("South Coast Plaza (1220,-520)", 1220, -520),
        ("Showroom (1172,-600)", 1172, -600),
        ("Police Stn (545,-248)", 545, -248),
        ("School (1073,-241)", 1073, -241),
        ("Stadium (928,-755)", 928, -755),
        ("Parliament Block (632,-476)", 632, -476),
    ]
    for nm, zx, zz in zones:
        near = sorted(y for x, y, z in pts if abs(x - zx) <= 65 and abs(z - zz) <= 65)
        if near:
            out.append(f"  {nm:32s}: n={len(near):3d} y=[{near[0]:.2f} .. med={near[len(near)//2]:.2f} .. {near[-1]:.2f}]")
        else:
            out.append(f"  {nm:32s}: n=0")

    # Check NavMeshData & asset types in level1
    types = {}
    for pid, o in l1.objects.items():
        types[o.type.name] = types.get(o.type.name, 0) + 1
    out.append("\nlevel1 NavMesh/Lighting/Terrain types:")
    for k in sorted(types):
        if any(w in k.lower() for w in ("nav", "occ", "terrain", "light", "mesh", "bundle", "static")):
            out.append(f"  {k}: {types[k]}")

    (out_dir / "b5_stream_audit.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote b5_stream_audit.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
