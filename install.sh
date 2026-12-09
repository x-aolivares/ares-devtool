#!/usr/bin/env bash
# Ares Devtool installer
# - ensures runtimes via Odin (source of truth)
# - installs this package (editable)
set -euo pipefail

ODIN_INSTALL_URL="${ODIN_INSTALL_URL:-https://raw.githubusercontent.com/x-aolivares/odin-devtool/master/install.sh}"

info() { printf '\033[0;36m[ares]\033[0m %s\n' "$*"; }
ok()   { printf '\033[0;32m[ok]\033[0m   %s\n' "$*"; }
warn() { printf '\033[1;33m[warn]\033[0m %s\n' "$*"; }

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$SCRIPT_DIR"

info "Asegurando runtimes via Odin..."
bash <(curl -fsSL --ssl-no-revoke "$ODIN_INSTALL_URL") --service ares-devtool --need python

# resolve python (prefer odin)
PYTHON=""
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1; then PYTHON="$c"; break; fi
done
# windows embedded python installed by odin
if [ -z "$PYTHON" ] && [ -x "$HOME/.odin/tools/python/python.exe" ]; then
  PYTHON="$HOME/.odin/tools/python/python.exe"
fi
[ -n "$PYTHON" ] || { echo "[err] Python no encontrado tras bootstrap de Odin" >&2; exit 1; }

info "Instalando ares-devtool (editable) con $PYTHON ..."
"$PYTHON" -m pip install --upgrade pip >/dev/null 2>&1 || true
"$PYTHON" -m pip install -e "$REPO_DIR"
ok "ares-devtool instalado."
