#!/usr/bin/env bash
set -euo pipefail

# Zero-config installer for Linux and macOS.
# Creates a local virtual environment (.venv), installs mdcv2pdf + pinned dependencies,
# and symlinks `cv2pdf` into ~/.local/bin for direct shell use (bash, zsh, fish).

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${SCRIPT_DIR}/.venv"
PYTHON_BIN="${PYTHON:-python3}"

if ! command -v "${PYTHON_BIN}" >/dev/null 2>&1; then
  echo "Error: ${PYTHON_BIN} not found. Please install Python 3.10+ first." >&2
  exit 1
fi

echo "Installing mdcv2pdf into ${VENV_DIR} ..."
if [ ! -d "${VENV_DIR}" ]; then
  "${PYTHON_BIN}" -m venv "${VENV_DIR}"
fi

"${VENV_DIR}/bin/pip" install --upgrade pip >/dev/null 2>&1 || true
if [ -f "${SCRIPT_DIR}/requirements.txt" ]; then
  "${VENV_DIR}/bin/pip" install -r "${SCRIPT_DIR}/requirements.txt"
fi
"${VENV_DIR}/bin/pip" install --no-build-isolation --no-deps "${SCRIPT_DIR}"

mkdir -p "${HOME}/.local/bin"
ln -sf "${VENV_DIR}/bin/cv2pdf" "${HOME}/.local/bin/cv2pdf"

echo ""
echo "Installed: $("${VENV_DIR}/bin/cv2pdf" --version)"
echo "Symlinked: ${HOME}/.local/bin/cv2pdf -> ${VENV_DIR}/bin/cv2pdf"
if [[ ":${PATH}:" != *":${HOME}/.local/bin:"* ]]; then
  echo "Note: Add ${HOME}/.local/bin to your PATH:"
  echo "  bash/zsh: export PATH=\"\$HOME/.local/bin:\$PATH\""
  echo "  fish:     fish_add_path ~/.local/bin"
fi
echo ""
echo "Try: cv2pdf --list-templates"
