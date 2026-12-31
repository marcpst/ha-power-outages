"""Brand image asset validation for Home Assistant local brand assets.

Home Assistant 2026.3+ serves ``custom_components/<domain>/brand/icon.png``
and ``icon@2x.png`` locally (and the Marketplace sync uses the same files at
the latest release). These tests validate the generated files without
modifying them.
"""

from __future__ import annotations

import struct
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
BRAND = ROOT / "custom_components" / "power_outages" / "brand"
SVG_SOURCE = ROOT / "docs" / "branding" / "power-outages-icon.svg"
PREVIEW = ROOT / "docs" / "images" / "power-outages-icon-preview.png"
MASTER = ROOT / "docs" / "branding" / "power-outages-icon-1024.png"


def _png_chunks(path: Path) -> list[str]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    offset = 8
    kinds: list[str] = []
    while offset < len(data):
        length = struct.unpack(">I", data[offset : offset + 4])[0]
        kinds.append(data[offset + 4 : offset + 8].decode("ascii"))
        offset += 12 + length
    assert offset == len(data)
    return kinds


def _luminance(pixel: tuple[int, int, int]) -> float:
    channels = []
    for value in pixel:
        channel = value / 255.0
        channels.append(
            channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
        )
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def test_local_brand_icons_have_required_names_dimensions_and_png_structure() -> None:
    expected = {
        BRAND / "icon.png": (256, 256),
        BRAND / "icon@2x.png": (512, 512),
    }
    # HA 2026.3+ local brand assets are mapped by integration domain; the
    # manifest keeps the same domain and no branding-only rename is needed.
    manifest = (ROOT / "custom_components" / "power_outages" / "manifest.json").read_text()
    assert '"domain": "power_outages"' in manifest
    for path, size in expected.items():
        assert path.is_file(), f"missing local brand asset {path.name}"
        raw = path.read_bytes()
        assert raw[:8] == b"\x89PNG\r\n\x1a\n"
        width, height = struct.unpack(">II", raw[16:24])
        assert (width, height) == size
        chunks = _png_chunks(path)
        assert chunks[0] == "IHDR" and chunks[-1] == "IEND"
        assert set(chunks) <= {"IHDR", "IDAT", "IEND"}, "no unexpected metadata chunks"
        assert 10_000 < len(raw) < 400_000, "optimized lossless PNG size"
        with Image.open(path) as image:
            assert image.mode == "RGBA"
            assert image.size == size
            assert not image.info.get("interlace"), "non-interlaced PNG supported everywhere"


def test_icon_is_transparent_squircle_with_opaque_symbol_and_trimmed_bounds() -> None:
    for path in (BRAND / "icon.png", BRAND / "icon@2x.png"):
        with Image.open(path) as image:
            rgba = image.convert("RGBA")
            width, height = rgba.size
            # rounded corners are transparent, the icon occupies the full square
            for corner in ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)):
                assert rgba.getpixel(corner)[3] == 0, (
                    f"{path.name}: corner {corner} not transparent"
                )
            assert rgba.getpixel((width // 2, height // 2))[3] == 255
            alpha = rgba.getchannel("A")
            bbox = alpha.getbbox()
            assert bbox is not None
            assert bbox[2] - bbox[0] >= width * 0.98
            assert bbox[3] - bbox[1] >= height * 0.98
            # no stray fully transparent border rows/columns beyond antialiasing
            assert rgba.getpixel((width // 2, 0))[3] == 255
            assert rgba.getpixel((width // 2, height - 1))[3] == 255


def test_icon_colour_design_remains_readable_on_light_dark_and_small_sizes() -> None:
    with Image.open(BRAND / "icon@2x.png") as image:
        rgba = image.convert("RGBA")
        width, height = rgba.size
        # Deep navy background and blue house badge are distinct from the bright bolt.
        bg = rgba.getpixel((int(width * 0.12), int(height * 0.5)))[:3]
        house = rgba.getpixel((int(width * 0.5), int(height * 0.74)))[:3]
        bolt = rgba.getpixel((int(width * 0.5), int(height * 0.47)))[:3]
        bg_lum, house_lum, bolt_lum = _luminance(bg), _luminance(house), _luminance(bolt)
        # background is dark: strong contrast against a light UI background
        light_bg = (244, 246, 249)
        dark_bg = (17, 22, 31)
        contrast = lambda a, b: (max(a, b) + 0.05) / (min(a, b) + 0.05)  # noqa: E731
        assert contrast(bg_lum, _luminance(light_bg)) >= 7.0
        # symbol and badge are bright enough to stand out on a dark UI background
        assert contrast(bolt_lum, _luminance(dark_bg)) >= 7.0
        assert contrast(house_lum, _luminance(dark_bg)) >= 3.0
        assert bolt_lum > house_lum > bg_lum
        assert bolt[0] > bolt[2], "energy bolt uses warm amber accent"
        assert house[2] > house[0], "house badge uses cool blue gradient"
        # Warm bolt pixels remain present in the 32 px rendering.
        small = rgba.resize((32, 32), Image.Resampling.LANCZOS)
        pixels = [small.getpixel((x, y)) for y in range(32) for x in range(32)]
        opaque = [p for p in pixels if p[3] > 128]
        assert len(opaque) >= 600, "icon silhouette survives 32px downsampling"
        warm = [p for p in opaque if p[0] > 180 and p[1] > 110 and p[2] < 150]
        assert len(warm) >= 12, "amber bolt still readable at 32px"


def test_icon_source_svg_and_documentation_preview_exist() -> None:
    assert SVG_SOURCE.is_file()
    root = ET.parse(SVG_SOURCE).getroot()
    assert root.tag.endswith("svg")
    assert root.attrib["viewBox"] == "0 0 1024 1024"
    assert root.find("{http://www.w3.org/2000/svg}title") is not None
    text_elements = list(root.iter("{http://www.w3.org/2000/svg}text"))
    assert not text_elements, "icon contains no text"
    # Original vector self-contained source: no external image/href references.
    hrefs = [
        value for el in root.iter() for key, value in el.attrib.items() if key.endswith("href")
    ]
    assert not hrefs, "icon must be self-contained and not reuse third-party images"
    assert MASTER.is_file()
    with Image.open(MASTER) as master:
        assert master.size == (1024, 1024) and master.mode == "RGBA"
    assert PREVIEW.is_file()
    with Image.open(PREVIEW) as preview:
        assert preview.width >= 1000 and preview.height >= 300
