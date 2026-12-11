import curses
import unicodedata
from pathlib import Path

from .catalog import Catalog, discover, nameOf
from .i18n import language, tr
from .output import baseName, exportSelection
from .settings import remember
from .transpose import Options


class Back(Exception):
    pass


def width(c):
    if unicodedata.combining(c):
        return 0
    return 2 if unicodedata.east_asian_width(c) in "WF" else 1


def fit(text, room, fromEnd=False):
    chars = []
    for c in reversed(text) if fromEnd else text:
        room -= width(c)
        if room < 0:
            break
        chars.append(c)
    return "".join(reversed(chars) if fromEnd else chars)


class Screen:
    def __init__(self, win):
        self.win = win
        self.win.keypad(True)
        try:
            curses.curs_set(0)
        except curses.error:
            pass

    def line(self, y, text, style=0):
        rows, cols = self.win.getmaxyx()
        if 0 <= y < rows and cols > 1:
            try:
                self.win.addstr(y, 0, fit(str(text), cols - 1), style)
            except curses.error:
                pass

    def begin(self, title):
        self.win.erase()
        self.line(0, title, curses.A_BOLD)
        return self.win.getmaxyx()

    def key(self):
        return self.win.get_wch()

    def menu(self, title, items):
        index = 0
        while True:
            rows, _ = self.begin(title)
            perPage = max(1, min(9, rows - 3))
            start = index // perPage * perPage
            shown = items[start:start + perPage]
            for i, item in enumerate(shown):
                self.line(i + 2, f"{i+1} {item}", curses.A_REVERSE if start+i == index else 0)
            self.line(rows - 1, tr("{}/{}  ↑↓ Move  Enter Select  0 Back", index + 1, len(items)))
            k = self.key()
            if k in ("0", "q", "\x1b"):
                raise Back
            if k in (curses.KEY_UP, "k"):
                index = (index - 1) % len(items)
            elif k in (curses.KEY_DOWN, "j"):
                index = (index + 1) % len(items)
            elif k in (curses.KEY_NPAGE, curses.KEY_RIGHT):
                index = min(len(items)-1, index+perPage)
            elif k in (curses.KEY_PPAGE, curses.KEY_LEFT):
                index = max(0, index-perPage)
            elif k in ("\n", "\r", curses.KEY_ENTER):
                return index
            elif isinstance(k, str) and k in "123456789" and int(k) <= len(shown):
                return start + int(k) - 1

    def field(self, title, hint="", initial=""):
        value = initial
        while True:
            rows, cols = self.begin(title)
            self.line(2, hint)
            self.line(4, "> " + fit(value, max(1, cols-4), True) + "▏")
            self.line(rows-1, tr("Enter Confirm  Esc Back  Ctrl+U Clear"))
            k = self.key()
            if k == "\x1b":
                raise Back
            if k in ("\n", "\r", curses.KEY_ENTER):
                return value.strip()
            if k in ("\b", "\x7f", curses.KEY_BACKSPACE):
                value = value[:-1]
            elif k == "\x15":
                value = ""
            elif isinstance(k, str) and k.isprintable():
                value += k

    def message(self, title, lines):
        offset = 0
        while True:
            rows, cols = self.begin(title)
            wrapped = []
            for line in lines:
                tail = str(line)
                if not tail:
                    wrapped.append("")
                while tail:
                    part = fit(tail, max(2, cols-1)) or tail[0]
                    wrapped.append(part)
                    tail = tail[len(part):]
            height = max(1, rows-3)
            offset = min(offset, max(0, len(wrapped)-height))
            for i, line in enumerate(wrapped[offset:offset+height]):
                self.line(i+1, line)
            self.line(rows-1, tr("↑↓ Scroll  Enter Continue  Esc Back"))
            k = self.key()
            if k in ("\n", "\r", curses.KEY_ENTER, " "):
                return
            if k in ("\x1b", "q", "0"):
                raise Back
            if k in (curses.KEY_DOWN, "j", curses.KEY_NPAGE):
                offset += height if k == curses.KEY_NPAGE else 1
            elif k in (curses.KEY_UP, "k", curses.KEY_PPAGE):
                offset = max(0, offset - (height if k == curses.KEY_PPAGE else 1))

    def report(self, error):
        try:
            self.message(tr("Could not complete the operation"), [str(error)])
        except Back:
            pass


def selectQuery(ui, catalog):
    value = ui.field(nameOf(catalog.path), tr("Hymn number, title, p2-4, or * (all)"))
    if not value:
        raise Back
    items, matches = catalog.resolve(value)
    if matches:
        idx = ui.menu(tr("Choose a hymn"), [item.describe() for item in matches])
        return [catalog.checked(matches[idx])]
    return items


def tuning(ui):
    src = ui.field(tr("Source key"), tr("e.g. C, F#, Bb"))
    dst = ui.field(tr("Target key"), tr("e.g. G, Eb, A#"))
    from .music import parseKey
    parseKey(src)
    parseKey(dst)
    formats = ["vector", "png", "pdf"]
    which = ui.menu(tr("Transposition format"), [tr("Vector PDF"), tr("One PNG per page"), tr("Raster PDF")])
    opts = Options(src, dst, formats[which], insertFont="tiro" if which == 0 else "times-roman")
    if ui.menu(tr("Font and resolution"), [tr("Use defaults"), tr("Change settings")]) == 1:
        opts.font = ui.field(tr("Source chord font"), initial=opts.font)
        opts.size = float(ui.field(tr("Source chord font size"), initial=str(opts.size)))
        opts.insertFont = ui.field(tr("Output font"), tr("Vector PDF also accepts a font path."), opts.insertFont)
        if which != 0:
            opts.dpi = int(ui.field(tr("Resolution (DPI)"), initial=str(opts.dpi)))
    return opts


def bookScreen(ui, path, outDir):
    catalog = Catalog(path)
    selected = []
    if catalog.pages == 1:
        selected, _ = catalog.resolve("*")
    while True:
        if not selected:
            try:
                selected = selectQuery(ui, catalog)
            except (ValueError, OSError) as error:
                ui.report(error)
            continue
        try:
            pages = sum(p.last-p.first+1 for p in selected)
            preview = []
            for piece in selected:
                preview.append(piece.describe())
                if piece.bookmark and piece.bookmark != piece.first:
                    preview.append(tr(
                        "  Bookmark points to page {}. Using the pages from the hymn index.",
                        piece.bookmark))
                elif piece.bookmark and piece.label not in catalog.table:
                    preview.append(tr("  Using the first bookmarked page. For a page range, enter e.g. p2-4."))
            ui.message(tr("{} | Pages selected: {}", nameOf(path), pages), preview)
            action = ui.menu(tr("Selection actions"), [
                tr("Export PDF"), tr("Transpose and export"), tr("Add to selection"),
                tr("Remove last selection"), tr("Back to library"),
            ])
            if action == 4:
                return
            if action == 2:
                selected.extend(selectQuery(ui, catalog))
                continue
            if action == 3:
                selected.pop()
                continue
            options = tuning(ui) if action == 1 else None
            stem = baseName(path, selected) + (f"-{options.targetKey}" if options else "")
            stem = ui.field(tr("Output filename"), tr("The file extension is added automatically."), stem)
            dest = ui.field(tr("Output folder"), initial=str(outDir))
            if not dest:
                raise ValueError(tr("Enter an output folder."))
            ui.begin(tr("Processing score…"))
            ui.win.refresh()
            files, notes = exportSelection(path, selected, Path(dest).expanduser(), stem, options)
            ui.message(tr("Exported files"), [*map(str, files), *notes])
            return
        except Back:
            return
        except Exception as error:
            ui.report(error)


def run(win, root, outDir):
    ui = Screen(win)
    while True:
        try:
            books, singles = discover(root)
        except (OSError, ValueError) as error:
            ui.report(error)
            books, singles = [], []
        try:
            rows = [nameOf(p) for p in books]
            if singles:
                rows.append(tr("Individual scores ({})", len(singles)))
            switch_label = "English" if language.get() == "zh" else "繁體中文"
            idx = ui.menu(tr("Hymn library"), rows + [tr("Choose score folder"), switch_label, tr("Exit")])
            if idx == len(rows) + 1:
                language.set("en" if language.get() == "zh" else "zh")
                continue
            if idx == len(rows) + 2:
                return
        except Back:
            return
        try:
            if idx == len(rows):
                new = Path(ui.field(tr("Choose score folder"), initial=str(root))).expanduser().resolve()
                if not new.is_dir():
                    raise ValueError(tr("Score folder not found: {}", new))
                discover(new)
                remember(new)
                root = new
            else:
                if idx < len(books):
                    path = books[idx]
                else:
                    query = ui.field(tr("Individual scores"), tr("Filename keyword (Enter lists all)"))
                    hits = [p for p in singles if query.casefold() in p.stem.casefold()]
                    if not hits:
                        raise ValueError(tr("No matching scores."))
                    path = hits[ui.menu(tr("Choose a score"), [p.stem for p in hits])]
                bookScreen(ui, path, outDir)
        except Back:
            pass
        except Exception as error:
            ui.report(error)
