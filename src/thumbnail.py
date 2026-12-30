import logging
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .utils import clamp
from .video_maker import _find_font, _hex_to_rgb, _load_font, _shape_arabic, _wrap_text

log = logging.getLogger(__name__)


def make_thumbnail(
    title: str,
    out_path: str | Path,
    config: dict,
    category: str = "gaming",
) -> Path:
    out_path = Path(out_path)
    tcfg = config.get("thumbnail", {})
    w = int(tcfg.get("width", 1280))
    h = int(tcfg.get("height", 720))
    brand = tcfg.get("brand_text", "HARD GAMING AI")

    bg = _hex_to_rgb(config.get("video", {}).get("background_color", "#0B0F1A"))
    accent = _hex_to_rgb(config.get("video", {}).get("accent_color", "#7CFF00"), (124, 255, 0))

    img = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(img)

    # simple diagonal accent blocks
    draw.rectangle([(0, 0), (w, 140)], fill=(20, 28, 48))
    draw.rectangle([(0, h - 90), (w, h)], fill=(20, 28, 48))
    draw.rectangle([(40, 160), (w - 40, h - 110)], outline=accent, width=4)

    font_path = _find_font(config)
    font_brand = _load_font(font_path, 54)
    font_title = _load_font(font_path, 72)
    font_cat = _load_font(font_path, 40)

    # brand
    draw.text((w / 2, 70), _shape_arabic(brand), font=font_brand, fill=accent, anchor="mm")
    draw.text((90, h - 45), _shape_arabic(f"#{category.upper()}"), font=font_cat, fill=(230, 230, 230), anchor="lm")
    draw.text((w - 90, h - 45), _shape_arabic("NEWS"), font=font_cat, fill=accent, anchor="rm")

    # title
    wrapped = _wrap_text(clamp(title, 90), width=18)
    wrapped = _shape_arabic(wrapped)
    draw.multiline_text((w / 2, h / 2 + 10), wrapped, font=font_title, fill=(255, 255, 255),
                        anchor="mm", align="center", spacing=12)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, quality=95)
    log.info("Thumbnail saved: %s", out_path)
    return out_path
