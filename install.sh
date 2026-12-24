#!/usr/bin/env bash
# Ares Devtool installer
# - ensures runtimes via Odin (source of truth)
# - instala el comando `ares` y activa la integración de shell (ares setup)
#
# Dos modos, un solo contrato:
#   - Desde el repo (desarrollo): instalación editable desde el clon.
#   - One-liner curl (uso diario): MODO EMPAQUETADO — no clona nada; pip
#     instala el comando desde GitHub (@master) en el Python de Odín.
#     Actualizar con: ares update
#
# Uso (desde el repo):
#   bash install.sh
#
# Uso (one-liner, solo el comando, sin clon):
#   bash <(curl -fsSL --ssl-no-revoke https://raw.githubusercontent.com/x-aolivares/ares-devtool/master/install.sh)
#
# (la forma con pipe `curl ... | bash` también funciona, pero no puede recargar
#  la shell actual automáticamente; en ese caso ejecuta: eval "$(ares setup)")
#
# Variables opcionales:
#   ARES_GIT_URL       URL pip del paquete (default: git+https://github.com/x-aolivares/ares-devtool.git@master)
#   ARES_NO_RELOAD=1   no abrir una shell interactiva nueva al final
set -euo pipefail

ODIN_INSTALL_URL="${ODIN_INSTALL_URL:-https://raw.githubusercontent.com/x-aolivares/odin-devtool/master/install.sh}"

info() { printf '\033[0;36m[ares]\033[0m %s\n' "$*"; }
ok()   { printf '\033[0;32m[ok]\033[0m   %s\n' "$*"; }
warn() { printf '\033[1;33m[warn]\033[0m %s\n' "$*"; }

RUNNING_FROM_REPO=0
PACKAGED_MODE=0
REPO_DIR=""
ARES_GIT_URL="${ARES_GIT_URL:-git+https://github.com/x-aolivares/ares-devtool.git@master}"
ARES_RELEASE_REPO="${ARES_RELEASE_REPO:-x-aolivares/ares-devtool}"
ARES_HOME="$HOME/.ares"

resolve_repo() {
  # 1) Si el script vive dentro del repo, úsalo. Con `bash <(curl ...)` el
  # BASH_SOURCE es /dev/fd/NN: este chequeo no matchea y cae al clonado.
  local src="${BASH_SOURCE[0]:-}"
  if [ -n "$src" ] && [ -f "$src" ]; then
    local script_dir
    script_dir="$(cd "$(dirname "$src")" 2>/dev/null && pwd || true)"
    if [ -n "$script_dir" ] && [ -f "$script_dir/pyproject.toml" ] && grep -q 'ares-devtool' "$script_dir/pyproject.toml" 2>/dev/null; then
      REPO_DIR="$script_dir"
      RUNNING_FROM_REPO=1
      return
    fi
  fi
  # 2) Si el cwd es el repo.
  if [ -f "./pyproject.toml" ] && grep -q 'ares-devtool' ./pyproject.toml 2>/dev/null; then
    REPO_DIR="$(pwd)"
    RUNNING_FROM_REPO=1
    return
  fi
  # 3) Modo curl (fuera del repo): MODO EMPAQUETADO — no se clona nada.
  # El comando `ares` se instala con pip desde GitHub (master) en el Python
  # de Odín; el usuario de día a día no necesita el código fuente. Para
  # actualizar: `ares update`. El modo editable queda para correr este
  # script dentro de un clon (desarrollo).
  PACKAGED_MODE=1
  REPO_DIR=""
  RUNNING_FROM_REPO=0
}

resolve_repo

# Registrar la ruta en el registro único de Odín (odin open ares) — solo en
# modo repo: en modo empaquetado no hay clon que registrar.
# Canónico: ~/.odin/state/deps/repos/ares.path (el legacy state/repos/ se
# escribe también por compat con Odín viejo). Best-effort.
if [ -n "$REPO_DIR" ]; then
  mkdir -p "$HOME/.odin/state/deps/repos" "$HOME/.odin/state/repos" 2>/dev/null && printf '%s\n' "$REPO_DIR" > "$HOME/.odin/state/deps/repos/ares.path" 2>/dev/null && printf '%s\n' "$REPO_DIR" > "$HOME/.odin/state/repos/ares.path" 2>/dev/null || true
fi

bootstrap_odin_python() {
  info "Asegurando runtimes via Odin..."
  local _auth=()
  if [ -n "${GITHUB_TOKEN:-}" ]; then _auth=(-H "Authorization: Bearer $GITHUB_TOKEN");
  elif [ -n "${GH_TOKEN:-}" ]; then _auth=(-H "Authorization: Bearer $GH_TOKEN"); fi
  bash <(curl -fsSL --ssl-no-revoke "${_auth[@]}" "$ODIN_INSTALL_URL") --service ares-devtool --need python

  # resolve python (prefer odin). En Windows `python3` suele ser el stub de la
  # Microsoft Store ("Python was not found"): está en el PATH pero no corre.
  # Por eso cada candidato se prueba ejecutando `-V` (mismo criterio que Odin).
  PYTHON=""
  for c in "$HOME/.odin/tools/python/current/python.exe" "$HOME/.odin/tools/python/current/bin/python3" "$HOME/.odin/tools/python/python.exe" "$HOME/.odin/tools/python/bin/python3" python3 python; do
    if [ -x "$c" ] || command -v "$c" >/dev/null 2>&1; then
      if "$c" -V >/dev/null 2>&1; then PYTHON="$c"; break; fi
    fi
  done
  [ -n "$PYTHON" ] || { echo "[err] Python no encontrado tras bootstrap de Odin" >&2; exit 1; }
}

install_ares_binary() {
  info "[backend] Intentando instalar Ares binario (self-contained)..."
  local os arch asset url tmp bin_dir uname_s uname_m
  uname_s="$(uname -s 2>/dev/null || echo unknown)"
  uname_m="$(uname -m 2>/dev/null || echo unknown)"
  case "$uname_s" in
    MINGW*|MSYS*|CYGWIN*|Windows_NT) os="windows" ;;
    Darwin) os="macos" ;;
    Linux) os="linux" ;;
    *) os="linux" ;;
  esac
  case "$uname_m" in
    x86_64|amd64|AMD64) arch="x64" ;;
    arm64|aarch64) arch="arm64" ;;
    *) arch="x64" ;;
  esac
  asset="ares-${os}-${arch}"
  [ "$os" = "windows" ] && asset="${asset}.exe"

  url="https://github.com/${ARES_RELEASE_REPO}/releases/latest/download/${asset}"
  tmp="$(mktemp 2>/dev/null || mktemp -t ares-bin)"
  info "[backend] Descargando $url"
  if ! curl -fsSL --ssl-no-revoke "$url" -o "$tmp"; then
    warn "[backend] No se encontró binario precompilado ($asset). Se usará fallback pip."
    rm -f "$tmp" 2>/dev/null || true
    return 1
  fi

  bin_dir="$ARES_HOME/bin"
  mkdir -p "$bin_dir"
  if [ "$os" = "windows" ]; then
    mv "$tmp" "$bin_dir/ares.exe"
  else
    mv "$tmp" "$bin_dir/ares"
    chmod +x "$bin_dir/ares"
  fi
  case ":$PATH:" in *:"$bin_dir":*) ;; *) export PATH="$bin_dir:$PATH" ;; esac
  ok "[backend] Ares binario instalado en $bin_dir"
  return 0
}

# --- Instalación -------------------------------------------------------------
ARES_BIN_ONLY=0
if [ "$PACKAGED_MODE" = "1" ]; then
  if install_ares_binary; then
    ARES_BIN_ONLY=1
    ok "ares-devtool instalado (binario self-contained)."
  else
    warn "Fallback a instalación pip (requiere Python/Odin)."
    bootstrap_odin_python
    info "Instalando el comando ares (fallback pip, sin clon) con $PYTHON ..."
  fi
else
  bootstrap_odin_python
  info "Instalando ares-devtool (editable) con $PYTHON ..."
fi

if [ "$ARES_BIN_ONLY" != "1" ]; then
  # Índice público por defecto: el corporativo (JFrog) puede servir artefactos
  # corruptos (ej. setuptools con hash 0 bytes). Ver doc de Codespace.
  export PIP_INDEX_URL="${PIP_INDEX_URL:-https://pypi.org/simple}"
  unset PIP_EXTRA_INDEX_URL PIP_NO_INDEX 2>/dev/null || true
  "$PYTHON" -m pip install --upgrade pip -i "$PIP_INDEX_URL" >/dev/null 2>&1 || true
  "$PYTHON" -m pip install -i "$PIP_INDEX_URL" "setuptools>=68" wheel >/dev/null 2>&1 || true
  if [ "$PACKAGED_MODE" = "1" ]; then
    "$PYTHON" -m pip install --force-reinstall --upgrade -i "$PIP_INDEX_URL" "$ARES_GIT_URL"
  else
    "$PYTHON" -m pip install -e "$REPO_DIR" -i "$PIP_INDEX_URL" --no-build-isolation
  fi
  ok "ares-devtool instalado."
fi

# Dejar `ares` en el PATH de esta sesión: el entrypoint queda en el
# Scripts/bin del Python usado. Ojo: en Windows hay que normalizar la ruta a
# formato shell (`/c/Users/...`): con el `:` de la unidad, bash lo tomaría
# como separador de PATH y `command -v ares` no encontraría el comando.

win_to_posix() {
  local p="${1//\\//}"
  if [ "${#p}" -ge 3 ] && [ "${p:1:1}" = ":" ] && [ "${p:2:1}" = "/" ]; then
    local drive
    drive="$(printf '%s' "${p:0:1}" | tr '[:upper:]' '[:lower:]')"
    p="/${drive}${p:2}"
  fi
  printf '%s' "$p"
}

persist_path() {
  local dir="$1"
  local name="${2:-Ares}"
  local rc="$HOME/.bashrc"
  [ -f "$rc" ] || touch "$rc"
  if ! grep -Fq "$dir" "$rc" 2>/dev/null; then
    printf '\n# %s\nexport PATH="%s:$PATH"\n' "$name" "$dir" >> "$rc"
    ok "PATH actualizado en ~/.bashrc ($name)"
  fi
}

ARES_SCRIPTS=""
if [ "${ARES_BIN_ONLY:-0}" = "1" ]; then
  ARES_SCRIPTS="$ARES_HOME/bin"
  persist_path "$ARES_SCRIPTS" "Ares"
else
  ARES_SCRIPTS="$("$PYTHON" -c "from ares_devtool.config import path_entry; print(path_entry())" 2>/dev/null || true)"
  if [ -z "$ARES_SCRIPTS" ]; then
    ARES_SCRIPTS="$("$PYTHON" -c "import sys, pathlib; p = pathlib.Path(sys.executable).parent; print(p / 'Scripts' if p.name != 'bin' else p)" 2>/dev/null || true)"
    ARES_SCRIPTS="$(win_to_posix "$ARES_SCRIPTS")"
  fi
fi

case ":$PATH:" in
  *":$ARES_SCRIPTS:"*) ;;
  *) [ -n "$ARES_SCRIPTS" ] && export PATH="$ARES_SCRIPTS:$PATH" ;;
esac
hash -r 2>/dev/null || true

# En modo binario, Ares persiste su propio PATH. En modo pip, Odín ya persistió
# el Scripts/bin del Python usado.

# Activar la integración de shell: persiste el bloque en ~/.bashrc (lo que
# stdout de ares setup trae como código no se puede eval-uar desde este
# proceso hijo hacia la terminal del usuario; la shell interactiva de abajo
# lo sourcea al arrancar).
if command -v ares >/dev/null 2>&1; then
  info "Activando integración de shell (ares setup)..."
  ares setup >/dev/null || warn "ares setup terminó con advertencias (revisá arriba)."
fi

echo
ok "Instalación completa. Todo listo."
echo

# Cargar la integración automáticamente: si la terminal es interactiva
# (stdin+stdout son TTY y el script no vino por pipe), reemplazamos este
# proceso por una shell interactiva nueva que ya tiene `ares` en el PATH y
# el bloque de ~/.bashrc activo — equivalente al `eval "$(ares setup)"`
# manual. NO aplica a `curl ... | bash` (stdin es pipe) ni con ARES_NO_RELOAD=1.
if [ -t 0 ] && [ -t 1 ] && [ -z "${ARES_NO_RELOAD:-}" ]; then
  info "Abriendo una nueva shell con ares listo..."
  exec "${SHELL:-bash}" -i
fi

echo "Siguientes pasos:"
echo "  source ~/.bashrc              # cargar PATH/bloque en esta terminal"
echo "  eval \"\$(ares setup)\"        # alternativa: activar sin recargar la shell"
echo "  ares                          # usar la herramienta"
