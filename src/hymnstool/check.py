import re
from fractions import Fraction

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
        raise ValueError("拍號的分子與分母必須大於零")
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
                problems.append(f"第 {r} 列第 {c} 格「{token}」沒有按鍵；歌詞與和弦必須掛在某個音符、延長線或小節線上")
                continue
            kind, advance = cellKind(keys)
            width += advance
            cells.append((r, c, keys, kind))
            if kind == "note" and re.search(r"[\^m]", keys[1:]) and re.search(r"[+za]", keys[1:]) \
                    and not re.search(r"[za][\^m]", keys[1:]):
                problems.append(f"第 {r} 列第 {c} 格「{keys}」的高音點會和上方記號疊在一起，看起來像沒有高音點；"
                                "高音點改用 z 並緊接在記號前，例如 2z^、2*z^")
            words = LABEL.sub("", lyric).lstrip(OPENERS).rstrip(PUNCTUATION)
            if len(words) > 1:
                hints.append(f"第 {r} 列第 {c} 格歌詞「{words}」超過一個字，會蓋到右邊格子的歌詞位置")
        widths.append(width)

    # ---- 連線與三連音 ----
    triplet = set()
    opened = {start: None for start, _, _ in ARCS}      # 尚未收尾的連線起點在 cells 中的索引
    gaps = {start: [] for start, _, _ in ARCS}
    for index, (r, c, keys, kind) in enumerate(cells):
        where = f"第 {r} 列第 {c} 格「{keys}」"
        marks = set(keys[1:]) if kind != "mark" else set()
        for start, middle, end in ARCS:
            first = opened[start]
            if end in marks:
                if first is None:
                    problems.append(f"{where}有連線結尾 {end}，但前面沒有 {start}")
                else:
                    if cells[first][0] == r:        # 跨列的連線在列尾本來就會中斷
                        problems += [f"{gap}在 {start}…{end} 連線中間卻沒有 {middle[0]}，弧線會斷開" for gap in gaps[start]]
                    if any(";" in cells[k][2][1:] for k in range(first, index + 1)):
                        triplet.update(range(first, index + 1))
                opened[start], gaps[start] = None, []
            elif first is not None and not marks & set(middle):
                gaps[start].append(where)
            if start in marks:
                opened[start] = index
        if ";" in marks and opened["j"] is None and "l" not in marks:
            problems.append(f"{where}的三連音記號 ; 不在 j…l 之內；三連音要寫成「首音 j、中間音 ;、末音 l」"
                            "（u/o 是連結線用的圓弧，與「3」兩側接不上）")
    for start, _, end in ARCS:
        if opened[start] is not None:
            r, c, keys, _ = cells[opened[start]]
            problems.append(f"第 {r} 列第 {c} 格「{keys}」的 {start} 連線沒有以 {end} 收尾")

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
        hints.append("最後一小節沒有以小節線或終止線 ? 結束")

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
        hints.append(f"第 {n} 小節（結束於第 {r} 列）有 {fmt(got)} 拍，拍號應為 {fmt(want)} 拍；請回原譜逐音核對這一小節")

    # ---- 版面 ----
    size = float(meta.get("size", 16.6))
    widest = max(widths)
    heightEm = HEAD_EM + SYSTEM_EM * len(rows) + (VERSE_GAP_EM + VERSE_LINE_EM * len(verses) if verses else 0)
    limit = CONTENT_HEIGHT / heightEm
    if widest:
        limit = min(CONTENT_WIDTH / widest, limit)
    if widest * size > CONTENT_WIDTH:
        problems.append(f"第 {widths.index(widest) + 1} 列有 {widest:.0f} 格，字級 {size:g}pt 時寬 {widest * size:.0f}pt，"
                        f"超過可用寬度 {CONTENT_WIDTH}pt；請縮小 size 或把這一列拆成兩列")
    if heightEm * size > CONTENT_HEIGHT:
        hints.append(f"估計高度 {heightEm * size:.0f}pt 超過單頁可用的 {CONTENT_HEIGHT}pt，可能排成兩頁；以輸出的頁數為準")

    # ---- 報告 ----
    print(f"{meta.get('title', '（無歌名）')}　{meta.get('key', '（無調號）')}")
    for r in range(1, len(rows) + 1):
        inRow = [(n, m) for n, m in enumerate(measures, 1) if m[0] == r]
        text = " ".join(f"{fmt(m[1])}{'*' if n in wrong else '~' if n in split else ''}" for n, m in inRow)
        span = f"小節 {inRow[0][0]}–{inRow[-1][0]}　拍數 {text}" if inRow else "（這一列沒有小節線）"
        print(f"  第 {r} 列：{widths[r - 1]:.0f} 格　{span}")
    if expected is None:
        hints.append("key 欄沒有拍號（例如 4/4），無法核對每小節拍數")
    elif pickup:
        print(f"  弱起：第 1 小節 {fmt(measures[0][1])} 拍，最後一小節 {fmt(measures[-1][1])} 拍")
    if split:
        print(f"  標 ~ 的是行尾與下一列行首分寫的同一小節，共 {len(split) // 2} 處，合計都滿拍")
    print(f"版面：{len(rows)} 列，最寬 {widest:.0f} 格；字級 {size:g}pt 用掉寬 {widest * size:.0f}/{CONTENT_WIDTH}pt、"
          f"高約 {heightEm * size:.0f}/{CONTENT_HEIGHT}pt；單頁字級上限約 {int(limit * 10) / 10:g}pt")
    for label, items in (("問題", problems), ("提醒", hints)):
        for item in items:
            print(f"{label}：{item}")
    if not problems and not hints:
        print("拍數、連線、版面都沒有發現問題")
    return 1 if problems else 0
