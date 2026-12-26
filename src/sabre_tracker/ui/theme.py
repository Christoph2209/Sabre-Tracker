"""Theme: each game's colours, the drawn shapes, and picture loading.

One ``Palette`` per game (gold and navy League, amber and teal Deadlock, deep red Dota 2),
plus the functions that draw gradients, rounded shapes and glows as Pillow images. Shapes
are drawn four times too large and scaled down, so their edges are smooth. Large shapes
are drawn small once and stretched in the middle, so resizing the window stays quick.

Nothing here runs at import time: Tk objects are only made when a function is called from
the running app. The ``*_image`` functions need no window.

Text contrast: INK and the palettes' ``ink_2`` are at least 4.5:1 on every background they
are used on (``tests/u6/test_theme.py`` measures it). Win/loss always has a label or marker
shape as well as a colour.
"""

import logging
import threading
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
from tkinter import ttk

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageTk

from sabre_tracker import http
from sabre_tracker.http import ApiError

log = logging.getLogger(__name__)

# -------------------------------
# Colours and fonts
# -------------------------------
FONT = "Segoe UI"
INK = "#f6f4ef"  # primary text, in every game
DARK_INK = "#0b0c10"  # text on the bright button, tab and result colours
GOOD = "#2fd273"  # win
BAD = "#ff5d62"  # loss
NEUTRAL = "#a9b0ba"  # no result
WARN = "#ffd873"  # warning text


@dataclass(frozen=True)
class Palette:
    """One game's colours."""

    key: str
    page: str  # window background
    surface: str  # tiles, cards and chart backgrounds
    raised: str  # inputs, quiet buttons, placeholders
    border: str
    ink_2: str  # secondary text, axis labels
    grid: str
    accent: str  # primary buttons, selected tabs, focus rings
    accent_light: str  # the light top of the button gradient
    line: str  # chart lines and bars
    header: tuple  # the header gradient, left to right
    kills: str
    deaths: str
    assists: str


LEAGUE = Palette(
    key="League",
    page="#081020",
    surface="#12203f",
    raised="#1c2f5a",
    border="#34508c",
    ink_2="#b4c1dd",
    grid="#23355f",
    accent="#e2b04a",
    accent_light="#f8d98a",
    line="#e2b04a",
    header=("#0b2a78", "#15357f", "#6b4a14"),
    kills="#c98500",
    deaths="#d55181",
    assists="#3987e5",
)
DEADLOCK = Palette(
    key="Deadlock",
    page="#071617",
    surface="#112a2c",
    raised="#194143",
    border="#2c6b6b",
    ink_2="#a9cac7",
    grid="#1f4244",
    accent="#f5a02c",
    accent_light="#ffc673",
    line="#f5a02c",
    header=("#0a6660", "#0c4a4c", "#7a420c"),
    kills="#d98a1f",
    deaths="#b05ad6",
    assists="#1fa596",
)
DOTA = Palette(
    key="Dota",
    page="#160608",
    surface="#2b1014",
    raised="#47191f",
    border="#7c2b32",
    ink_2="#dcb7b4",
    grid="#45191e",
    accent="#ff7350",
    accent_light="#ffa184",
    line="#ffab7a",
    header=("#a01a22", "#6d0f1a", "#8a2a10"),
    kills="#c98500",
    deaths="#7a55d8",
    assists="#22a7b8",
)
PALETTES = (LEAGUE, DEADLOCK, DOTA)

# -------------------------------
# Sizes
# -------------------------------
CARD_MARGIN = 10  # room around a match card for its glow
CARD_RADIUS = 14
CARD_STRIPE = 5  # the solid result colour on a card's left edge
_TINT_WIDTH = 190  # how far the result colour fades into a card
_SCALE = 4  # shapes are drawn this many times too large, then scaled down


def rgb(colour):
    """``#rrggbb`` as three numbers from 0 to 255."""
    return tuple(int(colour[i : i + 2], 16) for i in (1, 3, 5))


def mix(first, second, amount):
    """The colour ``amount`` (0 to 1) of the way from ``first`` to ``second``."""
    parts = zip(rgb(first), rgb(second), strict=True)
    return "#" + "".join(f"{round(a + (b - a) * amount):02x}" for a, b in parts)


def _luminance(colour):
    """Relative luminance (WCAG) of ``#rrggbb`` or an ``(r, g, b)`` tuple."""
    channels = [c / 255 for c in (rgb(colour) if isinstance(colour, str) else colour[:3])]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(first, second):
    """The WCAG contrast ratio between two colours, from 1 to 21."""
    lighter, darker = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def result_colour(won):
    """The colour for a win (true), a loss (false) or a game with no result (``None``)."""
    if won is None:
        return NEUTRAL
    return GOOD if won else BAD


def apply(root):
    """Set the window background and the scrollbar styles (once, on the main thread)."""
    root.configure(bg=LEAGUE.page)
    style = ttk.Style(root)
    style.theme_use("clam")
    for palette in PALETTES:
        name = scrollbar_style(palette)
        # A thin thumb without arrow buttons.
        thumb = ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})
        trough = {"sticky": "ns", "children": [thumb]}
        style.layout(name, [("Vertical.Scrollbar.trough", trough)])
        style.configure(
            name,
            background=palette.border,
            troughcolor=palette.page,
            bordercolor=palette.page,
            lightcolor=palette.border,
            darkcolor=palette.border,
            gripcount=0,
            arrowsize=10,
        )
        style.map(
            name,
            background=[("disabled", palette.page), ("active", palette.accent)],
            lightcolor=[("disabled", palette.page), ("active", palette.accent)],
            darkcolor=[("disabled", palette.page), ("active", palette.accent)],
        )


def scrollbar_style(palette):
    """The ttk style name of a game's scrollbar."""
    return f"{palette.key}.Vertical.TScrollbar"


def style_axes(ax, title, palette):
    """Give a matplotlib axes the chart look in a game's colours."""
    ax.set_facecolor(palette.surface)
    ax.set_title(title, loc="left", color=INK, fontsize=11, fontweight="bold", pad=22)
    ax.tick_params(colors=palette.ink_2, labelsize=8, length=0, pad=6)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(palette.border)
    ax.set_axisbelow(True)
    ax.yaxis.grid(True, color=palette.grid, linewidth=1)


# -------------------------------
# Drawn shapes (Pillow only, no window needed)
# -------------------------------
def gradient_image(size, stops, vertical=False):
    """An RGB image fading evenly through the colours in ``stops``."""
    strip = Image.new("RGB", (len(stops), 1))
    strip.putdata([rgb(stop) for stop in stops])
    # Sampling from pixel centre to pixel centre keeps the end colours exact.
    ends = (0.5, 0, len(stops) - 0.5, 1)
    strip = strip.resize((256, 1), Image.Resampling.BILINEAR, box=ends)
    if vertical:
        strip = strip.transpose(Image.Transpose.ROTATE_270)
    return strip.resize(size, Image.Resampling.BILINEAR)


@lru_cache(maxsize=256)
def rounded_mask(size, radius):
    """A smooth-edged rounded rectangle as an ``L`` image (white inside)."""
    width, height = size
    mask = Image.new("L", (width * _SCALE, height * _SCALE), 0)
    box = (0, 0, width * _SCALE - 1, height * _SCALE - 1)
    ImageDraw.Draw(mask).rounded_rectangle(box, radius * _SCALE, fill=255)
    return mask.resize(size, Image.Resampling.LANCZOS)


@lru_cache(maxsize=256)
def rounded_image(size, radius, fill, outline=None, outline_width=1):
    """A rounded rectangle as RGBA. ``fill`` is a colour, or a (top, bottom) gradient."""
    stops = (fill, fill) if isinstance(fill, str) else fill
    if outline is None:
        shape = gradient_image(size, stops, vertical=True).convert("RGBA")
        shape.putalpha(rounded_mask(size, radius))
        return shape
    shape = Image.new("RGBA", size, outline)
    inner = (size[0] - 2 * outline_width, size[1] - 2 * outline_width)
    body = gradient_image(inner, stops, vertical=True)
    inner_mask = rounded_mask(inner, max(radius - outline_width, 0))
    shape.paste(body, (outline_width, outline_width), inner_mask)
    shape.putalpha(rounded_mask(size, radius))
    return shape


def _stretch(base, size, left, right, top, bottom):
    """Resize ``base`` by stretching only its middle, keeping the four edges as they are."""
    width, height = size
    columns = ((0, left), (left, base.width - right), (base.width - right, base.width))
    rows = ((0, top), (top, base.height - bottom), (base.height - bottom, base.height))
    x_sizes = (left, max(width - left - right, 1), right)
    y_sizes = (top, max(height - top - bottom, 1), bottom)
    out = Image.new(base.mode, (sum(x_sizes), sum(y_sizes)))
    y = 0
    for (y0, y1), new_height in zip(rows, y_sizes, strict=True):
        x = 0
        for (x0, x1), new_width in zip(columns, x_sizes, strict=True):
            piece = base.crop((x0, y0, x1, y1))
            if piece.size != (new_width, new_height):
                piece = piece.resize((new_width, new_height), Image.Resampling.NEAREST)
            out.paste(piece, (x, y))
            x += new_width
        y += new_height
    return out


def panel_image(size, palette):
    """A rounded panel of any size (``surface`` with a border) with see-through corners."""
    base = rounded_image((64, 64), CARD_RADIUS, palette.surface, palette.border)
    return _stretch(base, size, 24, 24, 24, 24)


@lru_cache(maxsize=16)
def _ring_base(colour, width):
    alpha = Image.new("L", (64, 64), 0)
    alpha.paste(rounded_mask((64, 64), CARD_RADIUS))
    inside = 64 - 2 * width
    hole = Image.new("L", (64, 64), 0)
    hole.paste(rounded_mask((inside, inside), CARD_RADIUS - width), (width, width))
    base = Image.new("RGBA", (64, 64), colour)
    base.putalpha(ImageChops.subtract(alpha, hole))
    return base


def ring_image(size, colour, width=2):
    """A rounded outline of any size with nothing inside: what the keyboard focus is on."""
    return _stretch(_ring_base(colour, width), size, 24, 24, 24, 24)


@lru_cache(maxsize=64)
def _card_base(height, palette, colour, hover):
    """A match card at a small fixed width: glow, tinted body, border and result stripe."""
    margin, body_height = CARD_MARGIN, height - 2 * CARD_MARGIN
    width = _TINT_WIDTH + 80
    body_size = (width - 2 * margin, body_height)
    mask = Image.new("L", (width, height), 0)
    mask.paste(rounded_mask(body_size, CARD_RADIUS), (margin, margin))

    # The glow is see-through, so whatever is behind the card shows through its fading edge.
    strength = 2.6 if hover else 1.7
    glow = mask.filter(ImageFilter.GaussianBlur(4.5)).point(lambda v: min(v * strength, 255))
    base = Image.new("RGBA", (width, height), colour)
    base.putalpha(glow)

    fill = mix(palette.surface, INK, 0.07) if hover else palette.surface
    border = Image.new("RGB", body_size, mix(palette.surface, colour, 0.9 if hover else 0.55))
    base.paste(border, (margin, margin), rounded_mask(body_size, CARD_RADIUS))
    inner = (body_size[0] - 2, body_size[1] - 2)
    body = Image.new("RGB", inner, fill)
    tint = mix(fill, colour, 0.22)
    body.paste(gradient_image((_TINT_WIDTH, inner[1]), (tint, fill)), (0, 0))
    body.paste(Image.new("RGB", (CARD_STRIPE, inner[1]), colour), (0, 0))
    base.paste(body, (margin + 1, margin + 1), rounded_mask(inner, CARD_RADIUS - 1))
    return base


def card_image(size, palette, won, hover=False):
    """A match card's background with its win, loss or neutral glow and see-through edges."""
    base = _card_base(size[1], palette, result_colour(won), hover)
    return _stretch(base, size, base.width - 40, 30, size[1] // 2, size[1] - size[1] // 2 - 1)


def _light(image, box, colour, strength):
    """Shine a soft round light of ``colour`` onto ``image`` inside ``box``."""
    size = (box[2] - box[0], box[3] - box[1])
    # Pillow's gradient is 181 (not 255) halfway along an edge; fade out fully by there, so
    # the light has no visible outline.
    spot = Image.radial_gradient("L").point(lambda v: max(1 - v / 180, 0) * 255 * strength)
    spot = spot.resize(size, Image.Resampling.BILINEAR)
    image.paste(Image.new(image.mode, size, colour), box[:2], spot)


def header_image(size, palette):
    """The gradient behind a tab's title and search box, with a glowing lower edge."""
    width, height = size
    image = gradient_image(size, palette.header)
    _light(image, (-160, -height, 420, height + 30), palette.accent, 0.16)
    # Slanted bands of light towards the right.
    bands = Image.new("L", size, 0)
    draw = ImageDraw.Draw(bands)
    for start, band, alpha in ((0.52, 90, 13), (0.64, 34, 20), (0.86, 130, 11)):
        x = int(width * start)
        draw.polygon([(x, height), (x + band, height), (x + band + 60, 0), (x + 60, 0)], alpha)
    image.paste(Image.new("RGB", size, "#ffffff"), (0, 0), bands)
    edge = gradient_image((width, 3), (palette.accent_light, palette.accent, palette.header[2]))
    image.paste(edge, (0, height - 3))
    return image


def banner_image(size, palette, won):
    """The player banner: a rounded gradient lit in the colour of the current streak."""
    width, height = size
    start = mix(palette.header[1], palette.page, 0.25)
    image = gradient_image(size, (start, palette.surface, palette.surface))
    _light(image, (width - 420, -height, width + 60, 2 * height), result_colour(won), 0.22)
    outline = rounded_image((64, 64), CARD_RADIUS, palette.border, palette.border)
    base = _stretch(outline, size, 24, 24, 24, 24)
    inner = _stretch(rounded_mask((64, 64), CARD_RADIUS - 1), (width - 2, height - 2), *[24] * 4)
    base.paste(image.crop((1, 1, width - 1, height - 1)), (1, 1), inner)
    return base


def emblem_image(palette, kind):
    """The glowing picture above a message: a magnifier, or an exclamation mark."""
    size, scale = 116, _SCALE
    colour = WARN if kind == "warning" else palette.accent
    mark = Image.new("L", (size * scale, size * scale), 0)
    draw = ImageDraw.Draw(mark)

    def box(x0, y0, x1, y1):
        return tuple(v * scale for v in (x0, y0, x1, y1))

    draw.ellipse(box(16, 16, 100, 100), outline=110, width=2 * scale)
    if kind == "warning":
        draw.rounded_rectangle(box(54, 36, 62, 66), 4 * scale, fill=255)
        draw.ellipse(box(53, 73, 63, 83), fill=255)
    else:
        draw.ellipse(box(36, 34, 68, 66), outline=255, width=6 * scale)
        draw.line(box(64, 62, 80, 79), fill=255, width=8 * scale)
        draw.ellipse(box(76, 75, 84, 83), fill=255)
    mark = mark.resize((size, size), Image.Resampling.LANCZOS)
    light = Image.new("L", mark.size, 0)
    _light(light, (0, 0, size, size), 255, 0.35)
    shape = ImageChops.lighter(mark, mark.filter(ImageFilter.GaussianBlur(5)))
    image = Image.new("RGBA", mark.size, colour)
    image.putalpha(ImageChops.lighter(light, shape))
    return image


def spinner_images(palette, size=84, frames=24):
    """The frames of the loading ring: a bright head with a fading, glowing tail."""
    scale, segments = 3, 60
    ring = Image.new("L", (size * scale, size * scale), 0)
    draw = ImageDraw.Draw(ring)
    box = tuple(v * scale for v in (13, 13, size - 13, size - 13))
    for index in range(segments):
        start = 300 * index / segments
        shade = round(255 * ((index + 1) / segments) ** 1.6)
        draw.arc(box, start, start + 300 / segments + 1.5, fill=shade, width=7 * scale)
    images = []
    for frame in range(frames):
        turned = ring.rotate(-360 * frame / frames, Image.Resampling.BILINEAR)
        mask = turned.resize((size, size), Image.Resampling.LANCZOS)
        image = Image.new("RGBA", (size, size), palette.accent)
        image.putalpha(mask.filter(ImageFilter.GaussianBlur(6)))
        image.paste(Image.new("RGBA", image.size, palette.accent_light), (0, 0), mask)
        images.append(image)
    return images


def _pattern_tile(palette):
    """One repeat of a game's background pattern as an ``L`` image (white lines on black).

    League has linked hexagons, Deadlock art deco fans and Dota 2 nested rune diamonds. Each
    shape is also drawn over the tile's edges, so the repeats join without a seam.
    """
    scale = _SCALE
    width, height = {"League": (104, 180), "Deadlock": (128, 64)}.get(palette.key, (112, 112))
    tile = Image.new("L", (width * scale, height * scale), 0)
    draw = ImageDraw.Draw(tile)

    def outline(points, shade=255):
        points = [(x * scale, y * scale) for x, y in points]
        draw.line([*points, points[0]], fill=shade, width=scale)

    def diamond(x, y, across, down, shade=255):
        outline([(x, y - down), (x + across, y), (x, y + down), (x - across, y)], shade)

    if palette.key == "League":
        for x, y in ((0, 0), (104, 0), (52, 90), (0, 180), (104, 180)):
            outline([(x, y - 60), (x + 52, y - 30), (x + 52, y + 30), (x, y + 60),
                     (x - 52, y + 30), (x - 52, y - 30)])  # fmt: skip
            diamond(x, y, 9, 14, 190)
    elif palette.key == "Deadlock":
        # Each row covers the lower part of the fans above it, like roof tiles.
        for row in range(5):
            y, shift = row * 32, 64 * (row % 2)
            for x in (shift - 128, shift, shift + 128):
                for radius, shade in ((64, 255), (48, 170), (32, 130), (16, 100)):
                    box = [v * scale for v in (x - radius, y - radius, x + radius, y + radius)]
                    draw.ellipse(box, fill=0, outline=shade, width=scale)
    else:
        for x, y in ((0, 0), (112, 0), (56, 56), (0, 112), (112, 112)):
            for reach, shade in ((56, 255), (40, 120), (14, 200)):
                diamond(x, y, reach, reach, shade)
            for side in (-1, 1):
                line = [(x + side * 14) * scale, y * scale, (x + side * 40) * scale, y * scale]
                draw.line(line, fill=120, width=scale)
    return tile.resize((width, height), Image.Resampling.LANCZOS)


def backdrop_image(size, palette):
    """The faint pattern behind a whole page, in the game's colours."""
    tile = _pattern_tile(palette)
    lines = Image.new("L", size, 0)
    for x in range(0, size[0], tile.width):
        for y in range(0, size[1], tile.height):
            lines.paste(tile, (x, y))
    image = Image.new("RGB", size, palette.page)
    image.paste(Image.new("RGB", size, mix(palette.page, palette.border, 0.5)), (0, 0), lines)
    return image


# -------------------------------
# Pictures from the web
# -------------------------------
_pil_cache = {}  # (url, size) -> PIL image, filled by worker threads
_pil_lock = threading.Lock()
_photo_cache = {}  # (key, size) -> Tk PhotoImage, main thread only


def _corner(size):
    """The corner radius for a picture of this size."""
    return max(min(size) // 6, 4)


def fit_image(image, size):
    """Scale a picture to fit inside ``size``, keeping its proportions, with round corners.

    The result is exactly ``size``; any space left over is transparent.
    """
    scale = min(size[0] / image.width, size[1] / image.height)
    fitted = (max(round(image.width * scale), 1), max(round(image.height * scale), 1))
    picture = image.convert("RGBA").resize(fitted, Image.Resampling.LANCZOS)
    alpha = ImageChops.multiply(picture.getchannel("A"), rounded_mask(fitted, _corner(fitted)))
    picture.putalpha(alpha)
    out = Image.new("RGBA", tuple(size), (0, 0, 0, 0))
    out.paste(picture, ((size[0] - fitted[0]) // 2, (size[1] - fitted[1]) // 2))
    return out


def load_image(url, size):
    """Download a picture on a worker thread and fit it to ``size``. ``None`` on failure.

    Results are kept in memory, so each URL and size is downloaded once per run.
    """
    if not url:
        return None
    key = (url, tuple(size))
    with _pil_lock:
        if key in _pil_cache:
            return _pil_cache[key]
    try:
        with Image.open(BytesIO(http.get_bytes(url, timeout=10))) as picture:
            img = fit_image(picture, size)
    except (ApiError, OSError, ValueError, SyntaxError, Image.DecompressionBombError) as e:
        # Pillow raises SyntaxError and ValueError for some damaged files.
        log.warning("Could not load image %s: %s", url, e)
        return None
    with _pil_lock:
        _pil_cache[key] = img
    return img


def placeholder_picture(size, palette, kind="icon"):
    """A rounded themed stand-in: a missing ``icon``, a ``person`` or an empty item ``slot``."""
    width, height = size
    fill = palette.surface if kind == "slot" else (palette.border, palette.raised)
    image = rounded_image(tuple(size), _corner(size), fill, palette.border).copy()
    if kind == "slot":
        return image
    scale, middle, unit = _SCALE, width / 2, min(size) / 24
    mark = Image.new("L", (width * scale, height * scale), 0)
    draw = ImageDraw.Draw(mark)

    def points(*pairs):
        return [((middle + x * unit) * scale, (height / 2 + y * unit) * scale) for x, y in pairs]

    if kind == "person":
        draw.ellipse(points((-4, -8), (4, 0)), fill=255)
        draw.pieslice(points((-8, 2), (8, 18)), 180, 360, fill=255)
    else:
        draw.polygon(points((0, -6), (6, 0), (0, 6), (-6, 0)), outline=255, width=scale * 2)
    mark = mark.resize((width, height), Image.Resampling.LANCZOS)
    image.paste(Image.new("RGBA", image.size, palette.accent), (0, 0), mark)
    return image


def photo_image(url, pil_image, size, palette, kind="icon"):
    """Turn a downloaded picture into a Tk image (main thread only), or a placeholder."""
    if pil_image is None:
        key = (palette.key, kind, tuple(size))
        pil_image = None if key in _photo_cache else placeholder_picture(size, palette, kind)
    else:
        key = (url, tuple(size))
    if key not in _photo_cache:
        _photo_cache[key] = ImageTk.PhotoImage(pil_image)
    return _photo_cache[key]
