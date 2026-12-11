# hymnstool

用終端選單或命令列整理自己的樂譜。介面預設為繁體中文，也支援英文。可以按首數或書籤找到 PDF 頁面、合併選頁、轉換和弦，也可以把自己輸入的數字簡譜排成 A4 PDF。

本套件以 MIT 授權提供工具程式。樂譜 PDF、歌詞、旋律、逐曲和弦資料與字型皆由使用者另備。內建書目只記錄檔名、簡稱及首數對應的頁碼。

## English quick start

Version 0.2.0 adds English menus, command help, search results, and diagnostics. Install or upgrade with Python 3.10 or later, then open the folder containing your score PDFs.

```sh
python -m pip install --upgrade hymnstool
hymnstool --lang en browse ~/Scores
hymnstool --lang en find ~/Scores/practice.pdf -q p2-4
```

Replace `practice.pdf` with your filename. Run `hymnstool --lang en --help` for the command list. You can also select **English** in the library menu. The language applies only to the current session. Running `hymnstool` on its own starts in Traditional Chinese.

## 安裝與開始使用

需要 Python 3.10 以上。從 PyPI 安裝或升級後，即可開啟樂譜資料夾。

```sh
python -m pip install --upgrade hymnstool
hymnstool browse ~/Scores
```

要啟用和弦編輯及轉調，可執行 `python -m pip install --upgrade 'hymnstool[transpose]'`。只需要切圖、比對圖片時可選 `[images]`。從原始碼安裝時，在專案目錄執行 `python -m pip install .` 或 `python -m pip install '.[transpose]'`。若 Termux 無法安裝 PyMuPDF，仍可在基本安裝中選曲與合併 PDF。

直接執行 `hymnstool` 會開啟選曲選單。第一次從目前目錄尋找 PDF，也會列出「其他詩歌」子目錄中的單曲。用方向鍵或數字選書，輸入首數或頁碼後，可預覽頁面、加選、移除，或轉調後匯出。按 0 或 Esc 返回。指定過的資料夾會記在 `~/.config/hymnstool/config.json`（支援 `XDG_CONFIG_HOME`）。可用 `python -m hymnstool` 啟動相同工具。

0.2.0 新增英文介面。在書目選單選「English」可切換成英文，選「繁體中文」可切回。命令列也可指定語言，例如 `hymnstool --lang en find ~/Scores/練習冊.pdf -q p2`。語言選擇只在本次執行生效。

## 查找與匯出

```sh
hymnstool list ~/Scores
hymnstool find ~/Scores/練習冊.pdf -q p2-4
hymnstool export ~/Scores/練習冊.pdf -q p4 p2-3 p4 -o ./output --name 練習選頁
```

此例輸出的頁序是 4、2、3、4。頁碼從 1 開始；選整份用 `-q '*'`。數字首數（如 `12-15`、`附3`、`53e`）依內建頁碼索引或 PDF 的數字書籤查找。用書籤標題的一部分查詢時，`find` 會列出所有符合項目。只有書籤的曲目會取書籤起始頁，多頁請明列頁碼。多份 PDF 放在同一資料夾時，可用 `-b` 指定檔名或書名簡稱；例如自備對應版本的 `db-詩歌本.pdf` 後可執行 `hymnstool find ~/Scores -b 大本 -q 128 附3`。

`export` 和 `transpose` 預設寫入 `~/Download/hymnstool-export/`；同名檔已存在時會提示更換檔名。

## 轉調與替換和弦

```sh
hymnstool transpose 練習冊.pdf --from-key C --to-key Bb -o ./output
hymnstool transpose 練習冊.pdf -q p2 --from-key C --to-key D --format png --dpi 150 -o ./output
hymnstool chords 練習冊.pdf --dump p2 --font Helvetica
hymnstool chords 練習冊.pdf --data 替換.json --only p2 --font Helvetica -o 改編.pdf
```

轉調以 PDF 文字層辨識和弦，適用於有文字和弦的 PDF。請用 `--font`、`--font-size` 指定與來源相符的字型名稱和字級，預設為 TimesNewRomanPSMT、18 pt。輸出格式 `vector` 是向量 PDF，`pdf` 是點陣 PDF，`png` 會逐頁輸出。`--dpi` 控制點陣輸出的解析度。

`chords --dump` 列出有色和弦列的水平座標。自行建立的 JSON 以首數或實體頁碼為鍵，`rows` 依頁面由上到下排列；每一列包含若干組 `[水平座標, 和弦名]`。下例適用於第 2 頁正好有一列可辨識和弦的 PDF：

```json
{"p2": {"rows": [[[100, "Dm7"], [180, "G/B"]]]}}
```

省略 `--data` 時，程式會讀取來源 PDF 旁的 `jazz/<檔名去除副檔名>.json`，再按檔名順序套用同名子目錄中的 JSON。

## 使用 X-VACLE 排版

1. 從作者的 GitHub 取得 `XVACLE-Regular.ttf`，存到自己的字型目錄。從 Releases 下載壓縮檔時，先解壓縮。音符、時值和連線的按鍵可查官方鍵位表。[X-Vacle 專案](https://github.com/xPanZuo/x-Vacle) · [官方鍵位表](https://github.com/xPanZuo/x-Vacle/blob/main/xVacle_KeyValue.pdf)
2. 準備 Chrome 或 Chromium，或安裝具有 `weasyprint` 指令的 WeasyPrint。使用非標準位置的 Chrome 時，以環境變數 `CHROME_PATH` 指定執行檔。使用 WeasyPrint 另存預覽時，需要下節列出的任一 PDF 轉圖工具。
3. 把下面的拍點練習存成 UTF-8 文字檔 `練習.txt`。第一個 `---` 之後每行是一列簡譜，每格格式為 `按鍵[:文字][@和弦]`。可加第二個 `---`，將其後文字排在譜的下方。

```text
title: 四拍拍點練習
key: C 4/4
size: 16
---
1:一@C 0 0 0 ?
```

```sh
hymnstool check 練習.txt
hymnstool render 練習.txt --font ~/Fonts/XVACLE-Regular.ttf -o 練習.pdf --preview 練習.png
```

`--font` 讀取本機檔案。省略時會搜尋已安裝的字型和 `$XVACLE_FONT_HOME/x-Vacle/XVACLE-Regular.ttf`（`XVACLE_FONT_HOME` 預設為 `~/gits`）；找不到會顯示取得指引。和弦優先採用本機 Sarasa Term TC，其次是系統等寬字型，也可用 `--chord-font` 指定 TTF 或 OTF。`check` 可獨立執行，會列出小節拍數、連線和版面問題；發現「問題」時回傳結束碼 1，「提醒」供人工核對。

## 切圖與逐列校對

```sh
hymnstool slice 原稿.pdf --page 2 --out ./切圖 --rows 6 --cols 2
hymnstool compare 原稿.pdf 練習.txt --page 2 --pdf 練習.pdf --out ./比對
```

兩個指令皆需 Pillow。原稿可為圖片或 PDF；讀取 PDF 時需 `pdftoppm`（Poppler）、`mutool`、Ghostscript 或 PyMuPDF 其中之一。`slice` 輸出整頁縮圖及分段放大圖。`compare` 將每列原稿置於上方、排版成品置於下方，適用於單頁排版成品。原稿列距不規則時會輸出成品各列，並提示另用切圖核對。每次作業可指定不同的輸出目錄。

## 測試與建置發行檔

```sh
python -m pip install -e .
python -m pip install build twine
python -m build
python -m unittest discover -s tests -v
python -m twine check --strict dist/hymnstool-0.2.0-py3-none-any.whl dist/hymnstool-0.2.0.tar.gz
```

建置會在 `dist/` 產生 wheel 和原始碼封裝。兩者共用 README、MIT 授權及版本資訊。可先將 wheel 安裝到新的虛擬環境，以 `hymnstool --version` 和自備 PDF 驗證安裝。發布時，將上述 `twine check --strict` 改為 `twine upload`，上傳該版的兩個發行檔。[PyPA 發布指南](https://packaging.python.org/en/latest/tutorials/packaging-projects/)
