# Build from Git

Build on a machine with enough memory. **Do not compile on the 8 GB target.**
A one-job build exhausted memory there. The guarded script requires at least
9 GiB available RAM and 6 GiB free disk. Use CI or another builder and test
the resulting binaries on the target. See [.github/workflows/linux.yml](../.github/workflows/linux.yml)
for the exact ephemeral Ubuntu packages. X11 validation uses Xvfb, D-Bus,
ImageMagick, xclip, xdotool and desktop-file-utils. The source checkout requires
Zig 0.17.0 and Blueprint 0.20 or newer. The tool installer verifies hashes
and uses only the specified new directory.

```bash
git clone --branch develop https://github.com/SweetAlpac4/alpaca-terminal.git
cd alpaca-terminal
scripts/alpaca/tools.sh .alpaca-tools
export PATH="$PWD/.alpaca-tools/zig-x86_64-linux-0.17.0:$PWD/.alpaca-tools/blueprint/bin:$PATH"
scripts/alpaca/build.sh check
git worktree add --detach ../ghostty-reference 83fb95624b0439ee660c2679b43b38c8b63769cd
scripts/alpaca/build.sh baseline ../ghostty-reference
scripts/alpaca/x11.sh python3 scripts/alpaca/smoke.py zig-out/baseline/bin/ghostty
scripts/alpaca/build.sh app
scripts/alpaca/build.sh vt
scripts/alpaca/rust-vt.sh zig-out/app
app=zig-out/app/bin/alpaca-terminal
scripts/alpaca/x11.sh python3 scripts/alpaca/smoke.py "$app"
scripts/alpaca/x11.sh python3 scripts/alpaca/identity.py "$app" --upstream zig-out/baseline/bin/ghostty
scripts/alpaca/x11.sh python3 scripts/alpaca/input.py "$app"
```

Use a disposable Ubuntu builder with the ephemeral dependency list in
the workflow. Install Rust with Clippy and rustfmt for the offline VT
comparison only. The app and baseline use Zig, GTK and the system font
stack. Check `scripts/alpaca/tools.sh` for the exact download hashes.
The check command reports resources and prerequisites. Native build modes
enforce the limits. Keep compiler caches private and run one build at a time.

Run the [isolated shell, graphics and input probes](../COMPATIBILITY.md#reproduction).
Use [benchmark instructions](../BENCHMARK.md#reproduction) for comparisons.
For distribution follow [staging and provenance checks](RELEASING.md).
The build tree includes a development SDK and upstream names. Never copy
it into a shared prefix.
