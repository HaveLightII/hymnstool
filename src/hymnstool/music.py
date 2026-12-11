import re

from .i18n import tr

SHARP_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
FLAT_NAMES = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]
NATURAL_LETTERS = ["C", "D", "E", "F", "G", "A", "B"]
LETTER_SEMITONES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
ACCIDENTALS = {"#": 1, "♯": 1, "b": -1, "♭": -1}


def parseKey(key):
    text = key.strip().replace("♯", "#").replace("♭", "b")
    if text[-1:] == "m":
        text = text[:-1]
    letter, accidental = text[:1].upper(), text[1:]
    if letter not in LETTER_SEMITONES or accidental not in ("", "#", "b"):
        raise ValueError(tr("Unrecognized key: {}", key))
    return letter, ACCIDENTALS.get(accidental, 0)


def buildTransposer(sourceKey, targetKey):
    srcLetter, srcAcc = parseKey(sourceKey)
    tgtLetter, tgtAcc = parseKey(targetKey)
    letterShift = NATURAL_LETTERS.index(tgtLetter) - NATURAL_LETTERS.index(srcLetter)
    semitoneShift = (LETTER_SEMITONES[tgtLetter] + tgtAcc) - (LETTER_SEMITONES[srcLetter] + srcAcc)
    preferFlat = tgtAcc < 0 or (tgtLetter == "F" and tgtAcc == 0)

    def transpose(letter, accidental=0):
        newLetter = NATURAL_LETTERS[(NATURAL_LETTERS.index(letter) + letterShift) % 7]
        pitch = (LETTER_SEMITONES[letter] + accidental + semitoneShift) % 12
        newAcc = (pitch - LETTER_SEMITONES[newLetter] + 6) % 12 - 6
        if newAcc == 0:
            return newLetter
        if newAcc == 1 and newLetter not in ("E", "B"):
            return newLetter + "#"
        if newAcc == -1 and newLetter not in ("C", "F"):
            return newLetter + "b"
        return (FLAT_NAMES if preferFlat else SHARP_NAMES)[pitch]

    return transpose


TIME_SIGNATURE = re.compile(r"(?<!\S)\d{1,2}/\d{1,2}(?!\S)")


def isKeyLabelLine(line):
    text = "".join(ch["c"] for span in line.get("spans", []) for ch in span["chars"])
    return bool(TIME_SIGNATURE.search(text))
