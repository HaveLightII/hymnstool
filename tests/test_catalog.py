import tempfile
import unittest
from pathlib import Path

from pypdf import PdfReader, PdfWriter

from hymnstool.catalog import Catalog, discover
from hymnstool.output import exportSelection
from hymnstool.music import buildTransposer


class ScoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "新詩.pdf"
        writer = PdfWriter()
        for i in range(90):
            writer.add_blank_page(width=200+i, height=300)
        writer.add_outline_item("001 測試甲", 1)
        writer.add_outline_item("002 測試乙", 2)
        writer.write(str(self.path))
        self.catalog = Catalog(self.path)

    def testBookmarkAndIndex(self):
        pieces, _ = self.catalog.resolve("測試甲")
        self.assertEqual((pieces[0].bookmark, pieces[0].first, pieces[0].last), (2, 3, 3))
        pieces, _ = self.catalog.resolve("53e 2 p2-3")
        self.assertEqual([(p.first, p.last) for p in pieces], [(76, 76), (4, 6), (2, 3)])

    def testRanges(self):
        for query in ("p0", "p91", "p5-3", "3-2", "1000", "1-999999999"):
            with self.subTest(query=query), self.assertRaises(ValueError):
                self.catalog.resolve(query)
        pieces, _ = self.catalog.resolve("1-2")
        self.assertEqual([p.label for p in pieces], ["1", "2"])

    def testOrderAndCollision(self):
        pieces, _ = self.catalog.resolve("2 p2 1")
        files, _ = exportSelection(self.path, pieces, self.root, "聚會")
        reader = PdfReader(str(files[0]))
        self.assertEqual([int(p.mediabox.width) for p in reader.pages], [203, 204, 205, 201, 202])
        previous = files[0].read_bytes()
        with self.assertRaises(FileExistsError):
            exportSelection(self.path, pieces, self.root, "聚會")
        self.assertEqual(files[0].read_bytes(), previous)

    def testSingleScores(self):
        singleDir = self.root / "其他詩歌"
        singleDir.mkdir()
        song = singleDir / "單曲.PDF"
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=300)
        writer.write(str(song))
        books, singles = discover(self.root)
        self.assertEqual((books, singles), ([self.path], [song]))
        selected, _ = Catalog(song).resolve("*")
        self.assertEqual((selected[0].first, selected[0].last), (1, 1))

    def testKeySpelling(self):
        self.assertEqual(buildTransposer("C", "Bb")("F"), "Eb")
        self.assertEqual(buildTransposer("C", "A#")("F"), "D#")
