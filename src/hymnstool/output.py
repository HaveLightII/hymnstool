import os
import shutil
import tempfile
from pathlib import Path

from pypdf import PdfReader, PdfWriter


def writeSelection(source, pieces, destination):
    with Path(source).open("rb") as stream:
        reader = PdfReader(stream)
        writer = PdfWriter()
        for piece in pieces:
            for page in range(piece.first - 1, piece.last):
                writer.add_page(reader.pages[page])
        with Path(destination).open("wb") as out:
            writer.write(out)


def replace_file(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as stage:
        stagePath = Path(stage.name)
    try:
        shutil.copyfile(source, stagePath)
        os.replace(stagePath, target)
    finally:
        stagePath.unlink(missing_ok=True)


def publish(files, folder):
    """Reserve every name before publishing, including on Android shared storage."""
    folder.mkdir(parents=True, exist_ok=True)
    reserved = []
    try:
        for file in files:
            target = folder / file.name
            with target.open("xb"):
                pass
            reserved.append(target)
        for source, target in zip(files, reserved):
            replace_file(source, target)
    except BaseException:
        for target in reserved:
            target.unlink(missing_ok=True)
        raise
    return reserved


def baseName(path, pieces):
    if len(pieces) > 1:
        return f"{path.stem}-選曲{len(pieces)}筆"
    label = pieces[0].label
    if not label:
        label = f"p{pieces[0].first}"
    elif label[0].isdigit():
        label = f"第{label}首"
    return f"{path.stem}-{label}"


def exportSelection(source, pieces, folder, stem, options=None):
    if not pieces:
        raise ValueError("尚未選取頁面")
    if not stem.strip() or Path(stem).name != stem or stem in (".", ".."):
        raise ValueError("請輸入檔名，資料夾請另外指定")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        result = work / "result"
        result.mkdir()
        if options:
            from .transpose import convert
            if len(pieces) == 1 and pieces[0].label == "全檔":
                selection = source
            else:
                selection = work / "source.pdf"
                writeSelection(source, pieces, selection)
            files, notes = convert(selection, result / stem, options)
        else:
            files, notes = [result / (stem + ".pdf")], []
            writeSelection(source, pieces, files[0])
        return publish(files, Path(folder)), notes
