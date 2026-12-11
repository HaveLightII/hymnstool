import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from pypdf import PdfReader

from .i18n import tr
from .output import replace_file
from .pdfimage import rasterize
from .sheet import parseCell, parseSong

FONT_HOME = Path(os.environ.get("XVACLE_FONT_HOME") or Path.home() / "gits")
XVACLE_REPO = "https://github.com/xPanZuo/x-Vacle"
XVACLE_FILE = "XVACLE-Regular.ttf"
SARASA_FILE = "SarasaTermTC-Regular.ttf"
KAI_FAMILIES = ("DFKai-SB", "標楷體", "BiauKai", "BiauKaiTC", "TW-Kai", "AR PL UKai TW")
FONT_DIRS = (
    Path.home() / "Library/Fonts", Path("/Library/Fonts"), Path("/System/Library/Fonts"),
    Path.home() / ".local/share/fonts", Path.home() / ".fonts",
    Path("/usr/share/fonts"), Path("/usr/local/share/fonts"),
    Path(os.environ.get("WINDIR") or "C:/Windows") / "Fonts",
)
BROWSERS = (
    "google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
)
PUNCTUATION = "，。、？！；：,.?!;:”’」』》〉"
OPENERS = "“‘「『《〈"
TIGHT_MARKS = {"，": ",", "、": ",", "；": ";", "：": ":"}
LABEL = re.compile(r"^(?:[(（]([^)）]*)[)）]|[\[［]([^\]］]*)[\]］])(.*)$")
SIDE_MARGIN, SAFE_EDGE = 36, 12          # 左右邊界、標籤離紙邊至少留多少（多數印表機印不到紙邊 4mm 內），pt
LABEL_EM, BARE_LABEL_EM = 0.55, 0.85     # 帶括號、不帶括號的標籤字級，em

PAGE = """<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8"><title>{title}</title><style>
@font-face{{font-family:XVACLE;src:url("{fontUri}")}}
{chordFace}@page{{size:A4;margin:0}}
html,body{{margin:0}}
body{{padding:30pt {margin}pt 0;font-size:{size}pt;color:#000}}
.title,.key,.ly,.vs{{font-family:{kaiFamilies},serif}}
.title{{font-size:1.1em;line-height:1.6;text-align:center}}
.key{{line-height:1.3}}
.sys{{font-family:XVACLE;line-height:4.6em;white-space:nowrap}}
.ch,.ly,.tp{{display:inline-block;width:0;line-height:1;position:relative;white-space:nowrap}}
.ch{{font-family:{chordFamily};color:#d86ecc;top:-1.59em;left:.2em}}
.ly{{top:1.4em}}
.tp{{left:-.12em}}
.lb{{position:absolute;right:.15em;top:.4em;font-size:{labelEm}em}}
.op{{position:absolute;right:0}}
.vs{{white-space:pre-wrap;line-height:1.7;margin-top:1.2em}}
</style></head><body>
<div class="title">{title}</div>
<div class="key">{key}</div>
{systems}
{verses}</body></html>
"""


def note(message):
    print(message, file=sys.stderr)


# ---------- 排版 ----------

def renderLabel(text, bare, size, first):
    """
    段落標籤：掛在歌詞左邊。帶括號的排成小字，不帶括號的（節數「一」「二」）接近歌詞大小，
    太小會像一條橫線。位於列首時會伸進左邊界，太寬就再縮小，免得太靠近紙邊被印表機裁掉。
    """
    scale, gap = (BARE_LABEL_EM, 0.5) if bare else (LABEL_EM, 0.15)     # gap：標籤與歌詞的間隔，以標籤字級計
    if first:
        width = sum(1 if ord(ch) > 0x2E7F else 0.5 for ch in text) + gap
        scale = min(scale, (SIDE_MARGIN - SAFE_EDGE) / (width * size))
    style = ""
    if bare or scale != LABEL_EM:
        style = f' style="font-size:{scale:.3f}em;top:{(1 - scale) / (2 * scale):.2f}em;right:{gap}em"'
    return f'<span class="lb"{style}>{html.escape(text)}</span>'


def renderLyric(lyric, tight, size, first):
    label = ""
    if match := LABEL.match(lyric):
        bare = match[1] is None
        label = renderLabel(match[2] if bare else f"({match[1]})", bare, size, first)
        lyric = match[3]
    opener = lyric[:len(lyric) - len(lyric.lstrip(OPENERS))]       # 上引號掛在字的左邊，字仍對齊音符
    if opener:
        label += f'<span class="op">{html.escape(opener)}</span>'
        lyric = lyric[len(opener):]
    base = lyric.rstrip(PUNCTUATION)
    mark = lyric[len(base):]
    if mark and tight:
        mark = f'<span class="tp">{html.escape(TIGHT_MARKS.get(mark, mark))}</span>'
    else:
        mark = html.escape(mark)
    words = html.escape(base) or "&#8203;"      # 只有標籤時補零寬字元，讓標籤與其他歌詞同高
    return f'<span class="ly">{label}{words}{mark}</span>'


def renderSystem(tokens, size):
    cells = [parseCell(token) for token in tokens]
    parts = []
    for i, (keys, lyric, chord) in enumerate(cells):
        if chord:
            parts.append(f'<span class="ch">{html.escape(chord)}</span>')
        if lyric:
            tight = i + 1 < len(cells) and bool(cells[i + 1][1])
            parts.append(renderLyric(lyric, tight, size, i == 0))
        parts.append(html.escape(keys))
    return f'<div class="sys">{"".join(parts)}</div>'


def buildHtml(meta, systems, verses, fontPath, chordFamily, chordPath):
    chordFace = ""
    if chordPath:
        chordFace = f'@font-face{{font-family:{chordFamily};src:url("{chordPath.resolve().as_uri()}")}}\n'
    size = float(meta.get("size", 16.6))
    return PAGE.format(
        title=html.escape(meta["title"]),
        key=html.escape(meta.get("key", "")),
        size=size,
        margin=SIDE_MARGIN,
        labelEm=LABEL_EM,
        fontUri=fontPath.resolve().as_uri(),
        chordFace=chordFace,
        chordFamily=chordFamily,
        kaiFamilies=",".join(f'"{family}"' for family in KAI_FAMILIES),
        systems="\n".join(renderSystem(tokens, size) for tokens in systems),
        verses=f'<div class="vs">{html.escape(verses)}</div>\n' if verses else "",
    )


# ---------- 字型 ----------

def installedFonts():
    """系統字型：家族名稱（小寫）集合，與「檔名（小寫）→ 路徑」對照。"""
    files = {}
    for folder in FONT_DIRS:
        if folder.is_dir():
            for path in folder.rglob("*"):
                if path.suffix.lower() in (".ttf", ".otf", ".ttc"):
                    files.setdefault(path.name.lower(), path)
    families = set()
    if shutil.which("fc-list"):
        listing = subprocess.run(["fc-list", "--format", "%{file}\t%{family}\n"], capture_output=True, text=True).stdout
        for line in listing.splitlines():
            filename, _, names = line.partition("\t")
            path = Path(filename)
            if path.is_file():
                files.setdefault(path.name.lower(), path)
            families.update(name.strip().replace("\\", "").lower() for name in names.split(","))
    return families, files


def givenFont(value, flag):
    path = Path(value).expanduser()
    if not path.is_file():
        raise ValueError(tr("Font file specified by {0} does not exist: {1}", flag, path))
    if path.suffix.lower() not in (".ttf", ".otf"):
        raise ValueError(tr("{0} requires a single font file (.ttf or .otf): {1}", flag, path))
    return path


def notationFont(given, files):
    if given:
        return givenFont(given, "--font")
    local = FONT_HOME / "x-Vacle" / XVACLE_FILE
    if local.is_file():
        return local
    if XVACLE_FILE.lower() in files:
        return files[XVACLE_FILE.lower()]
    raise ValueError(tr(
        "Could not find {0}. Get the font from {1}, then run hymnstool render score.txt --font /path/to/{0}.",
        XVACLE_FILE, XVACLE_REPO))


def chordFont(given, families, files):
    """回傳 (CSS 字型家族, 字型檔路徑或 None)；None 表示直接用系統字型。"""
    if given:
        return "SarasaChord", givenFont(given, "--chord-font")
    if "sarasa term tc" in families or (not families and "sarasa-regular.ttc" in files):
        return '"Sarasa Term TC"', None
    for name in (SARASA_FILE.lower(), "sarasa-term-tc-regular.ttf"):
        if name in files:
            return "SarasaChord", files[name]
    local = FONT_HOME / "Sarasa-Gothic" / SARASA_FILE
    if local.is_file():
        return "SarasaChord", local
    note(tr(
        "Sarasa Term TC was not found. Chords will use the system monospace font. Use --chord-font to "
        "specify a font file."))
    return "monospace", None


def warnKai(families):
    if families and not any(family.lower() in families for family in KAI_FAMILIES):
        note(tr(
            "DFKai-SB was not found. A fallback font will be used for titles and lyrics, which may "
            "change the layout."))


# ---------- 輸出 ----------

def render_files(html_path, pdf, preview):
    browser = os.environ.get("CHROME_PATH") or next(
        (path for name in BROWSERS if (path := shutil.which(name))), None)
    if browser:
        flags = [browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--hide-scrollbars",
                 f"--user-data-dir={pdf.parent / 'chrome'}"]
        subprocess.run([*flags, f"--print-to-pdf={pdf}", html_path.as_uri()], check=True)
        if preview:
            subprocess.run([*flags, f"--screenshot={preview}", "--window-size=794,1123",
                            "--force-device-scale-factor=2", html_path.as_uri()], check=True)
    elif weasyprint := shutil.which("weasyprint"):
        subprocess.run([weasyprint, str(html_path), str(pdf)], check=True)
        if preview:
            rasterize(pdf, 1, 192, preview)
    else:
        raise ValueError(tr(
            "Typesetting requires Chrome, Chromium, or WeasyPrint. Use CHROME_PATH to specify the "
            "browser executable."))


def embeddedFonts(pdfPath):
    """成品 PDF 實際內嵌的字型名稱；沒有 pdffonts 可用時回傳空串列。"""
    if not shutil.which("pdffonts"):
        return []
    listing = subprocess.run(["pdffonts", str(pdfPath)], capture_output=True, text=True).stdout
    return re.findall(r"^[A-Z]{6}\+(\S+)", listing, re.M)


def run(args):
    source = args.source.expanduser().resolve()
    meta, systems, verses = parseSong(source.read_text(encoding="utf-8"))
    output = (args.output.expanduser() if args.output else source.with_suffix(".pdf")).resolve()
    preview = args.preview.expanduser().resolve() if args.preview else None
    if output == source or (preview is not None and preview in (output, source)):
        raise ValueError(tr("Use different paths for the source, PDF, and preview image."))
    families, files = installedFonts()
    fontPath = notationFont(args.font, files)
    chordFamily, chordPath = chordFont(args.chord_font, families, files)
    warnKai(families)

    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        htmlPath = work / "sheet.html"
        htmlPath.write_text(buildHtml(meta, systems, verses, fontPath, chordFamily, chordPath), encoding="utf-8")
        pdf = work / "sheet.pdf"
        png = work / "preview.png" if preview else None
        render_files(htmlPath, pdf, png)
        with pdf.open("rb") as stream:
            pages = len(PdfReader(stream).pages)
        if png and not png.is_file():
            raise RuntimeError(tr("No preview PNG was generated."))
        replace_file(pdf, output)
        if preview:
            replace_file(png, preview)

    print(tr("Saved {0} (pages: {1})", output, pages))
    if fonts := embeddedFonts(output):
        print(tr("Embedded fonts: ") + tr(", ").join(fonts))
    if pages > 1:
        note(tr(
            "The score spans more than one page. Reduce size or adjust the line breaks. The preview "
            "shows only the first page."))
    if preview:
        print(tr("Preview: {}", preview))
