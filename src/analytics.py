import logging
from pathlib import Path
from typing import Any

from .publisher import get_youtube_service
from .utils import ROOT, load_json, save_json, utc_now_iso

log = logging.getLogger(__name__)

HISTORY_PATH = ROOT / "data" / "history.json"


def load_history() -> list[dict[str, Any]]:
    return load_json(HISTORY_PATH, default=[])


def save_history(history: list[dict[str, Any]]) -> None:
    save_json(HISTORY_PATH, history)


def record_run(record: dict[str, Any]) -> None:
    history = load_history()
    record = dict(record)
    record.setdefault("recorded_at", utc_now_iso())
    history.append(record)
    save_history(history)
    log.info("Recorded run to %s", HISTORY_PATH)


def fetch_video_stats(video_ids: list[str], config: dict) -> list[dict[str, Any]]:
    """Fetch public/basic stats for videos using YouTube Data API (free quota applies)."""
    if not video_ids:
        return []
    youtube = get_youtube_service(config)
    resp = youtube.videos().list(part="snippet,statistics,contentDetails", id=",".join(video_ids)).execute()
    out = []
    for item in resp.get("items", []):
        stats = item.get("statistics", {})
        snippet = item.get("snippet", {})
        out.append(
            {
                "video_id": item.get("id"),
                "title": snippet.get("title"),
                "published_at": snippet.get("publishedAt"),
                "views": int(stats.get("viewCount", 0)),
                "likes": int(stats.get("likeCount", 0)),
                "comments": int(stats.get("commentCount", 0)),
                "fetched_at": utc_now_iso(),
            }
        )
    return out


def analyze_and_recommend(config: dict) -> dict[str, Any]:
    """
    Analyze recent performance and return simple recommendations.
    Uses local history + optionally YouTube stats if enabled.
    """
    history = load_history()
    uploaded = [h for h in history if h.get("youtube_video_id")]
    stats = []
    if config.get("analytics", {}).get("enabled") and uploaded:
        ids = [h["youtube_video_id"] for h in uploaded[-10:]]
        try:
            stats = fetch_video_stats(ids, config)
        except Exception as e:
            log.warning("Could not fetch YouTube stats: %s", e)

    # Simple local analysis
    categories = {}
    for h in history:
        cat = h.get("category", "unknown")
        categories.setdefault(cat, 0)
        categories[cat] += 1

    recommendations = []
    if not history:
        recommendations.append("لسا ما فيه بيانات كفاية. شغّل النظام كم مرة وجمع نتائج أول.")
    else:
        top_cat = max(categories, key=categories.get)
        recommendations.append(f"أكثر تصنيف اشتغلت عليه لين الحين: {top_cat}. جرّب توازن بين Fortnite/Anime/Gaming حسب التفاعل.")
    if stats:
        best = max(stats, key=lambda x: x.get("views", 0))
        recommendations.append(f"أفضل فيديو بالمشاهدات مؤخراً: {best.get('title')} ({best.get('views')} مشاهدة).")
        recommendations.append("كرر نمط العناوين والمواضيع اللي جابت مشاهدات أعلى، لكن بدون مبالغة أو Clickbait كاذب.")
    else:
        recommendations.append("فعّل analytics بعد ربط YouTube OAuth عشان نقرأ المشاهدات والتفاعل ونحسن تلقائياً.")

    report = {
        "generated_at": utc_now_iso(),
        "total_runs": len(history),
        "uploaded_count": len(uploaded),
        "categories": categories,
        "stats": stats,
        "recommendations": recommendations,
    }

    save_json(ROOT / "data" / "analytics_report.json", report)
    return report
