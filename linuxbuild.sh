#!/usr/bin/env bash
# Builds the two Linux programs, the same pair build_exe.bat makes on Windows:
#   dist/RollsOfExile        (everything)
#   dist/RollsOfExile-Safe   (never clicks, types or moves the mouse)
# Run it from anywhere: ./linuxbuild.sh   (a few minutes the first time)
# Needs Python 3.9+ with tkinter and venv:  sudo apt install python3-tk python3-venv
# A program built here runs on Linux only, on systems about as new as this one.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

echo "============================================================"
echo " Building RollsOfExile and RollsOfExile-Safe for Linux"
echo "============================================================"

PY="$(command -v python3 || true)"
if [ -z "$PY" ] || ! "$PY" -c "import sys, tkinter, venv; sys.exit(0 if sys.version_info >= (3, 9) else 1)" 2>/dev/null; then
    echo
    echo "Python 3.9+ with tkinter and venv was not found."
    echo "On Ubuntu:  sudo apt install python3-tk python3-venv"
    exit 1
fi

if [ ! -x .build-venv/bin/python ]; then
    "$PY" -m venv .build-venv
fi
VPY=.build-venv/bin/python
"$VPY" -m pip install --quiet --upgrade pip
"$VPY" -m pip install --quiet -r requirements.txt

"$VPY" -m PyInstaller --noconfirm --clean --onefile --windowed --noupx \
    --name RollsOfExile \
    --hidden-import pynput.keyboard._xorg \
    --hidden-import pynput.mouse._xorg \
    --add-data "data:data" \
    poe2_roller.py

# The Safe edition: no automation, and without pyautogui (the library that presses keys and clicks).
# poe2_edition.py is switched to "safe" for this build only and always put back, even if the build fails.
cp poe2_edition.py poe2_edition.full
trap 'mv -f poe2_edition.full poe2_edition.py' EXIT
echo 'EDITION = "safe"' > poe2_edition.py
"$VPY" -m PyInstaller --noconfirm --clean --onefile --windowed --noupx \
    --name RollsOfExile-Safe \
    --hidden-import pynput.keyboard._xorg \
    --hidden-import pynput.mouse._xorg \
    --exclude-module pyautogui --exclude-module pymsgbox --exclude-module pytweening \
    --exclude-module pyscreeze --exclude-module mouseinfo --exclude-module pygetwindow \
    --add-data "data:data" \
    poe2_roller.py

echo
echo "============================================================"
echo " Finished. Two files:"
echo "   $(pwd)/dist/RollsOfExile        (everything)"
echo "   $(pwd)/dist/RollsOfExile-Safe   (no automation)"
echo " Settings and logs go in ~/.local/share/PoE2Roller when the built program runs."
echo "============================================================"
