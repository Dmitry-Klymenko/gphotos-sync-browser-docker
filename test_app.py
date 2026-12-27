import contextlib
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch, Mock

import app


class Runner(unittest.TestCase):
    @patch.dict(os.environ, {"SYNC_MAX_RETRIES": "2", "WORKER_COUNT": "3", "SYNC_RETRY_BACKOFF": "1"})
    @patch("app.time.sleep")
    @patch("app.subprocess.run")
    def test_failure(self, run, sleep):
        run.side_effect = [Mock(returncode=7), Mock(returncode=12)]
        self.assertEqual(app.download("a b", "profile"), 12)
        sleep.assert_called_once_with(1)
        self.assertIn("a b", run.call_args.args[0])

    @patch("app.time.sleep")
    @patch("app.subprocess.run")
    def test_recovery(self, run, sleep):
        run.side_effect = [Mock(returncode=7), Mock(returncode=0)]
        self.assertEqual(app.download("raw", "profile"), 0)
        self.assertEqual(run.call_count, 2)

    @patch.dict(os.environ, {"SYNC_MAX_RETRIES": "0"})
    def test_invalid_attempts(self):
        with self.assertRaises(ValueError):
            app.download("raw", "profile")

    def test_mount_required(self):
        with self.assertRaises(ValueError):
            app.sync(Path.cwd(), Path.cwd())

    @patch("app.os.link", side_effect=PermissionError)
    @patch("app.child", return_value=Path.cwd())
    @patch("app.directory", return_value=Path.cwd())
    @patch("app.subprocess.run", return_value=Mock(returncode=2))
    def test_real_errors_propagate(self, run, directory, child, link):
        with self.assertRaises(PermissionError):
            app.organise(Path.cwd(), Path(__file__))
        link.assert_called_once()


class Storage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.raw = app.child(self.root, app.RAW)

    def test_links(self):
        files = [app.child(self.raw, n) / "a b.avi" for n in ("one", "two")]
        for path in files:
            path.write_bytes(b"sample")
            os.utime(path, (1705320000, 1705320000))
        first, second = [app.organise(self.root, p) for p in files]
        self.assertEqual(first, self.root / "photos/2024/01/a b.avi")
        self.assertEqual(second.name, "a b (2).avi")
        self.assertTrue(first.samefile(files[0]))
        self.assertEqual(app.organise(self.root, files[1]), second)
        files[0].unlink()
        with contextlib.redirect_stdout(io.StringIO()) as out:
            app.audit(self.root)
        self.assertIn(first.name, out.getvalue())
        self.assertNotIn(second.name, out.getvalue())
        self.assertTrue(first.exists())

    def test_boundary(self):
        outside = self.root / "other.avi"
        outside.touch()
        with self.assertRaises(ValueError):
            app.organise(self.root, outside)
        (self.root / "photos").symlink_to(self.raw.resolve())
        inside = self.raw / "image.avi"
        inside.touch()
        with self.assertRaises(ValueError):
            app.organise(self.root, inside)

    def test_exif(self):
        import base64
        path = self.raw / "pixel.png"
        path.write_bytes(base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="))
        os.utime(path, (1705320000, 1705320000))
        linked = app.organise(self.root, path)
        self.assertTrue(linked.samefile(path))
        self.assertEqual(int(path.stat().st_mtime), 1705320000)
        self.assertIn(b"2024:01:15", subprocess.check_output(["exiftool", "-s3", "-DateTimeOriginal", str(path)]))


if __name__ == "__main__":
    unittest.main()
