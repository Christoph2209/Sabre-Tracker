"""Tests for the game palettes, readability and picture handling (FR2.3, FR3, FR5, NFR2)."""

from io import BytesIO

import pytest
from PIL import Image

from sabre_tracker.http import ServiceError
from sabre_tracker.ui import theme

READABLE = 4.5


def _worst(text_colour, image):
    """The lowest contrast of a text colour against any pixel of an image."""
    colours = image.convert("RGB").getcolors(image.width * image.height)
    return min(theme.contrast(text_colour, colour) for _, colour in colours)


def test_contrast_matches_the_known_extremes():
    assert theme.contrast("#000000", "#ffffff") == pytest.approx(21)
    assert theme.contrast("#777777", "#777777") == 1


def test_each_game_has_its_own_colours():
    for part in ("page", "surface", "accent", "header"):
        assert len({getattr(p, part) for p in theme.PALETTES}) == 3


@pytest.mark.parametrize("palette", theme.PALETTES, ids=lambda p: p.key)
def test_normal_text_is_readable_on_every_flat_background(palette):
    for background in (palette.page, palette.surface, palette.raised):
        for text in (theme.INK, palette.ink_2, theme.WARN):
            assert theme.contrast(text, background) >= READABLE
    # Dark text sits on the bright buttons, tabs and result labels.
    for bright in (palette.accent, palette.accent_light, theme.GOOD, theme.BAD, theme.NEUTRAL):
        assert theme.contrast(theme.DARK_INK, bright) >= READABLE


@pytest.mark.parametrize("palette", theme.PALETTES, ids=lambda p: p.key)
def test_normal_text_is_readable_all_over_the_gradients(palette):
    header = theme.header_image((900, 84), palette).crop((0, 0, 900, 80))
    assert min(_worst(theme.INK, header), _worst(theme.WARN, header)) >= READABLE
    for won in (True, False, None):
        # Text never sits on the 1 px border or in the rounded corners.
        banner = theme.banner_image((700, 74), palette, won).crop((12, 4, 688, 70))
        assert min(_worst(theme.INK, banner), _worst(palette.ink_2, banner)) >= READABLE
        for hover in (False, True):
            card = theme.card_image((600, 110), palette, won, hover)
            text_area = card.crop((30, 20, 580, 90))
            assert min(_worst(theme.INK, text_area), _worst(palette.ink_2, text_area)) >= READABLE


def test_card_glow_shows_the_result_and_grows_on_hover():
    edges = {
        won: theme.card_image((600, 110), theme.DOTA, won).getpixel((300, 6))
        for won in (True, False, None)
    }
    assert edges[True][1] > edges[True][0]  # green for a win
    assert edges[False][0] > edges[False][1]  # red for a loss
    assert len(set(edges.values())) == 3
    assert 60 < edges[True][3] < 255  # strong enough to see, and see-through
    hovered = theme.card_image((600, 110), theme.DOTA, True, hover=True).getpixel((300, 6))
    assert hovered[3] > edges[True][3]


def test_card_and_panel_corners_let_the_pattern_through():
    assert theme.card_image((600, 110), theme.LEAGUE, True).getpixel((0, 0))[3] < 10
    assert theme.panel_image((300, 200), theme.LEAGUE).getpixel((0, 0))[3] < 10
    assert theme.panel_image((300, 200), theme.LEAGUE).getpixel((150, 100))[3] == 255


@pytest.mark.parametrize("palette", theme.PALETTES, ids=lambda p: p.key)
def test_background_pattern_is_there_repeats_and_keeps_text_readable(palette):
    image = theme.backdrop_image((700, 500), palette)

    assert image.size == (700, 500)
    assert len(image.getcolors(350_000)) > 5  # something is drawn on the page colour
    tile = theme._pattern_tile(palette)
    assert image.getpixel((5, 7)) == image.getpixel((5 + tile.width, 7 + tile.height))
    for text in (theme.INK, palette.ink_2, theme.WARN):
        assert _worst(text, image) >= READABLE


def test_each_game_has_its_own_pattern():
    assert len({theme._pattern_tile(palette).tobytes() for palette in theme.PALETTES}) == 3


@pytest.mark.parametrize(
    ("source", "expected"), [((256, 144), (64, 36)), ((100, 200), (32, 64)), ((50, 50), (64, 64))]
)
def test_pictures_keep_their_proportions(source, expected):
    fitted = theme.fit_image(Image.new("RGB", source, "#ff0000"), (64, 64))

    assert fitted.size == (64, 64)
    left, top, right, bottom = fitted.getchannel("A").getbbox()
    assert (right - left, bottom - top) == expected
    assert fitted.getpixel((left, top))[3] < 255  # rounded corner


def test_unloadable_picture_gives_none_and_a_rounded_themed_placeholder(monkeypatch):
    monkeypatch.setattr(theme, "_pil_cache", {})
    answers = {
        "https://pictures.example/gone.png": ServiceError(404),
        "https://pictures.example/broken.png": b"\x89PNG\r\n\x1a\nnot really",
    }

    def fake_bytes(url, timeout):
        if isinstance(answers[url], Exception):
            raise answers[url]
        return answers[url]

    monkeypatch.setattr(theme.http, "get_bytes", fake_bytes)

    assert [theme.load_image(url, (44, 44)) for url in answers] == [None, None]
    for kind in ("icon", "person", "slot"):
        stand_in = theme.placeholder_picture((44, 44), theme.DEADLOCK, kind)
        assert stand_in.size == (44, 44)
        assert stand_in.getpixel((0, 0))[3] < 60  # the corner is cut away
        assert stand_in.getpixel((22, 40))[3] == 255


def test_loaded_picture_is_downloaded_once(monkeypatch):
    monkeypatch.setattr(theme, "_pil_cache", {})
    body = BytesIO()
    Image.new("RGB", (30, 20), "#00ff00").save(body, "PNG")
    calls = []

    def fake_bytes(url, timeout):
        calls.append(url)
        return body.getvalue()

    monkeypatch.setattr(theme.http, "get_bytes", fake_bytes)

    first = theme.load_image("https://pictures.example/ok.png", (60, 60))
    assert theme.load_image("https://pictures.example/ok.png", (60, 60)) is first
    assert len(calls) == 1
