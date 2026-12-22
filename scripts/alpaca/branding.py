#!/usr/bin/env python3
"""Mask the supplied logo and generate Linux icons and a visual proof."""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "images/alpaca"
SIZES = (16, 24, 32, 48, 64, 96, 128, 256, 512, 1024, 2048)


def master(reference):
    # Only the rim meets this mint threshold. The left/right rim crossings
    # on each scanline define the opaque silhouette, including its interior.
    mask = Image.new("L", reference.size)
    draw = ImageDraw.Draw(mask)
    pixels = reference.load()
    for y in range(reference.height):
        rim = []
        for x in range(reference.width):
            r, g, b, _ = pixels[x, y]
            if mint(r, g, b):
                rim.append(x)
        if rim:
            draw.line((rim[0], y, rim[-1], y), fill=255)
    side = max(reference.size)
    result = Image.new("RGBA", (side, side))
    result.paste(reference, ((side - reference.width) // 2, (side - reference.height) // 2), mask)
    return result


def mint(r, g, b):
    return g > 140 and g > r + 35 and b > r + 20


def rasterize(logo, size):
    icon = logo.resize((size, size), Image.Resampling.NEAREST)
    if size > 32:
        return icon

    # At small sizes the narrow rim can fall between sampling centers.
    # Retain source rim color where it covers enough of an opaque pixel.
    rim = logo.copy()
    alpha = Image.new("L", logo.size)
    alpha.putdata([a if mint(r, g, b) else 0
                   for r, g, b, a in logo.get_flattened_data()])
    rim.putalpha(alpha)
    coverage = rim.resize(icon.size, Image.Resampling.BOX)
    # Source crop around the pale prompt, in the square master's coordinates.
    prompt = Image.new("RGBA", logo.size)
    bounds = (145, 160, 320, 285)
    prompt.paste(logo.crop(bounds), bounds[:2])
    prompt.putalpha(Image.frombytes("L", logo.size, bytes(
        a if min(r, g, b) > 220 else 0 for r, g, b, a in prompt.get_flattened_data()
    )))
    prompt = prompt.resize(icon.size, Image.Resampling.BOX)
    for y in range(size):
        for x in range(size):
            pixel = coverage.getpixel((x, y))
            if pixel[3] >= 56 and icon.getpixel((x, y))[3]:
                icon.putpixel((x, y), (*pixel[:3], 255))
            pale = prompt.getpixel((x, y))
            if pale[3] >= 44:
                icon.putpixel((x, y), (*pale[:3], 255))
    return icon


def sheet(reference, logo, icons):
    canvas = Image.new("RGBA", (1040, 715), "#eef1f4")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=15)
    for x, caption, source in ((32, "Owner reference", reference), (409, "Transparent master", logo)):
        draw.text((x, 18), caption, font=font, fill="#18222d")
        preview = source.copy()
        preview.thumbnail((320, 320), Image.Resampling.NEAREST)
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
    reference = Image.open(ASSETS / "reference.png").convert("RGBA")
    logo = master(reference)
    icons = {size: rasterize(logo, size) for size in SIZES}
    generated = {"master.png": logo, **{f"{size}.png": icon for size, icon in icons.items()},
                 "contact-sheet.png": sheet(reference, logo, icons)}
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
