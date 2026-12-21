#!/usr/bin/env python3
"""Drive a disposable, interactive Zsh session. Never send keys on a real desktop."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from benchmark import isolated_env
from smoke import require_xvfb


RC = r"""
HISTFILE=/dev/null
if [[ -n $TEST_P10K ]]; then
  typeset -g POWERLEVEL9K_DISABLE_CONFIGURATION_WIZARD=true
  typeset -g POWERLEVEL9K_LEFT_PROMPT_ELEMENTS=(dir status)
  typeset -g POWERLEVEL9K_RIGHT_PROMPT_ELEMENTS=()
  source "$TEST_P10K"
fi
trial() {
  local name=$1
  shift
  timeout 12 "$@"
  print -r -- "$name $?" >> "$HOME/results"
}
run_probes() {
  [[ -t 1 && -o interactive && -n $ZSH_VERSION ]]
  print "zsh $?" >> "$HOME/results"
  (( ${+_ghostty_state} && ${+functions[_ghostty_precmd]} ))
  print "shell_hooks $?" >> "$HOME/results"
  [[ "$GHOSTTY_BIN_DIR" = "$TEST_PREFIX/bin" && "$GHOSTTY_RESOURCES_DIR" = "$TEST_PREFIX/share/ghostty" ]]
  print "resources $?" >> "$HOME/results"
  if [[ -n $TEST_P10K ]]; then
    (( ${+functions[p10k]} ))
    print "p10k $?" >> "$HOME/results"
  fi
  trial terminfo infocmp "$TERM"
  trial git git -c color.ui=always status --short --branch
  if (( $+commands[tmux] )); then
    trial tmux tmux -f /dev/null -L theseus new-session 'printf "tmux: 界 👋\n"; sleep 0.4; touch "$HOME/tmux-ran"'
    [[ -f "$HOME/tmux-ran" ]]
    print "tmux_child $?" >> "$HOME/results"
  fi
  if (( $+commands[nvim] )); then
    trial neovim nvim -u NONE -i NONE -n '+call setline(1,"Alpaca 界 👋")' '+redraw' '+sleep 300m' '+qa!'
  fi
  if (( $+commands[fastfetch] )); then trial fastfetch fastfetch --logo none -s terminal:shell; fi
  if (( $+commands[pinfetch] )); then trial pinfetch_help pinfetch --help; fi
  if [[ -n $TEST_CODEX ]]; then trial codex_version "$TEST_CODEX" --version; fi
  print done >> "$HOME/results"
}
print ready > "$HOME/ready"
"""


def run(binary, home, theme, codex):
    require_xvfb()
    env = isolated_env(home)
    for key in ("ENV", "BASH_ENV", "ZDOTDIR", "TMUX", "TMUX_PANE", "WAYLAND_DISPLAY",
                "GIT_DIR", "GIT_WORK_TREE", "SSH_AUTH_SOCK", "CODEX_HOME"):
        env.pop(key, None)
    home.joinpath(".zshrc").write_text(RC)
    env.update(SHELL=shutil.which("zsh") or "/bin/zsh", XDG_SESSION_TYPE="x11",
               GDK_BACKEND="x11", GSETTINGS_BACKEND="memory", LIBGL_ALWAYS_SOFTWARE="1",
               TEST_PREFIX=str(binary.parent.parent), TEST_P10K=theme, TEST_CODEX=codex,
               TMUX_TMPDIR=str(home), XDG_RUNTIME_DIR=str(home))
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=home, env=env, check=True)
    args = [binary, "--gtk-single-instance=false", "--shell-integration=zsh",
            "--command=" + env["SHELL"], "--working-directory=" + str(home)]
    proc = subprocess.Popen(args, cwd=home, env=env, stdin=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + 15
        while not (home / "ready").exists():
            if time.monotonic() > deadline or proc.poll() is not None:
                raise RuntimeError("Zsh never reached .zshrc")
            time.sleep(.1)
        time.sleep(1)
        (window,) = subprocess.check_output(
            ["xdotool", "search", "--onlyvisible", "--pid", str(proc.pid)],
            text=True, timeout=5).splitlines()
        subprocess.run(["xdotool", "windowfocus", "--sync", window], timeout=5, check=True)
        subprocess.run(["xdotool", "type", "--delay", "25", "run_probes"], timeout=5, check=True)
        subprocess.run(["xdotool", "key", "Return"], timeout=5, check=True)
        deadline = time.monotonic() + 100
        report = home / "results"
        while not (report.exists() and report.read_text().endswith("done\n")):
            if time.monotonic() > deadline or proc.poll() is not None:
                raise RuntimeError("incomplete app probes")
            time.sleep(.2)
        subprocess.run(["xdotool", "key", "ctrl+d"], timeout=5, check=True)
        status = proc.wait(timeout=10)
        results = dict(line.split() for line in report.read_text().splitlines()[:-1])
        print(json.dumps(dict(binary=binary.name, exit_status=status, results=results)))
        if status or any(int(code) for code in results.values()):
            raise SystemExit(1)
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--p10k", type=Path, help="path to a trusted Powerlevel10k theme")
    parser.add_argument("--codex", type=Path, help="path to the stock CLI for --version only")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        run(args.binary.absolute(), Path(tmp), str(args.p10k.absolute()) if args.p10k else "",
            str(args.codex.absolute()) if args.codex else "")
