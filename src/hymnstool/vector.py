from pathlib import Path

import pymupdf as fitz

from .i18n import tr
from .music import ACCIDENTALS, LETTER_SEMITONES, isKeyLabelLine

INSERT_FONT_NAME = "chordFont"
ACCIDENTAL_SCALE = 0.63
ACCIDENTAL_RAISE = 0.44
SUFFIX_OVERLAP = 0.06
MIN_LETTER_SCALE = 0.75
REDACT_BANDS = [(0.15, 0.21), (0.215, 0.235), (0.25, 0.40)]


def toRgb(color):
    return ((color >> 16 & 255) / 255, (color >> 8 & 255) / 255, (color & 255) / 255)


def splitTokens(line, targetFont):
    tokens, current = [], []
    for span in line.get("spans", []):
        for ch in span["chars"]:
            if span["font"] != targetFont or ch["c"].isspace():
                if current:
                    tokens.append(current)
                current = []
                continue
            current.append({
                "c": ch["c"],
                "bbox": fitz.Rect(ch["bbox"]),
                "origin": ch["origin"],
                "size": span["size"],
                "rgb": toRgb(span.get("color", 0)),
            })
    if current:
        tokens.append(current)
    return tokens


def planToken(token, transpose, targetSize, insertFont):
    removals, inserts = [], []
    i = 0
    while i < len(token):
        ch = token[i]
        if ch["c"] not in LETTER_SEMITONES or abs(ch["size"] - targetSize) > 0.5:
            i += 1
            continue
        consumed = [ch]
        accidental = 0
        if i + 1 < len(token):
            nxt = token[i + 1]
            if nxt["c"] in ACCIDENTALS and abs(nxt["bbox"].x0 - ch["bbox"].x1) < ch["size"] * 0.3:
                accidental = ACCIDENTALS[nxt["c"]]
                consumed.append(nxt)
        i += len(consumed)
        newText = transpose(ch["c"], accidental)
        if newText == "".join(c["c"] for c in consumed):
            continue
        x, y = ch["origin"]
        size = ch["size"]
        letterWidth = insertFont.text_length(newText[0], fontsize=size)
        scale = 1.0
        if i < len(token):
            available = token[i]["origin"][0] - x + size * SUFFIX_OVERLAP
            scale = min(1.0, max(available / letterWidth, MIN_LETTER_SCALE))
        removals.extend((c["bbox"], c["origin"][1], c["size"]) for c in consumed)
        inserts.append((x, y, newText[0], size, ch["rgb"], scale))
        if len(newText) > 1:
            inserts.append((
                x + letterWidth * scale + size * 0.02,
                y - size * ACCIDENTAL_RAISE,
                newText[1],
                size * ACCIDENTAL_SCALE,
                ch["rgb"],
                1.0,
            ))
    return removals, inserts


def countChars(page, targetFont):
    target = other = 0
    for block in page.get_text("rawdict")["blocks"]:
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                visible = sum(1 for ch in span["chars"] if not ch["c"].isspace())
                if span["font"] == targetFont:
                    target += visible
                else:
                    other += visible
    return target, other


def removeChars(page, removals, band, targetFont):
    targetBefore, otherBefore = countChars(page, targetFont)
    for bbox, _, _ in removals:
        centerX = (bbox.x0 + bbox.x1) / 2
        halfWidth = max(bbox.width * 0.15, 0.2)
        core = fitz.Rect(
            centerX - halfWidth,
            bbox.y0 + bbox.height * band[0],
            centerX + halfWidth,
            bbox.y0 + bbox.height * band[1],
        )
        page.add_redact_annot(core, fill=False, cross_out=False)
    page.apply_redactions(
        images=fitz.PDF_REDACT_IMAGE_NONE,
        graphics=fitz.PDF_REDACT_LINE_ART_NONE,
        text=fitz.PDF_REDACT_TEXT_REMOVE,
    )
    targetAfter, otherAfter = countChars(page, targetFont)
    return abs(targetBefore - targetAfter - len(removals)) + (otherBefore - otherAfter)


def coverChars(page, removals):
    for bbox, baseline, size in removals:
        ink = fitz.Rect(bbox.x0 - 0.3, baseline - size * 0.72, bbox.x1 + 0.3, baseline + size * 0.04)
        page.draw_rect(ink, color=None, fill=(1, 1, 1), width=0)


def restorePage(doc, source, pageNo):
    doc.delete_page(pageNo)
    doc.insert_pdf(source, from_page=pageNo, to_page=pageNo, start_at=pageNo)
    return doc[pageNo]


def transposePage(doc, source, pageNo, transpose, targetFont, targetSize, insertFont, notes):
    page = doc[pageNo]
    removals, inserts = [], []
    for block in page.get_text("rawdict")["blocks"]:
        for line in block.get("lines", []):
            if isKeyLabelLine(line):
                continue
            for token in splitTokens(line, targetFont):
                tokenRemovals, tokenInserts = planToken(token, transpose, targetSize, insertFont)
                removals += tokenRemovals
                inserts += tokenInserts
    if not inserts:
        return 0
    errors = 0
    for attempt, band in enumerate(REDACT_BANDS):
        if attempt:
            page = restorePage(doc, source, pageNo)
        errors = removeChars(page, removals, band, targetFont)
        if errors == 0:
            break
    if errors:
        page = restorePage(doc, source, pageNo)
        coverChars(page, removals)
        notes.append(tr(
            "Chords on page {} overlap other characters. The original chords were covered with white.",
            pageNo + 1))
    page.insert_font(fontname=INSERT_FONT_NAME, fontbuffer=insertFont.buffer)
    for x, y, text, size, rgb, scale in inserts:
        morph = (fitz.Point(x, y), fitz.Matrix(scale, 1)) if scale < 1 else None
        page.insert_text((x, y), text, fontsize=size, fontname=INSERT_FONT_NAME, color=rgb, morph=morph)
    return len(removals)


def loadInsertFont(name):
    path = Path(name).expanduser()
    try:
        if path.is_file():
            return fitz.Font(fontfile=str(path))
        return fitz.Font(name)
    except Exception as e:
        raise ValueError(tr("Could not load output font {0}: {1}", name, e)) from e
