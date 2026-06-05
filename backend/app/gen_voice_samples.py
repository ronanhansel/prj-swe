"""Pre-render one short narration sample per Orpheus persona.

The teacher's AI Lecturer card previews voices by playing these static WAVs
(served from frontend/public/voices/), so previewing never calls the Groq API.
Re-run whenever settings.tts_voices changes.

Run with:  uv run python -m app.gen_voice_samples
"""
from __future__ import annotations

from pathlib import Path

from app.ai import llm_client
from app.config import settings

SAMPLE_TEXT = "Hi, I'm your AI lecturer. This is how I'll sound as I walk you through each lesson."

# backend/app/gen_voice_samples.py -> repo root -> frontend/public/voices
OUT_DIR = Path(__file__).resolve().parents[2] / "frontend" / "public" / "voices"


def run() -> None:
    if settings.tts_provider != "groq":
        raise SystemExit(
            "TTS_PROVIDER is not 'groq'; set it (and GROQ_API_KEY) to render samples."
        )
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Writing {len(settings.tts_voices)} samples to {OUT_DIR}")
    for voice in settings.tts_voices:
        dest = OUT_DIR / f"{voice}.wav"
        try:
            audio = llm_client.groq_tts(SAMPLE_TEXT, voice=voice)
        except llm_client.LLMUnavailable as e:
            print(f"  ✗ {voice}: {e}")
            continue
        dest.write_bytes(audio)
        print(f"  ✓ {voice}.wav ({len(audio):,} bytes)")
    print("Done.")


if __name__ == "__main__":
    run()
