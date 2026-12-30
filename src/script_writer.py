import logging
import re
from typing import Any

from .utils import clamp

log = logging.getLogger(__name__)


def _clean_text(text: str) -> str:
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    return text


def _saudi_hook(item: dict) -> str:
    cat = item.get("category", "gaming")
    hooks = {
        "fortnite": "يا هلا والله لاعبين فورتنايت! عندنا خبر جديد ومهم، خلونا ندخل فيه على طول.",
        "anime": "يا هلا والله محبين الأنمي! في خبر حلو يستاهل توقف له، خلونا نشرحه بسرعة.",
        "gaming": "يا هلا والله يا قيمنق! في خبر قوي اليوم، وخذوا التفاصيل بشكل واضح وسريع.",
    }
    return hooks.get(cat, hooks["gaming"])


def _saudi_cta() -> str:
    return (
        "إذا الخبر عجبك، لا تنسى تضغط لايك وتشترك في قناة HARD GAMING AI "
        "عشان يوصلك كل جديد أول بأول. وقل لنا تحت بالتعليقات: وش رأيك في الخبر؟"
    )


def _source_line(item: dict) -> str:
    name = item.get("source_name") or "المصدر"
    return f"المصدر: {name}."


def _build_points(item: dict) -> list[str]:
    summary = _clean_text(item.get("summary", ""))
    title = _clean_text(item.get("title", ""))
    points: list[str] = []
    if summary:
        # split into rough sentences
        parts = re.split(r"(?<=[.!؟\n])\s+", summary)
        for p in parts:
            p = p.strip(" -•")
            if len(p) > 25:
                points.append(clamp(p, 220))
            if len(points) >= 3:
                break
    if not points and title:
        points.append(f"الخبر يتكلم عن: {title}.")
    return points


def generate_script(
    item: dict[str, Any],
    mode: str = "short",
    dialect: str = "saudi_white",
    target_seconds: int = 45,
) -> dict[str, Any]:
    """
    Generate a script dict. Default is template-based (free, no API).
    The script is in clear Saudi white dialect understandable across Arab audiences.
    """
    title = _clean_text(item.get("title", "خبر جديد"))
    category = item.get("category", "gaming")
    hook = _saudi_hook(item)
    points = _build_points(item)
    source_line = _source_line(item)

    intro = f"عنوان خبرنا اليوم: {title}."

    if mode == "long":
        body_lines = [
            hook,
            intro,
            "خلونا ناخذ التفاصيل وحدة وحدة وبشكل واضح.",
        ]
        for i, p in enumerate(points, 1):
            body_lines.append(f"النقطة {i}: {p}")
        body_lines.extend(
            [
                "وش معنى هالخبر لنا كلاعبين؟ ببساطة، أي تحديث أو إعلان زي هذا ممكن يغير أسلوب اللعب أو يعطينا محتوى جديد نستمتع فيه.",
                "طبعاً نحن ننقل لكم الخبر من مصدره، وإذا صار فيه تحديث رسمي زيادة بنرجع نوضح لكم على طول.",
                source_line,
                _saudi_cta(),
            ]
        )
    else:
        # short: tight and punchy
        body_lines = [hook, intro]
        if points:
            body_lines.append(f"الخلاصة: {points[0]}")
        if len(points) > 1:
            body_lines.append(f"وكمان: {points[1]}")
        body_lines.extend(
            [
                "تابعونا عشان نجيب لكم الجديد أول ما ينزل.",
                source_line,
                "اشتركوا في HARD GAMING AI.",
            ]
        )

    script_text = "\n".join(body_lines).strip()
    script_text = _enforce_no_rumor_language(script_text, item)

    sections = {
        "hook": hook,
        "title": title,
        "points": points,
        "source": source_line,
        "cta": _saudi_cta(),
    }

    word_count = len(script_text.split())
    est_seconds = max(15, int(word_count / 2.2))  # rough Arabic narration pace

    return {
        "mode": mode,
        "dialect": dialect,
        "category": category,
        "title": title,
        "script": script_text,
        "sections": sections,
        "word_count": word_count,
        "estimated_seconds": est_seconds,
        "source_url": item.get("url"),
        "source_name": item.get("source_name"),
        "confidence": item.get("confidence"),
    }


def _enforce_no_rumor_language(script: str, item: dict) -> str:
    # If the source itself was flagged as rumor-suspect but passed (official), add caution.
    if item.get("is_rumor_suspect") and item.get("tier") != "official":
        script += "\nتنبيه: هذا الخبر لسه غير مؤكد بشكل كامل، فننتظر التأكيد الرسمي."
    return script


def generate_from_item(item: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    content = config.get("content", {})
    script_cfg = config.get("script", {})
    mode = content.get("video_mode", "short")
    dialect = config.get("project", {}).get("dialect", "saudi_white")
    if mode == "both":
        # default to short for main run; caller can request both explicitly
        mode = "short"
    target = script_cfg.get("target_shorts_seconds", 45) if mode == "short" else script_cfg.get("target_long_seconds", 240)
    return generate_script(item, mode=mode, dialect=dialect, target_seconds=target)
