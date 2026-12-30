import argparse
import logging
from pathlib import Path
from typing import Any

from .analytics import analyze_and_recommend, record_run
from .collector import collect_from_sources
from .config import load_config, load_sources
from .metadata import build_metadata
from .publisher import ApprovalRequiredError, upload_video
from .script_writer import generate_from_item
from .subtitles import generate_subtitles
from .thumbnail import make_thumbnail
from .tts_engine import synthesize_from_script
from .utils import ROOT, load_json, save_json, safe_filename, setup_logging, utc_now_iso
from .selector import select_topics
from .video_maker import build_video

log = logging.getLogger(__name__)


def run_pipeline(config_path: str | None = None, mode_override: str | None = None) -> dict[str, Any]:
    config = load_config(config_path)
    setup_logging()
    log.info("=== %s pipeline start ===", config.get("project", {}).get("name", "HARD GAMING AI"))

    sources = load_sources()
    categories = config.get("content", {}).get("categories", ["fortnite", "anime", "gaming"])

    # 1) Collect
    items = collect_from_sources(sources, categories=categories)
    save_json(ROOT / "data" / "latest_items.json", items)
    log.info("Collected %d items total", len(items))

    # 2) Select
    selected = select_topics(
        items,
        categories=categories,
        max_topics=int(config.get("content", {}).get("max_topics_per_run", 1)),
        min_confidence=float(config.get("content", {}).get("min_confidence", 0.6)),
        require_trusted_source=bool(config.get("content", {}).get("require_trusted_source", True)),
        block_unconfirmed=bool(config.get("safety", {}).get("block_unconfirmed", True)),
        allowed_tiers=config.get("safety", {}).get("allowed_source_tiers", ["official", "trusted"]),
    )
    save_json(ROOT / "data" / "selected_topics.json", selected)

    if not selected:
        log.warning("No topics selected (after filters). Nothing to produce.")
        return {"status": "no_topics", "collected": len(items), "selected": 0}

    results = []
    for item in selected:
        result = produce_one(item, config, mode_override=mode_override)
        results.append(result)

    # 5) Analytics/recommendations
    report = analyze_and_recommend(config)

    summary = {
        "status": "ok",
        "collected": len(items),
        "selected": len(selected),
        "results": results,
        "recommendations": report.get("recommendations", []),
        "finished_at": utc_now_iso(),
    }
    save_json(ROOT / "data" / "last_run.json", summary)
    log.info("=== pipeline finished ===")
    return summary


def produce_one(item: dict[str, Any], config: dict[str, Any], mode_override: str | None = None) -> dict[str, Any]:
    mode = mode_override or config.get("content", {}).get("video_mode", "short")
    modes = ["short", "long"] if mode == "both" else [mode]

    produced = []
    for m in modes:
        produced.append(produce_one_mode(item, config, m))
    return {"topic_id": item.get("id"), "title": item.get("title"), "modes": produced}


def produce_one_mode(item: dict[str, Any], config: dict[str, Any], mode: str) -> dict[str, Any]:
    slug = safe_filename(item.get("title", "topic"))[:60]
    stamp = utc_now_iso().replace(":", "-").replace(".", "-")
    run_dir = ROOT / "output" / f"{stamp}_{mode}_{slug}"
    run_dir.mkdir(parents=True, exist_ok=True)

    # script
    local_cfg = dict(config)
    local_cfg.setdefault("content", {})
    local_cfg["content"] = dict(local_cfg["content"])
    local_cfg["content"]["video_mode"] = mode
    script_data = generate_from_item(item, local_cfg)
    save_json(run_dir / "script.json", script_data)
    (run_dir / "script.txt").write_text(script_data["script"], encoding="utf-8")

    # tts
    audio_path = run_dir / "voice.mp3"
    tts_result = synthesize_from_script(script_data, config, audio_path)
    save_json(run_dir / "tts.json", {k: v for k, v in tts_result.items() if k != "timings"})
    timings = tts_result.get("timings", [])

    # subtitles
    subtitle_path = run_dir / "subtitles.srt"
    sub_result = {"path": None, "cue_count": 0}
    if config.get("subtitles", {}).get("enabled", True):
        fallback_duration = None
        if not timings:
            try:
                from .video_maker import get_audio_duration
                fallback_duration = get_audio_duration(audio_path)
            except Exception:
                fallback_duration = float(script_data.get("estimated_seconds", 30))
        sub_result = generate_subtitles(
            timings,
            subtitle_path,
            fmt=config.get("subtitles", {}).get("format", "srt"),
            width=config.get("video", {}).get("width", 1080),
            height=config.get("video", {}).get("height", 1920),
            fallback_text=script_data.get("script"),
            fallback_duration=fallback_duration,
        )

    # video
    video_path = run_dir / "video.mp4"
    # adjust dimensions for long mode (landscape) unless user wants vertical
    video_cfg = dict(config)
    if mode == "long":
        video_cfg = dict(config)
        video_cfg["video"] = dict(config.get("video", {}))
        video_cfg["video"].setdefault("width", 1920)
        video_cfg["video"].setdefault("height", 1080)
        # if still vertical default, switch to landscape for long
        if video_cfg["video"]["width"] < video_cfg["video"]["height"]:
            video_cfg["video"]["width"] = 1920
            video_cfg["video"]["height"] = 1080

    video_result = build_video(
        script_data=script_data,
        audio_path=audio_path,
        out_path=video_path,
        config=video_cfg,
        subtitle_path=Path(sub_result["path"]) if sub_result.get("path") else None,
    )

    # thumbnail
    thumb_path = run_dir / "thumbnail.png"
    make_thumbnail(script_data.get("title", item.get("title", "")), thumb_path, config, category=item.get("category", "gaming"))

    # metadata
    meta = build_metadata(item, script_data, config, credits=(video_result.get("audio") or {}).get("credits"))
    save_json(run_dir / "audio.json", video_result.get("audio") or {})
    save_json(run_dir / "metadata.json", meta)
    (run_dir / "description.txt").write_text(meta["description"], encoding="utf-8")
    (run_dir / "title.txt").write_text(meta["youtube_title"], encoding="utf-8")

    # publish (guarded)
    publish_result = {"status": "skipped", "reason": "dry_run_or_not_approved"}
    try:
        publish_result = upload_video(video_path, meta, config, thumbnail_path=thumb_path)
        publish_result["status"] = "uploaded"
    except ApprovalRequiredError as e:
        publish_result = {"status": "blocked", "reason": str(e)}
        log.info("Publish blocked (safe): %s", e)
    except Exception as e:
        publish_result = {"status": "error", "reason": str(e)}
        log.exception("Publish error")

    record = {
        "topic_id": item.get("id"),
        "title": item.get("title"),
        "category": item.get("category"),
        "mode": mode,
        "source_url": item.get("url"),
        "source_name": item.get("source_name"),
        "confidence": item.get("confidence"),
        "run_dir": str(run_dir),
        "video_path": str(video_path),
        "thumbnail_path": str(thumb_path),
        "youtube_title": meta["youtube_title"],
        "publish": publish_result,
        "youtube_video_id": publish_result.get("video_id"),
    }
    save_json(run_dir / "run_record.json", record)
    record_run(record)
    return record


def main() -> None:
    parser = argparse.ArgumentParser(description="HARD GAMING AI pipeline")
    parser.add_argument("--config", default=None, help="Path to config.yaml")
    parser.add_argument("--mode", default=None, choices=["short", "long", "both"], help="Override video mode")
    args = parser.parse_args()
    result = run_pipeline(config_path=args.config, mode_override=args.mode)
    print(json_dumps(result))


def json_dumps(obj: Any) -> str:
    import json

    return json.dumps(obj, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
