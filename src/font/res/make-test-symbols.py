"""Regenerate AlpyTestSymbols.ttf with FontTools. The build uses the saved fixture."""
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen


def build_font(path):
    font = FontBuilder(1000, isTTF=True)
    font.setupGlyphOrder([".notdef", "space", "rectangle"])
    font.setupCharacterMap({0x20: "space", 0xF024B: "rectangle"})
    pen = TTGlyphPen(None)
    empty = pen.glyph()
    pen.moveTo((100, 100))
    pen.lineTo((100, 600))
    pen.lineTo((500, 600))
    pen.lineTo((500, 100))
    pen.closePath()
    font.setupGlyf({".notdef": empty, "space": empty, "rectangle": pen.glyph()})
    font.setupHorizontalMetrics({".notdef": (600, 0), "space": (600, 0),
                                 "rectangle": (600, 100)})
    font.setupHorizontalHeader(ascent=800, descent=-200)
    font.setupNameTable({
        "familyName": "ALpy Test Symbols",
        "styleName": "Regular",
        "uniqueFontIdentifier": "ALpyTestSymbols-Regular-1.0",
        "fullName": "ALpy Test Symbols Regular",
        "psName": "ALpyTestSymbols-Regular",
        "version": "Version 1.0",
        "copyright": "Copyright (c) 2026 ALpy contributors",
        "licenseDescription": "MIT License, see the project LICENSE",
    })
    font.setupOS2(version=1, sTypoAscender=800, sTypoDescender=-200,
                  usWinAscent=800, usWinDescent=200)
    font.setupPost(isFixedPitch=1)
    font.setupHead(created=2082844800, modified=2082844800)
    font.font.recalcTimestamp = False
    font.save(path)


if __name__ == "__main__":
    build_font(Path(__file__).with_name("AlpyTestSymbols.ttf"))
