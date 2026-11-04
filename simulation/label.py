from io import BytesIO

from reportlab.graphics.barcode.code128 import Code128
from reportlab.lib.colors import HexColor
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas


def shipping_label(order, shipment, invoice):
    for name, suffix in (("Body", ""), ("Title", "-Bold")):
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, f"/usr/share/fonts/truetype/dejavu/DejaVuSans{suffix}.ttf"))
    output = BytesIO()
    width, height = 100 * mm, 150 * mm
    pdf = Canvas(output, pagesize=(width, height))
    pdf.setTitle(f"Örnek kargo etiketi · {shipment.tracking}")
    ink, accent = HexColor("#102441"), HexColor("#00756c")

    def line(y, text, size=11, font="Body", color=ink):
        pdf.setFillColor(color)
        pdf.setFont(font, size)
        pdf.drawString(18, y, text)

    line(390, "TextileRPA", 17, "Title")
    line(368, "SİMÜLASYON  /  GÖNDERİ İÇİN GEÇERSİZ", 9, "Title", accent)
    pdf.setStrokeColor(ink)
    pdf.line(18, 354, width - 18, 354)
    line(324, shipment.carrier, 16, "Title")
    line(303, f"{order.number}   /   {invoice.number}")
    line(266, "ALICI", 9, "Title", accent)
    line(245, order.customer, 13, "Title")
    for i, part in enumerate(order.address.split(", ")):
        line(226 - 15 * i, part)
    line(166, "PAKET İÇERİĞİ", 9, "Title", accent)
    line(145, f"{order.product} · {order.color} · {order.size} · {order.quantity} adet")
    pdf.line(18, 126, width - 18, 126)
    barcode = Code128(shipment.tracking, barHeight=50, barWidth=1.3)
    pdf.setFillColorRGB(0, 0, 0)
    barcode.drawOn(pdf, (width - barcode.width) / 2, 57)
    pdf.setFont("Title", 14)
    pdf.drawCentredString(width / 2, 32, shipment.tracking)
    pdf.save()
    return output.getvalue()
