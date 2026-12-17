#!/usr/bin/env python3
"""Generate character voice WAV files from config/dialogue_pack.json using the Fish Audio TTS API."""

import argparse
import json
import os
import urllib.request
from pathlib import Path


def synthesize_line(api_key: str, api_url: str, text: str, reference_id: str, out_wav: Path) -> None:
    payload = {
        "text": text,
        "format": "wav",
        "sample_rate": 22050,
    }
    if reference_id and not reference_id.startswith("REPLACE_WITH_"):
        payload["reference_id"] = reference_id

    req = urllib.request.Request(
        api_url,
        method="POST",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "model": "s1",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        out_wav.write_bytes(resp.read())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/dialogue_pack.json")
    parser.add_argument("--out-dir", default="assets_voices")
    parser.add_argument("--only-enabled", action="store_true", default=True)
    args = parser.parse_args()

    api_key = os.environ.get("FISH_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("FISH_API_KEY environment variable is required.")

    pack = json.loads(Path(args.config).read_text(encoding="utf-8"))
    fish = pack["fish_audio"]
    voices = fish["voices"]
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    count = 0
    for item in pack["clips"]:
        if args.only_enabled and not item.get("enabled"):
            continue
        text = (item.get("new_text") or "").strip()
        if not text:
            continue
        clip_name = item["clip_name"]
        role = item.get("role", "narrator")
        ref_id = voices.get(role, "")
        safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in clip_name)
        out_wav = out_dir / f"{safe}.wav"
        synthesize_line(api_key, fish["api_url"], text, ref_id, out_wav)
        count += 1
        print(f"[FishAudio] Generated {out_wav.name} ({role})")

    print(f"Done. Generated {count} WAV files in {out_dir}")


if __name__ == "__main__":
    main()
