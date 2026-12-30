from src.config import load_config, load_sources


def test_load_config_defaults_safe():
    cfg = load_config()
    assert cfg["project"]["name"] == "HARD GAMING AI"
    assert cfg["safety"]["dry_run"] is True
    assert cfg["youtube"]["enabled"] is False
    assert cfg["youtube"]["require_manual_approval"] is True


def test_load_sources_has_entries():
    sources = load_sources()
    assert len(sources) >= 3
    assert any(s["category"] == "fortnite" for s in sources)
    assert any(s["category"] == "anime" for s in sources)
