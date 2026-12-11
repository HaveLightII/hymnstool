"""Command-line interface for the local score library."""

import argparse
import importlib
import logging
import subprocess
import sys
from functools import partial
from pathlib import Path

from pypdf.errors import PdfReadError

from . import __version__
from .catalog import Catalog, discover, nameOf
from .i18n import tr, use_language
from .output import baseName, exportSelection
from .settings import defaultRoot, remember
from .transpose import Options


def positive_int(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError(tr("Enter a positive integer."))
    return number


def language_parser():
    parser = argparse.ArgumentParser(prog="hymnstool", add_help=False)
    parser.add_argument("--lang", choices=("zh", "en"), default=argparse.SUPPRESS,
                        help=tr("Interface language (default: Traditional Chinese)"))
    return parser


def parser_for_cli():
    common = language_parser()
    parser = argparse.ArgumentParser(prog="hymnstool", parents=[common], description=tr(
        "Manage local scores, transpose chords, and typeset numbered notation. Run without a command "
        "to browse your library."))
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", metavar=tr("command"))
    add_command = partial(commands.add_parser, parents=[common])

    for name, summary in [
        ("browse", tr("Open the interactive score browser")),
        ("list", tr("List PDFs in the score library")),
        ("find", tr("Find scores by hymn number, bookmark, or page")),
        ("export", tr("Export selected pages in the specified order")),
        ("transpose", tr("Transpose chords in a PDF")),
    ]:
        sub = add_command(name, help=summary, description=summary)
        sub.add_argument("source", nargs="?", type=Path, help=tr(
            "PDF or score folder (defaults to the last folder used or the current directory)"))
        if name in ("find", "export", "transpose"):
            sub.add_argument("-b", "--book", help=tr("Book title, short name, or part of a filename"))
            sub.add_argument("-q", "--query", nargs="+", required=name in ("find", "export"),
                             help=tr(
                                 "Hymn number or range, page (e.g. p2-4), bookmark text, or * for the "
                                 "entire PDF"))
        if name in ("browse", "export", "transpose"):
            sub.add_argument("-o", "--output", type=Path, help=tr("Output folder"))
        if name in ("export", "transpose"):
            sub.add_argument("--name", help=tr("Output filename without an extension"))
        if name == "transpose":
            sub.add_argument("--from-key", required=True, help=tr("Source key, e.g. C"))
            sub.add_argument("--to-key", required=True, help=tr("Target key, e.g. Bb"))
            sub.add_argument("--format", choices=("vector", "pdf", "png"), default="vector",
                             help=tr("Vector PDF (default), raster PDF, or one PNG per page"))
            sub.add_argument("--font", default="TimesNewRomanPSMT", help=tr("Chord font name in the source PDF"))
            sub.add_argument("--font-size", type=float, default=18, help=tr("Source chord font size in points (default: 18)"))
            sub.add_argument("--insert-font", help=tr("Output font name, or a font file path for vector output"))
            sub.add_argument("--dpi", type=positive_int, default=600, help=tr("Resolution in DPI for raster output (default: 600)"))

    chords = add_command("chords", help=tr("Inspect chord positions or replace chords using a JSON file"))
    chords.add_argument("input", type=Path, help=tr("PDF containing text-based chords"))
    chords.add_argument("--data", type=Path, help=tr(
        "Chord replacement JSON (defaults to the jazz/ folder beside the PDF)"))
    chords.add_argument("--dump", help=tr("List chord and note positions for a hymn number or page (e.g. p2)"))
    chords.add_argument("--only", nargs="+", help=tr("Apply only the specified JSON entries"))
    chords.add_argument("-o", "--output", type=Path, help=tr("Output PDF path"))
    chords.add_argument("--font", default="TimesNewRomanPSMT", help=tr("Source chord font name"))
    chords.add_argument("--font-size", type=float, default=18.0, help=tr("Source chord font size"))
    chords.add_argument("--insert-font", default="tiro", help=tr("Output font name or file"))

    render = add_command(
        "render", help=tr("Typeset numbered notation on A4 using a local X-VACLE font"),
        epilog=tr(
            "Get the font and key chart from https://github.com/xPanZuo/x-Vacle and specify the font "
            "with --font /path/to/XVACLE-Regular.ttf."),
    )
    render.add_argument("source", type=Path, help=tr("UTF-8 numbered notation text file"))
    render.add_argument("-o", "--output", type=Path, help=tr("Output PDF path"))
    render.add_argument("--preview", type=Path, help=tr("Save a PNG preview of the first page"))
    render.add_argument("--font", help=tr("Path to your copy of XVACLE-Regular.ttf"))
    render.add_argument("--chord-font", help=tr("Chord font file (TTF or OTF)"))
    check = add_command("check", help=tr("Check beats, slurs, and layout in a numbered notation file"))
    check.add_argument("source", type=Path, help=tr("UTF-8 numbered notation text file"))

    for name, summary in [
        ("slice", tr("Slice a score into enlarged images")),
        ("compare", tr("Compare the original and typeset scores row by row")),
    ]:
        sub = add_command(name, help=summary, description=summary)
        sub.add_argument("source", type=Path, help=tr("Original score (PDF or image)"))
        sub.add_argument("--page", type=positive_int, default=1, help=tr("Page of the source PDF, starting at 1"))
        sub.add_argument("--out", "-o", required=True, type=Path, help=tr("Output folder for images"))
        sub.add_argument("--cols", type=positive_int, help=tr("Number of horizontal segments per row"))
        if name == "slice":
            sub.add_argument("--rows", type=positive_int, help=tr("Number of rows of music in the original score"))
            sub.add_argument("--only", type=positive_int, help=tr("Export only the specified row or band"))
            sub.add_argument("--bands", type=positive_int, help=tr("Number of horizontal bands"))
            sub.add_argument("--dpi", type=positive_int, help=tr("Resolution in DPI for PDF rasterization"))
        else:
            sub.set_defaults(cols=2)
            sub.add_argument("sheet", type=Path, help=tr("Numbered notation text file used to typeset the score"))
            sub.add_argument("--pdf", type=Path, help=tr(
                "Typeset PDF (defaults to the notation file with a .pdf extension)"))
    parser.set_defaults(command="browse", source=None, output=None)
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
            raise ValueError(tr(
                "The interactive menu requires a terminal. For batch use, run hymnstool find or "
                "hymnstool export."))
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
        raise ValueError(tr("No matching PDF found: {}", args.book or root))
    if len(paths) != 1:
        raise ValueError(tr("Multiple PDFs found. Use -b to choose a book or specify a single PDF."))
    path = paths[0]
    catalog = Catalog(path)
    pieces, matches = catalog.resolve(" ".join(args.query or ["*"]))
    if args.command == "find":
        for piece in pieces or matches:
            print(piece.describe())
        return
    if matches:
        message = tr("Multiple hymns match. Narrow your search or choose a hymn number:\n")
        raise ValueError(message + "\n".join(p.describe() for p in matches))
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
    argv = sys.argv[1:] if argv is None else argv
    # Select the language before argparse builds help text or reports usage errors.
    options, _ = language_parser().parse_known_args(argv)
    with use_language(getattr(options, "lang", "zh")):
        return run_cli(argv)


def run_cli(argv):
    parser = parser_for_cli()
    args = parser.parse_args(argv)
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
        parser.exit(2, tr("Missing {0}. Run python -m pip install 'hymnstool[{1}]'\n", error.name, extra))
    except (ValueError, OSError, PdfReadError, RuntimeError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"hymnstool: {error}\n")
