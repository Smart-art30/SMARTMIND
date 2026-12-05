import io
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


def _prepare_logo(image_path):
    with Image.open(image_path) as original:
        logo = original.convert("RGBA")
    transparent = (255, 255, 255, 0)
    for point in [(0, 0), (logo.width - 1, 0), (0, logo.height - 1), (logo.width - 1, logo.height - 1)]:
        ImageDraw.floodfill(logo, point, transparent, thresh=BACKGROUND_THRESHOLD)
    alpha = logo.getchannel("A").point(lambda v: int(v * WATERMARK_OPACITY))
    logo.putalpha(alpha)
    return logo


def _make_watermark_page(width, height, logo, username=None):
    packet = io.BytesIO()
    c = canvas.Canvas(packet, pagesize=(width, height), pageCompression=1)

    logo_size = min(width, height) * WATERMARK_SIZE_RATIO
    ow, oh = logo.size
    ar = ow / oh
    if ar >= 1:
        dw, dh = logo_size, logo_size / ar
    else:
        dw, dh = logo_size * ar, logo_size
    c.saveState()
    c.drawImage(ImageReader(logo), (width - dw) / 2, (height - dh) / 2, width=dw, height=dh,
                mask="auto", preserveAspectRatio=True)
    c.restoreState()

    if username:
        label = f"SmartMind | Congratulations | {username}"
        fs = USER_WATERMARK_FONT_SIZE
        avail = width - 2 * USER_WATERMARK_SIDE_MARGIN
        tw = c.stringWidth(label, USER_WATERMARK_FONT, fs)
        if tw > avail:
            fs = max(7, fs * avail / tw)
        c.saveState()
        c.setFont(USER_WATERMARK_FONT, fs)
        c.setFillColor(Color(0.08, 0.08, 0.08, alpha=USER_WATERMARK_OPACITY))
        c.drawCentredString(width / 2, USER_WATERMARK_BOTTOM_MARGIN, label)
        c.restoreState()

    now = datetime.now()
    copyright_label = f"© {now.year} SmartMind. All rights reserved. 0720 593 081 | {now:%Y-%m-%d}."
    c.saveState()
    c.setFont(COPYRIGHT_FONT, COPYRIGHT_FONT_SIZE)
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

    reader = PdfReader(io.BytesIO(source)) if isinstance(source, (bytes, bytearray)) else PdfReader(source)
    writer = PdfWriter()
    logo = _prepare_logo(image_path)

    for page in reader.pages:
        w, h = float(page.mediabox.width), float(page.mediabox.height)
        page.merge_page(_make_watermark_page(w, h, logo, username=username))
        writer.add_page(page)

    output = io.BytesIO()
    writer.write(output)
    output.seek(0)
    return output