"""Validate a trusted private SDK before linking, and compare the two probes."""
import ctypes
import hashlib
import json
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import sys

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "20910d56f4ce1ff03bcdeb1fada8e49f4c7342ac714803f36f93ae9b1d2bcff8"
EXPORTS = "d4841fcbc079a2f5e2a7a0e5610515541332d23d1dda3ab2f91753a466978e2b"


def verify(prefix):
    subprocess.run(["diff", "-qr", ROOT / "include/ghostty", prefix / "include/ghostty"], check=True, stdout=subprocess.PIPE)
    library = prefix / "lib/libghostty-vt.so"
    if not library.samefile(prefix / "lib/libghostty-vt.so.0"):
        raise ValueError("link and runtime libraries differ")
    nm = subprocess.check_output(["nm", "-D", "--defined-only", library])
    symbols = sorted({s.split()[-1] for s in nm.splitlines() if s.split()[-1].startswith(b"ghostty_")})
    if hashlib.sha256(b"\n".join(symbols) + b"\n").hexdigest() != EXPORTS:
        raise ValueError("unexpected libghostty-vt exports")
    schema = ctypes.CDLL(str(library)).ghostty_type_json
    schema.argtypes, schema.restype = [], ctypes.c_char_p
    if hashlib.sha256(schema()).hexdigest() != SCHEMA:
        raise ValueError("unexpected libghostty-vt schema")


def compare(prefix, binary):
    expected = json.loads(subprocess.check_output([sys.executable, "-B", ROOT / "benchmarks/vt.py", prefix]))
    env = dict(os.environ, LD_LIBRARY_PATH=str(prefix / "lib"))
    actual = json.loads(subprocess.check_output([binary], env=env))
    actual["replies"] = bytes.fromhex(actual.pop("replies_hex")).decode("ascii")
    if expected["state"] != actual:
        raise ValueError((expected, actual))
    # Verify stdin boundaries and that terminal replies are never printed raw.
    cmd = [binary, "--stdin"]
    data = b"\0" * 65531 + b"x\x1b[6n"
    result = subprocess.check_output(cmd, input=data, env=env)
    if json.loads(result) != {"cursor": [1, 0], "replies_hex": b"\x1b[1;2R".hex()}:
        raise ValueError("unexpected stdin result")
    for args, payload in ((cmd, data + b"x"), ([binary, "--unknown"], b"")):
        bad = subprocess.run(args, input=payload, env=env, capture_output=True)
        if bad.returncode != 1 or bad.stdout:
            raise ValueError("invalid input accepted or abnormal exit")
    # A negative header fixture must stop before loading the shared object.
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp)
        shutil.copytree(prefix / "include/ghostty", copy / "include/ghostty")
        with (copy / "include/ghostty/vt/terminal.h").open("a") as header:
            header.write("\n/* drift */\n")
        try:
            verify(copy)
        except subprocess.CalledProcessError as error:
            if error.returncode != 1 or error.cmd[0] != "diff":
                raise
        else:
            raise ValueError("accepted changed headers")
    print(json.dumps(expected, sort_keys=True))


if __name__ == "__main__":
    sdk = Path(sys.argv[1]).resolve(strict=True)
    verify(sdk)
    if len(sys.argv) == 3:
        compare(sdk, sys.argv[2])
