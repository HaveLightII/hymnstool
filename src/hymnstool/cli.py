"""Command-line interface for the local score library."""

import argparse
import importlib
import logging
import subprocess
import sys
from pathlib import Path

from pypdf.errors import PdfReadError

from . import __version__
from .catalog import Catalog, discover, nameOf
from .output import baseName, exportSelection
from .settings import defaultRoot, remember
from .transpose import Options


def positive_int(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("請輸入正整數")
    return number


def parser_for_cli():
    parser = argparse.ArgumentParser(prog="hymnstool", description="整理本機樂譜、轉調及排版簡譜。直接執行可開啟選曲介面。")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", metavar="指令")

    for name, summary in [
        ("browse", "開啟互動選曲選單"), ("list", "列出樂譜資料夾的 PDF"),
        ("find", "按首數、書籤或頁碼查詢"), ("export", "依指定順序匯出選頁"),
        ("transpose", "將 PDF 的和弦轉調"),
    ]:
        sub = commands.add_parser(name, help=summary, description=summary)
        sub.add_argument("source", nargs="?", type=Path, help="PDF 或樂譜資料夾（預設為上次指定的資料夾或目前目錄）")
        if name in ("find", "export", "transpose"):
            sub.add_argument("-b", "--book", help="書名、簡稱或檔名關鍵字")
            sub.add_argument("-q", "--query", nargs="+", required=name in ("find", "export"),
                             help="首數、首數範圍、p頁碼、書籤關鍵字或 *（全檔）")
        if name in ("browse", "export", "transpose"):
            sub.add_argument("-o", "--output", type=Path, help="輸出資料夾")
        if name in ("export", "transpose"):
            sub.add_argument("--name", help="輸出檔名，不含副檔名")
        if name == "transpose":
            sub.add_argument("--from-key", required=True, help="來源調性，如 C")
            sub.add_argument("--to-key", required=True, help="目標調性，如 Bb")
            sub.add_argument("--format", choices=("vector", "pdf", "png"), default="vector",
                             help="向量 PDF（預設）、點陣 PDF 或逐頁 PNG")
            sub.add_argument("--font", default="TimesNewRomanPSMT", help="來源 PDF 的和弦字型名稱")
            sub.add_argument("--font-size", type=float, default=18, help="來源和弦字級，預設 18 pt")
            sub.add_argument("--insert-font", help="寫入字型名稱，向量輸出也可用字型檔路徑")
            sub.add_argument("--dpi", type=positive_int, default=600, help="點陣輸出解析度，預設 600")

    chords = commands.add_parser("chords", help="查看座標或依自備 JSON 替換和弦")
    chords.add_argument("input", type=Path, help="含文字和弦的 PDF")
    chords.add_argument("--data", type=Path, help="替換和弦 JSON，預設讀取 PDF 旁的 jazz/ 資料夾")
    chords.add_argument("--dump", help="列出指定首數或 p頁碼的和弦與音符座標")
    chords.add_argument("--only", nargs="+", help="只套用指定的 JSON 項目")
    chords.add_argument("-o", "--output", type=Path, help="輸出 PDF 路徑")
    chords.add_argument("--font", default="TimesNewRomanPSMT", help="來源和弦字型名稱")
    chords.add_argument("--font-size", type=float, default=18.0, help="來源和弦字級")
    chords.add_argument("--insert-font", default="tiro", help="寫入字型名稱或檔案")

    render = commands.add_parser(
        "render", help="使用本機 X-VACLE 字型排版 A4 簡譜",
        epilog="字型與鍵位表請至 https://github.com/xPanZuo/x-Vacle 取得，"
               "並以 --font /路徑/XVACLE-Regular.ttf 指定。",
    )
    render.add_argument("source", type=Path, help="UTF-8 簡譜文字檔")
    render.add_argument("-o", "--output", type=Path, help="輸出 PDF 路徑")
    render.add_argument("--preview", type=Path, help="另存第一頁預覽 PNG")
    render.add_argument("--font", help="自行取得的 XVACLE-Regular.ttf 路徑")
    render.add_argument("--chord-font", help="和弦字型檔（TTF 或 OTF）")
    check = commands.add_parser("check", help="檢查簡譜文字的拍數、連線與版面")
    check.add_argument("source", type=Path, help="UTF-8 簡譜文字檔")

    for name, summary in [("slice", "把原譜切成可放大閱讀的圖塊"), ("compare", "逐列比對原譜與排版成品")]:
        sub = commands.add_parser(name, help=summary, description=summary)
        sub.add_argument("source", type=Path, help="原譜 PDF 或圖片")
        sub.add_argument("--page", type=positive_int, default=1, help="原譜 PDF 的頁碼，從 1 開始")
        sub.add_argument("--out", "-o", required=True, type=Path, help="圖片輸出目錄")
        sub.add_argument("--cols", type=positive_int, help="每列橫切的段數")
        if name == "slice":
            sub.add_argument("--rows", type=positive_int, help="原譜的樂譜列數")
            sub.add_argument("--only", type=positive_int, help="只輸出指定列或橫帶")
            sub.add_argument("--bands", type=positive_int, help="橫帶數")
            sub.add_argument("--dpi", type=positive_int, help="PDF 轉圖片的解析度")
        else:
            sub.set_defaults(cols=2)
            sub.add_argument("sheet", type=Path, help="排版時使用的簡譜文字檔")
            sub.add_argument("--pdf", type=Path, help="成品 PDF，預設與簡譜文字檔同名")
    return parser


def book_command(args):
    root = args.source.expanduser() if args.source else defaultRoot()
    if args.command == "list":
        books, singles = discover(root)
        for path in books + singles:
            print(f"{nameOf(path)}\t{path}")
        return
    out = getattr(args, "output", None)
    folder = out.expanduser() if out else Path.home() / "Download" / "hymnstool-export"
    if args.command == "browse":
        if not sys.stdin.isatty() or not sys.stdout.isatty():
            raise ValueError("互動選單需要終端機。批次操作請用 hymnstool find 或 hymnstool export。")
        import curses
        from .ui import run
        if args.source and root.is_dir():
            remember(root.resolve())
        logging.getLogger("pypdf").setLevel(logging.ERROR)
        curses.wrapper(run, root, folder)
        return

    books, singles = discover(root)
    paths = books + singles
    if args.book:
        exact = [p for p in paths if args.book in (p.name, p.stem, nameOf(p))]
        paths = exact or [p for p in paths if args.book.casefold() in p.name.casefold()]
    if not paths:
        raise ValueError(f"找不到符合的 PDF：{args.book or root}")
    if len(paths) != 1:
        raise ValueError("找到多份 PDF，請以 -b 指定書名或傳入單一 PDF 路徑")
    path = paths[0]
    catalog = Catalog(path)
    pieces, matches = catalog.resolve(" ".join(args.query or ["*"]))
    if args.command == "find":
        for piece in pieces or matches:
            print(piece.describe())
        return
    if matches:
        raise ValueError("符合多首，請縮小關鍵字或以首數選取：\n" + "\n".join(p.describe() for p in matches))
    options = None
    stem = baseName(path, pieces)
    if args.command == "transpose":
        insert_font = args.insert_font or ("tiro" if args.format == "vector" else "times-roman")
        options = Options(args.from_key, args.to_key, args.format, args.font, args.font_size, insert_font, args.dpi)
        stem = f"{stem}-{args.to_key}"
    files, notes = exportSelection(path, pieces, folder, args.name or stem, options)
    for dest in files:
        print(dest)
    for note in notes:
        print(note, file=sys.stderr)


def main(argv=None):
    parser = parser_for_cli()
    argv = sys.argv[1:] if argv is None else argv
    args = parser.parse_args(argv or ["browse"])
    try:
        if args.command in ("render", "check", "chords", "slice", "compare"):
            module = importlib.import_module(f".{args.command}", __package__)
            return module.run(args)
        return book_command(args)
    except KeyboardInterrupt:
        return 130
    except ModuleNotFoundError as error:
        extra = {"PIL": "images", "pymupdf": "transpose"}.get(error.name)
        if extra is None:
            raise
        parser.exit(2, f"缺少 {error.name}，請執行 python -m pip install 'hymnstool[{extra}]'\n")
    except (ValueError, OSError, PdfReadError, RuntimeError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"hymnstool: {error}\n")
