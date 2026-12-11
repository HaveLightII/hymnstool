import io
import math
from dataclasses import dataclass
from pathlib import Path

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
        raise ValueError("轉調需要 PyMuPDF，請安裝 hymnstool[transpose]") from error
    if not math.isfinite(opts.size) or opts.size <= 0 or opts.dpi <= 0:
        raise ValueError("字級與 DPI 必須大於零")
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
                raise ValueError("點陣轉調需要 Pillow，請安裝 hymnstool[transpose]") from error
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
            raise ValueError(f"未知的輸出格式：{opts.format}")
    if changed == 0:
        notes.append("未偵測到需要替換的和弦，請核對來源調、目標調、和弦字型與字級。")
    return files, notes
