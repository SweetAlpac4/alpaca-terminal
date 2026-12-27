"""Verify the reviewed font payload in a Linux application prefix."""
import argparse
import hashlib
from pathlib import Path
import re
import struct


INVENTORY = Path(__file__).resolve().parents[2] / "docs/licenses/embedded-fonts.sha256"
FONT_SUFFIXES = {".ttf", ".otf", ".ttc", ".otc", ".woff", ".woff2", ".bdf", ".pcf",
                 ".pfa", ".pfb", ".dfont"}
FONT_HEADERS = {b"\x00\x01\x00\x00", b"OTTO", b"ttcf", b"wOFF", b"wOF2", b"\x01fcp"}


def font_hashes(binary):
    """Inventory uncompressed standalone SFNT files, independent of ELF offsets."""
    data = binary.read_bytes()
    found = []
    for match in re.finditer(b"\x00\x01\x00\x00|OTTO", data):
        start = match.start()
        base = start + 12
        if base > len(data):
            continue
        count, search, selector, shift = struct.unpack_from(">4H", data, start + 4)
        if not 5 <= count <= 4095 or selector != count.bit_length() - 1:
            continue
        end = base + count * 16
        if end > len(data) or search != 16 << selector or shift != count * 16 - search:
            continue
        tables = {tag: offset + size for tag, _, offset, size in
                  struct.iter_unpack(">4sIII", data[base:end])}
        if not {b"head", b"maxp", b"name", b"cmap"} <= tables.keys():
            continue
        last = start + max(tables.values())
        if last > len(data):
            raise ValueError("truncated embedded font")
        found.append(hashlib.sha256(data[start:last]).hexdigest())
    return sorted(found)


def verify_font_payload(prefix, inventory=INVENTORY):
    expected = sorted(row.split()[0] for row in inventory.read_text().splitlines())
    found = font_hashes(prefix / "bin/alpaca-terminal")
    if not expected or found != expected:
        raise ValueError(f"embedded font inventory changed (expected {len(expected)} faces, "
                         f"found {len(found)}), review the sources and notices")

    for path in prefix.rglob("*"):
        if path.is_symlink() or not path.is_file():
            continue
        with path.open("rb") as stream:
            header = stream.read(4)
        if FONT_SUFFIXES.intersection(suffix.lower() for suffix in path.suffixes) or header in FONT_HEADERS:
            raise ValueError(f"unexpected standalone font: {path.relative_to(prefix)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", type=Path)
    args = parser.parse_args()
    try:
        verify_font_payload(args.prefix)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Font verification failed: {error}\n")
    print("Verified the embedded font inventory and standalone font exclusion")
