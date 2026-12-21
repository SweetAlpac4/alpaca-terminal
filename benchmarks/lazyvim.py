#!/usr/bin/env python3
"""Run a trusted, installed LazyVim core in a disposable Neovim profile."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/alpaca"))
from benchmark import isolated_env
from smoke import require_xvfb

INIT = r"""
local root = vim.fn.stdpath("data") .. "/lazy/"
vim.opt.runtimepath:prepend(root .. "lazy.nvim")
vim.g.lazyvim_check_order = false
vim.opt.more = false
require("lazy").setup({
  spec = {
    { dir = root .. "snacks.nvim", lazy = false, priority = 1000, opts = {} },
    { dir = root .. "LazyVim", lazy = false, priority = 10000, config = function()
      local config = require("lazyvim.config")
      config.init()
      config.setup({colorscheme = "habamax", news = {lazyvim = false, neovim = false}})
    end },
  },
  install = {missing = false}, checker = {enabled = false},
  change_detection = {enabled = false}, pkg = {enabled = false}, rocks = {enabled = false},
})
local line = "Alpaca 界 👋"
vim.api.nvim_buf_set_lines(0, 0, -1, false, {line})
vim.cmd("redraw!")
vim.defer_fn(function()
  local result = {
    nvim = tostring(vim.version()), lazyvim = require("lazyvim.config").version,
    ui = #vim.api.nvim_list_uis() > 0, setup = LazyVim.config.did_init,
    very_lazy = vim.fn.exists(":LazyExtras") == 2,
    text = vim.api.nvim_get_current_line() == line, truecolor = vim.o.termguicolors,
    no_error = vim.v.errmsg == "",
  }
  vim.fn.writefile({vim.json.encode(result)}, vim.fn.expand("~/result"))
  vim.cmd("qa!")
end, 1000)
"""


def run(binary, plugins, home):
    env = isolated_env(home)
    for name in ("NVIM", "NVIM_LISTEN_ADDRESS", "NVIM_APPNAME", "VIMINIT", "VIMRUNTIME",
                 "VIM", "EXINIT", "XDG_CONFIG_DIRS", "LUA_PATH", "LUA_CPATH", "SSH_AUTH_SOCK"):
        env.pop(name, None)
    env["XDG_RUNTIME_DIR"] = str(home)
    env["GIT_TERMINAL_PROMPT"] = "0"
    config = Path(env["XDG_CONFIG_HOME"]) / "nvim"
    config.mkdir()
    (config / "init.lua").write_text(INIT)
    for plugin in ("LazyVim", "lazy.nvim", "snacks.nvim"):
        # Copy only plugin code. Exclude the user's profile, lock, sessions and Git metadata.
        target = Path(env["XDG_DATA_HOME"]) / "nvim/lazy" / plugin
        shutil.copytree(plugins / plugin / "lua", target / "lua")
    subprocess.run([binary.absolute(), "--gtk-single-instance=false", "-e",
                    shutil.which("nvim") or "nvim", "-i", "NONE", "-n"],
                   cwd=home, env=env, timeout=20, check=True)
    result = json.loads((home / "result").read_text())
    print(json.dumps(dict(binary=binary.name, **result), sort_keys=True))
    if not all(result.get(k) for k in ("lazyvim", "setup", "ui", "very_lazy", "text",
                                       "truecolor", "no_error")):
        raise RuntimeError("incomplete LazyVim setup")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("plugins", type=Path, help="trusted lazy.nvim plugin directory")
    args = parser.parse_args()
    require_xvfb()
    with tempfile.TemporaryDirectory() as tmp:
        run(args.binary, args.plugins, Path(tmp))
