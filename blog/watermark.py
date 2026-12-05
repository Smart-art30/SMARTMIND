import io
import unicodedata
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw
from django.conf import settings
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from reportlab.lib.colors import Color
from pypdf import PdfReader, PdfWriter

WATERMARK_OPACITY = 0.42
WATERMARK_SIZE_RATIO = 0.35
BACKGROUND_THRESHOLD = 20

USER_WATERMARK_FONT = "Helvetica-Bold"
USER_WATERMARK_FONT_SIZE = 10
USER_WATERMARK_OPACITY = 0.90
USER_WATERMARK_BOTTOM_MARGIN = 35
USER_WATERMARK_SIDE_MARGIN = 30

COPYRIGHT_FONT = "Helvetica"
COPYRIGHT_FONT_SIZE = 8
COPYRIGHT_OPACITY = 0.75
COPYRIGHT_BOTTOM_MARGIN = 18


def _safe_pdf_text(value):
    value = str(value or "")
    value = unicodedata.normalize("NFKD", value)
    return value.encode("ascii", errors="ignore").decode("ascii").strip()


def _prepare_logo(image_path):
    with Image.open(image_path) as original:
        logo = original.convert("RGBA")

    transparent = (255, 255, 255, 0)
    corner_points = [
        (0, 0),
        (logo.width - 1, 0),
        (0, logo.height - 1),
        (logo.width - 1, logo.height - 1),
    ]

    for point in corner_points:
        ImageDraw.floodfill(logo, point, transparent, thresh=BACKGROUND_THRESHOLD)

    alpha = logo.getchannel("A").point(lambda value: int(value * WATERMARK_OPACITY))
    logo.putalpha(alpha)
    return logo


def _make_watermark_page(width, height, logo, username=None):
    packet = io.BytesIO()
    c = canvas.Canvas(packet, pagesize=(width, height), pageCompression=1)

    logo_size = min(width, height) * WATERMARK_SIZE_RATIO
    original_width, original_height = logo.size
    aspect_ratio = original_width / original_height

    if aspect_ratio >= 1:
        display_width = logo_size
        display_height = logo_size / aspect_ratio
    else:
        display_height = logo_size
        display_width = logo_size * aspect_ratio

    x = (width - display_width) / 2
    y = (height - display_height) / 2

    c.saveState()
    c.drawImage(
        ImageReader(logo), x, y,
        width=display_width, height=display_height,
        mask="auto", preserveAspectRatio=True,
    )
    c.restoreState()

    if username:
        safe_username = _safe_pdf_text(username) or "Champion"
        label = f"SmartMind | Congratulations | {safe_username}"
        fs = USER_WATERMARK_FONT_SIZE
        available_width = width - (2 * USER_WATERMARK_SIDE_MARGIN)
        text_width = c.stringWidth(label, USER_WATERMARK_FONT, fs)

        if text_width > available_width:
            fs = max(7, fs * available_width / text_width)

        c.saveState()
        c.setFont(USER_WATERMARK_FONT, fs)
        c.setFillColor(Color(0.08, 0.08, 0.08, alpha=USER_WATERMARK_OPACITY))
        c.drawCentredString(width / 2, USER_WATERMARK_BOTTOM_MARGIN, label)
        c.restoreState()

    now = datetime.now()
    copyright_label = (
        f"(c) {now.year} SmartMind. All rights reserved. "
        f"0720 593 081 | {now:%Y-%m-%d}."
    )
    copyright_label = _safe_pdf_text(copyright_label)
    footer_font_size = COPYRIGHT_FONT_SIZE
    footer_width = c.stringWidth(copyright_label, COPYRIGHT_FONT, footer_font_size)
    footer_available_width = width - 40

    if footer_width > footer_available_width:
        footer_font_size = max(6, footer_font_size * footer_available_width / footer_width)

    c.saveState()
    c.setFont(COPYRIGHT_FONT, footer_font_size)
    c.setFillColor(Color(0.20, 0.20, 0.20, alpha=COPYRIGHT_OPACITY))
    c.drawCentredString(width / 2, COPYRIGHT_BOTTOM_MARGIN, copyright_label)
    c.restoreState()

    c.save()
    packet.seek(0)
    return PdfReader(packet).pages[0]


def watermark_pdf(source, image_path=None, username=None):
    if image_path is None:
        image_path = Path(settings.BASE_DIR) / "static" / "images" / "smartmind-trials.png"
    else:
        image_path = Path(image_path)
        if not image_path.is_absolute():
            image_path = Path(settings.BASE_DIR) / image_path

    if not image_path.exists():
        raise FileNotFoundError(f"SmartMind watermark image not found: {image_path}")

    if isinstance(source, (bytes, bytearray)):
        reader = PdfReader(io.BytesIO(source))
    else:
        reader = PdfReader(source)

    writer = PdfWriter()
    logo = _prepare_logo(image_path)
    safe_username = _safe_pdf_text(username) if username else None

    for page in reader.pages:
        width = float(page.mediabox.width)
        height = float(page.mediabox.height)
        watermark_page = _make_watermark_page(width, height, logo, username=safe_username)
        page.merge_page(watermark_page)
        writer.add_page(page)

    output = io.BytesIO()
    writer.write(output)
    output.seek(0)
    return output