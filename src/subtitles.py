import logging
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)


def _fmt_srt_time(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    ms = int(round(seconds * 1000))
    h = ms // 3_600_000
    ms %= 3_600_000
    m = ms // 60_000
    ms %= 60_000
    s = ms // 1000
    ms %= 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _fmt_ass_time(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    cs = int(round(seconds * 100))
    h = cs // 360000
    cs %= 360000
    m = cs // 6000
    cs %= 6000
    s = cs // 100
    cs %= 100
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def timings_to_cues(
    timings: list[dict[str, Any]],
    max_words: int = 6,
    max_duration: float = 2.8,
) -> list[dict[str, Any]]:
    cues: list[dict[str, Any]] = []
    if not timings:
        return cues
    chunk: list[dict[str, Any]] = []
    chunk_start = timings[0]["start"]
    for t in timings:
        if not chunk:
            chunk_start = t["start"]
        chunk.append(t)
        duration = t["end"] - chunk_start
        text = " ".join(x["text"].strip() for x in chunk).strip()
        if len(chunk) >= max_words or duration >= max_duration or text.endswith((".", "؟", "!", "،")):
            cues.append({"start": chunk_start, "end": t["end"], "text": text})
            chunk = []
    if chunk:
        cues.append(
            {
                "start": chunk_start,
                "end": chunk[-1]["end"],
                "text": " ".join(x["text"].strip() for x in chunk).strip(),
            }
        )
    # avoid zero-length cues
    fixed = []
    for c in cues:
        if c["end"] <= c["start"]:
            c["end"] = c["start"] + 0.5
        if c["text"]:
            fixed.append(c)
    return fixed


def write_srt(cues: list[dict[str, Any]], out_path: str | Path) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for i, cue in enumerate(cues, 1):
        lines.append(str(i))
        lines.append(f"{_fmt_srt_time(cue['start'])} --> {_fmt_srt_time(cue['end'])}")
        lines.append(cue["text"])
        lines.append("")
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def write_ass(cues: list[dict[str, Any]], out_path: str | Path, width: int = 1080, height: int = 1920) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,54,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3,0,2,60,60,120,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    for cue in cues:
        text = cue["text"].replace("\n", "\\N")
        events.append(f"Dialogue: 0,{_fmt_ass_time(cue['start'])},{_fmt_ass_time(cue['end'])},Default,,0,0,0,,{text}")
    out_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out_path


def approximate_timings_from_text(text: str, total_seconds: float, words_per_cue: int = 6) -> list[dict[str, Any]]:
    """Fallback when TTS doesn't return word boundaries."""
    words = [w for w in text.replace("\n", " ").split() if w.strip()]
    if not words or total_seconds <= 0:
        return []
    # distribute evenly
    per_word = total_seconds / max(1, len(words))
    timings = []
    t = 0.0
    for w in words:
        start = t
        end = t + per_word
        timings.append({"text": w, "start": start, "end": end})
        t = end
    return timings


def generate_subtitles(
    timings: list[dict[str, Any]],
    out_path: str | Path,
    fmt: str = "srt",
    width: int = 1080,
    height: int = 1920,
    fallback_text: str | None = None,
    fallback_duration: float | None = None,
) -> dict[str, Any]:
    cues = timings_to_cues(timings)
    if not cues and fallback_text and fallback_duration:
        approx = approximate_timings_from_text(fallback_text, fallback_duration)
        cues = timings_to_cues(approx)
        log.info("Used approximate subtitle timings (%d cues)", len(cues))
    if fmt.lower() == "ass":
        path = write_ass(cues, out_path, width=width, height=height)
    else:
        path = write_srt(cues, out_path)
    log.info("Wrote %d subtitle cues to %s", len(cues), path)
    return {"path": str(path), "cue_count": len(cues), "format": fmt.lower()}
