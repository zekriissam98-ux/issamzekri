import json
import shutil
import subprocess

import pytest

from src.audio_mix import build_mix, credits_lines, pick_music, plan_sfx
from src.metadata import build_metadata


def _make_sfx_dir(tmp_path):
    sfx = tmp_path / "sfx"
    sfx.mkdir()
    for name in ("whoosh", "hit", "pop", "success"):
        (sfx / f"{name}.wav").write_bytes(b"RIFF")
    manifest = {
        "sounds": [
            {"name": "whoosh", "file": "whoosh.wav", "lufs_max": -23.0},
            {"name": "hit", "file": "hit.wav", "lufs_max": -19.0},
            {"name": "pop", "file": "pop.wav", "lufs_max": -23.0},
            {"name": "success", "file": "success.wav", "lufs_max": -17.0},
        ]
    }
    (sfx / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return sfx


def test_plan_sfx_levels_and_places_events(tmp_path):
    sfx = _make_sfx_dir(tmp_path)
    events = plan_sfx(["hook", "title", "point", "subscribe"], 2.0, sfx)
    assert [e["role"] for e in events] == ["hook", "title", "point", "subscribe"]
    by = {e["role"]: e for e in events}
    assert by["hook"]["at"] == 0.0
    assert by["title"]["at"] == 1.95  # small lead before the title slide
    assert by["hook"]["gain_db"] == 3.0  # -23 -> -20 LUFS
    assert by["subscribe"]["gain_db"] == -3.0  # -17 -> -20 LUFS
    assert by["point"]["at"] == 4.0


def test_plan_sfx_skips_missing_or_disabled(tmp_path):
    sfx = _make_sfx_dir(tmp_path)
    events = plan_sfx(["hook"], 2.0, sfx, {"events": {"hook": "", "title": "hit"}})
    assert events == []
    events = plan_sfx(["title"], 2.0, sfx, {"events": {"title": "does-not-exist"}})
    assert events == []


def test_pick_music_filters_licenses_and_duration():
    results = [
        {"title": "nc", "license": "by-nc", "duration": 60000, "url": "u", "filetype": "mp3", "provider": "freesound"},
        {"title": "short", "license": "cc0", "duration": 5000, "url": "u", "filetype": "mp3", "provider": "freesound"},
        {"title": "freesound-ok", "license": "by", "duration": 60000, "url": "u", "filetype": "mp3", "provider": "freesound"},
        {"title": "jam-ok", "license": "by-sa", "duration": 200000, "url": "u", "filetype": "mp32", "provider": "jamendo"},
        {"title": "nourl", "license": "cc0", "duration": 60000, "url": "", "filetype": "mp3", "provider": "freesound"},
        {"title": "nd", "license": "by-nd", "duration": 60000, "url": "u", "filetype": "mp3", "provider": "jamendo"},
    ]
    picks = pick_music(results)
    assert [p["title"] for p in picks] == ["jam-ok", "freesound-ok"]


def test_credits_added_to_description():
    item = {"title": "t", "summary": "s", "category": "gaming", "url": "https://e.com"}
    credits = credits_lines(
        {"attribution": '"X" by A is licensed under CC BY 4.0', "source_url": "https://openverse/1"}
    )
    meta = build_metadata(item, {"title": "t"}, {}, credits=credits)
    assert "CC BY 4.0" in meta["description"]
    assert "https://openverse/1" in meta["description"]


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
def test_build_mix_with_sfx_and_music(tmp_path):
    voice = tmp_path / "voice.wav"
    sfx = tmp_path / "sfx.wav"
    music = tmp_path / "music.wav"
    for p, freq in [(voice, 440), (sfx, 880), (music, 220)]:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"sine=frequency={freq}:duration=2", "-c:a", "pcm_s16le", str(p)],
            check=True,
        )
    out = tmp_path / "mix.wav"
    info = build_mix(
        voice,
        out,
        2.0,
        events=[{"role": "hook", "name": "whoosh", "path": str(sfx), "at": 0.5, "gain_db": -6}],
        music={"file": str(music), "attribution": "x"},
        audio_cfg={"music": {"duck": True, "volume_db": -24}},
    )
    assert out.exists() and out.stat().st_size > 1000
    assert info["events"][0]["role"] == "hook"
    assert info["credits"] == ["Music: x"]
