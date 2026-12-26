#!/usr/bin/env python3
"""Build Linux icon sizes and a visual proof from the independent alpaca master."""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "images/alpaca"
SIZES = (16, 24, 32, 48, 64, 96, 128, 256, 512, 1024, 2048)


# Small-size glyphs have dedicated pixel grids. At desktop menu scale
# simple downsampling can lose the prompt, eye highlights or ear gaps.
PALETTE = {".": "#00000000", "#": "#191b24", "m": "#56edc1",
           "g": "#9da1b1", "s": "#c5c8d4", "w": "#f7f7fc"}
GLYPHS = {
    16: """
......##...##...
.#####ww###ww##.
#mmmmmwsmmmwsmm#
#m####sw#w#sw#m#
#m#####wwwww##m#
#mm###wwwwwww#m#
#m#m##sswwsss#m#
#mm###w#www#w#m#
#m##m#www#www#m#
#m####sswwwss#m#
#m###wwsssswwwm#
#m##wwwwwwwwwsm#
#m##sswwsswwsgm#
#m###ggssggss#m#
#mmmmmmmmmmmmmm#
.##############.
""",
    24: """
.........##......##.....
........#ww#....#ww#....
.#######wwww####wwww###.
#mmmmmmmwgswmmmmwsgwmmm#
#m######wgsw####wsgw##m#
#m######sww#wwww#wws##m#
#m#######wwwwwwwwww###m#
#m######wwwwwwwwwwww##m#
#m#m###wwwwwwwwwwwwww#m#
#m##m###sswwsswwsssss#m#
#m###m##swwwwwwwwwwss#m#
#m##m##sw##wwwwww##ws#m#
#m#m###sw##wwwwww##ws#m#
#m###mmswwww#ww#wwwws#m#
#m######wwwww##wwwww##m#
#m#####sswwww##wwwwss#m#
#m######sswwwwwwwwss##m#
#m#####wwwsssssssswww#m#
#m####wwwwwwwsswwwwwwsm#
#m###sswwwwwwwwwwwsssgm#
#m###gsssswwsswwssggggm#
#m####################m#
#mmmmmmmmmmmmmmmmmmmmmm#
.######################.
""",
}


def rasterize(logo, size):
    if size in GLYPHS:
        rows = GLYPHS[size].strip().splitlines()
        if len(rows) != size or any(len(row) != size for row in rows):
            raise ValueError(f"Invalid {size}px grid")
        icon = Image.new("RGBA", (size, size))
        draw = ImageDraw.Draw(icon)
        for y, row in enumerate(rows):
            for x, color in enumerate(row):
                draw.point((x, y), fill=PALETTE[color])
        return icon
    return logo.resize((size, size), Image.Resampling.NEAREST)


def sheet(logo, icons):
    canvas = Image.new("RGBA", (1040, 715), "#eef1f4")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=15)
    for x, caption, source in ((32, "Pixel grid (24 px)", icons[24]), (409, "Transparent master", logo)):
        draw.text((x, 18), caption, font=font, fill="#18222d")
        preview = source.resize((320, 320), Image.Resampling.NEAREST)
        if source is logo:
            for y in range(20):
                for i in range(20):
                    shade = "#b5bec8" if (i+y)%2 else "#dce1e6"
                    draw.rectangle((x+i*16, 44+y*16, x+i*16+15, 44+y*16+15), fill=shade)
        canvas.alpha_composite(preview, (x, 44 + (320 - preview.height) // 2))
    draw.text((750, 18), "Small icons at 3x", font=font, fill="#18222d")
    for i, size in enumerate((16, 24, 32)):
        preview = icons[size].resize((size * 3, size * 3), Image.Resampling.NEAREST)
        y = 46 + 102 * i
        canvas.alpha_composite(preview, (750, y))
        draw.text((861, y + 25), f"{size} px", font=font, fill="#18222d")
    for index, (bg, fg, label) in enumerate(
        (("#ffffff", "#17212b", "Light"), ("#181b25", "#f2f5f7", "Dark"))
    ):
        y = 375 + index * 160
        draw.rectangle((20, y, 1019, y+151), fill=bg)
        draw.text((32, y+8), label, font=font, fill=fg)
        for i, (size, icon) in enumerate(icons.items()):
            x = 33 + i * 89
            preview = icon.copy()
            preview.thumbnail((80, 80), Image.Resampling.NEAREST)
            canvas.alpha_composite(preview, (x+(80-preview.width)//2, y+72-preview.height//2))
            draw.text((x+40, y+128), str(size), anchor="mm", font=font, fill=fg)
    return canvas.convert("RGB")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    logo = Image.open(ASSETS / "master.png").convert("RGBA")
    icons = {size: rasterize(logo, size) for size in SIZES}
    generated = {**{f"{size}.png": icon for size, icon in icons.items()},
                 "contact-sheet.png": sheet(logo, icons)}
    for name, image in generated.items():
        path = ASSETS / name
        if args.check:
            with Image.open(path) as committed:
                if (committed.mode != image.mode or committed.size != image.size
                        or committed.tobytes() != image.tobytes()):
                    raise SystemExit(f"Pixel mismatch for {path}")
        else:
            image.save(path)


if __name__ == "__main__":
    main()
