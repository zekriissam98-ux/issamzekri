import logging
import os
import subprocess
import textwrap
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from .utils import ROOT, clamp, safe_filename

log = logging.getLogger(__name__)

def _shape_arabic(text: str) -> str:
    """Reshape Arabic for proper Pillow rendering. Falls back to original text."""
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        reshaped = arabic_reshaper.reshape(text)
        return get_display(reshaped)
    except Exception:
        return text



def _find_font(config: dict) -> str | None:
    cfg_font = (config.get("video", {}) or {}).get("font_path") or ""
    candidates = [
        cfg_font,
        str(ROOT / "assets" / "fonts" / "NotoNaskhArabic-Regular.ttf"),
        str(ROOT / "assets" / "fonts" / "Amiri-Regular.ttf"),
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\tahoma.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf",
    ]
    for p in candidates:
        if p and Path(p).exists():
            return p
    return None


def _load_font(path: str | None, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if path:
        try:
            return ImageFont.truetype(path, size=size)
        except Exception:
            pass
    return ImageFont.load_default()


def _hex_to_rgb(hex_color: str, default=(11, 15, 26)) -> tuple[int, int, int]:
    try:
        h = hex_color.lstrip("#")
        return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))
    except Exception:
        return default


def _wrap_text(text: str, width: int = 22) -> str:
    # Simple wrap; Arabic doesn't break well with textwrap but it's acceptable as fallback.
    # We also split on spaces.
    words = str(text).split()
    lines = []
    cur = []
    cur_len = 0
    for w in words:
        if cur_len + len(w) + (1 if cur else 0) > width:
            lines.append(" ".join(cur))
            cur = [w]
            cur_len = len(w)
        else:
            cur.append(w)
            cur_len += len(w) + (1 if cur_len else 0)
    if cur:
        lines.append(" ".join(cur))
    return "\n".join(lines[:8])


def _make_gradient(size: tuple[int, int], top=(11, 15, 26), bottom=(30, 10, 50)) -> Image.Image:
    w, h = size
    img = Image.new("RGB", size, top)
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        r = int(top[0] * (1 - t) + bottom[0] * t)
        g = int(top[1] * (1 - t) + bottom[1] * t)
        b = int(top[2] * (1 - t) + bottom[2] * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))
    return img


def make_slide(
    text: str,
    out_path: Path,
    config: dict,
    title: str = "HARD GAMING AI",
    subtitle: str = "",
    size: tuple[int, int] | None = None,
) -> Path:
    vcfg = config.get("video", {})
    w = (size or (vcfg.get("width", 1080), vcfg.get("height", 1920)))[0]
    h = (size or (vcfg.get("width", 1080), vcfg.get("height", 1920)))[1]
    bg = _hex_to_rgb(vcfg.get("background_color", "#0B0F1A"))
    accent = _hex_to_rgb(vcfg.get("accent_color", "#7CFF00"), (124, 255, 0))
    # gradient
    bottom = (min(255, bg[0] + 40), min(255, bg[1] + 20), min(255, bg[2] + 70))
    img = _make_gradient((w, h), bg, bottom)
    draw = ImageDraw.Draw(img)

    font_path = _find_font(config)
    font_title = _load_font(font_path, 64)
    font_body = _load_font(font_path, 52)
    font_small = _load_font(font_path, 36)

    # accent bar
    draw.rectangle([(60, 120), (w - 60, 130)], fill=accent)

    # brand title
    draw.text((w / 2, 180), _shape_arabic(title), font=font_title, fill=accent, anchor="ma")

    if subtitle:
        draw.text((w / 2, 270), _shape_arabic(clamp(subtitle, 60)), font=font_small, fill=(220, 220, 220), anchor="ma")

    # body text box
    body = _wrap_text(text, width=20 if h > w else 34)
    body = _shape_arabic(body)
    # draw a translucent panel
    panel_top = int(h * 0.35)
    panel_bottom = int(h * 0.78)
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.rectangle([(60, panel_top), (w - 60, panel_bottom)], fill=(0, 0, 0, 120))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(img)

    # center text
    draw.multiline_text((w / 2, (panel_top + panel_bottom) / 2), body, font=font_body, fill=(255, 255, 255),
                        anchor="mm", align="center", spacing=14)

    # footer
    draw.rectangle([(60, h - 140), (w - 60, h - 132)], fill=accent)
    footer = _shape_arabic("Fortnite | Anime | Gaming News")
    draw.text((w / 2, h - 90), footer, font=font_small, fill=(200, 200, 200), anchor="ma")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, quality=92)
    return out_path


def _ffmpeg(args: list[str]) -> None:
    cmd = ["ffmpeg", "-y", *args]
    log.info("Running ffmpeg: %s", " ".join(cmd[:10]) + " ...")
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        log.error("ffmpeg stderr: %s", proc.stderr[-2000:])
        raise RuntimeError(f"ffmpeg failed ({proc.returncode})")


def get_audio_duration(audio_path: Path) -> float:
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path)
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {proc.stderr}")
    return float(proc.stdout.strip())


def build_video(
    script_data: dict[str, Any],
    audio_path: Path,
    out_path: Path,
    config: dict,
    subtitle_path: Path | None = None,
) -> dict[str, Any]:
    vcfg = config.get("video", {})
    w = int(vcfg.get("width", 1080))
    h = int(vcfg.get("height", 1920))
    fps = int(vcfg.get("fps", 30))

    duration = get_audio_duration(audio_path)
    # pad a little
    duration = max(10.0, duration + 0.5)

    # Build slides
    slides_dir = out_path.parent / "slides"
    slides_dir.mkdir(parents=True, exist_ok=True)

    title = script_data.get("title", "HARD GAMING AI")
    sections = script_data.get("sections", {})
    points = sections.get("points") or [title]
    hook = sections.get("hook", "")

    slide_texts: list[str] = []
    slide_texts.append(hook)
    slide_texts.append(f"خبر اليوم:\n{clamp(title, 120)}")
    for p in points[:3]:
        slide_texts.append(p)
    slide_texts.append("اشترك في HARD GAMING AI\nعشان يوصلك كل جديد")

    # distribute durations
    per = duration / len(slide_texts)
    roles = ["hook", "title"] + ["point"] * len(points[:3]) + ["subscribe"]
    slide_files = []
    for i, txt in enumerate(slide_texts):
        sp = slides_dir / f"slide_{i:02d}.png"
        make_slide(txt, sp, config, title="HARD GAMING AI", subtitle=clamp(title, 55), size=(w, h))
        slide_files.append((sp, per))

    # audio layer: earshot SFX on slide transitions + optional Openverse CC music
    mix_audio_path = audio_path
    audio_info: dict[str, Any] = {"sfx": [], "music": None, "credits": []}
    audio_cfg = config.get("audio", {}) or {}
    sfx_cfg = audio_cfg.get("sfx", {}) or {}
    music_cfg = audio_cfg.get("music", {}) or {}
    if sfx_cfg.get("enabled") or music_cfg.get("enabled"):
        try:
            from .audio_mix import build_mix, fetch_music, plan_sfx

            events: list[dict[str, Any]] = []
            if sfx_cfg.get("enabled"):
                sfx_dir = Path(sfx_cfg.get("dir", "assets/sfx/film"))
                if not sfx_dir.is_absolute():
                    sfx_dir = ROOT / sfx_dir
                events = plan_sfx(roles, per, sfx_dir, sfx_cfg)
            music = None
            if music_cfg.get("enabled"):
                try:
                    music = fetch_music(
                        query=music_cfg.get("query", "energetic electronic gaming"),
                        cache_dir=music_cfg.get("cache_dir", "assets/music"),
                        licenses=music_cfg.get("licenses", ["cc0", "by", "by-sa"]),
                        min_duration_ms=int(float(music_cfg.get("min_duration_seconds", 20)) * 1000),
                    )
                except Exception as e:
                    log.warning("Music fetch failed (%s); continuing without music.", e)
            if events or music:
                mixed = out_path.parent / "mixed_audio.wav"
                audio_info = build_mix(audio_path, mixed, duration, events, music, audio_cfg)
                mix_audio_path = mixed
        except Exception as e:
            log.warning("Audio mix failed (%s); muxing voice only.", e)
            mix_audio_path = audio_path

    # make concat file
    concat_file = out_path.parent / "slides_concat.txt"
    lines = []
    for sp, dur in slide_files:
        # ffmpeg concat demuxer needs forward slashes or escaped paths
        safe = str(sp.resolve()).replace("\\", "/")
        lines.append(f"file '{safe}'")
        lines.append(f"duration {dur:.3f}")
    # repeat last
    last = str(slide_files[-1][0].resolve()).replace("\\", "/")
    lines.append(f"file '{last}'")
    concat_file.write_text("\n".join(lines), encoding="utf-8")

    temp_video = out_path.parent / "temp_video.mp4"
    # build video from slides
    _ffmpeg([
        "-f", "concat", "-safe", "0", "-i", str(concat_file),
        "-vf", f"scale={w}:{h},format=yuv420p",
        "-r", str(fps),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        str(temp_video),
    ])

    # mux audio (and optionally burn subtitles)
    vf = None
    sub_filter_ok = False
    if subtitle_path and subtitle_path.exists() and config.get("subtitles", {}).get("burn_in", True):
        # try to burn subs; escape path for ffmpeg filter
        sub = str(subtitle_path.resolve()).replace("\\", "/").replace(":", "\\:")
        # try ass/srt via subtitles filter
        vf = f"subtitles='{sub}'"
        sub_filter_ok = True

    if vf and sub_filter_ok:
        # attempt with subtitles filter; if it fails we fallback
        try:
            _ffmpeg([
                "-i", str(temp_video), "-i", str(mix_audio_path),
                "-vf", vf,
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-c:a", "aac", "-b:a", "160k",
                "-shortest", "-movflags", "+faststart",
                str(out_path),
            ])
        except Exception as e:
            log.warning("Subtitle burn-in failed (%s). Exporting without burned subs.", e)
            _ffmpeg([
                "-i", str(temp_video), "-i", str(mix_audio_path),
                "-c:v", "copy",
                "-c:a", "aac", "-b:a", "160k",
                "-shortest", "-movflags", "+faststart",
                str(out_path),
            ])
    else:
        _ffmpeg([
            "-i", str(temp_video), "-i", str(mix_audio_path),
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "160k",
            "-shortest", "-movflags", "+faststart",
            str(out_path),
        ])

    # cleanup temp
    try:
        temp_video.unlink(missing_ok=True)
    except Exception:
        pass

    return {
        "video_path": str(out_path),
        "duration_seconds": duration,
        "width": w,
        "height": h,
        "slides": len(slide_files),
        "audio": audio_info,
    }
