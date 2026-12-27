"""Imagini QR și „legitimația” descărcabilă a jucătorului."""
from __future__ import annotations

import io

import qrcode
from PIL import Image, ImageDraw, ImageFont


def _qr_image(data: str, box: int = 10) -> Image.Image:
    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=box, border=3)
    code.add_data(data)
    code.make(fit=True)
    return code.make_image(fill_color="#14213d", back_color="white").get_image().convert("RGB")


def _png(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def qr_png(data: str) -> bytes:
    return _png(_qr_image(data))


def access_card_png(pin: str, resume_url: str) -> bytes:
    """Card vertical, ușor de salvat în galeria telefonului."""
    width, height = 720, 1040
    card = Image.new("RGB", (width, height), "#14213d")
    draw = ImageDraw.Draw(card)

    def text(y: int, content: str, size: int, fill: str) -> None:
        font = ImageFont.load_default(size=size)
        draw.text(((width - draw.textlength(content, font=font)) / 2, y), content, font=font, fill=fill)

    text(52, "ConstructEd", 44, "#ffc400")
    text(116, "Legitimatia ta de acces", 34, "#ffffff")
    code = _qr_image(resume_url).resize((520, 520), Image.Resampling.NEAREST)
    card.paste(code, ((width - 520) // 2, 190))
    text(752, "PIN", 34, "#aab6d3")
    text(796, "  ".join(pin), 128, "#ffffff")
    text(962, "Pastreaza imaginea. Nu o trimite altcuiva.", 27, "#aab6d3")
    return _png(card)
