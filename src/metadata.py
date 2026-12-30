import logging
from typing import Any

from .utils import clamp

log = logging.getLogger(__name__)


def build_metadata(
    item: dict[str, Any],
    script_data: dict[str, Any],
    config: dict[str, Any],
    credits: list[str] | None = None,
) -> dict[str, Any]:
    title = script_data.get("title") or item.get("title") or "خبر قيمنق جديد"
    category = item.get("category", "gaming")

    # YouTube title (keep under ~100 chars)
    yt_title = clamp(f"{title} | HARD GAMING AI", 100)

    hashtags = _hashtags_for(category)
    description = _build_description(item, script_data, hashtags, credits=credits)

    tags = _tags_for(category, title)

    return {
        "youtube_title": yt_title,
        "description": description,
        "tags": tags,
        "hashtags": hashtags,
        "category": category,
        "source_url": item.get("url"),
        "source_name": item.get("source_name"),
    }


def _hashtags_for(category: str) -> list[str]:
    base = ["#HARD_GAMING_AI", "#Gaming", "#ألعاب"]
    extra = {
        "fortnite": ["#Fortnite", "#فورتنايت", "#EpicGames"],
        "anime": ["#Anime", "#أنمي", "#AnimeNews"],
        "gaming": ["#GamingNews", "#أخبار_الألعاب", "#PCGaming"],
    }
    return base + extra.get(category, extra["gaming"])


def _tags_for(category: str, title: str) -> list[str]:
    common = ["hard gaming ai", "gaming news", "أخبار ألعاب", "شورتس", "shorts"]
    cat_tags = {
        "fortnite": ["fortnite", "فورتنايت", "fortnite news", "epic games", "fortnite update"],
        "anime": ["anime", "أنمي", "anime news", "crunchyroll", "manga"],
        "gaming": ["gaming", "video games", "ps5", "xbox", "pc gaming"],
    }
    # add a few words from title (simple)
    words = [w for w in title.replace("|", " ").split() if len(w) > 3][:4]
    return list(dict.fromkeys(common + cat_tags.get(category, []) + words))[:25]


def _build_description(
    item: dict,
    script_data: dict,
    hashtags: list[str],
    credits: list[str] | None = None,
) -> str:
    source_name = item.get("source_name") or "المصدر"
    source_url = item.get("url") or ""
    summary = clamp(item.get("summary") or script_data.get("title") or "", 400)
    lines = [
        f"🔥 {script_data.get('title')}",
        "",
        summary,
        "",
        "📌 في قناة HARD GAMING AI نغطي أخبار فورتنايت والأنمي والألعاب بشكل سريع وواضح باللهجة السعودية البيضاء.",
        "",
        f"📰 المصدر: {source_name}",
        f"🔗 {source_url}",
        "",
        "⚠️ ننقل الأخبار من مصادر موثوقة. إذا فيه تحديث رسمي جديد بننشره لكم.",
    ]
    if credits:
        lines += ["", "🎵 الموسيقى / Credits:"] + list(credits)
    lines += ["", " ".join(hashtags)]
    return "\n".join(lines).strip()
