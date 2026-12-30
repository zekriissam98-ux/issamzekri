"""Generate HARD GAMING AI channel branding locally (no paid tools).

Outputs (in assets/brand/):
  logo.png               1024x1024  channel logo / emblem
  logo_512.png            512x512
  profile_800.png         800x800   YouTube profile picture (circle-safe)
  banner_2560x1440.png   2560x1440  YouTube banner (text inside 1546x423 safe area)
  banner_safe_preview.png           banner with the TV/desktop crop safe area marked

Brand colors (same as the videos):
  background #0B0F1A   accent #7CFF00   white #FFFFFF

Run:  python scripts/make_brand_assets.py
"""
from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "brand"

BG = (11, 15, 26)
BG_DEEP = (5, 7, 13)
ACCENT = (124, 255, 0)
ACCENT_SOFT = (96, 200, 20)
WHITE = (255, 255, 255)
MUTED = (158, 168, 186)

BRAND = "HARD GAMING AI"
TAGLINE_AR = "أخبار فورتنايت والأنمي والقيمنق"
SUBLINE_AR = "أخبار سريعة • لهجة سعودية • كل جديد أول بأول"


# ------------------------------------------------------------------ fonts

def _first_existing(paths: list[str]) -> str | None:
    for p in paths:
        if p and Path(p).exists():
            return p
    return None


FONT_DISPLAY = _first_existing([
    r"C:\Windows\Fonts\impact.ttf",
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
])
# NOTE: Dubai Bold is installed on Windows but its cmap maps Arabic presentation
# forms without real glyphs (renders as boxes after shaping), so we use Tahoma /
# Segoe UI which shape correctly with Pillow.
FONT_AR_BOLD = _first_existing([
    r"C:\Windows\Fonts\tahomabd.ttf",
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
])
FONT_AR_REG = _first_existing([
    r"C:\Windows\Fonts\tahoma.ttf",
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
])


def _font(path: str | None, size: int) -> ImageFont.FreeTypeFont:
    if path:
        try:
            return ImageFont.truetype(path, size=size)
        except Exception:
            pass
    return ImageFont.load_default()


def _ar(text: str) -> str:
    """Shape and reorder Arabic so Pillow renders it correctly."""
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display

        return get_display(arabic_reshaper.reshape(text))
    except Exception:
        return text


# ------------------------------------------------------------------ helpers

def _vgradient(w: int, h: int, top: tuple, bottom: tuple) -> Image.Image:
    img = Image.new("RGB", (w, h), top)
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        d.line([(0, y), (w, y)], fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return img


def _soft_glow(size: tuple[int, int], center: tuple[float, float], radius: float,
               color: tuple, max_alpha: int) -> Image.Image:
    """Radial glow as RGBA layer."""
    w, h = size
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    cx, cy = center
    md.ellipse([(cx - radius, cy - radius), (cx + radius, cy + radius)], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(radius * 0.55))
    mask = mask.point(lambda v: int(v * max_alpha / 255))
    layer = Image.new("RGBA", (w, h), color + (0,))
    layer.putalpha(mask)
    return layer


def _hex_points(cx: float, cy: float, r: float, rotation: float = 0.0) -> list[tuple[float, float]]:
    return [
        (cx + r * math.cos(math.radians(rotation + 60 * i - 90)),
         cy + r * math.sin(math.radians(rotation + 60 * i - 90)))
        for i in range(6)
    ]


def _draw_hex_grid(draw: ImageDraw.ImageDraw, w: int, h: int, spacing: float,
                   color: tuple, width: int = 2) -> None:
    r = spacing
    dx = spacing * math.sqrt(3)
    dy = spacing * 1.5
    for row in range(-1, int(h / dy) + 2):
        cy = row * dy
        for col in range(-1, int(w / dx) + 2):
            cx = col * dx + (dx / 2 if row % 2 else 0)
            pts = _hex_points(cx, cy, r)
            draw.line(pts + [pts[0]], fill=color, width=width)


def _skew_points(pts: list[tuple[float, float]], skew: float) -> list[tuple[float, float]]:
    return [(x + skew, y) for x, y in pts]


# ------------------------------------------------------------------ emblem

def _emblem(size: int) -> Image.Image:
    """Neon hexagon emblem: white+green H monogram with a lightning bolt."""
    s = size
    S = float(s)
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    cx = cy = S / 2

    # --- glow + outer hexagon
    glow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    R = 0.415 * S
    hex_out = _hex_points(cx, cy, R)
    gd.line(hex_out + [hex_out[0]], fill=ACCENT + (255,), width=max(4, int(0.026 * S)), joint="curve")
    glow = glow.filter(ImageFilter.GaussianBlur(S * 0.022))

    # --- main layer
    art = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(art)

    # inner fill (dark plate)
    R_in = 0.375 * S
    d.polygon(_hex_points(cx, cy, R_in), fill=(7, 10, 18, 245))
    # inner thin outline
    d.line(_hex_points(cx, cy, R_in) + [_hex_points(cx, cy, R_in)[0]],
           fill=(255, 255, 255, 38), width=max(2, int(0.006 * S)))

    # outer crisp hexagon
    lw = max(4, int(0.026 * S))
    d.line(hex_out + [hex_out[0]], fill=ACCENT + (255,), width=lw, joint="curve")

    # corner accents: short white ticks at top & bottom vertices
    for ang in (-90, 90):
        px = cx + (R - 0.012 * S) * math.cos(math.radians(ang))
        py = cy + (R - 0.012 * S) * math.sin(math.radians(ang))
        d.ellipse([(px - 0.022 * S, py - 0.022 * S), (px + 0.022 * S, py + 0.022 * S)],
                  fill=WHITE + (255,))

    # H monogram (forward-slanted)
    skew = 0.045 * S
    top, bot = 0.315 * S, 0.690 * S
    lw_bar = 0.098 * S
    # left pillar (white)
    left_x0 = 0.352 * S
    d.polygon(_skew_points([
        (left_x0, top), (left_x0 + lw_bar, top),
        (left_x0 + lw_bar, bot), (left_x0, bot),
    ], skew), fill=WHITE + (255,))
    # right pillar (green)
    right_x0 = 0.552 * S
    d.polygon(_skew_points([
        (right_x0, top), (right_x0 + lw_bar, top),
        (right_x0 + lw_bar, bot), (right_x0, bot),
    ], skew), fill=ACCENT + (255,))
    # crossbar (white)
    cb_top, cb_bot = 0.452 * S, 0.552 * S
    d.polygon(_skew_points([
        (left_x0, cb_top), (right_x0 + lw_bar, cb_top),
        (right_x0 + lw_bar, cb_bot), (left_x0, cb_bot),
    ], skew), fill=WHITE + (255,))

    # lightning bolt slicing diagonally over the crossbar (accent with dark keyline)
    bolt = [
        (0.640 * S, 0.205 * S),
        (0.505 * S, 0.445 * S),
        (0.590 * S, 0.445 * S),
        (0.485 * S, 0.615 * S),
        (0.400 * S, 0.795 * S),
        (0.545 * S, 0.545 * S),
        (0.460 * S, 0.545 * S),
        (0.575 * S, 0.360 * S),
    ]
    # Actually build a classic 7-point bolt:
    bolt = [
        (0.600 * S, 0.170 * S),
        (0.455 * S, 0.480 * S),
        (0.545 * S, 0.480 * S),
        (0.420 * S, 0.830 * S),
        (0.610 * S, 0.455 * S),
        (0.515 * S, 0.455 * S),
    ]
    # dark outline for separation
    d.line(bolt + [bolt[0]], fill=(7, 10, 18, 255), width=int(0.034 * S), joint="curve")
    d.polygon(bolt, fill=WHITE + (255,))
    # inner accent core
    d.line(bolt + [bolt[0]], fill=ACCENT + (255,), width=max(2, int(0.010 * S)), joint="curve")

    # composite: glow (twice) -> art
    out = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    out.alpha_composite(glow)
    out.alpha_composite(glow)
    out.alpha_composite(art)
    return out


# ------------------------------------------------------------------ logo

def make_logo(size: int = 1024) -> Image.Image:
    img = _vgradient(size, size, (14, 19, 34), BG_DEEP).convert("RGBA")
    img.alpha_composite(_soft_glow((size, size), (size * 0.5, size * 0.5), size * 0.50, ACCENT, 30))

    grid = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    _draw_hex_grid(ImageDraw.Draw(grid), size, size, spacing=size / 12.5, color=ACCENT + (16,), width=2)
    img.alpha_composite(grid)

    # diagonal speed lines (subtle)
    deco = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    dd = ImageDraw.Draw(deco)
    for i, (off, alpha) in enumerate([(0.06, 70), (0.11, 40), (0.16, 24)]):
        x = int(off * size)
        dd.line([(x, int(0.18 * size)), (x, int(0.82 * size))], fill=ACCENT + (alpha,), width=max(2, int(0.006 * size)))
        dd.line([(size - x, int(0.18 * size)), (size - x, int(0.82 * size))], fill=WHITE + (alpha // 2,), width=max(2, int(0.005 * size)))
    deco = deco.filter(ImageFilter.GaussianBlur(1.2))
    img.alpha_composite(deco)

    emb = _emblem(int(size * 0.84))
    img.alpha_composite(emb, ((size - emb.width) // 2, (size - emb.height) // 2))

    # vignette
    img = _apply_vignette(img, strength=0.35)
    return img.convert("RGB")


def _apply_vignette(img: Image.Image, strength: float = 0.35) -> Image.Image:
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([(-w * 0.15, -h * 0.15), (w * 1.15, h * 1.15)], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(min(w, h) * 0.14))
    dark = Image.new("RGBA", (w, h), (0, 0, 0, int(255 * strength)))
    dark.putalpha(mask.point(lambda v: int((255 - v) * strength)))
    base = img.convert("RGBA")
    base.alpha_composite(dark)
    return base


# ------------------------------------------------------------------ profile picture

def make_profile(size: int = 800) -> Image.Image:
    img = _vgradient(size, size, (15, 21, 37), BG_DEEP).convert("RGBA")
    img.alpha_composite(_soft_glow((size, size), (size * 0.5, size * 0.5), size * 0.46, ACCENT, 64))

    d = ImageDraw.Draw(img)
    c = size / 2
    # outer accent ring
    ring_r = size * 0.452
    # ring glow
    glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([(c - ring_r, c - ring_r), (c + ring_r, c + ring_r)], outline=ACCENT + (255,), width=int(size * 0.028))
    glow = glow.filter(ImageFilter.GaussianBlur(size * 0.018))
    img.alpha_composite(glow)
    # inner plate
    d.ellipse([(c - ring_r + size * 0.012, c - ring_r + size * 0.012),
               (c + ring_r - size * 0.012, c + ring_r - size * 0.012)], fill=(7, 10, 18, 255))
    # subtle hex grid clipped to circle
    grid = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    _draw_hex_grid(ImageDraw.Draw(grid), size, size, spacing=size / 11.0, color=ACCENT + (20,), width=2)
    circle_mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(circle_mask).ellipse(
        [(c - ring_r + size * 0.012, c - ring_r + size * 0.012),
         (c + ring_r - size * 0.012, c + ring_r - size * 0.012)], fill=255)
    img.paste(Image.alpha_composite(img, grid), (0, 0), Image.composite(Image.new("L", (size, size), 255), Image.new("L", (size, size), 0), circle_mask))
    # accent ring on top
    d = ImageDraw.Draw(img)
    d.ellipse([(c - ring_r, c - ring_r), (c + ring_r, c + ring_r)], outline=ACCENT + (255,), width=int(size * 0.026))

    emb = _emblem(int(size * 0.70))
    img.alpha_composite(emb, ((size - emb.width) // 2, (size - emb.height) // 2))
    return img.convert("RGB")


# ------------------------------------------------------------------ banner

def make_banner(w: int = 2560, h: int = 1440) -> Image.Image:
    img = _vgradient(w, h, (14, 20, 36), BG_DEEP).convert("RGBA")

    # neon glow behind the logo/brand (inside safe area)
    img.alpha_composite(_soft_glow((w, h), (w * 0.30, h * 0.50), w * 0.22, ACCENT, 34))
    img.alpha_composite(_soft_glow((w, h), (w * 0.70, h * 0.50), w * 0.18, (40, 90, 200), 34))

    # hex grid
    grid = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    _draw_hex_grid(ImageDraw.Draw(grid), w, h, spacing=95, color=ACCENT + (14,), width=2)
    img.alpha_composite(grid)

    # --- edge art (left & right, outside the safe area)
    edge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ed = ImageDraw.Draw(edge)
    rng = random.Random(7)

    # big partial hexagons at edges
    for cx, r, alpha in [(90, 330, 60), (40, 520, 30), (w - 90, 330, 60), (w - 40, 520, 30)]:
        pts = _hex_points(cx, h * 0.5, r)
        ed.line(pts + [pts[0]], fill=ACCENT + (alpha,), width=10)

    # diagonal speed lines near edges
    for side in (0, 1):
        for i in range(9):
            x0 = rng.randint(40, 400) if side == 0 else rng.randint(w - 400, w - 40)
            y0 = rng.randint(120, h - 120)
            length = rng.randint(160, 420)
            dx = -rng.randint(90, 180) if side == 0 else rng.randint(90, 180)
            alpha = rng.randint(50, 190)
            col = ACCENT + (alpha,) if rng.random() < 0.7 else WHITE + (alpha // 2,)
            ed.line([(x0, y0), (x0 + dx, y0 + length)], fill=col, width=rng.choice([4, 6, 8, 10]))
        # particles
        for _ in range(70):
            px = rng.randint(30, 455) if side == 0 else rng.randint(w - 455, w - 30)
            py = rng.randint(40, h - 40)
            rr = rng.choice([3, 4, 5, 7, 9])
            alpha = rng.randint(70, 220)
            col = ACCENT + (alpha,) if rng.random() < 0.65 else WHITE + (alpha // 2,)
            ed.ellipse([(px - rr, py - rr), (px + rr, py + rr)], fill=col)
    img.alpha_composite(edge)
    glow_edge = edge.filter(ImageFilter.GaussianBlur(10))
    img.alpha_composite(glow_edge)

    # --- safe area content: 1546 x 423 centered
    safe_w, safe_h = 1546, 423
    sx0 = (w - safe_w) // 2
    sy0 = (h - safe_h) // 2
    cy = h // 2

    # emblem
    emb_size = 320
    emb = _emblem(emb_size)
    emb_x = sx0 + 74
    emb_y = cy - emb_size // 2
    img.alpha_composite(emb, (emb_x, emb_y))

    # text block
    tx = emb_x + emb_size + 46
    draw = ImageDraw.Draw(img)

    # brand: HARD GAMING (white) + AI (accent)
    f_brand = _font(FONT_DISPLAY, 132)
    brand_y = cy - 108
    p1, p2 = "HARD GAMING ", "AI"
    w1 = draw.textlength(p1, font=f_brand)
    w2 = draw.textlength(p2, font=f_brand)
    total = w1 + w2
    # fit inside safe area if too wide
    if tx + total > sx0 + safe_w - 30:
        scale = (sx0 + safe_w - 30 - tx) / total
        f_brand = _font(FONT_DISPLAY, int(132 * scale))
        w1 = draw.textlength(p1, font=f_brand)
        w2 = draw.textlength(p2, font=f_brand)
    draw.text((tx, brand_y), p1, font=f_brand, fill=WHITE, anchor="lm")
    draw.text((tx + w1, brand_y), p2, font=f_brand, fill=ACCENT, anchor="lm")

    # accent underline
    line_y = brand_y + 74
    draw.rectangle([(tx + 4, line_y), (tx + 4 + min(w1 + w2, 620), line_y + 8)], fill=ACCENT)

    # Arabic tagline
    f_tag = _font(FONT_AR_BOLD, 58)
    draw.text((tx + 2, cy + 34), _ar(TAGLINE_AR), font=f_tag, fill=ACCENT, anchor="lm")

    # sub line
    f_sub = _font(FONT_AR_REG, 34)
    draw.text((tx + 2, cy + 118), _ar(SUBLINE_AR), font=f_sub, fill=MUTED, anchor="lm")

    # bottom/footer outside safe area (visible on desktop/TV): subtle stripes
    footer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fd = ImageDraw.Draw(footer)
    fd.rectangle([(0, h - 34), (w, h - 22)], fill=ACCENT + (150,))
    img.alpha_composite(footer)

    return img.convert("RGB")


def make_safe_preview(banner: Image.Image) -> Image.Image:
    """Preview: dim everything outside the 1546x423 safe area and outline it."""
    w, h = banner.size
    sw, sh = 1546, 423
    x0 = (w - sw) // 2
    y0 = (h - sh) // 2
    out = banner.convert("RGBA")
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 150))
    od = ImageDraw.Draw(overlay)
    od.rectangle([(x0, y0), (x0 + sw, y0 + sh)], fill=(0, 0, 0, 0))
    out.alpha_composite(overlay)
    d = ImageDraw.Draw(out)
    d.rectangle([(x0, y0), (x0 + sw, y0 + sh)], outline=(255, 60, 60, 255), width=6)
    return out.convert("RGB")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    logo = make_logo(1024)
    logo.save(OUT / "logo.png")
    logo.resize((512, 512), Image.LANCZOS).save(OUT / "logo_512.png")

    profile = make_profile(800)
    profile.save(OUT / "profile_800.png")

    banner = make_banner(2560, 1440)
    banner.save(OUT / "banner_2560x1440.png")
    make_safe_preview(banner).save(OUT / "banner_safe_preview.png")

    print("Saved branding to", OUT)
    for f in ["logo.png", "logo_512.png", "profile_800.png", "banner_2560x1440.png", "banner_safe_preview.png"]:
        p = OUT / f
        print(f"  {f:26s} {p.stat().st_size/1024:7.1f} KB")


if __name__ == "__main__":
    main()
