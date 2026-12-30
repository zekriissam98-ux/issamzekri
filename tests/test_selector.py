from src.selector import select_topics


def test_selector_blocks_rumor_and_picks_official():
    items = [
        {
            "id": "1",
            "title": "Fortnite leak says something big",
            "summary": "A leaked rumor suggests ...",
            "url": "https://example.com/leak",
            "source_name": "Random",
            "category": "fortnite",
            "tier": "trusted",
            "published_at": "2026-12-30T10:00:00+00:00",
        },
        {
            "id": "2",
            "title": "Fortnite announces new season update",
            "summary": "Epic Games announced a new update for Fortnite with new content.",
            "url": "https://www.fortnite.com/news/1",
            "source_name": "Fortnite Official Blog",
            "category": "fortnite",
            "tier": "official",
            "published_at": "2026-12-30T09:00:00+00:00",
        },
    ]
    selected = select_topics(
        items,
        categories=["fortnite", "anime", "gaming"],
        max_topics=1,
        min_confidence=0.5,
        require_trusted_source=True,
        block_unconfirmed=True,
        allowed_tiers=["official", "trusted"],
    )
    assert len(selected) == 1
    assert selected[0]["id"] == "2"
    assert selected[0]["tier"] == "official"
