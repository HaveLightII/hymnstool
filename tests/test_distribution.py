"""Audit the built archives. Run after python -m build."""
import tarfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from hymnstool import __version__


ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
STEM = f"hymnstool-{__version__}"
MODULES = {p.name for p in (ROOT / "src" / "hymnstool").glob("*.py")}


@unittest.skipUnless(DIST.is_dir(), "建置發行檔後可執行封裝內容檢查")
class DistributionTests(unittest.TestCase):
    def test_wheel_payload(self):
        info = f"{STEM}.dist-info/"
        metadata = {"METADATA", "RECORD", "WHEEL", "entry_points.txt", "licenses/LICENSE", "top_level.txt"}
        allowed = {info + name for name in metadata} | {"hymnstool/" + name for name in MODULES}
        with ZipFile(DIST / f"{STEM}-py3-none-any.whl") as archive:
            files = {f.filename for f in archive.infolist() if not f.is_dir()}
            self.assertEqual(files, allowed)
            self.assertEqual(archive.read(info + "licenses/LICENSE"), (ROOT / "LICENSE").read_bytes())

    def test_source_payload(self):
        allowed = {"LICENSE", "README.md", "MANIFEST.in", "pyproject.toml", "setup.cfg", "PKG-INFO"}
        allowed.update("src/hymnstool/" + name for name in MODULES)
        allowed.update(str(p.relative_to(ROOT).as_posix()) for p in (ROOT / "tests").glob("*.py"))
        egg_info = {"PKG-INFO", "SOURCES.txt", "dependency_links.txt", "entry_points.txt", "requires.txt", "top_level.txt"}
        allowed.update("src/hymnstool.egg-info/" + name for name in egg_info)
        with tarfile.open(DIST / f"{STEM}.tar.gz") as archive:
            files = {Path(f.name).relative_to(STEM).as_posix() for f in archive if not f.isdir()}
        self.assertFalse(files - allowed, files - allowed)
        self.assertTrue({"LICENSE", "README.md", "pyproject.toml"} <= files)
        self.assertTrue({"src/hymnstool/" + name for name in MODULES} <= files)
