#!/usr/bin/env bash
# Starts Rolls of Exile (formerly PoE2 Roller) on Linux from this folder: ./start-RollsOfExile.sh
# On the first launch it sets up the program's libraries in ~/.local/share/RollsOfExile/venv; later launches
# just open the program. Settings stay in this folder, next to poe2_roller.py.
# Needs Python 3.9+ with tkinter and venv:  sudo apt install python3-tk python3-venv
# For copying items: xclip (X11) or wl-clipboard (Wayland).
cd "$(dirname "$(readlink -f "$0")")" || exit 1
ROOT="${XDG_DATA_HOME:-$HOME/.local/share}/RollsOfExile"
VENV="$ROOT/venv"
PACKAGES="pyautogui pyperclip pynput"

usable() { "$1" -c "import sys, tkinter, venv; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >/dev/null 2>&1; }

PY=""
for p in "$VENV/bin/python3" "$(command -v python3)"; do
  if [ -n "$p" ] && [ -x "$p" ] && usable "$p"; then PY="$p"; break; fi
done
if [ -z "$PY" ]; then
  echo "Rolls of Exile needs Python 3.9 or newer with tkinter and venv."
  echo "On Ubuntu:  sudo apt install python3-tk python3-venv"
  exit 1
fi

if [ ! -x "$VENV/bin/python3" ]; then
  mkdir -p "$ROOT"
  "$PY" -m venv "$VENV" || { echo "Could not set up the program folder in $ROOT."; exit 1; }
fi
if ! "$VENV/bin/python3" -c "import pyautogui, pyperclip, pynput" >/dev/null 2>&1; then
  echo "Installing the program's libraries (first launch only)..."
  "$VENV/bin/python3" -m pip install --quiet --upgrade pip
  "$VENV/bin/python3" -m pip install --quiet $PACKAGES || { echo "Could not install $PACKAGES. Check the internet connection."; exit 1; }
fi

if ! command -v xclip >/dev/null 2>&1 && ! command -v xsel >/dev/null 2>&1 && ! command -v wl-copy >/dev/null 2>&1; then
  echo "Note: copying items needs a clipboard tool:  sudo apt install xclip wl-clipboard"
fi
if [ "${XDG_SESSION_TYPE:-}" = "wayland" ]; then
  echo "Note: on Wayland, clicking in the game may not work. Prices, checks and the planner do."
  echo "      For clicking, log in with \"Ubuntu on Xorg\"."
fi

exec "$VENV/bin/python3" poe2_roller.py "$@"
