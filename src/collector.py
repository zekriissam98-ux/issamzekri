import hashlib
import logging
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import feedparser
import requests

from .utils import clamp, utc_now_iso

log = logging.getLogger(__name__)

USER_AGENT = "HARD-GAMING-AI/1.0 (+https://github.com/your-channel/hard-gaming-ai; news collector)"


def _parse_date(entry: dict) -> str | None:
    for key in ("published", "updated", "created"):
        val = entry.get(key)
        if not val:
            continue
        try:
            dt = parsedate_to_datetime(val)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc).isoformat()
        except Exception:
            pass
    # feedparser struct_time
    for key in ("published_parsed", "updated_parsed"):
        st = entry.get(key)
        if st:
            try:
                dt = datetime(*st[:6], tzinfo=timezone.utc)
                return dt.isoformat()
            except Exception:
                pass
    return None


def _id_for(url: str, title: str) -> str:
    base = (url or title).strip().lower()
    return hashlib.sha1(base.encode("utf-8")).hexdigest()[:16]


def fetch_rss(source: dict, timeout: int = 20) -> list[dict[str, Any]]:
    url = source["url"]
    headers = {"User-Agent": USER_AGENT}
    log.info("Fetching RSS: %s (%s)", source.get("name"), url)
    resp = requests.get(url, headers=headers, timeout=timeout)
    resp.raise_for_status()
    feed = feedparser.parse(resp.content)
    items: list[dict[str, Any]] = []
    for entry in feed.entries:
        title = (entry.get("title") or "").strip()
        link = (entry.get("link") or "").strip()
        summary = (entry.get("summary") or entry.get("description") or "").strip()
        summary = clamp(replace_html(summary), 600)
        if not title or not link:
            continue
        items.append(
            {
                "id": _id_for(link, title),
                "title": title,
                "url": link,
                "summary": summary,
                "published_at": _parse_date(entry),
                "source_name": source.get("name"),
                "source_url": url,
                "category": source.get("category", "gaming"),
                "tier": source.get("tier", "trusted"),
                "collected_at": utc_now_iso(),
            }
        )
    log.info("Fetched %d items from %s", len(items), source.get("name"))
    return items


def replace_html(text: str) -> str:
    import re

    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def collect_from_sources(sources: list[dict], categories: list[str] | None = None) -> list[dict[str, Any]]:
    all_items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for src in sources:
        if not src.get("enabled", True):
            continue
        if categories and src.get("category") not in categories:
            # allow gaming sources to also be useful generally, but respect filter
            pass
        try:
            items = fetch_rss(src)
        except Exception as e:
            log.warning("Failed to fetch %s: %s", src.get("name"), e)
            continue
        for item in items:
            if item["id"] in seen:
                continue
            seen.add(item["id"])
            all_items.append(item)
    # sort newest first (None last)
    def sort_key(x: dict):
        return x.get("published_at") or ""

    all_items.sort(key=sort_key, reverse=True)
    return all_items
