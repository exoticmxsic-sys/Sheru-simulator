#!/usr/bin/env python3
"""Deep inspection of v1-next-apks (3D GAME.zip, Unity 6000.3.23f1) compatibility & assets."""

from pathlib import Path
import struct
import traceback
from PIL import Image
import UnityPy


def read_safe(obj):
    try:
        return obj.read()
    except Exception:
        return None


def inspect_metadata_v39(meta_path: Path, out: list[str]):
    out.append("=== GLOBAL-METADATA.DAT HEADER & STRINGS ===")
    data = meta_path.read_bytes()
    magic, ver = struct.unpack_from("<II", data, 0)
    out.append(f"size={len(data):,} magic=0x{magic:08x} version={ver}")
    # Inspect header pairs (offset, size)
    hdr_pairs = [struct.unpack_from("<II", data, o) for o in range(8, min(len(data), 0x110), 8)]
    out.append(f"literalTableOff=0x{hdr_pairs[0][0]:x} len={hdr_pairs[0][1]} (count={hdr_pairs[0][1]//8})")
    out.append(f"literalDataOff=0x{hdr_pairs[1][0]:x} len={hdr_pairs[1][1]}")

    lit_off, lit_len = hdr_pairs[0]
    dat_off, dat_len = hdr_pairs[1]
    cnt = lit_len // 8
    hits = []
    keys = ("sheru", "sherni", "chhota", "skorax", "king", "guard", "bhai", "abu", "ammu", "raz", "ca-app-pub", "http", "loading", "play", "mission", "cash", "level", "car", "police", "talk")
    for i in range(cnt):
        slen, soff = struct.unpack_from("<II", data, lit_off + i * 8)
        if soff + slen <= dat_len and 2 <= slen <= 220:
            raw = data[dat_off + soff : dat_off + soff + slen]
            try:
                s = raw.decode("utf-8")
            except UnicodeDecodeError:
                continue
            sl = s.lower()
            if any(k in sl for k in keys) and "\n" not in s:
                hits.append((i, s))
    out.append(f"Total stringLiterals={cnt}, interesting matches={len(hits)}")
    for idx, s in hits[:200]:
        out.append(f"  str[{idx}]={s!r}")


def inspect_bundle(label: str, path: Path, out: list[str], previews: Path, test_roundtrip: bool = False):
    out.append(f"\n=== BUNDLE {label}: {path.name} ({path.stat().st_size:,} bytes) ===")
    try:
        env = UnityPy.load(str(path))
    except Exception as e:
        out.append(f"FAILED UnityPy.load: {e}\n{traceback.format_exc()}")
        return

    files = list(env.file.files.keys())
    out.append(f"Internal files ({len(files)}): {files}")

    tex_preview_dir = previews / label / "tex"
    tex_preview_dir.mkdir(parents=True, exist_ok=True)

    audio_list = []
    tex_list = []
    go_interesting = []

    for fname in files:
        af = env.file.files.get(fname)
        if not af or not hasattr(af, "objects"):
            continue
        type_counts = {}
        for pid, obj in af.objects.items():
            tn = obj.type.name
            type_counts[tn] = type_counts.get(tn, 0) + 1
            if tn == "AudioClip":
                d = read_safe(obj)
                if d:
                    res = getattr(d, "m_Resource", None)
                    src = getattr(res, "m_Source", "") if res else ""
                    sz = getattr(res, "m_Size", 0) if res else 0
                    audio_list.append(
                        f"[{fname}[{pid}]] {d.m_Name!r} ch={d.m_Channels} hz={d.m_Frequency} len={d.m_Length:.2f}s fmt={d.m_CompressionFormat} src={src!r} sz={sz}"
                    )
            elif tn == "Texture2D":
                d = read_safe(obj)
                if d:
                    nm = d.m_Name or ""
                    tex_list.append((fname, pid, d.m_Width, d.m_Height, d.m_TextureFormat, nm))
                    nl = nm.lower()
                    if (d.m_Width >= 64 and any(k in nl for k in (
                        "sheru", "lion", "tripo", "suit", "sherni", "chhot", "police", "guard",
                        "load", "splash", "menu", "logo", "icon", "jump", "run", "smash", "talk",
                        "joystick", "empty", "tank", "camera", "map", "atlas", "stone", "pause",
                        "building", "city", "sky", "shop", "house", "road", "paving", "ui"
                    ))):
                        try:
                            img = d.image
                            if max(img.size) > 512:
                                img.thumbnail((512, 512))
                            safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in nm)[:45]
                            img.save(tex_preview_dir / f"{fname}_{pid}_{d.m_Width}x{d.m_Height}_{safe}.png")
                        except Exception as ex:
                            out.append(f"  tex decode err {fname}[{pid}] {nm!r}: {ex}")
            elif tn == "GameObject" and fname.startswith("level"):
                d = read_safe(obj)
                if d:
                    nl = (d.m_Name or "").lower()
                    if any(k in nl for k in ("eye", "patch", "sheru", "sherni", "chhot", "lion", "tripo", "guard", "family", "airship", "plane", "pause", "jump", "talk", "fly")):
                        go_interesting.append(f"{fname}[{pid}] {d.m_Name!r} act={d.m_IsActive}")

        out.append(f"  {fname}: {dict(sorted(type_counts.items()))}")

    out.append(f"AudioClips ({len(audio_list)}):")
    for a in audio_list[:250]:
        out.append("  " + a)
    if len(audio_list) > 250:
        out.append(f"  ... ({len(audio_list) - 250} more)")

    out.append(f"Textures ({len(tex_list)} total, showing >=128px or UI):")
    shown = 0
    for fname, pid, w, h, fmt, nm in tex_list:
        if max(w, h) >= 128 or any(k in nm.lower() for k in ("pause", "jump", "run", "talk", "logo", "icon", "sheru", "sherni", "suit", "tripo")):
            out.append(f"  [{fname}[{pid}]] {w}x{h} fmt={fmt} {nm!r}")
            shown += 1
            if shown >= 260:
                out.append("  ... (truncated)")
                break

    out.append(f"Interesting scene GameObjects ({len(go_interesting)}):")
    for g in go_interesting[:120]:
        out.append("  " + g)

    if test_roundtrip:
        try:
            saved = env.file.save(packer="lz4")
            out.append(f"ROUNDTRIP SAVE OK! packer=lz4 size={len(saved):,} bytes")
            env2 = UnityPy.load(saved)
            out.append(f"ROUNDTRIP RELOAD OK! files={len(env2.file.files)}")
        except Exception as e:
            out.append(f"ROUNDTRIP SAVE FAILED: {e}\n{traceback.format_exc()}")


def main():
    out_dir = Path("inspect_v1_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    out = []

    meta = Path("v1_data/global-metadata.dat")
    if meta.exists():
        inspect_metadata_v39(meta, out)

    for label, p in [("data_unity3d", Path("v1_data/data.unity3d")), ("datapack_unity3d", Path("v1_data/datapack.unity3d"))]:
        if p.exists():
            inspect_bundle(label, p, out, out_dir, test_roundtrip=True)

    txt = "\n".join(out)
    (out_dir / "v1_report.txt").write_text(txt, encoding="utf-8")
    print(f"Wrote v1_report.txt ({len(txt):,} bytes, {len(out)} lines)")


if __name__ == "__main__":
    main()
