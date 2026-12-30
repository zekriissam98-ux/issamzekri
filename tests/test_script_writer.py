from src.script_writer import generate_script


def test_script_is_saudi_white_and_has_source():
    item = {
        "title": "Fortnite launches new update",
        "summary": "Epic Games released a new Fortnite update with bug fixes and new items.",
        "category": "fortnite",
        "source_name": "Fortnite Official Blog",
        "url": "https://www.fortnite.com/news/x",
        "confidence": 0.9,
        "tier": "official",
    }
    result = generate_script(item, mode="short")
    script = result["script"]
    assert "يا هلا" in script
    assert "HARD GAMING AI" in script
    assert "المصدر" in script
    assert result["mode"] == "short"
    assert result["estimated_seconds"] > 5
