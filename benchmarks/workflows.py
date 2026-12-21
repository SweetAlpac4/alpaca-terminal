"""Additional interactive checks on the isolated headless Wayland display."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

from native import check, frame, isolated_env, private, run, wait_for

# Each function runs at an interactive prompt. The control files carry no screen data.
RC = r"""
HISTFILE=/dev/null
typeset -g POWERLEVEL9K_DISABLE_CONFIGURATION_WIZARD=true
typeset -g POWERLEVEL9K_LEFT_PROMPT_ELEMENTS=(dir status)
typeset -g POWERLEVEL9K_RIGHT_PROMPT_ELEMENTS=()
source "$P10K"
probe() {
  (( $+functions[p10k] && $+functions[_ghostty_precmd] )) || return 1
  cd demo && git init -q -b main && print 'Alpaca 界' > sample &&
    git add sample && git diff --cached --color=always | grep -a 'Alpaca' &&
    fastfetch --logo none -s terminal:shell:os && touch "$HOME/basic"
}
multiplex() {
  tmux -f /dev/null new-session -s validation 'echo "Alpaca 界"; exec /bin/sh' &&
    tmux attach-session -t validation && touch "$HOME/attached"
}
navigate() {
  cd "$HOME/files" && "$YAZI" --cwd-file="$HOME/cwd"
}
monitor() {
  "$RAMTOP" && touch "$HOME/refreshed"
}
panel() {
  "$PANEL" --desktop && touch "$HOME/panel"
}
onboard() {
  script -qefc '"$CLI"' "$HOME/cli.log"
  print $? > "$HOME/cli.exit"
}
touch "$HOME/ready"
"""


def exercise(binary, home, args):
    private()
    check(os.environ["GDK_BACKEND"] == "wayland", "Wayland only")
    env = isolated_env(home)
    keep = ("PATH LD_LIBRARY_PATH LANG HOME WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS "
            "GDK_BACKEND GSK_RENDERER GTK_A11Y GSETTINGS_BACKEND XDG_RUNTIME_DIR "
            "XDG_CONFIG_HOME XDG_STATE_HOME XDG_DATA_HOME XDG_CACHE_HOME XDG_SESSION_TYPE")
    env = {k: env[k] for k in keep.split() if k in env}
    env.update(SHELL="/usr/bin/zsh", TMUX_TMPDIR=str(home), PYTHONDONTWRITEBYTECODE="1",
               CODEX_HOME=str(home / ".codex"), CLI=str(args.codex), YAZI=str(args.yazi),
               P10K=str(args.p10k), RAMTOP=str(args.ramtop), PANEL=str(args.panel))
    (home / ".zshrc").write_text(RC)
    (home / "demo").mkdir()
    (home / ".codex").mkdir(mode=0o700)
    (home / "files/inner").mkdir(parents=True)
    (home / "files/inner/preview.txt").write_text("Alpaca 界 👋\n")
    modules = home / ".config/pinfetch"
    modules.mkdir(parents=True)
    for src in args.sonora.glob("sonora*.py"):
        shutil.copyfile(src, modules / src.name)

    proc = subprocess.Popen([binary, "--gtk-single-instance=false", "--shell-integration=zsh",
                             "--command=/usr/bin/zsh", f"--working-directory={home}"],
                            cwd=home, env=env, stdin=subprocess.DEVNULL)

    def keys(*args):
        run("wtype", "-s", "150", *args, "-s", "100")

    def enter(name):
        keys(name, "-k", "Return")

    def marker(name):
        wait_for(proc, (home / name).is_file)
        print(json.dumps(dict(binary=binary.name, passed=name)), flush=True)

    def tmux(*args):
        return subprocess.check_output(["tmux", *args], env=env, timeout=4)

    try:
        marker("ready")
        time.sleep(.7)
        enter("probe")
        marker("basic")
        enter("multiplex")
        time.sleep(.8)
        original = tmux("display-message", "-p", "#{pane_pid}")
        check(b"Alpaca" in tmux("capture-pane", "-p"), "missing tmux text")
        tmux("detach-client", "-s", "validation")
        time.sleep(.7)
        check(tmux("list-clients").strip() and
              tmux("display-message", "-p", "#{pane_pid}") == original, "reattach")
        enter("exit")
        marker("attached")
        enter("navigate")
        time.sleep(1)
        keys("-k", "l", "-s", "500", "-k", "q")
        marker("cwd")
        check((home / "cwd").read_text().strip() == str(home / "files/inner"), "Yazi directory")
        enter("monitor")
        wait_for(proc, lambda: b'Ramtop' in run("swaymsg", "-t", "get_tree"))
        keys("-k", "F5", "-s", "600", "-k", "Escape")
        marker("refreshed")
        enter("panel")
        time.sleep(1.5)
        before = frame()
        keys("-k", "Tab")
        time.sleep(.5)
        check(frame() != before, "no change in Sonora frame")
        keys("-k", "q")
        marker("panel")
        enter("onboard")
        log = home / "cli.log"
        wait_for(proc, lambda: log.exists() and log.stat().st_size > 300)
        time.sleep(1)
        text = re.sub(rb"\x1b\[[0-9;?]*[a-zA-Z]", b"", log.read_bytes()).lower()
        check(b"codex" in text and (b"sign in" in text or b"chatgpt" in text), "onboarding")
        before = log.stat().st_size
        keys("-k", "Down")
        wait_for(proc, lambda: log.stat().st_size > before)
        keys("-M", "ctrl", "-k", "c")
        marker("cli.exit")
        print(json.dumps(dict(binary=binary.name, codex_exit=(home / "cli.exit").read_text().strip())))
        enter("exit")
        check(proc.wait(timeout=8) == 0, "Zsh exit")
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=8)
        subprocess.run(["tmux", "kill-server"], env=env, timeout=4, stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binaries", nargs=2, type=Path)
    for tool in ("p10k", "yazi", "ramtop", "codex", "panel", "sonora"):
        parser.add_argument("--" + tool, type=Path, required=True)
    args = parser.parse_args()
    for binary in args.binaries:
        with tempfile.TemporaryDirectory() as tmp:
            exercise(binary.absolute(), Path(tmp), args)
