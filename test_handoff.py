"""The receiver can verify unmodified source without a remote or Git checkout."""

import io
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from check_handoff import committed, extracted, verify


class SourceTransfer(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "web"
        self.folder.mkdir()
        self.script = self.root / "app.py"
        self.files = {self.script: b"test\n", self.folder / "guide.zip": b"\0\xff\x00"}
        for path, data in self.files.items():
            path.write_bytes(data)
        raw = io.BytesIO()
        with tarfile.open(fileobj=raw, mode="w") as tree:
            for path in reversed(self.files):
                tree.add(path, arcname=path.relative_to(self.root))
        with mock.patch(
            "check_handoff.subprocess.run",
            return_value=subprocess.CompletedProcess([], 0, raw.getvalue()),
        ):
            self.expected, count = committed(self.root, "a" * 40)
            self.assertEqual(count, 2)

    def test_receiver_ignores_zip_container_and_order(self):
        with mock.patch("check_handoff.subprocess.run", side_effect=AssertionError):
            self.assertEqual(verify(self.root, self.expected), (self.expected, 2))

    def test_same_length_edit_rename_missing_extra_line_endings(self):
        for new in [b"lest\n", b"test\r\n"]:
            self.script.write_bytes(new)
            with self.assertRaisesRegex(ValueError, "Source mismatch"):
                verify(self.root, self.expected)
        self.script.write_bytes(self.files[self.script])
        self.script.rename(self.folder / "app.py")
        with self.assertRaisesRegex(ValueError, "Source mismatch"):
            verify(self.root, self.expected)
        self.script.write_bytes(self.files[self.script])
        with self.assertRaisesRegex(ValueError, "Source mismatch"):
            verify(self.root, self.expected)
        self.script.unlink()
        (self.folder / "app.py").unlink()
        with self.assertRaisesRegex(ValueError, "Source mismatch"):
            verify(self.root, self.expected)

    def test_no_symbolic_links(self):
        try:
            (self.folder / "link").symlink_to(self.script)
        except OSError:
            self.skipTest("Host does not support unprivileged symlinks")
        with self.assertRaisesRegex(ValueError, "Links"):
            extracted(self.root)

    def test_both_directions_require_full_digests(self):
        for wrong in ("", "HEAD", "a" * 39, "-@" * 20):
            with self.assertRaises(ValueError):
                committed(self.root, wrong)
            with self.assertRaises(ValueError):
                verify(self.root, wrong)
