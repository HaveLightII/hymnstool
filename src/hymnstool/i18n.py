"""Interface language for a single CLI or browser session."""

from contextlib import contextmanager
from contextvars import ContextVar

language = ContextVar("hymnstool_language", default="zh")


@contextmanager
def use_language(code):
    token = language.set(code)
    try:
        yield
    finally:
        language.reset(token)


def tr(message, *values):
    template = ZH[message] if language.get() == "zh" else message
    return template.format(*values) if values else template


ZH = {
    "Specify a PDF or a score folder.": "請指定 PDF 或樂譜資料夾",
    "Score folder not found: {}": "找不到樂譜資料夾：{}",
    "Page range out of bounds. Pages in this PDF: {}.": "頁碼超出範圍，本檔共 {} 頁",
    "Invalid hymn number: {}": "無法辨識首數：{}",
    "Hymn {1} was not found in {0}.": "{0}找不到第 {1} 首",
    "Enter a hymn number, page, or title.": "請輸入首數、頁碼或歌名",
    "Invalid hymn number range: {}": "無效的首數範圍：{}",
    "No match for “{}”. Try a hymn number or a page such as p2.": "找不到「{}」；可改用首數或 p頁碼",
    "The numerator and denominator of the time signature must be greater than zero.": "拍號的分子與分母必須大於零",
    ("Row {0}, cell {1} (“{2}”) has no notation keys. Attach lyrics and chords to a note, extension "
     "line, or barline."):
        "第 {0} 列第 {1} 格「{2}」沒有按鍵；歌詞與和弦必須掛在某個音符、延長線或小節線上",
    ("Row {0}, cell {1} (“{2}”): the upper octave dot overlaps the mark above it. Place z immediately "
     "before the mark, as in 2z^ or 2*z^."):
        "第 {0} 列第 {1} 格「{2}」的高音點會和上方記號疊在一起，看起來像沒有高音點；高音點改用 z 並緊接在記號前，例如 2z^、2*z^",
    "Row {0}, cell {1}: the lyric “{2}” has more than one character and may overlap the next cell.":
        "第 {0} 列第 {1} 格歌詞「{2}」超過一個字，會蓋到右邊格子的歌詞位置",
    "Row {0}, cell {1} (“{2}”)": "第 {0} 列第 {1} 格「{2}」",
    "{0}: slur ends with {1} but has no opening {2}.": "{0}有連線結尾 {1}，但前面沒有 {2}",
    "{0}: missing {3} inside the {1}…{2} slur. This leaves a gap in the curve.":
        "{0}在 {1}…{2} 連線中間卻沒有 {3}，弧線會斷開",
    ("{}: the triplet mark ; falls outside j…l. Use j on the first note, ; on the middle note, and l on "
     "the last. The u/o arcs do not connect to the 3."):
        "{}的三連音記號 ; 不在 j…l 之內；三連音要寫成「首音 j、中間音 ;、末音 l」（u/o 是連結線用的圓弧，與「3」兩側接不上）",
    "Row {0}, cell {1} (“{2}”): the slur starting with {3} has no closing {4}.":
        "第 {0} 列第 {1} 格「{2}」的 {3} 連線沒有以 {4} 收尾",
    "The final measure has no closing barline or final barline (?).": "最後一小節沒有以小節線或終止線 ? 結束",
    ("Measure {0} (ending in row {1}) has {2} beats. The time signature calls for {3}. Check the notes "
     "against the original score."):
        "第 {0} 小節（結束於第 {1} 列）有 {2} 拍，拍號應為 {3} 拍；請回原譜逐音核對這一小節",
    ("Row {0} has {1:.0f} cells. At {2:g} pt it spans {3:.0f} pt, exceeding the available {4} pt. "
     "Reduce size or split the row."):
        "第 {0} 列有 {1:.0f} 格，字級 {2:g}pt 時寬 {3:.0f}pt，超過可用寬度 {4}pt；請縮小 size 或把這一列拆成兩列",
    ("Estimated height is {0:.0f} pt. A page has {1} pt available. Check the rendered PDF for the final "
     "page count."):
        "估計高度 {0:.0f}pt 超過單頁可用的 {1}pt，可能排成兩頁；以輸出的頁數為準",
    "Measures {0}–{1}, beats: {2}": "小節 {0}–{1}　拍數 {2}",
    "(no barline in this row)": "（這一列沒有小節線）",
    "  Row {0} | Cells: {1:.0f} | {2}": "  第 {0} 列：{1:.0f} 格　{2}",
    "The key field has no time signature (e.g. 4/4). Beats per measure could not be checked.":
        "key 欄沒有拍號（例如 4/4），無法核對每小節拍數",
    "  Pickup in beats: first measure {0}, last measure {1}.": "  弱起：第 1 小節 {0} 拍，最後一小節 {1} 拍",
    ("  Measures marked ~ continue on the next row. All {} split measures have the expected total "
     "beats."):
        "  標 ~ 的是行尾與下一列行首分寫的同一小節，共 {} 處，合計都滿拍",
    ("Rows: {0}. Widest row (cells): {1:.0f}. At {2:g} pt, width is {3:.0f}/{4} pt and estimated "
     "height is {5:.0f}/{6} pt. Maximum font size for one page is about {7:g} pt."):
        "版面：{0} 列，最寬 {1:.0f} 格；字級 {2:g}pt 用掉寬 {3:.0f}/{4}pt、高約 {5:.0f}/{6}pt；單頁字級上限約 {7:g}pt",
    "Problem": "問題",
    "Note": "提醒",
    "No problems found with beats, slurs, or layout.": "拍數、連線、版面都沒有發現問題",
    "Could not remove the chords on page {} individually. The original chords were covered with white.":
        "第 {} 頁的和弦無法單獨移除，改以白底覆蓋原和弦",
    "Unrecognized chord: {}": "無法辨識的和弦：{}",
    "Detected {0} chord rows, but the data file specifies {1}.": "偵測到 {0} 個和弦列，資料檔有 {1} 列",
    "On page {0}, {1} still overlaps the next chord at the minimum size.": "第 {0} 頁 {1} 已縮到下限仍與下一和弦重疊",
    "Invalid page selection: {}": "無效頁碼：{}",
    "{} must be a JSON object keyed by hymn number or page.": "{} 應為以首數或頁碼為鍵的 JSON 物件",
    "No chord replacements found. Use --data to specify a JSON file with chord rows.":
        "找不到替換項目，請以 --data 指定含有和弦列的 JSON",
    "{} is missing the rows array.": "{} 缺少 rows 陣列",
    "Each chord in {} must be a pair [x coordinate, chord name].": "{} 的每個和弦須為 [水平座標, 和弦名]",
    "fontSize in {} must be positive.": "{} 的 fontSize 必須是正數",
    "Chord font size must be greater than zero.": "和弦字級必須大於零",
    "Choose an output path different from the source.": "請將輸出存到與來源不同的位置",
    "No replacement entry for {} in the JSON file.": "JSON 沒有 {} 的替換項目",
    "Enter a positive integer.": "請輸入正整數",
    ("Manage local scores, transpose chords, and typeset numbered notation. Run without a command to "
     "browse your library."):
        "整理本機樂譜、轉調及排版簡譜。直接執行可開啟選曲介面。",
    "command": "指令",
    "Open the interactive score browser": "開啟互動選曲選單",
    "List PDFs in the score library": "列出樂譜資料夾的 PDF",
    "Find scores by hymn number, bookmark, or page": "按首數、書籤或頁碼查詢",
    "Export selected pages in the specified order": "依指定順序匯出選頁",
    "Transpose chords in a PDF": "將 PDF 的和弦轉調",
    "PDF or score folder (defaults to the last folder used or the current directory)":
        "PDF 或樂譜資料夾（預設為上次指定的資料夾或目前目錄）",
    "Book title, short name, or part of a filename": "書名、簡稱或檔名關鍵字",
    "Hymn number or range, page (e.g. p2-4), bookmark text, or * for the entire PDF":
        "首數、首數範圍、p頁碼、書籤關鍵字或 *（全檔）",
    "Output folder": "輸出資料夾",
    "Output filename without an extension": "輸出檔名，不含副檔名",
    "Source key, e.g. C": "來源調性，如 C",
    "Target key, e.g. Bb": "目標調性，如 Bb",
    "Vector PDF (default), raster PDF, or one PNG per page": "向量 PDF（預設）、點陣 PDF 或逐頁 PNG",
    "Chord font name in the source PDF": "來源 PDF 的和弦字型名稱",
    "Source chord font size in points (default: 18)": "來源和弦字級，預設 18 pt",
    "Output font name, or a font file path for vector output": "寫入字型名稱，向量輸出也可用字型檔路徑",
    "Resolution in DPI for raster output (default: 600)": "點陣輸出解析度，預設 600",
    "Inspect chord positions or replace chords using a JSON file": "查看座標或依自備 JSON 替換和弦",
    "PDF containing text-based chords": "含文字和弦的 PDF",
    "Chord replacement JSON (defaults to the jazz/ folder beside the PDF)": "替換和弦 JSON，預設讀取 PDF 旁的 jazz/ 資料夾",
    "List chord and note positions for a hymn number or page (e.g. p2)": "列出指定首數或 p頁碼的和弦與音符座標",
    "Apply only the specified JSON entries": "只套用指定的 JSON 項目",
    "Output PDF path": "輸出 PDF 路徑",
    "Source chord font name": "來源和弦字型名稱",
    "Source chord font size": "來源和弦字級",
    "Output font name or file": "寫入字型名稱或檔案",
    "Typeset numbered notation on A4 using a local X-VACLE font": "使用本機 X-VACLE 字型排版 A4 簡譜",
    ("Get the font and key chart from https://github.com/xPanZuo/x-Vacle and specify the font with "
     "--font /path/to/XVACLE-Regular.ttf."):
        "字型與鍵位表請至 https://github.com/xPanZuo/x-Vacle 取得，並以 --font /路徑/XVACLE-Regular.ttf 指定。",
    "UTF-8 numbered notation text file": "UTF-8 簡譜文字檔",
    "Save a PNG preview of the first page": "另存第一頁預覽 PNG",
    "Path to your copy of XVACLE-Regular.ttf": "自行取得的 XVACLE-Regular.ttf 路徑",
    "Chord font file (TTF or OTF)": "和弦字型檔（TTF 或 OTF）",
    "Check beats, slurs, and layout in a numbered notation file": "檢查簡譜文字的拍數、連線與版面",
    "Slice a score into enlarged images": "把原譜切成可放大閱讀的圖塊",
    "Compare the original and typeset scores row by row": "逐列比對原譜與排版成品",
    "Original score (PDF or image)": "原譜 PDF 或圖片",
    "Page of the source PDF, starting at 1": "原譜 PDF 的頁碼，從 1 開始",
    "Output folder for images": "圖片輸出目錄",
    "Number of horizontal segments per row": "每列橫切的段數",
    "Number of rows of music in the original score": "原譜的樂譜列數",
    "Export only the specified row or band": "只輸出指定列或橫帶",
    "Number of horizontal bands": "橫帶數",
    "Resolution in DPI for PDF rasterization": "PDF 轉圖片的解析度",
    "Numbered notation text file used to typeset the score": "排版時使用的簡譜文字檔",
    "Typeset PDF (defaults to the notation file with a .pdf extension)": "成品 PDF，預設與簡譜文字檔同名",
    "The interactive menu requires a terminal. For batch use, run hymnstool find or hymnstool export.":
        "互動選單需要終端機。批次操作請用 hymnstool find 或 hymnstool export。",
    "No matching PDF found: {}": "找不到符合的 PDF：{}",
    "Multiple PDFs found. Use -b to choose a book or specify a single PDF.":
        "找到多份 PDF，請以 -b 指定書名或傳入單一 PDF 路徑",
    "Multiple hymns match. Narrow your search or choose a hymn number:\n": "符合多首，請縮小關鍵字或以首數選取：\n",
    "Missing {0}. Run python -m pip install 'hymnstool[{1}]'\n":
        "缺少 {0}，請執行 python -m pip install 'hymnstool[{1}]'\n",
    "The number of horizontal segments exceeds the image width.": "橫切段數超過圖片寬度",
    "Could not find the source file or typeset PDF: {0}, {1}. Run hymnstool render first.":
        "找不到來源檔或成品 PDF：{0}、{1}（先用 hymnstool render 輸出）",
    "{0} is older than {1}. Render the score again before comparing.": "提醒：{0} 比 {1} 舊，比對的可能不是最新內容；請先重新輸出",
    ("Could not identify {} rows in the original score. Only the typeset rows will be exported. Use "
     "hymnstool slice to inspect the original."):
        "原譜找不出剛好 {} 列（來源檔的列數）；只輸出成品各列，原譜請用 hymnstool slice 的放大圖對照",
    "Unrecognized key: {}": "無法辨識的調性：{}",
    "{}-selection-{}": "{}-選曲{}筆",
    "hymn-{}": "第{}首",
    "No pages selected.": "尚未選取頁面",
    "Enter a filename and specify the folder separately.": "請輸入檔名，資料夾請另外指定",
    "Converting a PDF to an image requires pdftoppm (Poppler), mutool, Ghostscript, or PyMuPDF.":
        "把 PDF 轉成圖片需要 pdftoppm（Poppler）、mutool、Ghostscript 或 PyMuPDF 其中之一",
    "Font file specified by {0} does not exist: {1}": "{0} 指定的字型檔不存在：{1}",
    "{0} requires a single font file (.ttf or .otf): {1}": "{0} 需要單一字型檔（.ttf 或 .otf）：{1}",
    ("Could not find {0}. Get the font from {1}, then run hymnstool render score.txt --font "
     "/path/to/{0}."):
        "找不到 {0}。請從 {1} 取得字型，再以 hymnstool render 來源檔.txt --font /路徑/{0} 指定。",
    ("Sarasa Term TC was not found. Chords will use the system monospace font. Use --chord-font to "
     "specify a font file."):
        "未找到 Sarasa Term TC，和弦將使用系統等寬字型；可用 --chord-font 指定字型檔",
    ("DFKai-SB was not found. A fallback font will be used for titles and lyrics, which may change the "
     "layout."):
        "提醒：系統找不到標楷體（DFKai-SB），歌名與歌詞會以替代字型顯示，版面將與既有的譜不同",
    ("Typesetting requires Chrome, Chromium, or WeasyPrint. Use CHROME_PATH to specify the browser "
     "executable."):
        "排版需要 Chrome、Chromium 或 WeasyPrint，可用 CHROME_PATH 指定瀏覽器執行檔",
    "Use different paths for the source, PDF, and preview image.": "來源、PDF 與預覽圖須使用不同的路徑",
    "No preview PNG was generated.": "沒有產生預覽 PNG",
    "Saved {0} (pages: {1})": "已輸出 {0}（{1} 頁）",
    "Embedded fonts: ": "內嵌字型：",
    ("The score spans more than one page. Reduce size or adjust the line breaks. The preview shows only "
     "the first page."):
        "提醒：內容超過一頁；請縮小 size 或調整分行，預覽圖只涵蓋第一頁",
    "Preview: {}": "預覽圖 {}",
    "The source must contain a title field and at least one row of music after ---.":
        "來源檔需有 title 欄位，且 --- 之後至少一列樂譜",
    "size must be a finite number greater than zero.": "size 必須是大於零的有限數值",
    "File not found: {}": "找不到檔案：{}",
    "The output would overwrite the source image at {}. Choose another output folder.":
        "輸出會覆蓋原圖：{}，請指定其他輸出目錄",
    ("Could not identify {} rows. Check the row count, image alignment, and row spacing. Using "
     "horizontal bands."):
        "找不出剛好 {} 列樂譜（列數不對、照片歪斜或列距不規則），改切橫帶",
    "The number of bands exceeds the image height.": "橫帶數超過圖片高度",
    "Rows or bands available in this image: {}.": "圖中只有 {} 列或橫帶",
    "Transposing requires PyMuPDF. Install hymnstool[transpose].": "轉調需要 PyMuPDF，請安裝 hymnstool[transpose]",
    "Font size and DPI must be greater than zero.": "字級與 DPI 必須大於零",
    "Raster transposition requires Pillow. Install hymnstool[transpose].":
        "點陣轉調需要 Pillow，請安裝 hymnstool[transpose]",
    "Unknown output format: {}": "未知的輸出格式：{}",
    "No chords were found to replace. Check the source and target keys, chord font, and font size.":
        "未偵測到需要替換的和弦，請核對來源調、目標調、和弦字型與字級。",
    "{}/{}  ↑↓ Move  Enter Select  0 Back": "{}/{}  ↑↓ 選  Enter  0 返回",
    "Enter Confirm  Esc Back  Ctrl+U Clear": "Enter 確定  Esc 返回  Ctrl+U 清除",
    "↑↓ Scroll  Enter Continue  Esc Back": "↑↓ 捲動  Enter 繼續  Esc 返回",
    "Could not complete the operation": "操作未完成",
    "Hymn number, title, p2-4, or * (all)": "首數、歌名、p頁碼；* 表示全檔",
    "Choose a hymn": "選擇歌名",
    "Source key": "來源調",
    "e.g. C, F#, Bb": "例如 C、F#、Bb",
    "Target key": "目標調",
    "e.g. G, Eb, A#": "例如 G、Eb、A#",
    "Transposition format": "轉調格式",
    "Vector PDF": "向量 PDF",
    "One PNG per page": "逐頁 PNG",
    "Raster PDF": "點陣 PDF",
    "Font and resolution": "字型與解析度",
    "Use defaults": "使用預設",
    "Change settings": "調整設定",
    "Source chord font": "來源和弦字型",
    "Output font": "寫入字型",
    "Vector PDF also accepts a font path.": "向量可填字型檔路徑",
    "Resolution (DPI)": "解析度 DPI",
    "  Bookmark points to page {}. Using the pages from the hymn index.": "  書籤指向第 {} 頁，依首數索引取頁",
    "  Using the first bookmarked page. For a page range, enter e.g. p2-4.": "  取書籤起始頁；多頁可用 p起頁-迄頁",
    "{} | Pages selected: {}": "{}｜{} 頁",
    "Selection actions": "選曲操作",
    "Export PDF": "匯出 PDF",
    "Transpose and export": "轉調後匯出",
    "Add to selection": "繼續加選",
    "Remove last selection": "移除最後一筆",
    "Back to library": "返回書目",
    "Output filename": "輸出檔名",
    "The file extension is added automatically.": "副檔名會依格式加入",
    "Enter an output folder.": "請輸入輸出資料夾",
    "Processing score…": "正在處理樂譜…",
    "Exported files": "已匯出",
    "Individual scores ({})": "其他詩歌（{}）",
    "Hymn library": "詩歌書目",
    "Choose score folder": "指定樂譜資料夾",
    "Exit": "離開",
    "Individual scores": "其他詩歌",
    "Filename keyword (Enter lists all)": "輸入檔名關鍵字，直接 Enter 列出全部",
    "No matching scores.": "沒有符合的單曲",
    "Choose a score": "選擇單曲",
    "Chords on page {} overlap other characters. The original chords were covered with white.":
        "第 {} 頁的和弦與其他字元重疊，改以白底覆蓋原和弦",
    "Could not load output font {0}: {1}": "無法載入寫入用字型 {0}：{1}",
    "Interface language (default: Traditional Chinese)": "介面語言（預設為繁體中文；English: --lang en）",
    "Entire PDF": "全檔",
    "entire-file": "全檔",
    "{} | Page {}": "{}｜第 {} 頁",
    "{} | Pages {}–{}": "{}｜第 {}–{} 頁",
    "(no key)": "（無調號）",
    "{}  {}": "{}　{}",
    "{}: {}": "{}：{}",
    ", ": "、",
}
