"""Regression tests for the staged application file manifest."""
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory
import unittest


verify_file_manifest = runpy.run_path(
    str(Path(__file__).with_name("check-package.py"))
)["verify_file_manifest"]


class FileManifestTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.prefix = Path(directory.name)
        (self.prefix / "NOTICES").mkdir()
        (self.prefix / "bin").mkdir()
        (self.prefix / "NOTICES/.font notice").write_text("Font notice\n")
        self.executable = self.prefix / "bin/alpaca-terminal"
        self.executable.write_bytes(b"application")
        (self.prefix / "bin/alpy").symlink_to("alpaca-terminal")
        self.manifest = self.prefix / "FILES.sha256"
        self.rows = subprocess.check_output(
            ["sha256sum", "./NOTICES/.font notice", "./bin/alpaca-terminal"], cwd=self.prefix
        ).splitlines(keepends=True)
        self.manifest.write_bytes(b"".join(self.rows))

    def assert_mismatch(self):
        with self.assertRaisesRegex(ValueError, r"FILES\.sha256 does not match"):
            verify_file_manifest(self.prefix)

    def test_complete_tree(self):
        verify_file_manifest(self.prefix)

    def test_omitted_notice(self):
        self.manifest.write_bytes(self.rows[1])
        self.assert_mismatch()

    def test_unlisted_file(self):
        (self.prefix / "NOTICES/extra").touch()
        self.assert_mismatch()

    def test_duplicate_row(self):
        self.manifest.write_bytes(b"".join([*self.rows, self.rows[-1]]))
        self.assert_mismatch()

    def test_unsorted_rows(self):
        self.manifest.write_bytes(b"".join(reversed(self.rows)))
        self.assert_mismatch()

    def test_changed_file(self):
        self.executable.write_bytes(b"changed")
        self.assert_mismatch()


if __name__ == "__main__":
    unittest.main()
