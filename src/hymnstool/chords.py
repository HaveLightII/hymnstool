import collections
import json
import math
import re
import tempfile
from pathlib import Path

import pymupdf as fitz

from .i18n import tr
from .catalog import Catalog
from .index import nfc
from .music import TIME_SIGNATURE, isKeyLabelLine
from .output import replace_file
from .vector import ACCIDENTAL_RAISE, ACCIDENTAL_SCALE, INSERT_FONT_NAME, coverChars, loadInsertFont, restorePage, splitTokens

chordPattern = re.compile(r"([A-G])([#b]?)(.*?)(/[A-G][#b]?)?")
jianPuDigits = dict(zip("asdfghjk", "12345670"))
minGap = 4.0
minScale = 0.7


def chordRows(page, chordFont, chordSize):
    """Return chord rows on a page: baseline, letter/suffix sizes, color and every chord char."""
    rows, loose = [], []
    for block in page.get_text("rawdict")["blocks"]:
        for line in block.get("lines", []):
            tokens = splitTokens(line, chordFont)
            if isKeyLabelLine(line):
                chars = [ch for span in line["spans"] for ch in span["chars"]]
                spans = [(chars[m.start()]["bbox"][0], chars[m.end() - 1]["bbox"][2])
                         for m in TIME_SIGNATURE.finditer("".join(ch["c"] for ch in chars))]
                tokens = [t for t in tokens if not any(t[0]["bbox"].x0 < x1 and t[-1]["bbox"].x1 > x0 for x0, x1 in spans)]
            for token in tokens:
                start = next((i for i, c in enumerate(token) if c["c"] in "ABCDEFG"), len(token))
                loose += [c for c in token[:start] if c["rgb"] != (0, 0, 0)]
                for ch in token[start:]:
                    if ch["rgb"] == (0, 0, 0):
                        continue
                    y = ch["origin"][1]
                    row = next((r for r in rows if -1 < y - r["y"] < ch["size"] * 0.3), None)
                    if row is None:
                        row = {"y": y, "chars": [], "rgb": ch["rgb"], "size": chordSize, "subSize": None, "drop": 0}
                        rows.append(row)
                    row["chars"].append(ch)
    def isLetter(c):
        return c["c"] in "ABCDEFG" and chordSize * 0.9 <= c["size"] <= chordSize + 0.5

    rows0 = list(rows)
    for row in rows:
        letters = [c for c in row["chars"] if isLetter(c)]
        if letters:
            row["y"] = min(c["origin"][1] for c in letters)
            row["size"] = max(c["size"] for c in letters)
        subs = [c for c in row["chars"] if abs(c["size"] - row["size"]) > 0.5
                and c["c"] not in "ABCDEFG" and c["origin"][1] - row["y"] > 0.5]
        if subs:
            row["subSize"] = subs[0]["size"]
            row["drop"] = subs[0]["origin"][1] - row["y"]
    rows = [r for r in rows if any(isLetter(c) for c in r["chars"])]
    loose += [c for r in rows0 if r not in rows for c in r["chars"]]
    for ch in sorted(loose, key=lambda c: c["bbox"].x0):
        y = ch["origin"][1]
        for row in rows:
            if -row["size"] * 0.6 <= y - row["y"] <= row["size"] * 0.75 and any(
                    c["bbox"].x1 - 0.5 <= ch["bbox"].x0 < c["bbox"].x1 + row["size"] * 0.4
                    or ch["c"] in "(#" and 0 <= c["bbox"].x0 - ch["bbox"].x1 < row["size"] * 0.3 for c in row["chars"]):
                row["chars"].append(ch)
                break
    return sorted(rows, key=lambda r: r["y"])


def pageChars(page):
    return [(ch["c"], round(ch["origin"][0], 1), round(ch["origin"][1], 1), fitz.Rect(ch["bbox"]))
            for block in page.get_text("rawdict")["blocks"] for line in block.get("lines", [])
            for span in line["spans"] for ch in span["chars"] if not ch["c"].isspace()]


def charKey(ch):
    return ch["c"], round(ch["origin"][0], 1), round(ch["origin"][1], 1)


def redact(page, rects):
    for rect in rects:
        page.add_redact_annot(rect, fill=False, cross_out=False)
    page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE, graphics=fitz.PDF_REDACT_LINE_ART_NONE,
                          text=fitz.PDF_REDACT_TEXT_REMOVE)


def coreRect(ch, pageBytes, before):
    """Probe tiny rects inside the glyph ink on a scratch copy until one removes exactly this char."""
    box, base, size = ch["bbox"], ch["origin"][1], ch["size"]
    top, bottom = base - size * 0.62, base - size * 0.08
    for fy in (0.2, 0.05, 0.4, 0.6, 0.8):
        for fx in (0.5, 0.3, 0.7, 0.15, 0.85):
            x, y = box.x0 + box.width * fx, top + (bottom - top) * fy
            rect = fitz.Rect(x - 0.3, y - 0.3, x + 0.3, y + 0.3)
            with fitz.open("pdf", pageBytes) as scratch:
                redact(scratch[0], [rect])
                gone = before - collections.Counter(k[:3] for k in pageChars(scratch[0]))
            if list(gone.elements()) == [charKey(ch)]:
                return rect
    return None


def clearChords(doc, source, pageNo, chars, notes):
    page = doc[pageNo]
    with fitz.open() as single:
        single.insert_pdf(doc, from_page=pageNo, to_page=pageNo)
        pageBytes = single.tobytes()
    before = collections.Counter(k[:3] for k in pageChars(page))
    rects = [coreRect(c, pageBytes, before) for c in chars]
    if all(rects):
        redact(page, rects)
        expected = before - collections.Counter(charKey(c) for c in chars)
        if collections.Counter(k[:3] for k in pageChars(page)) == expected:
            return page
        page = restorePage(doc, source, pageNo)
    coverChars(page, [(c["bbox"], c["origin"][1], c["size"]) for c in chars])
    notes.append(tr(
        "Could not remove the chords on page {} individually. The original chords were covered with "
        "white.",
        pageNo + 1))
    return page


def layoutChord(name, x, y, row, font, available):
    match = chordPattern.fullmatch(name)
    if not match:
        raise ValueError(tr("Unrecognized chord: {}", name))
    root, accidental, suffix, bass = match.groups()
    size = row["size"]
    subSize = row["subSize"] or size * 0.63
    accSize = size * ACCIDENTAL_SCALE
    rootWidth = font.text_length(root, fontsize=size)
    tailWidth = max(font.text_length(accidental, fontsize=accSize), font.text_length(suffix, fontsize=subSize))
    bassWidth = font.text_length(bass or "", fontsize=size)
    scale = max(minScale, min(1.0, available / (rootWidth + tailWidth + bassWidth)))
    tailX = x + (rootWidth + size * 0.02) * scale
    parts = [(x, y, root, size * scale)]
    if accidental:
        parts.append((tailX, y - size * ACCIDENTAL_RAISE * scale, accidental, accSize * scale))
    if suffix:
        parts.append((tailX, y + row["drop"] * scale, suffix, subSize * scale))
    if bass:
        parts.append((x + (rootWidth + tailWidth) * scale, y, bass, size * scale))
    return parts, x + (rootWidth + tailWidth + bassWidth) * scale


def applyHymn(doc, source, pages, spec, font, chordFont, chordSize, notes):
    chordSize = spec.get("fontSize", chordSize)
    found = [(n, row) for n in pages for row in chordRows(doc[n], chordFont, chordSize)]
    wanted = spec["rows"]
    if len(found) != len(wanted):
        raise ValueError(tr("Detected {0} chord rows, but the data file specifies {1}.", len(found), len(wanted)))
    for pageNo in pages:
        pairs = [(row, chords) for (n, row), chords in zip(found, wanted) if n == pageNo]
        page = clearChords(doc, source, pageNo, [c for row, _ in pairs for c in row["chars"]], notes)
        page.insert_font(fontname=INSERT_FONT_NAME, fontbuffer=font.buffer)
        for row, chords in pairs:
            chords = sorted(chords)
            for i, (x, name) in enumerate(chords):
                nextX = chords[i + 1][0] if i + 1 < len(chords) else page.rect.width
                parts, right = layoutChord(name, x, row["y"], row, font, nextX - x - minGap)
                if right > nextX - minGap:
                    notes.append(tr(
                        "On page {0}, {1} still overlaps the next chord at the minimum size.",
                        pageNo + 1, name))
                for px, py, text, size in parts:
                    page.insert_text((px, py), text, fontsize=size, fontname=INSERT_FONT_NAME, color=row["rgb"])


def dumpHymn(doc, pages, chordFont, chordSize):
    for n in pages:
        page = doc[n]
        notesByLine = {}
        for block in page.get_text("rawdict")["blocks"]:
            for line in block.get("lines", []):
                for span in line["spans"]:
                    if span["font"].startswith("JianPu"):
                        for ch in span["chars"]:
                            if ch["c"] in jianPuDigits:
                                notesByLine.setdefault(round(ch["origin"][1], 1), []).append((round(ch["origin"][0], 1), jianPuDigits[ch["c"]]))
        rows = chordRows(page, chordFont, chordSize)
        for i, row in enumerate(rows):
            chords = " ".join(f"{c['origin'][0]:.1f}:{c['c']}" for c in row["chars"] if c["c"] in "ABCDEFG" and c["size"] >= chordSize * 0.9)
            below = min((y for y in notesByLine if y > row["y"]), default=None)
            nextY = rows[i + 1]["y"] if i + 1 < len(rows) else page.rect.height
            band = [y for y in notesByLine if below is not None and below - 3 <= y <= below + 8 and y < nextY]
            melody = " ".join(f"{x}:{d}" for x, d in sorted(n for y in band for n in notesByLine[y]))
            print(f"p{n + 1} row{i} y={row['y']:.1f}\n  chords {chords}\n  notes  {melody}")


def page_range(catalog, label):
    if label.lower().startswith("p"):
        if not re.fullmatch(r"p[0-9]+(?:-p?[0-9]+)?", label, re.I):
            raise ValueError(tr("Invalid page selection: {}", label))
        pieces, _ = catalog.resolve(label)
        piece = pieces[0]
    else:
        piece = catalog.hymn(label.lower())
    return range(piece.first - 1, piece.last)


def read_replacements(source, explicit):
    if explicit:
        paths = [explicit.expanduser()]
    else:
        folder = source.parent / "jazz"
        stem = nfc(source.stem)
        paths = [p for p in [folder / f"{stem}.json", *sorted((folder / stem).glob("*.json"))] if p.is_file()]
    data = {}
    for path in paths:
        entries = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(entries, dict):
            raise ValueError(tr("{} must be a JSON object keyed by hymn number or page.", path))
        data.update(entries)
    if not data:
        raise ValueError(tr("No chord replacements found. Use --data to specify a JSON file with chord rows."))
    return data


def validate_spec(label, spec):
    if not isinstance(spec, dict) or not isinstance(spec.get("rows"), list):
        raise ValueError(tr("{} is missing the rows array.", label))
    for row in spec["rows"]:
        if not isinstance(row, list) or any(
            not isinstance(chord, list) or len(chord) != 2 or
            not isinstance(chord[0], (float, int)) or not math.isfinite(chord[0]) or
            not isinstance(chord[1], str) or not chordPattern.fullmatch(chord[1])
            for chord in row
        ):
            raise ValueError(tr("Each chord in {} must be a pair [x coordinate, chord name].", label))
    if "fontSize" in spec and not (isinstance(spec["fontSize"], (int, float)) and
                                   math.isfinite(spec["fontSize"]) and spec["fontSize"] > 0):
        raise ValueError(tr("fontSize in {} must be positive.", label))


def run(args):
    source = args.input.expanduser()
    catalog = Catalog(source)
    if not math.isfinite(args.font_size) or args.font_size <= 0:
        raise ValueError(tr("Chord font size must be greater than zero."))
    if args.dump:
        with fitz.open(source) as doc:
            dumpHymn(doc, page_range(catalog, args.dump), args.font, args.font_size)
        return
    data = read_replacements(source, args.data)
    target = args.output.expanduser() if args.output else source.with_name(f"{source.stem}-jazz.pdf")
    if target.resolve() == source.resolve():
        raise ValueError(tr("Choose an output path different from the source."))
    font = loadInsertFont(args.insert_font)
    notes = []
    with tempfile.TemporaryDirectory() as folder:
        pdf = Path(folder) / "result.pdf"
        with fitz.open(source) as doc, fitz.open(source) as original:
            for label in args.only or data:
                if label not in data:
                    raise ValueError(tr("No replacement entry for {} in the JSON file.", label))
                validate_spec(label, data[label])
                pages = page_range(catalog, label)
                applyHymn(doc, original, pages, data[label], font, args.font, args.font_size, notes)
            doc.save(pdf, garbage=3, deflate=True)
        replace_file(pdf, target)
    print(target)
    for note in notes:
        print(note)
