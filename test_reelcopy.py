import io
import json
import os
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import reelcopy as rc


class CopyTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src, self.dst = Path(tmp.name) / "card", Path(tmp.name) / "ssd"
        self.src.mkdir()
        self.dst.mkdir()
        self.a, self.b = self.src / "clip.mov", self.dst / "clip.mov"
        self.a.write_bytes(b"abcd")
        self.b.write_bytes(b"abcd")

    def run_cli(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = rc.main([str(self.src), str(self.dst), "--json", *args])
        return code, json.loads(buf.getvalue())

    def test_display_missing_unicode(self):
        name = "雪山 01.MOV"
        (self.src / name).touch()
        out = io.StringIO()
        with redirect_stdout(out):
            code = rc.main([str(self.src), str(self.dst)])
        self.assertEqual(code, 1)
        self.assertIn(repr(name), out.getvalue())
        self.assertIn(name, self.run_cli()[1]["missing"])

    def test_display_controls(self):
        self.assertEqual(rc.display("雪\n山", io.StringIO()), r"'雪\n山'")

    def test_display_legacy_encoding(self):
        stream = io.TextIOWrapper(io.BytesIO(), encoding="ascii")
        self.assertEqual(rc.display("雪山", stream), ascii("雪山"))

    def test_identical_across_chunks(self):
        with patch.object(rc, "CHUNK", 2):
            code, result = self.run_cli()
        self.assertEqual((code, result["matched_bytes"]), (0, 4))

    def test_same_size_corruption(self):
        self.b.write_bytes(b"abce")
        code, result = self.run_cli()
        self.assertEqual(code, 1)
        self.assertEqual(result["changed"], [{"path": "clip.mov", "reason": "sha256"}])
        self.assertEqual(self.b.read_bytes(), b"abce")

    def test_size(self):
        self.b.write_bytes(b"abc")
        self.assertEqual(self.run_cli()[1]["changed"][0]["reason"], "size")

    def test_missing(self):
        self.b.unlink()
        code, result = self.run_cli()
        self.assertEqual((code, result["missing"]), (1, ["clip.mov"]))
        self.assertFalse(self.b.exists())

    def test_extra(self):
        (self.dst / ".extra").touch()
        self.assertEqual(self.run_cli()[0], 0)
        self.assertEqual(self.run_cli("--exact")[0], 1)

    def test_nested_unicode_and_empty_file(self):
        for root in (self.src, self.dst):
            (root / "雪 山").mkdir()
            (root / "雪 山" / "clip.mov").touch()
        self.assertEqual(self.run_cli()[1]["matched"], 2)

    def test_empty_source(self):
        self.a.unlink()
        self.assertEqual(self.run_cli()[0], 2)

    def test_overlap(self):
        with self.assertRaises(ValueError):
            rc.verify(self.src, self.src)
        with self.assertRaises(ValueError):
            rc.verify(self.src, self.src.parent)

    def test_symlink(self):
        try:
            (self.dst / "link").symlink_to(self.src, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        self.assertEqual(self.run_cli()[0], 2)

    def test_shared_file(self):
        self.b.unlink()
        os.link(self.a, self.b)
        self.assertEqual(self.run_cli()[0], 2)

    def test_read_error(self):
        with patch.object(rc, "digest", side_effect=PermissionError("denied")):
            self.assertEqual(self.run_cli()[0], 2)

    def test_change_during_scan(self):
        original = rc.digest

        def change(path, info):
            (self.src / "late.wav").touch()
            return original(path, info)

        with patch.object(rc, "digest", change):
            self.assertEqual(self.run_cli()[0], 2)

    def test_missing_directory(self):
        self.b.unlink()
        self.dst.rmdir()
        self.assertEqual(self.run_cli()[0], 2)


if __name__ == "__main__":
    unittest.main()
