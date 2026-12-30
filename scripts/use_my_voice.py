import argparse
import json
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import load_config
from src.metadata import build_metadata
from src.subtitles import generate_subtitles
from src.thumbnail import make_thumbnail
from src.utils import load_json, save_json, safe_filename, setup_logging, utc_now_iso
from src.video_maker import build_video, get_audio_duration


def main() -> None:
    ap = argparse.ArgumentParser(description="Build a Short using YOUR OWN recorded voice (no TTS, no upload).")
    ap.add_argument("--audio", default=str(ROOT / "input" / "voice.wav"),
                    help="Your recording (wav/mp3/m4a). Default: input/voice.wav")
    ap.add_argument("--script-json", default=str(ROOT / "input" / "script.json"))
    ap.add_argument("--out-dir", default=None)
    args = ap.parse_args()

    setup_logging()
    logging.getLogger("src.video_maker").setLevel(logging.INFO)

    audio = Path(args.audio)
    if not audio.exists():
        raise SystemExit(
            f"Audio not found: {audio}\n"
            "Put your recording at input/voice.wav (wav/mp3/m4a) then run again."
        )
    script_data = load_json(Path(args.script_json))
    config = load_config()

    slug = safe_filename(script_data.get("title", "video"))[:50]
    stamp = utc_now_iso().replace(":", "-").replace(".", "-")
    run_dir = Path(args.out_dir) if args.out_dir else ROOT / "output" / f"{stamp}_own_voice_{slug}"
    run_dir.mkdir(parents=True, exist_ok=True)
    save_json(run_dir / "script.json", script_data)
    (run_dir / "script.txt").write_text(script_data.get("script", ""), encoding="utf-8")

    duration = get_audio_duration(audio)
    print(f"[own-voice] audio: {audio} ({duration:.2f}s)")

    sub_result = {"path": None, "cue_count": 0}
    subtitle_path = run_dir / "subtitles.srt"
    if config.get("subtitles", {}).get("enabled", True):
        vcfg = config.get("video", {})
        sub_result = generate_subtitles(
            [],
            subtitle_path,
            fmt=config.get("subtitles", {}).get("format", "srt"),
            width=int(vcfg.get("width", 1080)),
            height=int(vcfg.get("height", 1920)),
            fallback_text=script_data.get("script"),
            fallback_duration=duration,
        )

    video_result = build_video(
        script_data=script_data,
        audio_path=audio,
        out_path=run_dir / "video.mp4",
        config=config,
        subtitle_path=Path(sub_result["path"]) if sub_result.get("path") else None,
    )

    thumb_path = run_dir / "thumbnail.png"
    make_thumbnail(script_data.get("title", "HARD GAMING AI"), thumb_path, config,
                   category=script_data.get("category", "gaming"))

    item = {
        "title": script_data.get("title"),
        "summary": script_data.get("title"),
        "category": script_data.get("category", "gaming"),
        "source_name": script_data.get("source_name"),
        "url": script_data.get("source_url"),
    }
    audio_info = video_result.get("audio") or {}
    meta = build_metadata(item, script_data, config, credits=audio_info.get("credits"))
    save_json(run_dir / "audio.json", audio_info)
    save_json(run_dir / "metadata.json", meta)
    (run_dir / "description.txt").write_text(meta["description"], encoding="utf-8")
    (run_dir / "title.txt").write_text(meta["youtube_title"], encoding="utf-8")

    print(json.dumps({
        "run_dir": str(run_dir),
        "video_path": video_result["video_path"],
        "duration_seconds": video_result["duration_seconds"],
        "subtitles": sub_result,
        "audio": audio_info,
        "publish": "preview only (not uploaded)",
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
