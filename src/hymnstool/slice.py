import array
import math
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops

from .i18n import tr
from .pdfimage import rasterize

OVERVIEW_SIDE = 1400      # 整頁縮圖的長邊，px
PIECE_WIDTH = 2200        # 每張放大圖的寬度，px；原圖不夠大時會放大到這個寬度
BAND_ASPECT = 2.6         # 橫帶的寬高比，約可容納兩列樂譜
OVERLAP = 0.12            # 相鄰橫帶（或左右分段）重疊的比例，避免內容剛好被切在邊上
INK_LEVEL = 150           # 灰階低於此值視為墨跡
BLANK_SHARE = 0.001       # 一條橫線上墨跡少於這個比例視為空白


def loadPage(source, page, dpi):
    """讀入 PDF 的一頁或一張圖片，回傳 RGB 影像。"""
    source = Path(source).expanduser()
    if not source.is_file():
        raise ValueError(tr("File not found: {}", source))
    if source.suffix.lower() != ".pdf":
        with Image.open(source) as image:
            return image.convert("RGB")
    with tempfile.TemporaryDirectory() as folder:
        raw = rasterize(source.resolve(), page, dpi, Path(folder) / "raw.png")
        with Image.open(raw) as image:
            return image.convert("RGB")


def trim(image):
    """裁掉四周空白，留一點邊。"""
    box = ImageChops.difference(image, Image.new("RGB", image.size, "white")).point(lambda v: 255 if v > 40 else 0).getbbox()
    if not box:
        return image
    pad = round(image.width * 0.015)
    return image.crop((max(box[0] - pad, 0), max(box[1] - pad, 0),
                       min(box[2] + pad, image.width), min(box[3] + pad, image.height)))


def inkRuns(image):
    """由上而下找出有墨跡的區段，回傳 [(上緣, 下緣)]。"""
    ink = image.convert("L").point(lambda v: 255 if v < INK_LEVEL else 0).convert("F")
    share = [v / 255 for v in array.array("f", ink.resize((1, image.height), Image.BOX).tobytes())]
    runs, start = [], None
    for y, value in enumerate(share + [0]):
        if value >= BLANK_SHARE and start is None:
            start = y
        elif value < BLANK_SHARE and start is not None:
            runs.append((start, y))
            start = None
    return runs


def findRows(image, count):
    """
    找出 count 列樂譜，回傳每一列的裁切範圍 [(上緣, 下緣)]；找不到就回傳 None。

    一列樂譜是「和弦、音符、歌詞」幾行貼在一起，列與列之間隔得較遠。所以把相鄰的墨跡區段
    由大間距往小間距逐步切開，直到出現連續 count 個高度相近、間隔規律的區塊；歌名、調號、
    頁碼只有一行高，不會被當成一列。

    有些版面的歌詞離下一列比離自己的音符還近，區塊會切在歌詞上方。因此區塊只用來定出
    每一列的中心，裁切範圍則是中心上下各 0.9 個列距：不論哪種版面，整列都在圖內，
    上下另外帶到相鄰列的一部分。
    """
    runs = inkRuns(image)
    if len(runs) < count:
        return None
    gaps = sorted({b[0] - a[1] for a, b in zip(runs, runs[1:])}, reverse=True)
    span = runs[-1][1] - runs[0][0]
    for limit in gaps or [0]:
        blocks = [list(runs[0])]
        for run in runs[1:]:
            if run[0] - blocks[-1][1] >= limit:
                blocks.append(list(run))
            else:
                blocks[-1][1] = run[1]
        for first in range(len(blocks) - count + 1):
            rows = blocks[first:first + count]
            heights = [bottom - top for top, bottom in rows]
            beside = [b[1] - b[0] for b in blocks[max(first - 1, 0):first] + blocks[first + count:first + count + 1]]
            centers = [(top + bottom) / 2 for top, bottom in rows]
            steps = [b - a for a, b in zip(centers, centers[1:])] or [heights[0] * 1.3]
            if (max(heights) <= min(heights) * 2 and max(steps) <= min(steps) * 1.6
                    and rows[-1][1] - rows[0][0] >= span * 0.55
                    and all(h < min(heights) * 0.6 for h in beside)):      # 緊鄰的區塊若一樣高，表示列數給錯了
                pitch = sorted(steps)[len(steps) // 2]
                return [(max(round(c - pitch * 0.9), 0), min(round(c + pitch * 0.9), image.height)) for c in centers]
    return None


def pieces(image, box, cols):
    """把 box（上、下緣）這一條橫切成 cols 段，各自放大到固定寬度。"""
    top, bottom = box
    if cols > image.width:
        raise ValueError(tr("The number of horizontal segments exceeds the image width."))
    step = image.width / cols
    for m in range(cols):
        left = max(round(step * m - step * OVERLAP), 0) if cols > 1 else 0
        right = min(round(step * (m + 1) + step * OVERLAP), image.width) if cols > 1 else image.width
        part = image.crop((left, top, right, bottom))
        yield part.resize((PIECE_WIDTH, max(1, round(part.height * PIECE_WIDTH / part.width))), Image.LANCZOS)


def save_image(image, target, source):
    if target.resolve() == Path(source).expanduser().resolve():
        raise ValueError(tr(
            "The output would overwrite the source image at {}. Choose another output folder.",
            target))
    image.save(target)


def run(args):
    cols = max(1, args.cols or (2 if args.rows else 1))
    folder = Path(args.out).expanduser()
    folder.mkdir(parents=True, exist_ok=True)
    image = trim(loadPage(args.source, args.page, args.dpi or min(300 * cols, 600)))

    overview = image.copy()
    overview.thumbnail((OVERVIEW_SIDE, OVERVIEW_SIDE))
    save_image(overview, folder / "page.png", args.source)
    print(folder / "page.png")

    rows = findRows(image, args.rows) if args.rows else None
    if args.rows and not rows:
        print(tr(
            "Could not identify {} rows. Check the row count, image alignment, and row spacing. Using "
            "horizontal bands.",
            args.rows), file=sys.stderr)
    if rows:
        boxes, name = rows, "row"
    else:
        bands = args.bands or max(1, math.ceil(image.height / (image.width / BAND_ASPECT)))
        if bands > image.height:
            raise ValueError(tr("The number of bands exceeds the image height."))
        step = image.height / bands
        boxes = [(max(round(step * n - step * OVERLAP), 0), min(round(step * (n + 1) + step * OVERLAP), image.height))
                 for n in range(bands)]
        name = "band"
    if args.only and args.only > len(boxes):
        raise ValueError(tr("Rows or bands available in this image: {}.", len(boxes)))
    for n, box in enumerate(boxes, 1):
        if args.only and n != args.only:
            continue
        for m, part in enumerate(pieces(image, box, cols), 1):
            target = folder / (f"{name}-{n:02d}-{m}.png" if cols > 1 else f"{name}-{n:02d}.png")
            save_image(part, target, args.source)
            print(target)
