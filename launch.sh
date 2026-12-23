#!/usr/bin/env bash
set -euo pipefail

# Zero-config launcher for Linux and macOS.
# Auto-provisions .venv on first run and forwards all arguments to `cv2pdf`.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${SCRIPT_DIR}/.venv"
PYTHON_BIN="${PYTHON:-python3}"

if [ ! -x "${VENV_DIR}/bin/cv2pdf" ]; then
  echo "First run: provisioning virtual environment in ${VENV_DIR} ..." >&2
  "${PYTHON_BIN}" -m venv "${VENV_DIR}"
  if [ -f "${SCRIPT_DIR}/requirements.txt" ]; then
    "${VENV_DIR}/bin/pip" install -r "${SCRIPT_DIR}/requirements.txt" >&2
  fi
  "${VENV_DIR}/bin/pip" install --no-build-isolation --no-deps "${SCRIPT_DIR}" >&2
fi

exec "${VENV_DIR}/bin/cv2pdf" "$@"
