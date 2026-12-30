from src.subtitles import timings_to_cues, write_srt


def test_timings_to_srt(tmp_path):
    timings = [
        {"text": "يا", "start": 0.0, "end": 0.3},
        {"text": "هلا", "start": 0.3, "end": 0.6},
        {"text": "والله", "start": 0.6, "end": 1.0},
        {"text": "يا", "start": 1.0, "end": 1.2},
        {"text": "قيمنق", "start": 1.2, "end": 1.8},
    ]
    cues = timings_to_cues(timings, max_words=3, max_duration=2.0)
    assert len(cues) >= 1
    out = tmp_path / "test.srt"
    write_srt(cues, out)
    content = out.read_text(encoding="utf-8")
    assert "00:00:00,000" in content
    assert "يا هلا والله" in content
