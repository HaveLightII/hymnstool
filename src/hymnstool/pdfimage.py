import shutil
import subprocess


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
            raise ValueError("把 PDF 轉成圖片需要 pdftoppm（Poppler）、mutool、Ghostscript 或 PyMuPDF 其中之一")
        with fitz.open(pdf) as doc:
            if page > len(doc):
                raise ValueError(f"頁碼超出範圍，本檔共 {len(doc)} 頁")
            doc[page - 1].get_pixmap(dpi=dpi).save(target)
    return target
