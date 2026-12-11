import re
from fractions import Fraction

from .i18n import tr
from .sheet import parseCell, parseSong

CONTENT_WIDTH = 595 - 36 * 2      # A4 寬度扣掉左右邊界，pt
CONTENT_HEIGHT = 842 - 30         # A4 高度扣掉上邊界，pt
HEAD_EM, SYSTEM_EM = 3.06, 4.6    # 歌名加調號列、每列樂譜的高度，em
VERSE_GAP_EM, VERSE_LINE_EM = 1.2, 1.7
BARS = "/?|[]\\"
NOTES = "01234567XCDEFGABP"
PUNCTUATION = "，。、？！；：,.?!;:”’」』》〉"
OPENERS = "“‘「『《〈"
LABEL = re.compile(r"^(?:[(（][^)）]*[)）]|[\[［][^\]］]*[\]］])")
ARCS = (("u", "i;", "o"), ("j", "k;", "l"))    # 起點、中間可用的按鍵、終點


def cellKind(keys):
    """回傳 (種類, 佔幾格)。"""
    if re.fullmatch(r"\d+%\d+", keys):
        return "time", 1
    first = keys[0]
    if first == "~":
        if match := re.fullmatch(r"~(\d+)_", keys):
            return "skip", int(match[1])
        return ("bar", 1) if len(keys) == 2 and keys[1] in BARS else ("mark", 0)
    if first in NOTES:
        return "note", 1
    if first in "-Z":
        return "dash", 1.024
    if first == ".":
        return "dot", 1
    if first in BARS:
        return "bar", 1
    if first in "&_":
        return "skip", 1
    return "other", 1


def noteValue(keys):
    marks = set(keys[1:])
    lines = 3 if marks & set("rty") else 2 if marks & set("fgh") or keys.count("*") >= 2 else 1 if marks & set("*vbn") else 0
    value = Fraction(1, 2 ** lines)
    return value * Fraction(3, 2) if "," in marks else value


def fmt(value):
    return str(value.numerator) if value.denominator == 1 else f"{float(value):.3g}"


def quarter_beats(numerator, denominator):
    if int(numerator) < 1 or int(denominator) < 1:
        raise ValueError(tr("The numerator and denominator of the time signature must be greater than zero."))
    return Fraction(int(numerator) * 4, int(denominator))


def run(args):
    meta, rows, verse_text = parseSong(args.source.expanduser().read_text(encoding="utf-8"))
    verses = verse_text.splitlines()
    problems, hints = [], []

    cells = []      # 依序的每一格：(列, 格, 按鍵, 種類)
    widths = []
    for r, tokens in enumerate(rows, 1):
        width = 0
        for c, token in enumerate(tokens, 1):
            keys, lyric, _ = parseCell(token)
            if not keys:
                problems.append(tr(
                    "Row {0}, cell {1} (“{2}”) has no notation keys. Attach lyrics and chords to a "
                    "note, extension line, or barline.",
                    r, c, token))
                continue
            kind, advance = cellKind(keys)
            width += advance
            cells.append((r, c, keys, kind))
            if kind == "note" and re.search(r"[\^m]", keys[1:]) and re.search(r"[+za]", keys[1:]) \
                    and not re.search(r"[za][\^m]", keys[1:]):
                problems.append(tr(
                    "Row {0}, cell {1} (“{2}”): the upper octave dot overlaps the mark above it. Place "
                    "z immediately before the mark, as in 2z^ or 2*z^.",
                    r, c, keys))
            words = LABEL.sub("", lyric).lstrip(OPENERS).rstrip(PUNCTUATION)
            if len(words) > 1:
                hints.append(tr(
                    "Row {0}, cell {1}: the lyric “{2}” has more than one character and may overlap "
                    "the next cell.",
                    r, c, words))
        widths.append(width)

    # ---- 連線與三連音 ----
    triplet = set()
    opened = {start: None for start, _, _ in ARCS}      # 尚未收尾的連線起點在 cells 中的索引
    gaps = {start: [] for start, _, _ in ARCS}
    for index, (r, c, keys, kind) in enumerate(cells):
        where = tr("Row {0}, cell {1} (“{2}”)", r, c, keys)
        marks = set(keys[1:]) if kind != "mark" else set()
        for start, middle, end in ARCS:
            first = opened[start]
            if end in marks:
                if first is None:
                    problems.append(tr("{0}: slur ends with {1} but has no opening {2}.", where, end, start))
                else:
                    if cells[first][0] == r:        # 跨列的連線在列尾本來就會中斷
                        problems += [tr(
                            "{0}: missing {3} inside the {1}…{2} slur. This leaves a gap in the curve.",
                            gap, start, end, middle[0]) for gap in gaps[start]]
                    if any(";" in cells[k][2][1:] for k in range(first, index + 1)):
                        triplet.update(range(first, index + 1))
                opened[start], gaps[start] = None, []
            elif first is not None and not marks & set(middle):
                gaps[start].append(where)
            if start in marks:
                opened[start] = index
        if ";" in marks and opened["j"] is None and "l" not in marks:
            problems.append(tr(
                "{}: the triplet mark ; falls outside j…l. Use j on the first note, ; on the middle "
                "note, and l on the last. The u/o arcs do not connect to the 3.",
                where))
    for start, _, end in ARCS:
        if opened[start] is not None:
            r, c, keys, _ = cells[opened[start]]
            problems.append(tr(
                "Row {0}, cell {1} (“{2}”): the slur starting with {3} has no closing {4}.",
                r, c, keys, start, end))

    # ---- 每小節拍數 ----
    signature = re.search(r"(\d+)\s*/\s*(\d+)", meta.get("key", ""))
    expected = quarter_beats(*signature.groups()) if signature else None
    measures = []                   # (結束於第幾列, 拍數, 應有拍數, 是否略過, 小節線是否在列尾)
    rowLength = {r: len(tokens) for r, tokens in enumerate(rows, 1)}
    beats, last, skip, filled = Fraction(0), Fraction(0), False, False
    for index, (r, c, keys, kind) in enumerate(cells):
        if kind == "time":
            numerator, denominator = keys.split("%")
            expected = quarter_beats(numerator, denominator)
        elif kind == "note":
            last = noteValue(keys) * (Fraction(2, 3) if index in triplet else 1)
            beats += last
            filled = True
        elif kind == "dash":
            beats += 1
            filled = True
        elif kind == "dot":
            last /= 2
            beats += last
        elif kind == "skip":
            skip = filled = True
        elif kind == "bar" and filled:
            measures.append((r, beats, expected, skip, c == rowLength[r]))
            beats, skip, filled = Fraction(0), False, False
    if filled:
        measures.append((len(rows), beats, expected, skip, True))
        hints.append(tr("The final measure has no closing barline or final barline (?)."))

    # 原譜若在行尾和下一列行首的弱起音之後都印了小節線，一個小節會被分寫成兩段；兩段合計滿拍就不算錯
    split = set()
    for n in range(1, len(measures)):
        (_, a, want, skipA, atEnd), (_, b, wantB, skipB, _) = measures[n - 1], measures[n]
        if atEnd and want and want == wantB and not (skipA or skipB) and n not in split and a != want and a + b == want:
            split.update((n, n + 1))
    wrong = [n for n, (r, got, want, skipped, _) in enumerate(measures, 1)
             if want and not skipped and got != want and n not in split]
    pickup = (len(measures) > 1 and wrong[:1] == [1] and measures[0][1] < measures[0][2]
              and measures[-1][1] in (measures[-1][2], measures[-1][2] - measures[0][1]))
    if pickup:
        wrong = [n for n in wrong if n not in (1, len(measures))]
    for n in wrong:
        r, got, want = measures[n - 1][:3]
        hints.append(tr(
            "Measure {0} (ending in row {1}) has {2} beats. The time signature calls for {3}. Check "
            "the notes against the original score.",
            n, r, fmt(got), fmt(want)))

    # ---- 版面 ----
    size = float(meta.get("size", 16.6))
    widest = max(widths)
    heightEm = HEAD_EM + SYSTEM_EM * len(rows) + (VERSE_GAP_EM + VERSE_LINE_EM * len(verses) if verses else 0)
    limit = CONTENT_HEIGHT / heightEm
    if widest:
        limit = min(CONTENT_WIDTH / widest, limit)
    if widest * size > CONTENT_WIDTH:
        problems.append(tr(
            "Row {0} has {1:.0f} cells. At {2:g} pt it spans {3:.0f} pt, exceeding the available {4} "
            "pt. Reduce size or split the row.",
            widths.index(widest) + 1, widest, size, widest * size, CONTENT_WIDTH))
    if heightEm * size > CONTENT_HEIGHT:
        hints.append(tr(
            "Estimated height is {0:.0f} pt. A page has {1} pt available. Check the rendered PDF for "
            "the final page count.",
            heightEm * size, CONTENT_HEIGHT))

    # ---- 報告 ----
    print(tr("{}  {}", meta["title"], meta.get("key", tr("(no key)"))))
    for r in range(1, len(rows) + 1):
        inRow = [(n, m) for n, m in enumerate(measures, 1) if m[0] == r]
        text = " ".join(f"{fmt(m[1])}{'*' if n in wrong else '~' if n in split else ''}" for n, m in inRow)
        span = (tr("Measures {0}–{1}, beats: {2}", inRow[0][0], inRow[-1][0], text)
                if inRow else tr("(no barline in this row)"))
        print(tr("  Row {0} | Cells: {1:.0f} | {2}", r, widths[r - 1], span))
    if expected is None:
        hints.append(tr("The key field has no time signature (e.g. 4/4). Beats per measure could not be checked."))
    elif pickup:
        print(tr("  Pickup in beats: first measure {0}, last measure {1}.",
                 fmt(measures[0][1]), fmt(measures[-1][1])))
    if split:
        print(tr(
            "  Measures marked ~ continue on the next row. All {} split measures have the expected "
            "total beats.",
            len(split) // 2))
    print(tr(
        "Rows: {0}. Widest row (cells): {1:.0f}. At {2:g} pt, width is {3:.0f}/{4} pt and "
        "estimated height is {5:.0f}/{6} pt. Maximum font size for one page is about {7:g} pt.",
        len(rows), widest, size, widest * size, CONTENT_WIDTH, heightEm * size, CONTENT_HEIGHT,
        int(limit * 10) / 10))
    for label, items in ((tr("Problem"), problems), (tr("Note"), hints)):
        for item in items:
            print(tr("{}: {}", label, item))
    if not problems and not hints:
        print(tr("No problems found with beats, slurs, or layout."))
    return 1 if problems else 0
