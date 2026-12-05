
import io
import tempfile
import unicodedata

from datetime import datetime
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw
from django.conf import settings

from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from reportlab.lib.colors import Color

from pypdf import PdfReader, PdfWriter


# =====================================================
# SMARTMIND LOGO SETTINGS
# =====================================================

WATERMARK_OPACITY = 0.42
WATERMARK_SIZE_RATIO = 0.35
BACKGROUND_THRESHOLD = 20


# =====================================================
# USERNAME WATERMARK SETTINGS
# =====================================================

USER_WATERMARK_FONT = "Helvetica-Bold"
USER_WATERMARK_FONT_SIZE = 10
USER_WATERMARK_OPACITY = 0.90
USER_WATERMARK_BOTTOM_MARGIN = 35
USER_WATERMARK_SIDE_MARGIN = 30


# =====================================================
# COPYRIGHT FOOTER SETTINGS
# =====================================================

COPYRIGHT_FONT = "Helvetica"
COPYRIGHT_FONT_SIZE = 8
COPYRIGHT_OPACITY = 0.75
COPYRIGHT_BOTTOM_MARGIN = 18


# =====================================================
# OUTPUT SETTINGS
# =====================================================

# Keep smaller PDFs in memory.
# Larger PDFs automatically spill to temporary disk storage.
PDF_MEMORY_LIMIT = 8 * 1024 * 1024


# =====================================================
# SAFE PDF TEXT
# =====================================================

def _safe_pdf_text(value):

    value = str(value or "")

    value = unicodedata.normalize("NFKD", value)

    return (
        value.encode("ascii", errors="ignore")
        .decode("ascii")
        .strip()
    )


# =====================================================
# PREPARE LOGO
# =====================================================

def _prepare_logo(image_path):

    with Image.open(image_path) as original:
        logo = original.convert("RGBA")

    transparent = (255, 255, 255, 0)

    corners = [
        (0, 0),
        (logo.width - 1, 0),
        (0, logo.height - 1),
        (logo.width - 1, logo.height - 1),
    ]

    for point in corners:

        ImageDraw.floodfill(
            logo,
            point,
            transparent,
            thresh=BACKGROUND_THRESHOLD
        )

    alpha = logo.getchannel("A").point(
        lambda value: int(value * WATERMARK_OPACITY)
    )

    logo.putalpha(alpha)

    return logo


# =====================================================
# CACHE PROCESSED LOGO
# =====================================================

@lru_cache(maxsize=4)
def _get_cached_logo_reader(image_path, modified_time, file_size):

    logo = _prepare_logo(image_path)

    return ImageReader(logo)


def _get_logo_reader(image_path):

    image_path = Path(image_path)

    stat = image_path.stat()

    return _get_cached_logo_reader(
        str(image_path),
        stat.st_mtime_ns,
        stat.st_size
    )


# =====================================================
# CREATE WATERMARK OVERLAY
# =====================================================

def _make_watermark_page(
    width,
    height,
    logo_reader,
    logo_size,
    username=None
):

    packet = io.BytesIO()

    c = canvas.Canvas(
        packet,
        pagesize=(width, height),
        pageCompression=1
    )

    # -------------------------------------------------
    # 1. CENTRED SMARTMIND LOGO
    # -------------------------------------------------

    original_width, original_height = logo_reader.getSize()

    aspect_ratio = original_width / original_height

    if aspect_ratio >= 1:

        display_width = logo_size
        display_height = logo_size / aspect_ratio

    else:

        display_height = logo_size
        display_width = logo_size * aspect_ratio

    x = (width - display_width) / 2
    y = (height - display_height) / 2

    c.drawImage(
        logo_reader,
        x,
        y,
        width=display_width,
        height=display_height,
        mask="auto",
        preserveAspectRatio=True
    )

    # -------------------------------------------------
    # 2. USERNAME WATERMARK
    # -------------------------------------------------

    if username:

        label = (
            f"SmartMind | Congratulations | {username}"
        )

        font_size = USER_WATERMARK_FONT_SIZE

        available_width = (
            width - 2 * USER_WATERMARK_SIDE_MARGIN
        )

        text_width = c.stringWidth(
            label,
            USER_WATERMARK_FONT,
            font_size
        )

        if text_width > available_width and available_width > 0:

            font_size = max(
                7,
                font_size * available_width / text_width
            )

        c.saveState()

        c.setFont(
            USER_WATERMARK_FONT,
            font_size
        )

        c.setFillColor(
            Color(
                0.08,
                0.08,
                0.08,
                alpha=USER_WATERMARK_OPACITY
            )
        )

        c.drawCentredString(
            width / 2,
            USER_WATERMARK_BOTTOM_MARGIN,
            label
        )

        c.restoreState()

    # -------------------------------------------------
    # 3. COPYRIGHT FOOTER
    # -------------------------------------------------

    now = datetime.now()

    copyright_label = (
        f"(c) {now.year} SmartMind. All rights reserved. "
        f"0720 593 081 | {now:%Y-%m-%d}."
    )

    footer_size = COPYRIGHT_FONT_SIZE

    footer_width = c.stringWidth(
        copyright_label,
        COPYRIGHT_FONT,
        footer_size
    )

    available_footer_width = width - 40

    if footer_width > available_footer_width and available_footer_width > 0:

        footer_size = max(
            6,
            footer_size * available_footer_width / footer_width
        )

    c.saveState()

    c.setFont(
        COPYRIGHT_FONT,
        footer_size
    )

    c.setFillColor(
        Color(
            0.20,
            0.20,
            0.20,
            alpha=COPYRIGHT_OPACITY
        )
    )

    c.drawCentredString(
        width / 2,
        COPYRIGHT_BOTTOM_MARGIN,
        copyright_label
    )

    c.restoreState()

    c.save()

    packet.seek(0)

    overlay_reader = PdfReader(packet, strict=False)

    return packet, overlay_reader, overlay_reader.pages[0]


# =====================================================
# APPLY WATERMARK TO EVERY PAGE
# =====================================================

def watermark_pdf(source, image_path=None, username=None):

    if image_path is None:

        image_path = (
            Path(settings.BASE_DIR)
            / "static"
            / "images"
            / "smartmind-trials.png"
        )

    else:

        image_path = Path(image_path)

        if not image_path.is_absolute():

            image_path = (
                Path(settings.BASE_DIR) / image_path
            )

    if not image_path.is_file():

        raise FileNotFoundError(
            f"SmartMind watermark image not found: {image_path}"
        )

    # -------------------------------------------------
    # OPEN SOURCE PDF
    # -------------------------------------------------

    if isinstance(source, (bytes, bytearray)):

        source_stream = io.BytesIO(source)

    else:

        source_stream = source

    reader = PdfReader(
        source_stream,
        strict=False
    )

    if reader.is_encrypted:

        raise ValueError(
            "Encrypted PDFs cannot be watermarked."
        )

    writer = PdfWriter()

    # -------------------------------------------------
    # REUSE CACHED LOGO
    # -------------------------------------------------

    logo_reader = _get_logo_reader(image_path)

    safe_username = (
        _safe_pdf_text(username) or "Champion"
        if username else None
    )

    # -------------------------------------------------
    # CACHE OVERLAYS BY PAGE DIMENSIONS
    # -------------------------------------------------

    overlay_cache = {}

    for page in reader.pages:

        width = float(page.mediabox.width)
        height = float(page.mediabox.height)

        page_key = (
            round(width, 2),
            round(height, 2)
        )

        if page_key not in overlay_cache:

            page_logo_size = (
                min(width, height) * WATERMARK_SIZE_RATIO
            )

            overlay_cache[page_key] = _make_watermark_page(
                width,
                height,
                logo_reader,
                page_logo_size,
                username=safe_username
            )

        overlay_packet, overlay_reader, watermark_page = (
            overlay_cache[page_key]
        )

        page.merge_page(watermark_page)

        writer.add_page(page)

    # -------------------------------------------------
    # WRITE PDF USING MEMORY-LIMITED TEMPORARY STORAGE
    # -------------------------------------------------

    output = tempfile.SpooledTemporaryFile(
        max_size=PDF_MEMORY_LIMIT,
        mode="w+b"
    )

    try:

        writer.write(output)

        output.seek(0)

        return output

    except Exception:

        output.close()

        raise
