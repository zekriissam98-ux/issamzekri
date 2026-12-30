import logging
import re
from datetime import datetime, timezone
from typing import Any

log = logging.getLogger(__name__)

# Keywords that boost relevance per category
KEYWORDS = {
    "fortnite": [
        "fortnite", "epic games", "battle royale", "season", "chapter", "live event",
        "fortnite crew", "unreal editor", "uefn", "v-bucks", "tournament", "fncs",
    ],
    "anime": [
        "anime", "manga", "season 2", "season 3", "trailer", "episode", "film",
        "movie", "adaptation", "crunchyroll", "one piece", "naruto", "jujutsu",
        "demon slayer", "attack on titan", "solo leveling",
    ],
    "gaming": [
        "game", "gaming", "xbox", "playstation", "pc", "nintendo", "steam",
        "release", "update", "patch", "trailer", "gameplay", "review", "esports",
    ],
}

RUMOR_WORDS = [
    "rumor", "rumour", "leak", "leaked", "speculation", "supposedly", "might",
    "could be", "reportedly", "unconfirmed", "insider claims", "alleged",
    "تسريب", "إشاعة", "غير مؤكد", "مزعوم",
]

OFFICIAL_BOOST = {"official": 0.25, "trusted": 0.1, "community": -0.2}


def _recency_score(published_at: str | None) -> float:
    if not published_at:
        return 0.2
    try:
        dt = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
        age_hours = (datetime.now(timezone.utc) - dt.astimezone(timezone.utc)).total_seconds() / 3600
    except Exception:
        return 0.2
    if age_hours < 0:
        age_hours = 0
    # fresh news gets higher score; decay over a week
    return max(0.0, 1.0 - (age_hours / (24 * 7)))


def _keyword_score(text: str, category: str) -> float:
    text_l = text.lower()
    kws = KEYWORDS.get(category, []) + KEYWORDS.get("gaming", [])
    hits = sum(1 for kw in kws if kw.lower() in text_l)
    return min(1.0, hits / 5)


def _rumor_penalty(text: str) -> float:
    text_l = text.lower()
    hits = sum(1 for w in RUMOR_WORDS if w.lower() in text_l)
    return min(0.6, hits * 0.2)


def score_item(item: dict[str, Any], target_categories: list[str]) -> dict[str, Any]:
    text = f"{item.get('title','')} {item.get('summary','')}"
    category = item.get("category", "gaming")
    recency = _recency_score(item.get("published_at"))
    relevance = _keyword_score(text, category)
    tier = item.get("tier", "trusted")
    tier_boost = OFFICIAL_BOOST.get(tier, 0.0)
    rumor = _rumor_penalty(text)

    # confidence: higher for official + fresh + no rumor
    confidence = 0.45 + tier_boost + (recency * 0.2) - rumor
    confidence = max(0.0, min(1.0, confidence))

    # final score
    score = (recency * 0.45) + (relevance * 0.35) + (tier_boost * 0.4) - (rumor * 0.5)
    # category preference
    if category in target_categories:
        score += 0.1

    enriched = dict(item)
    enriched["score"] = round(score, 4)
    enriched["confidence"] = round(confidence, 4)
    enriched["is_rumor_suspect"] = rumor > 0
    enriched["score_breakdown"] = {
        "recency": round(recency, 4),
        "relevance": round(relevance, 4),
        "tier_boost": tier_boost,
        "rumor_penalty": round(rumor, 4),
    }
    return enriched


def select_topics(
    items: list[dict[str, Any]],
    categories: list[str],
    max_topics: int = 1,
    min_confidence: float = 0.6,
    require_trusted_source: bool = True,
    block_unconfirmed: bool = True,
    allowed_tiers: list[str] | None = None,
) -> list[dict[str, Any]]:
    allowed_tiers = allowed_tiers or ["official", "trusted"]
    scored = [score_item(it, categories) for it in items]
    # filter by category
    scored = [it for it in scored if it.get("category") in categories]
    # filter by tier
    if require_trusted_source:
        scored = [it for it in scored if it.get("tier") in allowed_tiers]
    # filter rumors/unconfirmed
    if block_unconfirmed:
        scored = [it for it in scored if not it.get("is_rumor_suspect") or it.get("tier") == "official"]
    # filter confidence
    scored = [it for it in scored if it.get("confidence", 0) >= min_confidence]

    scored.sort(key=lambda x: (x.get("score", 0), x.get("published_at") or ""), reverse=True)

    # avoid near-duplicate titles
    selected: list[dict[str, Any]] = []
    seen_titles: list[str] = []
    for item in scored:
        title = re.sub(r"\W+", " ", item.get("title", "").lower()).strip()
        if any(_too_similar(title, t) for t in seen_titles):
            continue
        selected.append(item)
        seen_titles.append(title)
        if len(selected) >= max_topics:
            break

    log.info("Selected %d topics out of %d candidates", len(selected), len(scored))
    return selected


def _too_similar(a: str, b: str) -> bool:
    if not a or not b:
        return False
    a_words = set(a.split())
    b_words = set(b.split())
    if not a_words or not b_words:
        return False
    overlap = len(a_words & b_words) / max(1, min(len(a_words), len(b_words)))
    return overlap > 0.8
