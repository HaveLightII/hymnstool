import math

from .i18n import tr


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
        raise ValueError(tr("The source must contain a title field and at least one row of music after ---."))
    size = float(meta.get("size", 16.6))
    if not math.isfinite(size) or size <= 0:
        raise ValueError(tr("size must be a finite number greater than zero."))
    return meta, systems, verses.strip("\n")


def parseCell(token):
    rest, _, chord = token.partition("@")
    keys, _, lyric = rest.partition(":")
    return keys, lyric, chord
