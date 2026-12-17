#!/usr/bin/env python3
"""Patch global-metadata.dat dialogues/names, level2 FamilyCharacter names, and Unity AudioClips + .resource FSB5 streams."""

from __future__ import annotations

import hashlib
import json
import struct
import wave
from pathlib import Path
import numpy as np


FREQ_IDX_22050 = 5


def patch_unity_aligned_string(raw: bytes, old_str: str, new_str: str) -> tuple[bytes, bool]:
    old_b = old_str.encode("utf-8")
    new_b = new_str.encode("utf-8")
    old_pad = (4 - (len(old_b) % 4)) % 4
    new_pad = (4 - (len(new_b) % 4)) % 4
    old_pattern = struct.pack("<I", len(old_b)) + old_b + (b"\x00" * old_pad)
    new_pattern = struct.pack("<I", len(new_b)) + new_b + (b"\x00" * new_pad)
    if old_pattern in raw:
        return raw.replace(old_pattern, new_pattern), True
    return raw, False


def patch_global_metadata_dialogues(meta_path: Path, dialogue_pack: dict) -> int:
    """Replace all dialogue texts & UI character names in global-metadata.dat using EOF stringLiteralData relocation."""
    data = bytearray(meta_path.read_bytes())
    magic, ver, lit_off, lit_size, data_off, data_size = struct.unpack_from("<6I", data, 0)
    if magic != 0xFAB11BAF:
        print(f"[AudioMeta] Unexpected metadata magic {hex(magic)}, skipping.")
        return 0

    replacements: dict[str, str] = {}
    for k, v in dialogue_pack.get("ui_renames", {}).items():
        replacements[k] = v
    for item in dialogue_pack.get("clips", []):
        if item.get("kind") == "family_hashed" and item.get("old_text") and item.get("new_text"):
            replacements[item["old_text"]] = item["new_text"]

    # Preserve existing stringLiteralData prefix so untouched strings keep valid indices;
    # append longer/new UTF-8 strings at end of relocated stringLiteralData block.
    new_data = bytearray(data[data_off : data_off + data_size])
    count = lit_size // 8
    patched = 0
    for i in range(count):
        ln, idx = struct.unpack_from("<Ii", data, lit_off + i * 8)
        val = bytes(data[data_off + idx : data_off + idx + ln]).decode("utf-8", errors="ignore")
        new_val = replacements.get(val)
        if new_val is not None and new_val != val:
            new_b = new_val.encode("utf-8")
            if len(new_b) <= ln:
                struct.pack_into("<I", data, lit_off + i * 8, len(new_b))
                new_data[idx : idx + len(new_b)] = new_b
                if len(new_b) < ln:
                    new_data[idx + len(new_b) : idx + ln] = b"\x00" * (ln - len(new_b))
            else:
                new_idx = len(new_data)
                new_data.extend(new_b)
                struct.pack_into("<Ii", data, lit_off + i * 8, len(new_b), new_idx)
            patched += 1

    if patched:
        while len(data) % 4 != 0:
            data.append(0)
        new_data_off = len(data)
        while len(new_data) % 4 != 0:
            new_data.append(0)
        data.extend(new_data)
        struct.pack_into("<II", data, 16, new_data_off, len(new_data))
        meta_path.write_bytes(bytes(data))
        print(f"[AudioMeta] Relocated stringLiteralData -> off={new_data_off} sz={len(new_data)}, patched={patched} strings")

    return patched


def patch_level2_family_names(env, dirty_files: set[str]) -> int:
    """Update FamilyCharacter.displayName strings in level2 MonoBehaviours cleanly."""
    l2 = env.file.files.get("level2")
    if not l2 or not hasattr(l2, "objects"):
        return 0
    pairs = [
        ("Sherni Begum", "Rani"),
        ("Chhota Sheru", "Veer"),
        ("Chhotu Sheru", "Veer"),
        ("Chhotu", "Veer"),
        ("Sherni", "Rani"),
    ]
    patched = 0
    for pid, obj in l2.objects.items():
        if obj.type.name != "MonoBehaviour":
            continue
        raw = obj.get_raw_data()
        # Only touch compact FamilyCharacter-like MonoBehaviours (<2KB) containing exact display names
        if len(raw) > 2048:
            continue
        changed = False
        for old_s, new_s in pairs:
            raw, did = patch_unity_aligned_string(raw, old_s, new_s)
            if did:
                changed = True
                print(f"[AudioLevel2] Renamed {old_s!r} -> {new_s!r} in level2 MB pid={pid}")
        if changed:
            obj.set_raw_data(raw)
            dirty_files.add("level2")
            patched += 1
    return patched


def read_wav_pcm16_22050(wav_path: Path) -> np.ndarray:
    with wave.open(str(wav_path), "rb") as wf:
        ch = wf.getnchannels()
        sr = wf.getframerate()
        frames = wf.readframes(wf.getnframes())
    arr = np.frombuffer(frames, dtype=np.int16).astype(np.float32)
    if ch > 1:
        arr = arr.reshape(-1, ch).mean(axis=1)
    if sr != 22050 and len(arr) > 1:
        new_len = max(1, int(round(len(arr) * 22050.0 / sr)))
        arr = np.interp(np.linspace(0, len(arr) - 1, new_len), np.arange(len(arr)), arr)
    return arr


def _decode_wav_bytes_to_22k_float(wav_bytes: bytes) -> np.ndarray | None:
    if len(wav_bytes) < 44 or wav_bytes[:4] != b"RIFF":
        return None
    pos = 12
    ch, sr, bits = 1, 22050, 16
    pcm_raw = None
    while pos + 8 <= len(wav_bytes):
        cid = wav_bytes[pos : pos + 4]
        csz = struct.unpack_from("<I", wav_bytes, pos + 4)[0]
        if cid == b"fmt ":
            _, ch, sr, _, _, bits = struct.unpack_from("<HHIIHH", wav_bytes, pos + 8)
            pos += 8 + csz + (csz & 1)
        elif cid == b"data":
            pcm_raw = wav_bytes[pos + 8 : pos + 8 + csz]
            break
        else:
            pos += 8 + csz + (csz & 1)
    if not pcm_raw or bits != 16:
        return None
    usable = (len(pcm_raw) // (2 * ch)) * (2 * ch)
    arr = np.frombuffer(pcm_raw[:usable], dtype=np.int16).astype(np.float32)
    if ch > 1:
        arr = arr.reshape(-1, ch).mean(axis=1)
    if sr != 22050 and len(arr) > 1:
        new_len = max(1, int(round(len(arr) * 22050.0 / sr)))
        arr = np.interp(np.linspace(0, len(arr) - 1, new_len), np.arange(len(arr)), arr)
    return arr


def mix_sfx_and_voice(orig_obj, voice_arr: np.ndarray, clip_name: str) -> np.ndarray:
    """Blend original SFX (gunshot/door/coin/hit) with Fish Audio voice cleanly."""
    try:
        samples = orig_obj.read().samples
        if not samples:
            return voice_arr
        first_wav = next(iter(samples.values()))
        sfx = _decode_wav_bytes_to_22k_float(first_wav)
        if sfx is None or len(sfx) < 100:
            return voice_arr
        # Cap long engine/coin SFX tail at 1.4s so dialogue stays clear
        max_sfx = int(22050 * 1.4)
        if len(sfx) > max_sfx:
            sfx = sfx[:max_sfx]
            fade = np.linspace(1.0, 0.0, int(22050 * 0.25), dtype=np.float32)
            sfx[-len(fade) :] *= fade

        spk = float(np.max(np.abs(sfx)))
        if spk > 10.0:
            sfx = sfx * (15000.0 / spk)

        delay = int(22050 * (0.22 if "door" in clip_name.lower() or "engine" in clip_name.lower() else 0.08))
        out_len = max(len(sfx), delay + len(voice_arr))
        mixed = np.zeros(out_len, dtype=np.float32)
        mixed[: len(sfx)] += sfx
        mixed[delay : delay + len(voice_arr)] += voice_arr
        mpk = float(np.max(np.abs(mixed)))
        if mpk > 29000.0:
            mixed = mixed * (29000.0 / mpk)
        return mixed
    except Exception as e:
        print(f"[AudioMix] Warning mixing {clip_name!r}: {e} (using voice only)")
        return voice_arr


def build_fsb5_pcm16(pcm_float: np.ndarray, sample_rate: int = 22050) -> tuple[bytes, int]:
    pcm_i16 = np.clip(pcm_float, -32767, 32767).astype(np.int16)
    n_samples = len(pcm_i16)
    raw = pcm_i16.tobytes()
    pad = (16 - (len(raw) % 16)) % 16
    pcm_padded = raw + (b"\x00" * pad)

    sample_hdr = (
        (0 & 1)
        | ((FREQ_IDX_22050 & 0xF) << 1)
        | (0 << 5)
        | (0 << 6)
        | ((n_samples & 0x3FFFFFFF) << 34)
    )
    main_hdr = struct.pack(
        "<4sIIIIIIQ16sQ",
        b"FSB5",
        1,
        1,
        8,
        0,
        len(pcm_padded),
        2,  # FMOD_SOUND_FORMAT_PCM16
        0,
        hashlib.md5(pcm_padded).digest(),
        0,
    )
    return main_hdr + struct.pack("<Q", sample_hdr) + pcm_padded, n_samples


def patch_audio_clips_and_resources(
    env,
    decoded_data_dir: Path,
    voices_dir: Path,
    dialogue_pack: dict,
    dirty_files: set[str],
) -> int:
    if not voices_dir.exists():
        print(f"[AudioPack] Voices dir {voices_dir} missing, skipping AudioClip replacement.")
        return 0

    clip_map = {c["old_clip_name"]: c for c in dialogue_pack.get("clips", [])}
    renamed_res_paths: dict[str, str] = {}
    replaced = 0

    # Open target .resource streams for appending FSB5 PCM16 blobs
    stream_buffers: dict[str, bytearray] = {}
    for res_name in ("sharedassets2.resource", "resources.resource"):
        rp = decoded_data_dir / res_name
        if rp.exists():
            stream_buffers[res_name] = bytearray(rp.read_bytes())

    for fname in ("sharedassets2.assets", "resources.assets"):
        af = env.file.files.get(fname)
        if not af or not hasattr(af, "objects"):
            continue
        default_res = "sharedassets2.resource" if fname == "sharedassets2.assets" else "resources.resource"
        for pid, obj in af.objects.items():
            if obj.type.name != "AudioClip":
                continue
            d = obj.read()
            old_name = d.m_Name
            entry = clip_map.get(old_name)
            if not entry:
                continue

            safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in old_name)
            wav_path = voices_dir / f"{safe}.wav"
            if not wav_path.exists():
                print(f"[AudioPack] Missing WAV {wav_path.name}, skipping {old_name!r}")
                continue

            voice_arr = read_wav_pcm16_22050(wav_path)
            if entry.get("mix_sfx"):
                voice_arr = mix_sfx_and_voice(obj, voice_arr, old_name)

            fsb_bytes, n_samples = build_fsb5_pcm16(voice_arr, 22050)
            buf = stream_buffers.setdefault(default_res, bytearray())
            # 16-byte align append offset
            while len(buf) % 16 != 0:
                buf.append(0)
            off = len(buf)
            buf.extend(fsb_bytes)

            if idx_checked := (replaced == 0):
                try:
                    import fsb5
                    parsed = fsb5.FSB5(fsb_bytes)
                    assert parsed.header.mode == 2 and len(parsed.samples) == 1
                    print(f"[AudioPack] Verified sample FSB5 PCM16 header ({old_name!r}, mode=2, samples={n_samples})")
                except Exception as ve:
                    print(f"[AudioPack] FSB5 verify warning: {ve}")

            tt = obj.read_typetree()
            new_name = entry["new_clip_name"]
            if new_name != old_name:
                tt["m_Name"] = new_name
                if fname == "resources.assets":
                    renamed_res_paths[f"familyvoices/{old_name.lower()}"] = f"familyvoices/{new_name.lower()}"
            tt["m_BitsPerSample"] = 16
            tt["m_Channels"] = 1
            tt["m_Frequency"] = 22050
            tt["m_Length"] = float(n_samples) / 22050.0
            tt["m_CompressionFormat"] = 0  # PCM
            tt["m_Resource"] = {
                "m_Source": default_res,
                "m_Offset": off,
                "m_Size": len(fsb_bytes),
            }
            obj.save_typetree(tt)
            dirty_files.add(fname)
            replaced += 1

    # Write updated .resource stream files
    for res_name, buf in stream_buffers.items():
        (decoded_data_dir / res_name).write_bytes(bytes(buf))
        print(f"[AudioPack] Wrote {res_name} ({len(buf)} bytes)")

    # Update ResourceManager container paths for renamed resources.assets voice clips
    if renamed_res_paths:
        ggm = env.file.files.get("globalgamemanagers")
        if ggm:
            for pid, obj in ggm.objects.items():
                if obj.type.name == "ResourceManager":
                    tt = obj.read_typetree()
                    cont = tt.get("m_Container", [])
                    rm_changed = False
                    for i, entry_item in enumerate(cont):
                        if isinstance(entry_item, dict):
                            k = entry_item.get("first", "")
                            if k.lower() in renamed_res_paths:
                                entry_item["first"] = renamed_res_paths[k.lower()]
                                rm_changed = True
                        else:
                            k, v = entry_item
                            if k.lower() in renamed_res_paths:
                                cont[i] = (renamed_res_paths[k.lower()], v)
                                rm_changed = True
                    if rm_changed:
                        obj.save_typetree(tt)
                        dirty_files.add("globalgamemanagers")
                        print(f"[AudioPack] Updated {len(renamed_res_paths)} ResourceManager voice paths")

    print(f"[AudioPack] Replaced {replaced} AudioClips with Hindi Fish Audio FSB5 streams")
    return replaced
