#!/usr/bin/env python3
"""Generate all Hindi voice WAVs (22050Hz mono PCM16) from config/dialogue_pack.json using Fish Audio free models."""

import argparse
from array import array
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import struct
import time
import urllib.request
import wave
from pathlib import Path


def extract_pcm16_mono_22050(wav_bytes: bytes) -> bytes:
    """Parse Fish Audio streamed WAV (ignores 0x7fffffff placeholder size) and convert cleanly to 22050Hz mono PCM16."""
    if len(wav_bytes) < 44 or wav_bytes[:4] != b"RIFF":
        raise ValueError("Invalid WAV response")
    pos = 12
    channels, sr, bits = 1, 44100, 16
    pcm_raw = None
    while pos + 8 <= len(wav_bytes):
        cid = wav_bytes[pos : pos + 4]
        csz = struct.unpack_from("<I", wav_bytes, pos + 4)[0]
        if cid == b"fmt ":
            _, channels, sr, _, _, bits = struct.unpack_from("<HHIIHH", wav_bytes, pos + 8)
            pos += 8 + csz + (csz & 1)
        elif cid == b"data":
            pcm_raw = wav_bytes[pos + 8 :]
            break
        else:
            pos += 8 + csz + (csz & 1)
    if not pcm_raw:
        raise ValueError("No data chunk in WAV")

    frame_bytes = (bits // 8) * channels
    usable = (len(pcm_raw) // frame_bytes) * frame_bytes
    samples = array("h")
    samples.frombytes(pcm_raw[:usable])
    if channels > 1:
        mono = [int(sum(samples[i : i + channels]) / channels) for i in range(0, len(samples), channels)]
    else:
        mono = list(samples)

    # Trim leading/trailing near-silence (>40ms)
    peak_raw = max((abs(x) for x in mono), default=0)
    if peak_raw > 0:
        thresh = peak_raw * 0.015
        first = next((i for i, x in enumerate(mono) if abs(x) > thresh), 0)
        last = next((i for i in range(len(mono) - 1, -1, -1) if abs(mono[i]) > thresh), len(mono) - 1)
        pad = int(sr * 0.04)
        mono = mono[max(0, first - pad) : min(len(mono), last + pad + 1)]

    # Downsample cleanly to 22050Hz
    if sr == 44100 and len(mono) >= 2:
        mono = [(mono[i] + mono[i + 1]) // 2 for i in range(0, len(mono) - 1, 2)]
    elif sr != 22050 and len(mono) > 1:
        new_len = max(1, int(round(len(mono) * 22050.0 / sr)))
        scale = (len(mono) - 1) / max(1, new_len - 1)
        mono = [int(mono[min(len(mono) - 1, int(round(i * scale)))]) for i in range(new_len)]

    pk = max((abs(x) for x in mono), default=0)
    if pk > 10:
        gain = 27800.0 / pk
        mono = [max(-32767, min(32767, int(x * gain))) for x in mono]
    out = array("h", mono)
    return out.tobytes()


def write_wav_22050(out_wav: Path, pcm_bytes: bytes) -> None:
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(22050)
        wf.writeframes(pcm_bytes)


def _tts_pcm22k(api_key: str, api_url: str, primary: str, fallback: str, ref_id: str, text: str) -> bytes:
    last_err = None
    for attempt in range(4):
        model = primary if attempt < 2 else fallback
        payload = {"text": text, "format": "wav"}
        if ref_id and not ref_id.startswith("REPLACE_WITH_"):
            payload["reference_id"] = ref_id
        req = urllib.request.Request(
            api_url,
            method="POST",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "model": model,
                "User-Agent": "curl/8.0",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                wav_raw = resp.read()
            return extract_pcm16_mono_22050(wav_raw)
        except Exception as e:
            last_err = e
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"TTS failed for {text[:40]!r}: {last_err}")


def synthesize_one(api_key: str, api_url: str, primary: str, fallback: str, item: dict, voices: dict, out_dir: Path, force: bool = False) -> str:
    clip_name = item["old_clip_name"]
    safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in clip_name)
    out_wav = out_dir / f"{safe}.wav"
    if (not force) and out_wav.exists() and out_wav.stat().st_size > 1000:
        return f"SKIP {out_wav.name}"

    turns = item.get("dialogue_turns")
    if turns:
        gap = b"\x00" * (int(22050 * 0.18) * 2)  # 180ms pause between speakers
        parts = []
        for idx, t in enumerate(turns):
            ttxt = (t.get("text") or "").strip()
            if not ttxt:
                continue
            ref_id = voices.get(t.get("role", "narrator"), "")
            pcm = _tts_pcm22k(api_key, api_url, primary, fallback, ref_id, ttxt)
            if idx > 0:
                parts.append(gap)
            parts.append(pcm)
        if not parts:
            return f"EMPTY {clip_name}"
        pcm_22k = b"".join(parts)
        write_wav_22050(out_wav, pcm_22k)
        dur = len(pcm_22k) / (22050 * 2)
        return f"OK [MULTI-{len(turns)}] {out_wav.name} ({dur:.2f}s)"

    role = item.get("role", "narrator")
    ref_id = voices.get(role, "")
    text = (item.get("tts_text") or item.get("new_text") or "").strip()
    if not text:
        return f"EMPTY {clip_name}"

    pcm_22k = _tts_pcm22k(api_key, api_url, primary, fallback, ref_id, text)
    write_wav_22050(out_wav, pcm_22k)
    dur = len(pcm_22k) / (22050 * 2)
    return f"OK [{primary}] {out_wav.name} ({dur:.2f}s)"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/dialogue_pack.json")
    parser.add_argument("--out-dir", default="assets_voices")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    api_key = os.environ.get("FISH_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("FISH_API_KEY environment variable is required.")

    pack = json.loads(Path(args.config).read_text(encoding="utf-8"))
    fish = pack["fish_audio"]
    api_url = fish["api_url"]
    primary = fish.get("primary_model", "s3-pro-free")
    fallback = fish.get("fallback_model", "s2.1-pro-free")
    voices = fish["voices"]
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    clips = pack["clips"]
    done = 0
    errors = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(synthesize_one, api_key, api_url, primary, fallback, item, voices, out_dir, args.force): item for item in clips}
        for fut in as_completed(futs):
            done += 1
            try:
                msg = fut.result()
                if done % 15 == 0 or done == len(clips) or not msg.startswith("SKIP"):
                    print(f"[{done}/{len(clips)}] {msg}", flush=True)
            except Exception as e:
                errors.append(str(e))
                print(f"[{done}/{len(clips)}] ERR: {e}", flush=True)

    if errors:
        raise SystemExit(f"Completed with {len(errors)} errors: {errors[:5]}")
    print(f"All {len(clips)} voice WAVs ready in {out_dir}")


if __name__ == "__main__":
    main()
