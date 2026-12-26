# Symbols Nerd Font 3.4.0 in ALpy

The [alpha.2 candidate](https://github.com/SweetAlpac4/alpaca-terminal/tree/b68a3f05f670c327b34078cd49c93aa64695978d)
pins a six-face [embedded inventory](https://github.com/SweetAlpac4/alpaca-terminal/blob/b68a3f05f670c327b34078cd49c93aa64695978d/docs/licenses/embedded-fonts.sha256).
This audit covers the Symbols face. Its name table lacks a license field.
The [3.4.0 license audit](https://github.com/ryanoasis/nerd-fonts/blob/fa7b859994228a9c8759f99c55a8d31ee92a1b5e/license-audit.md)
and glyph names alone cannot identify every input.

Of 10,410 Unicode slots in the face, 10,386 have entries in
`glyphnames.json` after grouping aliases. The patcher's input ranges
account for the other 24. Each of the 10,410 slots has one matching
source under these rules.

| Input | Slots | Missing from name index |
|---|---:|---:|
| Material Design Icons | 6,896 | 16 |
| Font Awesome | 1,475 | 0 |
| Devicons | 496 | 0 |
| Codicons | 439 | 1 |
| Octicons | 310 | 0 |
| Weather Icons | 228 | 0 |
| Seti and original icons | 191 | 0 |
| Font Awesome Extension | 170 | 0 |
| Font Logos | 130 | 0 |
| Powerline Extra | 34 | 1 |
| Extra glyphs | 18 | 6 |
| Pomicons | 11 | 0 |
| Powerline | 7 | 0 |
| IEC symbols | 5 | 0 |

The extra glyph source includes six angle brackets and twelve progress
indicators. Powerline Extra supplies U+2630. The remaining unnamed slots
are U+EAFB and sixteen Material Design icons.

The [SVG list](https://github.com/ryanoasis/nerd-fonts/blob/fa7b859994228a9c8759f99c55a8d31ee92a1b5e/src/svgs/icons.tsv)
has 191 filename rows. Comparing file contents against
[Seti](https://github.com/jesseweed/seti-ui/tree/2d6c5e68b4ded73c92dac291845ee44e1182d511/icons)
gave 87 matching Git blobs, 64 matching filenames with different bytes
and 40 Nerd Fonts originals by filename convention. Simplification can
change SVG bytes. These counts do not establish authorship or trademark
rights.

Keep the [component notices](https://github.com/SweetAlpac4/alpaca-terminal/blob/b68a3f05f670c327b34078cd49c93aa64695978d/docs/NOTICES.md).
The mapping checks encoded slots. It cannot prove identical outlines,
clear rights to logos or custom drawings, or cover arbitrary compressed
resources. Review those separately before distribution.

## Reproduce the mapping

Use the extracted candidate executable and a fresh directory. This
developer check used Python 3 and fontTools 4.61.1. Set `APP` to the
absolute path of the extracted `bin/alpaca-terminal`. No compiler or
network access is needed once the pinned inputs are present.

Save the following list as `inputs.sha256`. These are Nerd Fonts inputs
at commit `fa7b859994228a9c8759f99c55a8d31ee92a1b5e`. Each file was
compared to its Git blob ID.

```text
994fbbf6be2330bde2bdcd1498a01e6efe751f479eceef00e56bb442d2194c3b  ./font-patcher
e2d10d23f5bff0bd6f0676e9b01d9789fcdc656de7b498a2955c27716ea4439c  ./glyphnames.json
6fac775371f33ea71d2136d5c516ea46287c8627576fb673de1a21bd1b0a7f89  ./src/glyphs/Unicode_IEC_symbol_font.otf
9fa329ff7420642ec65d17085249dc639a635d83d6a58952b2431cfc934689e6  ./src/glyphs/codicons/codicon.ttf
5d25c4140c64dde78b4ab273e537ae22f2bc4f5a6f21482bdae396fb4a36fb58  ./src/glyphs/devicons/devicons.otf
7bbbf90b3fce478e3487a5358e90aa7cfa5d214b0f7be414c1fa00f10421697d  ./src/glyphs/extraglyphs.sfd
b3c40985a8f23bbe450926e87b55fb3937b0aee742805ea4a6443242e224ea33  ./src/glyphs/font-awesome-extension.ttf
c88532152e2d58a29d3677c8f069ecfc3a4fdbbd618d11f3f914f468792f63df  ./src/glyphs/font-awesome/FontAwesome.otf
7f0b055275bb3710afee586519884f3e302ec295a2f4ff4158daacf437c49852  ./src/glyphs/font-logos.ttf
a10085e807b1df0e311402659b04a8468be37f382dbf4edfe7cb18a4ed3233f3  ./src/glyphs/materialdesign/MaterialDesignIconsDesktop.ttf
65549010f09586c48eccd00e4c32b381834ef537a4a5b6c2ef7dcd6b3911acea  ./src/glyphs/octicons/octicons.otf
3fed9b17232a907588d8abf27ba44a00f443c1d48786c4e61d6e12e52270cba2  ./src/glyphs/original-source.otf
b215bcfb88927419b81c8e86ae8948ad83a9ca34870d71566962032e5afd75a9  ./src/glyphs/pomicons/Pomicons.otf
f9c74aa14a079c21d1399868ef6bafb8237883fe146be05d79a596ecb683d420  ./src/glyphs/powerline-extra/PowerlineExtraSymbols.otf
829f6e226f492eeebf8dda994aa9c8671e7cb6af61a4fd96d43b2894b9563c60  ./src/glyphs/powerline-symbols/PowerlineSymbols.otf
176bda6661f213dde47c2114d76e476ec8ca9aae07dd54f9550d2d28fe02b4fd  ./src/glyphs/weather-icons/weathericons-regular-webfont.ttf
```

Copy the named inputs from the pinned source or fetch those files only.

```sh
set -eu
base=https://raw.githubusercontent.com/ryanoasis/nerd-fonts/fa7b859994228a9c8759f99c55a8d31ee92a1b5e
while read -r hash path; do
    mkdir -p "$(dirname "$path")"
    curl -fsSL "$base/${path#./}" -o "$path"
done < inputs.sha256
sha256sum -c inputs.sha256
```

Save this example as `slots.py`. It reads the verified patch table as
data. For exact encodings keep the source codepoint. For remapped sets
use the rank of each present codepoint within its range. Sparse inputs
such as Weather Icons would be miscounted by adding a fixed offset.

```python
from collections import Counter, defaultdict
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from struct import iter_unpack, unpack_from
import sys
from fontTools.ttLib import TTFont

# Locate the reviewed SFNT span without relying on linker offsets.
data = Path(sys.argv[1]).read_bytes()
expected = '71db104aa66567d0efe0b98758f9dfc1895573a453fe85fb53d1c38544a55106'
for signature in re.finditer(b'\x00\x01\x00\x00|OTTO', data):
    start = signature.start()
    if start + 12 > len(data):
        continue
    n = unpack_from('>H', data, start + 4)[0]
    if not 5 <= n <= 256 or start + 12 + n * 16 > len(data):
        continue
    table = data[start + 12:start + 12 + n * 16]
    end = max(pos + size for _, _, pos, size in iter_unpack('>4sIII', table))
    if start + end <= len(data) and sha256(data[start:start + end]).hexdigest() == expected:
        break
else:
    sys.exit('Reviewed Symbols Nerd Font span missing')
embedded = TTFont(BytesIO(data[start:start + end])).getBestCmap()

# Read the pinned patch table as data. Skip the disabled legacy Material set.
ranges = re.compile(
    r"""'Filename': "([^"]+)".+?'SymStart': (0[xX]\w+),\s*"""
    r"""'SymEnd': (0[xX]\w+),\s*'SrcStart': (None|0[xX]\w+)"""
)
sources = defaultdict(list)
for row in Path('font-patcher').read_text().splitlines():
    match = ranges.search(row)
    if not match or 'legacy' in row:
        continue
    name, first, last, destination = match.groups()
    path = Path('src/glyphs') / name
    if path.suffix == '.sfd':
        points = map(int, re.findall(r'^Encoding: \d+ (\d+) ', path.read_text(), re.M))
    else:
        points = TTFont(path).getBestCmap()
    selected = sorted(p for p in points if int(first, 16) <= p <= int(last, 16))
    for rank, original in enumerate(selected):
        slot = original if destination == 'None' else int(destination, 16) + rank
        sources[slot].append((name, original))

labels = json.loads(Path('glyphnames.json').read_text())
named = {int(v['code'], 16) for v in labels.values() if 'code' in v}
if len(embedded) != 10410 or not named <= embedded.keys():
    sys.exit('Check the input versions')
counts, unnamed = Counter(), Counter()
for slot in sorted(embedded):
    (name, original), = sources[slot]  # Require exactly one input.
    print(f'U+{slot:04X}\t{name}\tU+{original:04X}')
    counts[name] += 1
    if slot not in named:
        unnamed[name] += 1
print(counts, unnamed, file=sys.stderr)
```

The three columns are the destination codepoint, input filename and
original codepoint. Check the complete mapping with GNU coreutils.

```sh
set -eu
python3 slots.py "$APP" > slots.tsv
printf '%s  slots.tsv\n' df9bea1a186506412c608e5286081bfa4da2e195eccb33658d8ff138ecab6d19 | sha256sum -c -
```

A change to the inputs or the font requires a new review. Revisit the
range parser and enabled sets whenever the patcher changes.
