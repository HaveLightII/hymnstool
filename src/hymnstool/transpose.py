import io
import math
from dataclasses import dataclass
from pathlib import Path

from .i18n import tr
from .music import buildTransposer


@dataclass
class Options:
    sourceKey: str
    targetKey: str
    format: str = "vector"
    font: str = "TimesNewRomanPSMT"
    size: float = 18
    insertFont: str = "tiro"
    dpi: int = 600


def convert(source, prefix, opts):
    try:
        import pymupdf
    except ImportError as error:
        raise ValueError(tr("Transposing requires PyMuPDF. Install hymnstool[transpose].")) from error
    if not math.isfinite(opts.size) or opts.size <= 0 or opts.dpi <= 0:
        raise ValueError(tr("Font size and DPI must be greater than zero."))
    transpose = buildTransposer(opts.sourceKey, opts.targetKey)
    notes, files = [], []
    changed = 0
    with pymupdf.open(source) as doc:
        if opts.format == "vector":
            from .vector import loadInsertFont, transposePage
            font = loadInsertFont(opts.insertFont)
            with pymupdf.open(source) as original:
                for number in range(len(doc)):
                    changed += transposePage(doc, original, number, transpose, opts.font, opts.size, font, notes)
            files.append(Path(str(prefix) + ".pdf"))
            doc.save(files[0], garbage=3, deflate=True)
        elif opts.format in ("png", "pdf"):
            try:
                from .raster import collectChordBoxes, renderPage
            except ImportError as error:
                raise ValueError(tr("Raster transposition requires Pillow. Install hymnstool[transpose].")) from error
            with pymupdf.open() as rasterPdf:
                for number, page in enumerate(doc, 1):
                    boxes = collectChordBoxes(page, transpose, opts.font, opts.size)
                    changed += len(boxes)
                    with renderPage(page, boxes, opts.dpi, opts.insertFont, opts.size) as bitmap:
                        if opts.format == "png":
                            out = Path(f"{prefix}_p{number}.png")
                            bitmap.save(out, dpi=(opts.dpi, opts.dpi))
                            files.append(out)
                        else:
                            with io.BytesIO() as stream:
                                bitmap.save(stream, format="PNG")
                                sheet = rasterPdf.new_page(width=page.rect.width, height=page.rect.height)
                                sheet.insert_image(sheet.rect, stream=stream.getvalue())
                if opts.format == "pdf":
                    files.append(Path(str(prefix) + ".pdf"))
                    rasterPdf.save(files[0], deflate=True)
        else:
            raise ValueError(tr("Unknown output format: {}", opts.format))
    if changed == 0:
        notes.append(tr(
            "No chords were found to replace. Check the source and target keys, chord font, and font "
            "size."))
    return files, notes
