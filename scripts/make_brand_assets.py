"""Generate LEVI (ليفاي) channel branding locally (no paid tools).

Character art: assets/brand/levi_b.jpg (original AI-generated illustration, Levi-inspired
soldier: black hair, sharp grey eyes, green cloak, white cravat). It is automatically
cut out onto the channel's navy backdrop, so no watermark / light background remains.

Outputs (in assets/brand/):
  logo.png                1024x1024  character inside neon hexagon
  logo_512.png             512x512
  profile_800.png          800x800   YouTube profile picture (circle-safe)
  banner_2560x1440.png    2560x1440  YouTube banner (text inside 1546x423 safe area)
  banner_safe_preview.png            banner with the TV/desktop crop safe area marked
  levi_cutout.png          processed character art on navy backdrop

Brand colors (same as the videos):
  background #0B0F1A   accent #7CFF00   white #FFFFFF

Run:  python scripts/make_brand_assets.py
"""
from __future__ import annotations

import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "brand"
SRC_CHARACTER = OUT / "levi_b.jpg"

BG = (11, 15, 26)
BG_DEEP = (5, 7, 13)
ACCENT = (124, 255, 0)
WHITE = (255, 255, 255)
MUTED = (158, 168, 186)

BRAND = "LEVI"
BRAND_AR = "ليفاي"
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


# ------------------------------------------------------------------ character art

_LEVI_CACHE: Image.Image | None = None


def levi_cutout() -> Image.Image:
    """Cut the character out of levi_b.jpg and place it on a navy backdrop."""
    global _LEVI_CACHE
    if _LEVI_CACHE is not None:
        return _LEVI_CACHE

    if not SRC_CHARACTER.exists():
        raise FileNotFoundError(f"Character art not found: {SRC_CHARACTER}")

    im = Image.open(SRC_CHARACTER).convert("RGB")
    w, h = im.size
    marker = (255, 0, 255)
    test = im.copy()
    seeds = [
        (3, 3), (w - 4, 3), (3, h // 2), (w - 4, h // 2), (3, h - 4), (w - 4, h - 4),
        (int(0.12 * w), int(0.30 * h)), (int(0.88 * w), int(0.30 * h)),
        (int(0.50 * w), int(0.04 * h)), (int(0.08 * w), int(0.55 * h)), (int(0.93 * w), int(0.55 * h)),
        (w // 2, 10), (12, h // 2), (w - 12, h // 2), (w // 2, h - 12),
        (80, 90), (w - 80, 90), (60, h - 120), (w - 60, h - 120),
    ]
    for s in seeds:
        if 0 <= s[0] < w and 0 <= s[1] < h and test.getpixel(s) != marker:
            ImageDraw.floodfill(test, s, marker, thresh=55)

    arr = np.array(test)
    mask = (arr[:, :, 0] == 255) & (arr[:, :, 1] == 0) & (arr[:, :, 2] == 255)
    mask_img = Image.fromarray((mask * 255).astype("uint8"), "L")
    # grow the background mask slightly to eat the anti-aliased gray fringe
    mask_img = mask_img.filter(ImageFilter.MaxFilter(5))
    mask = np.array(mask_img) > 128

    # crop away the original border ring + the AI-site watermark (bottom-right)
    x0, y0, x1, y1 = 16, 10, 752, 726
    art = im.crop((x0, y0, x1, y1))
    mask_c = Image.fromarray((mask[y0:y1, x0:x1] * 255).astype("uint8"), "L")
    aw, ah = art.size

    # navy backdrop with a soft green glow behind the character
    bg = Image.new("RGB", (aw, ah), BG)
    ba = np.array(bg).astype(np.float32)
    yy = np.linspace(0, 1, ah)[:, None]
    ba[:, :, 0] = BG[0] + (18 - BG[0]) * yy
    ba[:, :, 1] = BG[1] + (26 - BG[1]) * yy
    ba[:, :, 2] = BG[2] + (46 - BG[2]) * yy
    bg = Image.fromarray(ba.astype("uint8"))
    gm = Image.new("L", (aw, ah), 0)
    ImageDraw.Draw(gm).ellipse([(aw * 0.15, ah * 0.08), (aw * 0.85, ah * 0.80)], fill=90)
    gm = gm.filter(ImageFilter.GaussianBlur(70))
    bg = Image.composite(Image.blend(bg, Image.new("RGB", (aw, ah), ACCENT), 0.16), bg, gm)

    comp = Image.composite(bg, art, mask_c)
    comp = ImageEnhance.Contrast(comp).enhance(1.06)
    comp = ImageEnhance.Color(comp).enhance(1.08)
    _LEVI_CACHE = comp
    return comp


def _place_art(size: int, focus_y: float = 0.42) -> Image.Image:
    """Scale the cut-out to cover a size x size square, keeping the face in view."""
    art = levi_cutout()
    aw, ah = art.size
    scale = max(size / aw, size / ah)
    nw, nh = max(size, int(round(aw * scale))), max(size, int(round(ah * scale)))
    big = art.resize((nw, nh), Image.LANCZOS)
    x = (nw - size) // 2
    # focus_y: vertical anchor in the *scaled* art that should land near the top-third
    y = int(max(0, min(nh - size, round(nh * 0.28 - size * focus_y))))
    return big.crop((x, y, x + size, y + size))


# ------------------------------------------------------------------ character emblem (hexagon)

def _emblem(size: int) -> Image.Image:
    """Character portrait inside a neon hexagon with glow."""
    s = size
    S = float(s)
    cx = cy = S / 2
    R = 0.450 * S

    # glow layer (outline of hexagon)
    glow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    hex_out = _hex_points(cx, cy, R)
    gd.line(hex_out + [hex_out[0]], fill=ACCENT + (255,), width=max(4, int(0.026 * S)), joint="curve")
    glow = glow.filter(ImageFilter.GaussianBlur(S * 0.024))

    # clipped art inside a slightly smaller hexagon
    art = _place_art(s, focus_y=0.30)
    R_in = R * 0.925
    mask = Image.new("L", (s, s), 0)
    md = ImageDraw.Draw(mask)
    md.polygon(_hex_points(cx, cy, R_in), fill=255)
    plate = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    plate.paste(art.convert("RGBA"), (0, 0), mask)

    # inner shading at the bottom for depth
    shade = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    shade_rows = int(0.22 * S)
    for i in range(shade_rows):
        # y runs from the bottom up; alpha is strongest at the bottom, 0 at the top
        alpha = int(110 * (1.0 - i / max(1, shade_rows)) ** 1.6)
        y = int(S - 1 - i)
        sd.line([(0, y), (s, y)], fill=(4, 6, 12, alpha))
    plate.alpha_composite(Image.composite(shade, Image.new("RGBA", (s, s), (0, 0, 0, 0)), mask))

    # crisp neon outline on top
    d = ImageDraw.Draw(plate)
    d.line(hex_out + [hex_out[0]], fill=ACCENT + (255,), width=max(4, int(0.026 * S)), joint="curve")
    # thin white inner line
    d.line(_hex_points(cx, cy, R * 0.905) + [_hex_points(cx, cy, R * 0.905)[0]],
           fill=(255, 255, 255, 60), width=max(2, int(0.006 * S)))

    out = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    out.alpha_composite(glow)
    out.alpha_composite(glow)
    out.alpha_composite(plate)
    return out


# ------------------------------------------------------------------ logo

def make_logo(size: int = 1024) -> Image.Image:
    img = _vgradient(size, size, (14, 19, 34), BG_DEEP).convert("RGBA")
    img.alpha_composite(_soft_glow((size, size), (size * 0.5, size * 0.5), size * 0.50, ACCENT, 34))

    grid = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    _draw_hex_grid(ImageDraw.Draw(grid), size, size, spacing=size / 12.5, color=ACCENT + (16,), width=2)
    img.alpha_composite(grid)

    # diagonal speed lines (subtle)
    deco = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    dd = ImageDraw.Draw(deco)
    for off, alpha in [(0.05, 70), (0.10, 40), (0.15, 24)]:
        x = int(off * size)
        dd.line([(x, int(0.18 * size)), (x, int(0.82 * size))], fill=ACCENT + (alpha,), width=max(2, int(0.006 * size)))
        dd.line([(size - x, int(0.18 * size)), (size - x, int(0.82 * size))], fill=WHITE + (alpha // 2,), width=max(2, int(0.005 * size)))
    deco = deco.filter(ImageFilter.GaussianBlur(1.2))
    img.alpha_composite(deco)

    emb = _emblem(int(size * 0.90))
    img.alpha_composite(emb, ((size - emb.width) // 2, (size - emb.height) // 2))

    img = _apply_vignette(img, strength=0.30)
    return img.convert("RGB")


# ------------------------------------------------------------------ profile picture

def make_profile(size: int = 800) -> Image.Image:
    img = _vgradient(size, size, (14, 19, 34), BG_DEEP).convert("RGBA")
    img.alpha_composite(_soft_glow((size, size), (size * 0.5, size * 0.5), size * 0.46, ACCENT, 56))

    c = size / 2
    ring_r = size * 0.462
    inner_r = ring_r - size * 0.030

    # glow ring
    glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([(c - ring_r, c - ring_r), (c + ring_r, c + ring_r)], outline=ACCENT + (255,), width=int(size * 0.028))
    glow = glow.filter(ImageFilter.GaussianBlur(size * 0.020))
    img.alpha_composite(glow)

    # circular clipped art
    art = _place_art(size, focus_y=0.30)
    cmask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(cmask).ellipse([(c - inner_r, c - inner_r), (c + inner_r, c + inner_r)], fill=255)
    plate = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    plate.paste(art.convert("RGBA"), (0, 0), cmask)
    img.alpha_composite(plate)

    # crisp accent ring
    d = ImageDraw.Draw(img)
    d.ellipse([(c - ring_r, c - ring_r), (c + ring_r, c + ring_r)], outline=ACCENT + (255,), width=int(size * 0.026))
    d.ellipse([(c - inner_r, c - inner_r), (c + inner_r, c + inner_r)], outline=(255, 255, 255, 55), width=max(2, int(size * 0.004)))
    return img.convert("RGB")


# ------------------------------------------------------------------ banner

def make_banner(w: int = 2560, h: int = 1440) -> Image.Image:
    img = _vgradient(w, h, (14, 20, 36), BG_DEEP).convert("RGBA")

    # neon glow behind the logo/brand (inside safe area)
    img.alpha_composite(_soft_glow((w, h), (w * 0.30, h * 0.50), w * 0.22, ACCENT, 30))
    img.alpha_composite(_soft_glow((w, h), (w * 0.70, h * 0.50), w * 0.18, (40, 90, 200), 34))

    # hex grid
    grid = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    _draw_hex_grid(ImageDraw.Draw(grid), w, h, spacing=95, color=ACCENT + (14,), width=2)
    img.alpha_composite(grid)

    # --- edge art (left & right, outside the safe area)
    edge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ed = ImageDraw.Draw(edge)
    rng = random.Random(7)

    for cx, r, alpha in [(90, 330, 60), (40, 520, 30), (w - 90, 330, 60), (w - 40, 520, 30)]:
        pts = _hex_points(cx, h * 0.5, r)
        ed.line(pts + [pts[0]], fill=ACCENT + (alpha,), width=10)

    for side in (0, 1):
        for _ in range(9):
            x0 = rng.randint(40, 400) if side == 0 else rng.randint(w - 400, w - 40)
            y0 = rng.randint(120, h - 120)
            length = rng.randint(160, 420)
            dx = -rng.randint(90, 180) if side == 0 else rng.randint(90, 180)
            alpha = rng.randint(50, 190)
            col = ACCENT + (alpha,) if rng.random() < 0.7 else WHITE + (alpha // 2,)
            ed.line([(x0, y0), (x0 + dx, y0 + length)], fill=col, width=rng.choice([4, 6, 8, 10]))
        for _ in range(70):
            px = rng.randint(30, 455) if side == 0 else rng.randint(w - 455, w - 30)
            py = rng.randint(40, h - 40)
            rr = rng.choice([3, 4, 5, 7, 9])
            alpha = rng.randint(70, 220)
            col = ACCENT + (alpha,) if rng.random() < 0.65 else WHITE + (alpha // 2,)
            ed.ellipse([(px - rr, py - rr), (px + rr, py + rr)], fill=col)
    img.alpha_composite(edge)
    img.alpha_composite(edge.filter(ImageFilter.GaussianBlur(10)))

    # --- safe area content: 1546 x 423 centered
    safe_w, safe_h = 1546, 423
    sx0 = (w - safe_w) // 2
    cy = h // 2

    emb_size = 340
    emb = _emblem(emb_size)
    emb_x = sx0 + 60
    emb_y = cy - emb_size // 2
    img.alpha_composite(emb, (emb_x, emb_y))

    tx = emb_x + emb_size + 40
    draw = ImageDraw.Draw(img)

    # brand: LEVI (white) + ليفاي (accent)
    f_brand = _font(FONT_DISPLAY, 172)
    brand_y = cy - 82
    p1, p2 = BRAND, _ar(BRAND_AR)
    w1 = draw.textlength(p1, font=f_brand)
    f_brand_ar = _font(FONT_AR_BOLD, 84)
    w2 = draw.textlength(p2, font=f_brand_ar)
    gap = 28
    total = w1 + gap + w2
    if tx + total > sx0 + safe_w - 30:
        scale = (sx0 + safe_w - 30 - tx) / total
        f_brand = _font(FONT_DISPLAY, int(172 * scale))
        f_brand_ar = _font(FONT_AR_BOLD, int(84 * scale))
        w1 = draw.textlength(p1, font=f_brand)
        w2 = draw.textlength(p2, font=f_brand_ar)
    draw.text((tx, brand_y), p1, font=f_brand, fill=WHITE, anchor="lm")
    draw.text((tx + w1 + gap, brand_y - 4), p2, font=f_brand_ar, fill=ACCENT, anchor="lm")

    # accent underline
    line_y = brand_y + 82
    draw.rectangle([(tx + 4, line_y), (tx + 4 + min(w1 + gap + w2, 680), line_y + 8)], fill=ACCENT)

    # Arabic tagline
    f_tag = _font(FONT_AR_BOLD, 52)
    draw.text((tx + 2, cy + 40), _ar(TAGLINE_AR), font=f_tag, fill=(232, 236, 244), anchor="lm")

    # sub line
    f_sub = _font(FONT_AR_REG, 32)
    draw.text((tx + 2, cy + 120), _ar(SUBLINE_AR), font=f_sub, fill=MUTED, anchor="lm")

    # bottom/footer outside safe area (visible on desktop/TV): subtle stripe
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
    levi_cutout().save(OUT / "levi_cutout.png")

    logo = make_logo(1024)
    logo.save(OUT / "logo.png")
    logo.resize((512, 512), Image.LANCZOS).save(OUT / "logo_512.png")

    profile = make_profile(800)
    profile.save(OUT / "profile_800.png")

    banner = make_banner(2560, 1440)
    banner.save(OUT / "banner_2560x1440.png")
    make_safe_preview(banner).save(OUT / "banner_safe_preview.png")

    print("Saved branding to", OUT)
    for f in ["logo.png", "logo_512.png", "profile_800.png", "banner_2560x1440.png",
              "banner_safe_preview.png", "levi_cutout.png"]:
        p = OUT / f
        print(f"  {f:26s} {p.stat().st_size/1024:7.1f} KB")


if __name__ == "__main__":
    main()
