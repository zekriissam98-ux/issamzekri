"""Audio layer: earshot sound effects + Openverse CC background music.

- SFX: the earshot "film" kit (assets/sfx/film) is free for any use, commercial too,
  no credit required (earshot is MIT; rendered sounds belong to whoever rendered them).
- Music: fetched from the Openverse audio API (https://api.openverse.org/v1/audio/).
  Each track has its own license, so we only accept commercial-safe ones
  (cc0, by, by-sa by default) and return an attribution string that must be
  included in the video description.
"""
from __future__ import annotations

import json
import logging
import shutil
import subprocess
import urllib.parse
from pathlib import Path
from typing import Any

from .utils import ROOT, safe_filename

log = logging.getLogger(__name__)

OPENVERSE_AUDIO_URL = "https://api.openverse.org/v1/audio/"
USER_AGENT = "HARD-GAMING-AI/1.0 (+https://github.com/zekriissam98-ux/issamzekri)"
# Licenses that allow commercial use AND edits/remixing (required for YouTube Shorts + music bed).
DEFAULT_LICENSES = ["cc0", "by", "by-sa"]
ALLOWED_FILETYPES = {"mp3", "mp32", "ogg", "wav", "flac", "m4a", "aiff", "aif"}
DEFAULT_EVENTS = {
    "hook": "whoosh",
    "title": "hit",
    "point": "pop",
    "subscribe": "success",
}


# --------------------------------------------------------------------------- SFX


def _load_manifest(sfx_dir: Path) -> dict[str, dict[str, Any]]:
    p = Path(sfx_dir) / "manifest.json"
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return {s["name"]: s for s in data.get("sounds", []) if s.get("file")}
    except Exception:
        log.warning("Could not read SFX manifest: %s", p)
        return {}


def plan_sfx(
    roles: list[str],
    per_slide: float,
    sfx_dir: Path | str,
    sfx_cfg: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Map slide roles (hook/title/point/subscribe) to SFX events on the timeline.

    Each event is placed at the slide start (with a tiny lead for the title hit)
    and levelled to ``target_lufs`` using the manifest's measured LUFS so quiet
    and loud effects sit at the same perceived level.
    """
    cfg = sfx_cfg or {}
    sfx_dir = Path(sfx_dir)
    target = float(cfg.get("target_lufs", -20))
    events_cfg = cfg.get("events") or DEFAULT_EVENTS
    manifest = _load_manifest(sfx_dir)
    events: list[dict[str, Any]] = []
    for i, role in enumerate(roles):
        name = events_cfg.get(role)
        if not name:
            continue
        meta = manifest.get(name) or {}
        fname = meta.get("file") or f"{name}.wav"
        fpath = sfx_dir / fname
        if not fpath.exists():
            log.debug("SFX %s (%s) not found in %s", name, role, sfx_dir)
            continue
        lufs = meta.get("lufs_max")
        gain = (target - float(lufs)) if lufs is not None else 0.0
        gain = max(-12.0, min(12.0, gain))
        lead = 0.05 if role == "title" else 0.0
        at = max(0.0, i * per_slide - lead)
        events.append(
            {
                "role": role,
                "name": name,
                "path": str(fpath),
                "at": round(at, 3),
                "gain_db": round(gain, 1),
            }
        )
    return events


# ------------------------------------------------------------------------- music


def search_openverse(
    query: str,
    licenses: list[str] | None = None,
    page_size: int = 20,
    timeout: int = 25,
) -> list[dict[str, Any]]:
    """Search Openverse audio. Anonymous, no API key needed."""
    import requests

    lic = ",".join(licenses or DEFAULT_LICENSES)
    params = {"q": query, "license": lic, "page_size": page_size}
    r = requests.get(
        OPENVERSE_AUDIO_URL,
        params=params,
        headers={"User-Agent": USER_AGENT},
        timeout=timeout,
    )
    r.raise_for_status()
    data = r.json()
    return data.get("results", []) or []


def pick_music(
    results: list[dict[str, Any]],
    licenses: list[str] | None = None,
    min_duration_ms: int = 20_000,
) -> list[dict[str, Any]]:
    """Keep only commercial-safe, long-enough, downloadable tracks; full tracks first."""
    allowed = {l.lower() for l in (licenses or DEFAULT_LICENSES)}
    out: list[dict[str, Any]] = []
    for r in results:
        lic = (r.get("license") or "").lower()
        if lic not in allowed:
            continue
        dur = r.get("duration") or 0
        if dur < min_duration_ms:
            continue
        if not r.get("url"):
            continue
        if (r.get("filetype") or "").lower() not in ALLOWED_FILETYPES:
            continue
        out.append(r)
    out.sort(key=lambda r: (0 if r.get("provider") == "jamendo" else 1, -(r.get("duration") or 0)))
    return out


def _ext_for(item: dict[str, Any]) -> str:
    ft = (item.get("filetype") or "mp3").lower()
    return {"mp32": "mp3", "aiff": "aif"}.get(ft, ft)


def fetch_music(
    query: str,
    cache_dir: Path | str,
    licenses: list[str] | None = None,
    min_duration_ms: int = 20_000,
    timeout: int = 40,
    refresh: bool = False,
) -> dict[str, Any] | None:
    """Get a CC music track for ``query`` (cached in ``cache_dir``).

    Returns a credit dict (file, title, creator, license, license_url, source_url,
    attribution) or None if nothing suitable was found. Never raises on network
    errors; caller falls back to voice + SFX only.
    """
    import requests

    cache_dir = Path(cache_dir)
    if not cache_dir.is_absolute():
        cache_dir = ROOT / cache_dir
    cache_dir.mkdir(parents=True, exist_ok=True)
    slug = safe_filename(query)[:40] or "music"

    if not refresh:
        for sc in sorted(cache_dir.glob(f"{slug}_*.license.json")):
            try:
                credit = json.loads(sc.read_text(encoding="utf-8"))
                if credit.get("file") and Path(credit["file"]).exists():
                    return credit
            except Exception:
                continue

    try:
        results = search_openverse(query, licenses=licenses)
    except Exception as e:
        log.warning("Openverse search failed: %s", e)
        return None

    for r in pick_music(results, licenses=licenses, min_duration_ms=min_duration_ms)[:5]:
        ext = _ext_for(r)
        fname = f"{slug}_{safe_filename(str(r.get('title') or 'track'))[:30]}_{str(r.get('id') or '')[:8]}.{ext}"
        fpath = cache_dir / fname
        try:
            resp = requests.get(r["url"], headers={"User-Agent": USER_AGENT}, timeout=timeout)
            resp.raise_for_status()
            if not resp.content:
                raise ValueError("empty audio file")
            fpath.write_bytes(resp.content)
        except Exception as e:
            log.warning("Music download failed (%s): %s", r.get("title"), e)
            continue
        credit = {
            "file": str(fpath),
            "title": r.get("title"),
            "creator": r.get("creator"),
            "license": r.get("license"),
            "license_version": r.get("license_version"),
            "license_url": r.get("license_url"),
            "source_url": r.get("foreign_landing_url"),
            "provider": r.get("provider"),
            "attribution": r.get("attribution")
            or f'"{r.get("title")}" by {r.get("creator")} is licensed under CC {r.get("license")} {r.get("license_version")}',
        }
        sc = cache_dir / (fpath.stem + ".license.json")
        sc.write_text(json.dumps(credit, ensure_ascii=False, indent=2), encoding="utf-8")
        return credit
    return None


def credits_lines(music: dict[str, Any] | None) -> list[str]:
    """Attribution lines to append to the video description."""
    if not music:
        return []
    lines = [f"Music: {music.get('attribution')}"]
    if music.get("source_url"):
        lines.append(f"Source: {music.get('source_url')}")
    return lines


# ------------------------------------------------------------------------- mix


def build_mix(
    voice_path: Path | str,
    out_path: Path | str,
    duration: float,
    events: list[dict[str, Any]] | None = None,
    music: dict[str, Any] | None = None,
    audio_cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Mix voice + SFX + optional ducked music into one WAV with ffmpeg.

    Voice stays first in amix so output length equals the voice length.
    Returns {"mix_path", "events", "music", "credits"}.
    """
    cfg = audio_cfg or {}
    events = events or []
    music_cfg = cfg.get("music", {}) or {}
    music_path = Path(music["file"]) if music and music.get("file") else None
    if music_path and not music_path.exists():
        music_path = None

    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(voice_path)]
    for ev in events:
        cmd += ["-i", str(ev["path"])]
    if music_path:
        cmd += ["-stream_loop", "-1", "-i", str(music_path)]

    fc: list[str] = []
    duck = bool(music_cfg.get("duck", True))
    if music_path and duck:
        fc.append("[0:a]aresample=48000,asplit=2[voice][sc]")
    else:
        fc.append("[0:a]aresample=48000[voice]")

    mix_inputs = ["[voice]"]
    for i, ev in enumerate(events):
        idx = i + 1
        ms = int(round(max(0.0, float(ev.get("at", 0.0))) * 1000))
        label = f"[sfx{i}]"
        fc.append(
            f"[{idx}:a]aresample=48000,volume={float(ev.get('gain_db', 0.0)):.1f}dB,"
            f"adelay={ms}:all=1{label}"
        )
        mix_inputs.append(label)

    if music_path:
        midx = 1 + len(events)
        mvol = float(music_cfg.get("volume_db", -24.0))
        fade_start = max(0.0, duration - 1.2)
        music_chain = (
            f"[{midx}:a]aresample=48000,volume={mvol:.1f}dB,"
            f"atrim=0:{duration:.3f},asetpts=PTS-STARTPTS"
        )
        if duck:
            fc.append(music_chain + "[mraw]")
            fc.append(
                "[mraw][sc]sidechaincompress=threshold=0.03:ratio=8:attack=15:release=280[mmix]"
            )
        else:
            fc.append(music_chain + "[mmix]")
        fc.append(f"[mmix]afade=t=out:st={fade_start:.3f}:d=1.2[music]")
        mix_inputs.append("[music]")

    n = len(mix_inputs)
    fc.append(
        "".join(mix_inputs)
        + f"amix=inputs={n}:duration=first:dropout_transition=0:normalize=0,"
        "alimiter=limit=0.95[mix]"
    )

    cmd += [
        "-filter_complex",
        ";".join(fc),
        "-map",
        "[mix]",
        "-c:a",
        "pcm_s16le",
        "-ar",
        "48000",
        str(out_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg audio mix failed: {proc.stderr[-800:]}")

    return {
        "mix_path": str(out_path),
        "events": [
            {"role": e.get("role"), "name": e.get("name"), "at": e.get("at"), "gain_db": e.get("gain_db")}
            for e in events
        ],
        "music": {k: music.get(k) for k in ("title", "creator", "license", "license_url", "source_url")}
        if music
        else None,
        "credits": credits_lines(music),
    }
