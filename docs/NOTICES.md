# Attribution and distribution inventory

ALpy (Alpaca Terminal) is derived from [Ghostty](https://github.com/ghostty-org/ghostty)
at commit `83fb95624b0439ee660c2679b43b38c8b63769cd`. The root MIT license
retains the original copyright notice for Mitchell Hashimoto and Ghostty
contributors. Alpaca's project additions are MIT licensed except where an
existing component carries other terms. Keep the source headers with copies.

| Component | Notice to retain |
|---|---|
| Terminal, GTK code and bundled upstream sources | LICENSE and individual source notices |
| Bash and Zsh integrations derived from Kitty | Headers in bash/ghostty.bash, zsh/.zshenv and zsh/ghostty-integration under src/shell-integration, GPL v3 or later |
| Nautilus extension, adapted from WezTerm | Header in dist/linux/ghostty_nautilus.py, copyright 2022 Sebastian Wiesner, GPL v2 or later |
| Font and glyph resources | [font inventory](../src/font/res/README.md), OFL, MIT and BSD-2-Clause texts as applicable, embedded font notices and vendor/nerd-fonts/LICENSE |
| Development tools | pkg/afl++/LICENSE and relevant package-level notices |
| Zig modules, C/C++ components, shaders and themes | Audit the exact fetched sources and installed tree. The build manifests and pinned hashes identify the inputs. |
| GTK, Adwaita, layer shell, EGL and other system libraries | Record the runtime packages and versions. CI uses system libraries and does not package a Linux distribution. |

Run the notice collector in the exact build tree for release preparation.
It gathers license files, integration sources, dependency manifests and
provenance. It cannot determine licensing from filenames alone. Check missing
or embedded attributions, redistribution terms, corresponding source,
dependency licenses and packaging paths before public release. CI archives
are for validation. The generated pkg-config metadata refers to the builder's
prefix and must be relocated or excluded when packaging an SDK.

## Session 02 inspection of development run 50811001340

The checked archive contains 819 theme files and a separate VT SDK.
The notice archive carries 23 dependency directories under zig-pkg. Its
MIT license, version, package manifest, Nerd Fonts license, font OFL and
Nautilus source matched the checkout. Each of the seven installed shell
integration files matched its notice copy, including Zsh's .zshenv.
Both GPL texts were present. The upstream and Alpaca commit markers
matched the pin and CI job. The root license alone cannot describe this
payload.

Before freezing the release, map the installed themes, actual embedded
fonts and linked dependencies to their exact sources and terms. The
collector includes src/font/res/OFL.txt but omits the adjacent inventory,
MIT and BSD texts. Check [embedded.zig](../src/font/embedded.zig) before
assigning obligations to test-only fonts. Retain applicable notices and
supply corresponding source where required. Review the generated
Nautilus extension separately from its template. This is an incomplete
inventory, with no redistribution sign-off.

Prefer an application-only release. Stage a new private tree without SDK
headers, libraries, builder-specific pkg-config files or Ghostty
completions. Keep the runtime resources, terminfo, shell integration and
launcher assets together. Recheck the final tree, startup, activation,
rollback and checksums. The later alpha payload review follows below.

## Linux alpha payload

scripts/alpaca/package.sh selects the binary, private shell integration,
terminfo, translations, icons and desktop metadata. Registration adds
a desktop file and command links. It leaves services private.
Do not publish the CI development tree. Exclude the VT SDK, pkg-config,
completions, editor and file manager extensions. Exclude the third-party
theme pack because the [collection license](https://github.com/mbadolato/iTerm2-Color-Schemes/blob/86a776d947b6f0c95d35005cb67f3cea435362fc/LICENSE)
reserves individual themes to their authors. Users may supply local themes.

The release includes the root MIT license and the following materials in
NOTICES. Paths in zig-pkg use the dependency hashes recorded by the top
level and pkg/* manifests. The collector is conservative and includes
some build-only inputs.

- z2d carries MPL 2.0 terms. Its source is supplied in z2d-source. The
  test-only font binaries are available in the [pinned z2d source bundle](https://deps.files.ghostty.org/z2d-40af3e84a4e15a9f31d126b3f281f23ce6a3dae5.tar.gz).
  The Zig runtime, LLVM C++ runtime and unwind notices are in zig. The
  protocol XML includes its original notices. Keep the corresponding
  source of the Bash and Zsh integrations in shell-integration alongside GPL-3.
- Check the fetched Zig modules including libxev, uucode, zig-wayland,
  zigimg, vaxis and zf and native inputs including Dear ImGui, glslang,
  SPIRV-Cross, Highway, Oniguruma, Wuffs and compression libraries against
  zig-pkg. Keep individual source headers. The complete application
  source is the Git tree identified by ALPACA_COMMIT.
- The font notices include JetBrains Mono and Noto Emoji, with the earlier
  Nerd Fonts inventory retained for provenance. Test-only resources are
  listed in the source tree. Additional
  upstream texts in licenses come from [zig-gobject](https://github.com/ghostty-org/zig-gobject),
  [the binding generator](https://github.com/ianprime0509/zig-gobject),
  [Dear Bindings](https://github.com/dearimgui/dear_bindings),
  [bash-preexec](https://github.com/rcaloras/bash-preexec) and
  [simdutf](https://github.com/simdutf/simdutf/tree/v9.0.0).
  The vendored simdutf header identifies 9.0.0 despite the older wrapper
  version. System libraries are supplied by the distribution.

For v0.1.0-alpha.1 the staging review added ALPACA-NOTICES.md with the
2026-12-21 SSH command change and Bash/Zsh GPL source locations, the four
vendor/glad source and platform files with original notices, CC0-1.0,
Apache-2.0, LGPL-2.1 and KDE's [MIT-CMU text](https://github.com/KDE/plasma-wayland-protocols/blob/master/LICENSES/MIT-CMU.txt)
with the kde-output-order-v1.xml copyright. These additions are in the
verified published NOTICES.tar.gz, including inside app.tar.gz. Preserve
them when preparing future artifacts. The CI notices alone are incomplete.

## Packaging after alpha.1

The release script now carries forward the published MIT-CMU text, the
glad sources and platform headers, CC0, Apache and LGPL texts. The Bash
and Zsh integrations derived from Kitty retain their GPL-3.0-or-later
headers. On 2026-12-21 Alpaca contributors changed the SSH helper in
Bash, Zsh, Fish, Nushell and Elvish to invoke alpaca-terminal. The
distributed scripts are checked against the supplied source, including
hidden files. Keep GPL-3 alongside that source.

The standalone MIT launcher uses the Rust standard library. Keep the
matching toolchain's COPYRIGHT-library.html and licenses in NOTICES/rust,
the crate and Python source, and the revision and hashes in BUILD.txt.
The compiler and Cargo stay on the builder. Review the build's dependency
inventory and the complete application source at ALPACA_COMMIT before
redistribution. System libraries remain distribution dependencies.

The current [alpaca mascot](../images/alpaca/README.md) was created
independently using text-only image generation and dedicated small
pixel grids. Include its provenance in NOTICES. Retired development
artwork lacks confirmed redistribution rights. Do not redistribute those
trees or binaries. The published alpha.1 uses an earlier silhouette.
Review historical branches separately. Replacing current files leaves
prior Git objects intact.

## Embedded faces and symbol sources

The released Linux alpha.1 executable contains six recognizable standalone
OpenType faces. The JetBrains Mono Project Authors supply regular, italic
and an additional static regular face at version 2.304. Google supplies
Noto Color Emoji 2.051 and Noto Emoji Regular 3.005. Keep the embedded
notices, the JetBrains Mono package's OFL and the OFL text from src/font/res.
Test resources in that directory have a larger inventory.

The sixth face in those earlier artifacts, Symbols Nerd Font 3.4.0,
credits Ryan McIntyre (2016).
It combines and remaps glyphs from multiple sources. The font has no
name-table license field. Keep the package's MIT text and the vendor
inventory. Also retain the individual notices under
`licenses/nerd-fonts-3.4.0/` in the packaged NOTICES directory.
They come from [the glyph sources for 3.4.0](https://github.com/ryanoasis/nerd-fonts/tree/fa7b859994228a9c8759f99c55a8d31ee92a1b5e/src/glyphs).
Each filename uses the source directory with a .txt extension.
Only the byte-order mark, line endings and trailing whitespace were normalized.

| Input to the symbol font | Included notice |
|---|---|
| [Microsoft Codicons](https://github.com/microsoft/vscode-codicons) | codicons.txt, CC BY 4.0 |
| [Font Awesome Free by Fonticons](https://fontawesome.com/license/free) | font-awesome.txt, including the distinctions between icons, fonts and code |
| Pictogrammers Material Design Icons | materialdesign.txt and Apache-2.0 |
| GitHub Octicons | octicons.txt |
| Pomicons | pomicons.txt and the designer credit below |
| Powerline Extra Symbols and Powerline Symbols | powerline-extra.txt and powerline-symbols.txt |

### Additional sources in Symbols Nerd Font 3.4.0

The [versioned glyph audit](https://github.com/ryanoasis/nerd-fonts/blob/fa7b859994228a9c8759f99c55a8d31ee92a1b5e/license-audit.md)
is a starting point. Preserve these additional source notices in the same
directory. The links identify the source of each notice. They do not
imply that the patcher used the exact same commit of every component.

| Notice file | Source |
|---|---|
| devicon.txt | [devicons/devicon](https://github.com/devicons/devicon/blob/6910f0503efdd315c8f9b858234310c06e04d9c0/LICENSE) |
| devicons.txt | [vorillaz/devicons](https://github.com/vorillaz/devicons/blob/9a4bc2db2092a2754616432d2cac6ed70098fb07/LICENSE) |
| seti-ui.txt | [jesseweed/seti-ui](https://github.com/jesseweed/seti-ui/blob/2d6c5e68b4ded73c92dac291845ee44e1182d511/LICENSE.md) |
| font-awesome-extension.txt | [AndreLZGava/font-awesome-extension](https://github.com/AndreLZGava/font-awesome-extension/blob/09d80249058ee8018a45da30add4339289dbb466/LICENCE) |
| unicode.txt | [jloughry/Unicode](https://github.com/jloughry/Unicode/blob/805536fb6f93604da985d80e0c6b099f98f8b4d9/LICENSE.txt) |
| font-logos.txt | [Lukas-W/font-logos](https://github.com/Lukas-W/font-logos/blob/e92426e28ee5bbf4ca328b33e3a393b7a5045f01/LICENSE) |
| hack.txt | [source-foundry/Hack](https://github.com/source-foundry/Hack/blob/b47d21f808fbf4784565feccde2213ef2af924b3/LICENSE.md) |

The [Devicon inputs](https://github.com/ryanoasis/nerd-fonts/tree/fa7b859994228a9c8759f99c55a8d31ee92a1b5e/src/glyphs/devicons)
include a custom 2.16.0 build and older icons from Vorillaz. The
[original-source inputs](https://github.com/ryanoasis/nerd-fonts/tree/fa7b859994228a9c8759f99c55a8d31ee92a1b5e/src/svgs)
combine modified Seti-UI and Nerd Fonts icons. The extra glyph source
identifies Hack, Source Foundry and Bitstream.

Font Awesome Extension by André Luiz Gava and the IEC symbol font by
Joe Loughry have separate MIT notices. [Weather Icons](https://github.com/erikflowers/weather-icons/blob/bb80982bf1f43f2d57f9dd753e7413bf88beb9ed/README.md)
credits Erik Flowers and Lukas Bischoff (v1 art). The font uses SIL OFL
1.1, included in src/font/res/OFL.txt. Those three input font files
matched the respective source repositories byte for byte. Font Logos
1.3.0 credits Lukas W (2014–2024). Its project uses the Unlicense.
Brand icons remain subject to their owners' marks.

Keep the font copyright records, modifications and attribution links with
the package. The eleven remapped Pomicons glyphs are from the font whose
original copyright record credits Davide Bignotti (2014). The
[original project](https://github.com/gabrielelana/pomicons/blob/d04478259e7be6ca44234661a2752975f977a4fe/README.md#credits)
credits Bignotti for the design for Moze and Gabriele Lana as sponsor.
Retain Lana's OFL notice and the reserved font name in `pomicons.txt`.

The [slot inventory](https://github.com/SweetAlpac4/alpaca-terminal/pull/10)
documents the earlier build, including the adapted Firebase outline at
U+E657. Rights for that artwork and other remapped logos and custom SVGs
remain unresolved. The alpha.2 release build excludes the entire mixed
face, and the source snapshot excludes the four patched JetBrains Mono
test faces containing the same flagged slots. The 3.4.0 component
notices document the earlier artifacts. The vendor MIT notice still
covers the retained patcher source. Independently installed fonts are
outside ALpy's distribution. Historic revisions and alpha.1 require
their own review.

### Embedded font checks

The list in licenses/embedded-fonts.sha256 records a hash of each SFNT
from its signature through the last referenced table, excluding external
padding. For alpha.2 it allows five faces from JetBrains Mono 2.304, Noto
Color Emoji 2.051 and Noto Emoji Regular 3.005. The JetBrains files come
from the dependency pinned in `build.zig.zon`. The Noto files come from
`src/font/res`. Preserve the [JetBrains Mono OFL notice](https://github.com/JetBrains/JetBrainsMono/blob/v2.304/OFL.txt),
the [Noto Emoji OFL terms](https://github.com/googlefonts/noto-emoji/blob/main/LICENSE)
and the embedded copyright records. The archive verifier rejects unexpected
embedded faces and standalone font files. Review any changed inventory,
asset format or packaging path before release.
