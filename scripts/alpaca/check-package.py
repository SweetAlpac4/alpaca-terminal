"""Check a trusted, staged release or explicitly labelled rehearsal on Linux."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile


def require(condition, message):
    if not condition:
        raise ValueError(message)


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
        require(last <= len(data), "truncated embedded font")
        found.append(hashlib.sha256(data[start:last]).hexdigest())
    return sorted(found)


def verify_notices(notes, binary):
    source = Path(__file__).resolve().parents[2]
    for name in ("docs/NOTICES.md", "src/font/res/README.md", "src/font/res/OFL.txt",
                 "vendor/nerd-fonts/LICENSE"):
        packaged = notes / name
        require(packaged.is_file() and packaged.read_bytes() == (source / name).read_bytes(),
                f"missing or changed notice: {name}")
    licenses = source / "docs/licenses"
    subprocess.run(["diff", "-qr", licenses, notes / "licenses"], check=True)
    expected = (licenses / "embedded-fonts.sha256").read_text().splitlines()
    require(expected and font_hashes(binary) == sorted(row.split()[0] for row in expected),
            "embedded font inventory changed, review the sources and notices")


def extract(archive, root, name):
    with tarfile.open(archive) as tar:
        paths = set()
        for member in tar:
            path = Path(member.name)
            require(path.is_relative_to(name) and ".." not in path.parts and path not in paths
                    and ((member.issym() and path == Path("app/bin/alpy")
                          and member.linkname == "alpaca-terminal")
                         or ((member.isfile() or member.isdir()) and not member.mode & 0o7002)),
                    f"unsafe or duplicate archive member in {archive.name}")
            paths.add(path)
        tar.extractall(root, filter="data")


def verify_file_manifest(prefix):
    manifest = prefix / "FILES.sha256"
    # Rebuild the same byte-sorted inventory as package.sh. The archive
    # supplies file contents, while the extracted tree supplies the paths.
    paths = sorted(os.fsencode(f"./{path.relative_to(prefix)}")
                   for path in prefix.rglob("*")
                   if path != manifest and not path.is_symlink() and path.is_file())
    actual = subprocess.run(["xargs", "-0r", "sha256sum"], cwd=prefix,
                            input=b"".join(path + b"\0" for path in paths),
                            stdout=subprocess.PIPE, check=True).stdout
    require(manifest.is_file() and paths and manifest.read_bytes() == actual,
            "FILES.sha256 does not match the complete application file inventory")


def check(stage, home, rehearsal):
    files = ("app.tar.gz", "NOTICES.tar.gz")
    manifest = ""
    for name in files:
        with (stage / name).open("rb") as stream:
            manifest += hashlib.file_digest(stream, "sha256").hexdigest() + "  " + name + "\n"
    require((stage / "SHA256SUMS").read_text() == manifest, "archive checksum mismatch")
    extract(stage / files[0], home, "app")
    extract(stage / files[1], home, "NOTICES")
    prefix = home / "app"
    require(os.readlink(prefix / "bin/alpy") == "alpaca-terminal", "incorrect command alias")
    notes = prefix / "NOTICES"
    subprocess.run(["diff", "-qr", notes, home / "NOTICES"], check=True)
    verify_file_manifest(prefix)
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    app_revision = (notes / "ALPACA_COMMIT").read_text().strip()
    verify_notices(notes, prefix / "bin/alpaca-terminal")
    mode = "rehearsal" if rehearsal else "release"
    build = (notes / "BUILD.txt").read_text().splitlines()
    require(f"packaging={revision}" in build and f"application={app_revision}" in build
            and f"mode={mode}" in build and (prefix / "REHEARSAL").exists() == rehearsal
            and (rehearsal or app_revision == revision), "wrong package revision or mode")
    require(not any((prefix / name).exists() for name in
                    ("include", "lib", "share/pkgconfig", "share/nautilus-python", "share/bash-completion"))
            and not any((prefix / "share/ghostty/themes").iterdir()), "unexpected runtime extras")
    for path in ("LICENSE", "GPL-3", "z2d-source/COPYING", "rust/COPYRIGHT-library.html",
                 "licenses/MIT-CMU.txt", "shell-integration/zsh/.zshenv",
                 "tools/launcher-registration/src/main.rs"):
        require((notes / path).stat().st_size > 0, f"missing notice or source {path}")
    for path in ("bin/alpaca-terminal", "desktop.py", "alpaca-launcher"):
        digest = hashlib.sha256((prefix / path).read_bytes()).hexdigest()
        require(f"{digest}  {path}" in build, f"wrong executable digest for {path}")
    # The native registration path gets no interpreter or toolchain in PATH.
    validator = home / "desktop-file-validate"
    validator.symlink_to(shutil.which(validator.name))
    env = dict(HOME=str(home), XDG_DATA_HOME=str(home / "data"),
               XDG_CONFIG_HOME=str(home / "config"), PATH=str(home))
    native = [prefix / "alpaca-launcher"]
    python = [sys.executable, "-B", prefix / "desktop.py"]
    link = home / ".local/bin/alpaca-terminal"
    desktop = home / "data/applications/io.github.SweetAlpac4.AlpacaTerminal.desktop"
    alias = home / ".local/bin/alpy"
    for installer, remover in ((native, python), (python, native)):
        subprocess.run([*installer, "install", prefix], env=env, check=True, timeout=10)
        require(alias.readlink() == prefix / "bin/alpaca-terminal", "short command missing")
        require(link.readlink() == prefix / "bin/alpaca-terminal" and desktop.is_file(), "install")
        subprocess.run([*remover, "uninstall", prefix], env=env, check=True, timeout=10)
        require(not os.path.lexists(alias), "short command remains")
        require(not os.path.lexists(link) and not desktop.exists(), "uninstall")
    print(f"Verified {mode} archives, notices and cross-removal at {revision}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("--rehearse", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        check(args.stage, Path(directory).resolve(), args.rehearse)
