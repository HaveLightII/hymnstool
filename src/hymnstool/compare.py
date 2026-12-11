import sys
from pathlib import Path

from .i18n import tr
from .slice import OVERLAP, PIECE_WIDTH, Image, ImageChops, findRows, loadPage, save_image, trim
from .sheet import parseSong

PAGE_WIDTH = 595.276                    # A4 寬度，pt
TOP, HEAD_EM, SYSTEM_EM = 30, 3.06, 4.6  # xvacleSheet 的版面：上邊界 pt、歌名加調號列、每列樂譜的高度 em
BAR = 14                                # 原譜與成品之間灰色橫條的高度，px


def inkSpan(image):
    """這一條影像中墨跡的左右範圍，留一點邊。"""
    box = ImageChops.difference(image, Image.new("RGB", image.size, "white")).point(lambda v: 255 if v > 40 else 0).getbbox()
    if not box:
        return 0, image.width
    pad = round(image.width * 0.012)
    return max(box[0] - pad, 0), min(box[2] + pad, image.width)


def segments(image, box, cols):
    """把 box（上、下緣）這一列裁到墨跡的左右範圍，再橫切成 cols 段並放大到固定寬度。"""
    strip = image.crop((0, box[0], image.width, box[1]))
    left, right = inkSpan(strip)
    strip = strip.crop((left, 0, right, strip.height))
    if cols > strip.width:
        raise ValueError(tr("The number of horizontal segments exceeds the image width."))
    step = strip.width / cols
    for m in range(cols):
        a = max(round(step * m - step * OVERLAP), 0) if cols > 1 else 0
        b = min(round(step * (m + 1) + step * OVERLAP), strip.width) if cols > 1 else strip.width
        part = strip.crop((a, 0, b, strip.height))
        yield part.resize((PIECE_WIDTH, max(1, round(part.height * PIECE_WIDTH / part.width))), Image.LANCZOS)


def run(args):
    sheet = Path(args.sheet).expanduser()
    pdf = Path(args.pdf).expanduser() if args.pdf else sheet.with_suffix(".pdf")
    if not sheet.is_file() or not pdf.is_file():
        raise ValueError(tr(
            "Could not find the source file or typeset PDF: {0}, {1}. Run hymnstool render first.",
            sheet, pdf))
    if pdf.stat().st_mtime < sheet.stat().st_mtime:
        print(tr("{0} is older than {1}. Render the score again before comparing.", pdf.name, sheet.name), file=sys.stderr)
    meta, rows, _ = parseSong(sheet.read_text(encoding="utf-8"))
    count, size = len(rows), float(meta.get("size", 16.6))
    cols = max(1, args.cols)
    dpi = min(300 * cols, 600)
    folder = Path(args.out).expanduser()
    folder.mkdir(parents=True, exist_ok=True)

    output = loadPage(pdf, 1, dpi)
    scale = output.width / PAGE_WIDTH
    outRows = [(round((TOP + (HEAD_EM + SYSTEM_EM * n - 0.1) * size) * scale),
                round((TOP + (HEAD_EM + SYSTEM_EM * (n + 1) + 0.1) * size) * scale)) for n in range(count)]

    source = trim(loadPage(args.source, args.page, dpi))
    srcRows = findRows(source, count)
    if not srcRows:
        print(tr(
            "Could not identify {} rows in the original score. Only the typeset rows will be exported. "
            "Use hymnstool slice to inspect the original.",
            count),
              file=sys.stderr)
    for n in range(count):
        tops = list(segments(source, srcRows[n], cols)) if srcRows else [None] * cols
        for m, (top, bottom) in enumerate(zip(tops, segments(output, outRows[n], cols)), 1):
            if top is None:
                target, sheetImage = folder / f"out-{n + 1:02d}-{m}.png", bottom
            else:
                target = folder / f"cmp-{n + 1:02d}-{m}.png"
                sheetImage = Image.new("RGB", (PIECE_WIDTH, top.height + BAR + bottom.height), (150, 150, 150))
                sheetImage.paste(top, (0, 0))
                sheetImage.paste(bottom, (0, top.height + BAR))
            save_image(sheetImage, target, args.source)
            print(target)
