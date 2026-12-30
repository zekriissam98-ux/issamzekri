import asyncio
import logging
from pathlib import Path
from typing import Any

import edge_tts

log = logging.getLogger(__name__)


async def _synthesize_async(
    text: str,
    voice: str,
    out_audio: Path,
    rate: str = "+0%",
    volume: str = "+0%",
) -> list[dict[str, Any]]:
    """Synthesize speech and return word-boundary timings."""
    communicate = edge_tts.Communicate(text, voice=voice, rate=rate, volume=volume)
    timings: list[dict[str, Any]] = []
    out_audio.parent.mkdir(parents=True, exist_ok=True)
    with open(out_audio, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                # offset/duration are in 100-ns units
                start = chunk["offset"] / 10_000_000
                dur = chunk["duration"] / 10_000_000
                timings.append(
                    {
                        "text": chunk["text"],
                        "start": start,
                        "end": start + dur,
                    }
                )
    return timings


def synthesize(
    text: str,
    out_audio: str | Path,
    voice: str = "ar-SA-HamedNeural",
    rate: str = "+0%",
    volume: str = "+0%",
) -> dict[str, Any]:
    out_audio = Path(out_audio)
    log.info("Generating TTS with voice=%s -> %s", voice, out_audio)
    try:
        timings = asyncio.run(_synthesize_async(text, voice, out_audio, rate, volume))
    except RuntimeError:
        # in case an event loop is already running
        loop = asyncio.new_event_loop()
        try:
            timings = loop.run_until_complete(_synthesize_async(text, voice, out_audio, rate, volume))
        finally:
            loop.close()

    if not out_audio.exists() or out_audio.stat().st_size == 0:
        raise RuntimeError("TTS output was not created or is empty")

    return {
        "audio_path": str(out_audio),
        "voice": voice,
        "timings": timings,
        "word_count": len(timings),
    }


def synthesize_from_script(script_data: dict[str, Any], config: dict[str, Any], out_audio: Path) -> dict[str, Any]:
    tts_cfg = config.get("tts", {})
    voice = tts_cfg.get("voice", "ar-SA-HamedNeural")
    rate = tts_cfg.get("rate", "+0%")
    volume = tts_cfg.get("volume", "+0%")
    text = script_data["script"]
    return synthesize(text, out_audio, voice=voice, rate=rate, volume=volume)
