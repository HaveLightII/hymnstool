import shutil
import subprocess

from .i18n import tr


def rasterize(pdf, page, dpi, target):
    """把 PDF 的一頁轉成 PNG。"""
    if shutil.which("pdftoppm"):
        subprocess.run(["pdftoppm", "-r", str(dpi), "-f", str(page), "-l", str(page), "-png", "-singlefile",
                        str(pdf), str(target.with_suffix(""))], check=True)
    elif shutil.which("mutool"):
        subprocess.run(["mutool", "draw", "-r", str(dpi), "-o", str(target), str(pdf), str(page)], check=True)
    elif shutil.which("gs"):
        subprocess.run(["gs", "-q", "-dNOPAUSE", "-dBATCH", "-sDEVICE=png16m", f"-r{dpi}", f"-dFirstPage={page}",
                        f"-dLastPage={page}", f"-sOutputFile={target}", str(pdf)], check=True)
    else:
        try:
            import pymupdf as fitz
        except ImportError:
            raise ValueError(tr(
                "Converting a PDF to an image requires pdftoppm (Poppler), mutool, Ghostscript, or "
                "PyMuPDF."))
        with fitz.open(pdf) as doc:
            if page > len(doc):
                raise ValueError(tr("Page range out of bounds. Pages in this PDF: {}.", len(doc)))
            doc[page - 1].get_pixmap(dpi=dpi).save(target)
    return target
