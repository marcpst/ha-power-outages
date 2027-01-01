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


def test_icon_has_transparent_background_and_centered_blueprint_frame() -> None:
    for path in (BRAND / "icon.png", BRAND / "icon@2x.png"):
        with Image.open(path) as image:
            rgba = image.convert("RGBA")
            width, height = rgba.size
            for corner in (
                (0, 0),
                (width - 1, 0),
                (0, height - 1),
                (width - 1, height - 1),
            ):
                assert rgba.getpixel(corner)[3] == 0, (
                    f"{path.name}: corner {corner} not transparent"
                )
            alpha = rgba.getchannel("A")
            bbox = alpha.getbbox()
            assert bbox is not None
            left, top, right, bottom = bbox
            assert right - left >= width * 0.88
            assert bottom - top >= height * 0.88
            assert abs((left + right) / 2 - width / 2) <= width * 0.01
            assert abs((top + bottom) / 2 - height / 2) <= height * 0.01
            assert rgba.getpixel((width // 2, height // 2))[3] == 255
            # The transparent margin is intentional; the frame is not a filled tile.
            assert rgba.getpixel((width // 2, 0))[3] == 0
            assert rgba.getpixel((width // 2, height - 1))[3] == 0


def test_icon_palette_and_small_size_remain_readable_on_light_and_dark() -> None:
    with Image.open(BRAND / "icon@2x.png") as image:
        rgba = image.convert("RGBA")
        width, height = rgba.size
        assert width == 512 and height == 512
        pixels = list(rgba.getdata())
        opaque = [pixel for pixel in pixels if pixel[3] == 255]

        def family(predicate) -> list[tuple[int, int, int, int]]:
            return [pixel for pixel in opaque if predicate(pixel)]

        indigo = family(lambda p: p[2] > 220 and 100 < p[0] < 180 and 120 < p[1] < 200)
        cyan = family(lambda p: p[2] > 230 and p[1] > 170 and p[0] < 160)
        light = family(lambda p: min(p[:3]) > 180)
        dark = family(lambda p: max(p[:3]) < 60)
        assert len(indigo) >= 10_000, "Halcyon indigo frame and power ring are present"
        assert len(cyan) >= 500, "cyan terminals are present"
        assert len(light) >= 500, "lightning bolt highlight is present"
        assert len(dark) >= 5_000, "dark contrast outline is present"

        def average_luminance(group) -> float:
            average = tuple(sum(pixel[i] for pixel in group) / len(group) for i in range(3))
            return _luminance(average)  # type: ignore[arg-type]

        contrast = lambda a, b: (max(a, b) + 0.05) / (min(a, b) + 0.05)  # noqa: E731
        dark_bg = _luminance((17, 22, 31))
        light_bg = _luminance((244, 246, 249))
        # Bright blueprint colours read on dark UI; dark outline reads on light UI.
        assert contrast(average_luminance(indigo), dark_bg) >= 4.5
        assert contrast(average_luminance(cyan), dark_bg) >= 7.0
        assert contrast(average_luminance(light), dark_bg) >= 10.0
        assert contrast(average_luminance(dark), light_bg) >= 10.0

        small = rgba.resize((32, 32), Image.Resampling.LANCZOS)
        small_pixels = list(small.getdata())
        opaque_small = [pixel for pixel in small_pixels if pixel[3] > 128]
        assert len(opaque_small) >= 280, "icon silhouette survives 32px downsampling"
        assert sum(1 for p in opaque_small if max(p[:3]) < 90) >= 30
        assert sum(1 for p in opaque_small if max(p[:3]) > 180) >= 120

        def composite(pixel, background) -> tuple[int, int, int]:
            alpha = pixel[3] / 255.0
            return tuple(round(pixel[i] * alpha + background[i] * (1.0 - alpha)) for i in range(3))

        dark_small = [
            contrast(_luminance(composite(pixel, (17, 22, 31))), dark_bg)
            for pixel in small_pixels
            if pixel[3] > 40
        ]
        light_small = [
            contrast(_luminance(composite(pixel, (244, 246, 249))), light_bg)
            for pixel in small_pixels
            if pixel[3] > 40
        ]
        assert sum(value >= 3.0 for value in dark_small) >= 100
        assert sum(value >= 3.0 for value in light_small) >= 80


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
