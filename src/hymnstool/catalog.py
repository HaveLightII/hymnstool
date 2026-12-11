import re
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

from .index import bookIndex, nfc

bookNames = {
    "db-詩歌本.pdf": "大本",
    "bb-補充本.pdf": "補充本",
    "xb-新歌頌詠.pdf": "新歌頌詠",
    "新詩-藍.pdf": "新詩－藍",
    "新詩.pdf": "新詩",
}
numberToken = re.compile(r"(?:附?[0-9]+e?|p[0-9]+(?:-p?[0-9]+)?|[0-9]+-[0-9]+)", re.I)


def nameOf(path):
    return bookNames.get(nfc(path.name), path.stem)


def discover(root):
    if root.is_file():
        if root.suffix.casefold() != ".pdf":
            raise ValueError("請指定 PDF 或樂譜資料夾")
        return [root], []
    if not root.is_dir():
        raise ValueError(f"找不到樂譜資料夾：{root}")

    def pdfs(folder):
        return sorted((p for p in folder.iterdir() if p.is_file() and p.suffix.casefold() == ".pdf"),
                      key=lambda p: nfc(p.name))

    books = pdfs(root)
    order = list(bookNames)
    books.sort(key=lambda p: order.index(nfc(p.name)) if nfc(p.name) in order else len(order))
    otherDir = root / "其他詩歌"
    return books, pdfs(otherDir) if otherDir.is_dir() else []


@dataclass(frozen=True)
class Piece:
    label: str
    title: str
    first: int
    last: int
    bookmark: int | None = None

    def describe(self):
        pages = str(self.first) if self.first == self.last else f"{self.first}–{self.last}"
        return f"{self.label} {self.title}｜第 {pages} 頁".strip()


def flattenOutline(entries):
    for entry in entries:
        if isinstance(entry, list):
            yield from flattenOutline(entry)
        else:
            yield entry


class Catalog:
    def __init__(self, path):
        self.path = Path(path)
        self.table = bookIndex.get(nfc(self.path.name), {})
        self.titles = []
        self.byLabel = {}
        with self.path.open("rb") as stream:
            reader = PdfReader(stream)
            self.pages = len(reader.pages)
            for entry in flattenOutline(reader.outline):
                title = nfc(entry.title).strip()
                if not title or title == "目錄" or re.fullmatch(r"附?\d+\s*[-－–]\s*附?\d+", title):
                    continue
                page = reader.get_destination_page_number(entry)
                if page is None or not 0 <= page < self.pages:
                    continue
                page += 1
                match = re.match(r"^(附?)([0-9]+)([eE]?)[\s.、]*(.*)$", title)
                label = ""
                if match:
                    prefix, number, suffix, rest = match.groups()
                    label = f"{prefix}{int(number)}{suffix.lower()}"
                    title = rest.strip() or title
                first, last = self.table.get(label, (page, page))
                piece = Piece(label, title, first, last, page)
                self.titles.append(piece)
                if label:
                    self.byLabel.setdefault(label, piece)

    def checked(self, piece):
        if not 1 <= piece.first <= piece.last <= self.pages:
            raise ValueError(f"頁碼超出範圍，本檔共 {self.pages} 頁")
        return piece

    def hymn(self, label):
        match = re.fullmatch(r"(附?)([0-9]+)(e?)", label)
        if not match:
            raise ValueError(f"無法辨識首數：{label}")
        label = f"{match[1]}{int(match[2])}{match[3]}"
        if label in self.byLabel:
            return self.checked(self.byLabel[label])
        if label not in self.table:
            raise ValueError(f"{nameOf(self.path)}找不到第 {label} 首")
        return self.checked(Piece(label, "", *self.table[label]))

    def resolve(self, query):
        """Return ordered selections and, separately, candidates requiring a choice."""
        query = nfc(query.strip())
        if not query:
            raise ValueError("請輸入首數、頁碼或歌名")
        if query == "*":
            return [self.checked(Piece("全檔", self.path.stem, 1, self.pages))], []
        tokens = [t.lower() for t in re.split(r"[\s,，、]+", query) if t]
        if tokens and all(numberToken.fullmatch(t) for t in tokens):
            pieces = []
            for token in tokens:
                if token.startswith("p"):
                    start, _, end = token[1:].partition("-")
                    first, last = int(start), int(end.lstrip("p") or start)
                    pieces.append(self.checked(Piece(token, "", first, last)))
                elif "-" in token:
                    first, last = map(int, token.split("-"))
                    if first > last or last - first + 1 > len(self.table) + len(self.byLabel):
                        raise ValueError(f"無效的首數範圍：{token}")
                    pieces.extend(self.hymn(str(i)) for i in range(first, last + 1))
                else:
                    pieces.append(self.hymn(token))
            return pieces, []
        matches = [p for p in self.titles if query.casefold() in p.title.casefold()]
        if not matches:
            raise ValueError(f"找不到「{query}」；可改用首數或 p頁碼")
        if len(matches) == 1:
            return [self.checked(matches[0])], []
        return [], matches
