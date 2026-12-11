import pymupdf as fitz
from PIL import Image, ImageDraw

from .music import ACCIDENTALS, LETTER_SEMITONES, isKeyLabelLine


def collectChordBoxes(page, transpose, targetFont, targetSize):
    raw = page.get_text("rawdict")
    chordBoxes = []
    for block in raw["blocks"]:
        for line in block.get("lines", []):
            if isKeyLabelLine(line):
                continue
            chars = [
                (ch["c"], fitz.Rect(ch["bbox"]), span["font"], span["size"], span.get("color", 0))
                for span in line.get("spans", [])
                for ch in span["chars"]
            ]
            for i, (c, bbox, font, size, color) in enumerate(chars):
                if c not in LETTER_SEMITONES or font != targetFont or abs(size - targetSize) > 0.5:
                    continue
                accidental = 0
                if i + 1 < len(chars):
                    nextC, nextBox, nextFont = chars[i + 1][:3]
                    if nextC in ACCIDENTALS and nextFont == font and abs(nextBox.x0 - bbox.x1) < size * 0.3:
                        accidental = ACCIDENTALS[nextC]
                        bbox = bbox | nextBox
                rgb = ((color >> 16 & 255) / 255, (color >> 8 & 255) / 255, (color & 255) / 255)
                chordBoxes.append((bbox, transpose(c, accidental), rgb))
    return chordBoxes


def renderPage(page, chordBoxes, dpi, fontName, fontSize):
    scale = dpi / 72
    pix = page.get_pixmap(dpi=dpi)
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    draw = ImageDraw.Draw(img)

    for bbox, _, _ in chordBoxes:
        pixBox = (bbox.x0 * scale, bbox.y0 * scale, bbox.x1 * scale, bbox.y1 * scale)
        draw.rectangle(pixBox, fill="white")

    overlay = fitz.open()
    overlayPage = overlay.new_page(width=page.rect.width, height=page.rect.height)
    for bbox, newNote, rgb in chordBoxes:
        overlayPage.insert_text(
            (bbox.x0, bbox.y1 - 1),
            newNote,
            fontsize=fontSize * 0.85,
            fontname=fontName,
            color=rgb,
        )
    overlayPix = overlayPage.get_pixmap(dpi=dpi, alpha=True)
    overlayImg = Image.frombytes("RGBA", (overlayPix.width, overlayPix.height), overlayPix.samples)

    img = img.convert("RGBA")
    img.alpha_composite(overlayImg)
    return img.convert("RGB")
