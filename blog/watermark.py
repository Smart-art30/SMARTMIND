# posts/watermark.py
import io
from reportlab.pdfgen import canvas
from reportlab.lib.colors import Color
from pypdf import PdfReader, PdfWriter


def _make_watermark_page(text, width, height):

    packet = io.BytesIO()
    c = canvas.Canvas(packet, pagesize=(width, height))

    c.saveState()

    c.setFont("Helvetica-Bold", 25)
    c.setFillColor(Color(0.20, 0.20, 0.20, alpha=0.35))

    # Position watermark at bottom centre
    c.drawCentredString(width / 2, 25, text)

    c.restoreState()

    c.save()
    packet.seek(0)

    return PdfReader(packet).pages[0]


def watermark_pdf(source, label="Smarmind"):
    if isinstance(source, (bytes, bytearray)):
        reader = PdfReader(io.BytesIO(source))
    else:
        reader = PdfReader(source)

    writer = PdfWriter()

    for page in reader.pages:
        w = float(page.mediabox.width)
        h = float(page.mediabox.height)
        page.merge_page(_make_watermark_page(label, w, h))
        writer.add_page(page)

    output = io.BytesIO()
    writer.write(output)
    output.seek(0)
    return output