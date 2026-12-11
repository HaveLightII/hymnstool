import curses
import unicodedata
from pathlib import Path

from .catalog import Catalog, discover, nameOf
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
            self.line(rows - 1, f"{index+1}/{len(items)}  ↑↓ 選  Enter  0 返回")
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
            self.line(rows-1, "Enter 確定  Esc 返回  Ctrl+U 清除")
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
            self.line(rows-1, "↑↓ 捲動  Enter 繼續  Esc 返回")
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
            self.message("操作未完成", [str(error)])
        except Back:
            pass


def selectQuery(ui, catalog):
    value = ui.field(nameOf(catalog.path), "首數、歌名、p頁碼；* 表示全檔")
    if not value:
        raise Back
    items, matches = catalog.resolve(value)
    if matches:
        idx = ui.menu("選擇歌名", [item.describe() for item in matches])
        return [catalog.checked(matches[idx])]
    return items


def tuning(ui):
    src = ui.field("來源調", "例如 C、F#、Bb")
    dst = ui.field("目標調", "例如 G、Eb、A#")
    from .music import parseKey
    parseKey(src)
    parseKey(dst)
    formats = ["vector", "png", "pdf"]
    which = ui.menu("轉調格式", ["向量 PDF", "逐頁 PNG", "點陣 PDF"])
    opts = Options(src, dst, formats[which], insertFont="tiro" if which == 0 else "times-roman")
    if ui.menu("字型與解析度", ["使用預設", "調整設定"]) == 1:
        opts.font = ui.field("來源和弦字型", initial=opts.font)
        opts.size = float(ui.field("來源和弦字級", initial=str(opts.size)))
        opts.insertFont = ui.field("寫入字型", "向量可填字型檔路徑", opts.insertFont)
        if which != 0:
            opts.dpi = int(ui.field("解析度 DPI", initial=str(opts.dpi)))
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
                    preview.append(f"  書籤指向第 {piece.bookmark} 頁，依首數索引取頁")
                elif piece.bookmark and piece.label not in catalog.table:
                    preview.append("  取書籤起始頁；多頁可用 p起頁-迄頁")
            ui.message(f"{nameOf(path)}｜{pages} 頁", preview)
            action = ui.menu("選曲操作", ["匯出 PDF", "轉調後匯出", "繼續加選", "移除最後一筆", "返回書目"])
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
            stem = ui.field("輸出檔名", "副檔名會依格式加入", stem)
            dest = ui.field("輸出資料夾", initial=str(outDir))
            if not dest:
                raise ValueError("請輸入輸出資料夾")
            ui.begin("正在處理樂譜…")
            ui.win.refresh()
            files, notes = exportSelection(path, selected, Path(dest).expanduser(), stem, options)
            ui.message("已匯出", [*map(str, files), *notes])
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
                rows.append(f"其他詩歌（{len(singles)}）")
            idx = ui.menu("詩歌書目", rows + ["指定樂譜資料夾", "離開"])
            if idx == len(rows) + 1:
                return
        except Back:
            return
        try:
            if idx == len(rows):
                new = Path(ui.field("指定樂譜資料夾", initial=str(root))).expanduser().resolve()
                if not new.is_dir():
                    raise ValueError(f"找不到樂譜資料夾：{new}")
                discover(new)
                remember(new)
                root = new
            else:
                if idx < len(books):
                    path = books[idx]
                else:
                    query = ui.field("其他詩歌", "輸入檔名關鍵字，直接 Enter 列出全部")
                    hits = [p for p in singles if query.casefold() in p.stem.casefold()]
                    if not hits:
                        raise ValueError("沒有符合的單曲")
                    path = hits[ui.menu("選擇單曲", [p.stem for p in hits])]
                bookScreen(ui, path, outDir)
        except Back:
            pass
        except Exception as error:
            ui.report(error)
