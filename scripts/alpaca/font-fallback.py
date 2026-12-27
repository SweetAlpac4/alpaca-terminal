"""Exercise ALpy's own font resolver with a private Fontconfig search path."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

from benchmark import isolated_env


FIXTURE = Path(__file__).resolve().parents[2] / "src/font/res/AlpyTestSymbols.ttf"


def check(binary, home):
    env = isolated_env(home)
    fonts = home / "fonts"
    fonts.mkdir()
    config = home / "fonts.conf"
    config.write_text(f"<fontconfig><dir>{fonts}</dir><cachedir>{home / 'cache'}</cachedir></fontconfig>")
    env.update(FONTCONFIG_FILE=str(config), XDG_CONFIG_DIRS=str(home / "config"))

    def show(codepoint):
        return subprocess.check_output(
            [binary, "+show-face", f"--cp=0x{codepoint:X}"], cwd=home, env=env, text=True, timeout=10
        ).strip()

    for codepoint, expected in ((0x41, "JetBrains Mono"), (0x1F600, "Noto Color Emoji"),
                                (0xE0B0, "internal sprites"), (0xE657, "not found."),
                                (0xF024B, "not found.")):
        result = show(codepoint)
        if expected not in result:
            raise ValueError(f"U+{codepoint:X}: expected {expected}, got {result}")
        print(result)

    shutil.copyfile(FIXTURE, fonts / FIXTURE.name)
    result = show(0xF024B)
    if "ALpy Test Symbols" not in result:
        raise ValueError(f"U+F024B: optional font fallback failed, got {result}")
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        check(args.binary.resolve(), Path(directory))
