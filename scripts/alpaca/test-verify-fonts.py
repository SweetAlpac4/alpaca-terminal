"""Test that extra fonts fail verification even when the ELF is otherwise valid."""
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from verify_fonts import font_hashes, verify_font_payload


class FontPayloadTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.inventory = root / "embedded-fonts.sha256"
        self.prefix = root / "app"
        self.binary = self.prefix / "bin/alpaca-terminal"
        self.binary.parent.mkdir(parents=True)
        fixture = Path(__file__).resolve().parents[2] / "src/font/res/AlpyTestSymbols.ttf"
        self.font = fixture.read_bytes()
        self.binary.write_bytes(b"\x7fELF" + self.font)
        digest, = font_hashes(self.binary)
        # The SFNT span excludes any trailing alignment bytes.
        self.assertIn(digest, {hashlib.sha256(self.font[:len(self.font) - n]).hexdigest()
                               for n in range(4)})
        self.inventory.write_text(f"{digest}  Synthetic test face\n")

    def test_exact_inventory(self):
        verify_font_payload(self.prefix, self.inventory)

    def test_extra_embedded_font(self):
        self.binary.write_bytes(self.binary.read_bytes() + self.font)
        with self.assertRaisesRegex(ValueError, "embedded font inventory changed"):
            verify_font_payload(self.prefix, self.inventory)

    def test_changed_font(self):
        self.inventory.write_text(f"{'0' * 64}  Hypothetical approved face\n")
        with self.assertRaisesRegex(ValueError, "embedded font inventory changed"):
            verify_font_payload(self.prefix, self.inventory)

    def test_stray_font_file_in_notices(self):
        fixtures = self.prefix / "NOTICES/z2d-source/src/internal/test-fonts"
        fixtures.mkdir(parents=True)
        (fixtures / "unexpected.ttc").touch()
        with self.assertRaisesRegex(ValueError, "unexpected standalone font"):
            verify_font_payload(self.prefix, self.inventory)

    def test_renamed_font_file(self):
        (self.prefix / "unexpected.dat").write_bytes(self.font)
        with self.assertRaisesRegex(ValueError, "unexpected standalone font"):
            verify_font_payload(self.prefix, self.inventory)


if __name__ == "__main__":
    unittest.main()
