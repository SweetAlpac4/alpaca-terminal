# Attribution and distribution inventory

Alpaca Terminal is derived from [Ghostty](https://github.com/ghostty-org/ghostty)
at commit `83fb95624b0439ee660c2679b43b38c8b63769cd`. The root MIT license
retains the original copyright notice for Mitchell Hashimoto and Ghostty
contributors. Alpaca's project additions are MIT licensed except where an
existing component carries other terms. Keep the source headers with copies.

| Component | Notice to retain |
|---|---|
| Terminal, GTK code and bundled upstream sources | LICENSE and individual source notices |
| Zsh integration, derived from Kitty | Headers in src/shell-integration/zsh/.zshenv and ghostty-integration, GPL v3 or later |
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
rollback and checksums. This selection has not been packaged or tested.
