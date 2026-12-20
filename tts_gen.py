"""tts_gen.py — Single-pass Gemini 3.8 Flash TTS (`Aoede`) generator.

Strictly follows PRODUCTION_GUIDE.md (v1.19):
- Sends ONLY pure spoken narration text (zero style prompt leakage)
- Generates the entire narration in ONE API call
- Uses ONLY gentle `silenceremove` (zero `atempo` / `rubberband`)
"""

import argparse
import base64
import json
import os
import subprocess as sp
import urllib.request
from pathlib import Path


def call_gemini_tts(text: str, api_key: str, model: str = "gemini-3.8-flash-tts", voice: str = "Aoede") -> bytes:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": text.strip()}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "prebuiltVoiceConfig": {"voiceName": voice}
                }
            },
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    audio_b64 = data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]
    return base64.b64decode(audio_b64)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--script", type=Path, default=Path("narration_ja.txt"))
    ap.add_argument("--out", type=Path, default=Path("out/voice_ja_v01.wav"))
    ap.add_argument("--model", default="gemini-3.8-flash-tts")
    ap.add_argument("--voice", default="Aoede")
    args = ap.parse_args()

    api_key = (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()
    if not api_key:
        raise SystemExit("GEMINI_API_KEY is not set.")

    text = args.script.read_text(encoding="utf-8").strip()
    print(f"Generating single-pass TTS ({args.model} / {args.voice}) for {len(text)} chars...")
    raw_bytes = call_gemini_tts(text, api_key, model=args.model, voice=args.voice)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    raw_pcm = args.out.with_suffix(".raw.wav")
    raw_pcm.write_bytes(raw_bytes)
    in_args = ["-i", str(raw_pcm)] if raw_bytes[:4] == b"RIFF" else ["-f", "s16le", "-ar", "24000", "-ac", "1", "-i", str(raw_pcm)]

    sp.run([
        "ffmpeg", "-y", "-loglevel", "error",
        *in_args,
        "-af", "silenceremove=start_periods=1:start_threshold=-40dB:stop_periods=-1:stop_threshold=-40dB:stop_duration=0.16",
        "-ar", "48000", "-ac", "1",
        str(args.out),
    ], check=True)
    raw_pcm.unlink(missing_ok=True)

    dur = float(sp.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(args.out)
    ], text=True).strip())
    print(f"Saved {args.out} ({dur:.3f}s)")


if __name__ == "__main__":
    main()
