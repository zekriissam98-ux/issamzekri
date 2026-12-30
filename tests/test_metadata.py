from src.metadata import build_metadata


def test_metadata_contains_source_and_hashtags():
    item = {
        "title": "New anime trailer released",
        "summary": "A new trailer was released.",
        "category": "anime",
        "source_name": "Anime News Network",
        "url": "https://example.com/anime",
    }
    script_data = {"title": "New anime trailer released"}
    meta = build_metadata(item, script_data, {"project": {"name": "HARD GAMING AI"}})
    assert "HARD GAMING AI" in meta["youtube_title"]
    assert "https://example.com/anime" in meta["description"]
    assert any("#Anime" == t or "#أنمي" == t for t in meta["hashtags"])
