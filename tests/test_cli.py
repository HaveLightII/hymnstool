import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from pypdf import PdfReader, PdfWriter

from hymnstool import render
from hymnstool.cli import main


class CommandTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.pdf = self.root / "自備.PDF"
        writer = PdfWriter()
        for width in (101, 102, 103):
            writer.add_blank_page(width=width, height=200)
        writer.add_outline_item("001 練習甲", 0)
        writer.add_outline_item("002 練習乙", 2)
        writer.write(self.pdf)

    def invoke(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = main(list(map(str, args)))
            except SystemExit as exc:
                code = exc.code
        return code or 0, out.getvalue(), err.getvalue()

    def test_list_find_and_export(self):
        self.assertIn(str(self.pdf), self.invoke("list", self.root)[1])
        self.assertIn("第 3 頁", self.invoke("find", self.root, "-b", "自備", "-q", "練習乙")[1])
        code, out, err = self.invoke("export", self.pdf, "-q", "2", "p1-2", "2",
                                     "-o", self.root, "--name", "合併")
        self.assertEqual(code, 0, err)
        self.assertEqual([int(p.mediabox.width) for p in PdfReader(out.strip()).pages], [103, 101, 102, 103])

    def test_ambiguous_bookmark_is_previewed(self):
        query = [self.pdf, "-q", "練習"]
        self.assertEqual(self.invoke("find", *query)[1].count("｜"), 2)
        code, _, err = self.invoke("export", *query, "-o", self.root, "--name", "多首")
        self.assertNotEqual(code, 0)
        self.assertIn("符合多首", err)
        self.assertFalse((self.root / "多首.pdf").exists())

    def test_language_applies_to_help_results_and_errors_for_one_invocation(self):
        for args in [("--lang", "en", "--help"), ("find", "--lang=en", "--help")]:
            with self.subTest(args=args):
                code, out, _ = self.invoke(*args)
                self.assertEqual(code, 0)
                self.assertIn("Interface language", out)
                self.assertNotRegex(out, r"[一-鿿]")

        code, out, _ = self.invoke("--lang", "en", "find", self.pdf, "-q", "練習乙")
        self.assertEqual((code, out.strip()), (0, "2 練習乙 | Page 3"))
        code, out, _ = self.invoke("find", self.pdf, "-q", "*", "--lang", "en")
        self.assertEqual((code, out.strip()), (0, "Entire PDF 自備 | Pages 1–3"))
        code, _, err = self.invoke("--lang", "en", "find", self.pdf, "-q", "p4")
        self.assertEqual(code, 1)
        self.assertIn("Page range out of bounds", err)
        self.assertIn("頁碼超出範圍", self.invoke("find", self.pdf, "-q", "p4")[2])

    def test_interactive_language_switch_and_restart(self):
        win = Mock()
        win.getmaxyx.return_value = (24, 80)
        with patch("hymnstool.cli.defaultRoot", return_value=self.root), \
                patch("sys.stdin.isatty", return_value=True), patch("sys.stdout.isatty", return_value=True), \
                patch("curses.wrapper", side_effect=lambda run, *args: run(win, *args)):
            # Switch to English, select page 2, return to the library, then exit.
            win.get_wch.side_effect = ["3", "1", "p", "2", "\n", "\n", "5", "4"]
            self.assertIsNone(main([]))
            shown = [call.args[2] for call in win.addstr.call_args_list]
            self.assertIn("詩歌書目", shown)
            self.assertIn("3 English", shown)
            self.assertIn("Hymn library", shown)
            self.assertIn("p2 | Page 2", shown)

            for args, title, toggle in [((), "詩歌書目", "English"), (("--lang", "en"), "Hymn library", "繁體中文")]:
                with self.subTest(args=args):
                    win.reset_mock()
                    win.get_wch.side_effect = ["3", "4"]
                    self.assertIsNone(main(list(args)))
                    shown = [call.args[2] for call in win.addstr.call_args_list]
                    self.assertEqual(shown[0], title)
                    self.assertIn("3 " + toggle, shown)
                    self.assertIn("詩歌書目", shown)
                    self.assertIn("Hymn library", shown)

    def test_missing_font_gives_upstream_link_without_fetching(self):
        sheet = self.root / "demo.txt"
        sheet.write_text("title: 節拍\nkey: C 2/4\n---\n0 0 ?\n", encoding="utf-8")
        with patch.object(render, "FONT_HOME", self.root), patch.object(render, "installedFonts", return_value=(set(), {})), \
                patch("subprocess.run", side_effect=AssertionError("unexpected external process")):
            code, _, err = self.invoke("render", sheet)
        self.assertNotEqual(code, 0)
        self.assertIn("https://github.com/xPanZuo/x-Vacle", err)
        self.assertIn("--font", err)
        self.assertFalse(sheet.with_suffix(".pdf").exists())
        self.assertFalse((self.root / "x-Vacle").exists())

    def test_check_requires_no_font(self):
        sheet = self.root / "demo.txt"
        sheet.write_text("title: 節拍\nkey: C 2/4\n---\n0 0 ?\n", encoding="utf-8")
        self.assertEqual(self.invoke("check", sheet)[0], 0)
        sheet.write_text("title: 格式測試\n---\n@C\n", encoding="utf-8")
        code, out, _ = self.invoke("check", sheet)
        self.assertEqual(code, 1)
        self.assertIn("沒有按鍵", out)
        code, out, _ = self.invoke("--lang", "en", "check", sheet)
        self.assertEqual(code, 1)
        self.assertIn("Problem: Row 1, cell 1", out)
        self.assertIn("has no notation keys", out)
