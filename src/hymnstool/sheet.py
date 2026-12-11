import math


def parseSong(text):
    head, _, rest = text.replace("\r\n", "\n").partition("\n---\n")
    body, _, verses = (rest + "\n").partition("\n---\n")
    meta = {}
    for line in head.splitlines():
        name, sep, value = line.partition(":")
        if sep:
            meta[name.strip()] = value.strip()
    systems = [line.split() for line in body.splitlines() if line.strip()]
    if not meta.get("title") or not systems:
        raise ValueError("來源檔需有 title 欄位，且 --- 之後至少一列樂譜")
    size = float(meta.get("size", 16.6))
    if not math.isfinite(size) or size <= 0:
        raise ValueError("size 必須是大於零的有限數值")
    return meta, systems, verses.strip("\n")


def parseCell(token):
    rest, _, chord = token.partition("@")
    keys, _, lyric = rest.partition(":")
    return keys, lyric, chord
