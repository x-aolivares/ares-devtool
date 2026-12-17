#!/usr/bin/env bash
# Ares Devtool installer
# - ensures runtimes via Odin (source of truth)
# - installs this package (editable)
# - activa la integración de shell (ares setup: bloque + aliases)
#
# Uso (desde el repo):
#   bash install.sh
#
# Uso (one-liner, instala/clona si hace falta):
#   bash <(curl -fsSL --ssl-no-revoke https://raw.githubusercontent.com/x-aolivares/ares-devtool/master/install.sh)
#
# (la forma con pipe `curl ... | bash` también funciona, pero no puede recargar
#  la shell actual automáticamente; en ese caso ejecuta: eval "$(ares setup)")
#
# Variables opcionales:
#   ARES_REPO_URL      URL git para clonar (default: origin de este repo)
#   ARES_INSTALL_DIR   Directorio destino si se clona (default: $PWD/ares-devtool)
#   ARES_NO_RELOAD=1   no abrir una shell interactiva nueva al final
set -euo pipefail

ODIN_INSTALL_URL="${ODIN_INSTALL_URL:-https://raw.githubusercontent.com/x-aolivares/odin-devtool/master/install.sh}"

info() { printf '\033[0;36m[ares]\033[0m %s\n' "$*"; }
ok()   { printf '\033[0;32m[ok]\033[0m   %s\n' "$*"; }
warn() { printf '\033[1;33m[warn]\033[0m %s\n' "$*"; }

RUNNING_FROM_REPO=0
REPO_DIR=""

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
  # 3) Modo curl (fuera del repo): clonar/actualizar.
  local install_dir="${ARES_INSTALL_DIR:-$PWD/ares-devtool}"
  local repo_url="${ARES_REPO_URL:-https://github.com/x-aolivares/ares-devtool.git}"
  if [ -d "$install_dir/.git" ]; then
    info "Repo existente en $install_dir — actualizando..."
    git -C "$install_dir" pull --ff-only || warn "No se pudo actualizar (continuando con la copia local)"
  else
    info "Clonando ares-devtool en $install_dir ..."
    command -v git >/dev/null 2>&1 || { echo "[err] git no está instalado. Instalá Git (incluye Git Bash en Windows) y volvé a intentar." >&2; exit 1; }
    git clone "$repo_url" "$install_dir"
  fi
  REPO_DIR="$install_dir"
  RUNNING_FROM_REPO=0
}

resolve_repo

# Registrar la ruta en el registro único de Odín (odin open ares).
# Odín es la fuente única: ~/.odin/state/repos/ares.path. Best-effort.
mkdir -p "$HOME/.odin/state/repos" 2>/dev/null && printf '%s\n' "$REPO_DIR" > "$HOME/.odin/state/repos/ares.path" 2>/dev/null || true

info "Asegurando runtimes via Odin..."
_auth=()
if [ -n "${GITHUB_TOKEN:-}" ]; then _auth=(-H "Authorization: Bearer $GITHUB_TOKEN");
elif [ -n "${GH_TOKEN:-}" ]; then _auth=(-H "Authorization: Bearer $GH_TOKEN"); fi
bash <(curl -fsSL --ssl-no-revoke "${_auth[@]}" "$ODIN_INSTALL_URL") --service ares-devtool --need python

# resolve python (prefer odin). En Windows `python3` suele ser el stub de la
# Microsoft Store ("Python was not found"): está en el PATH pero no corre.
# Por eso cada candidato se prueba ejecutando `-V` (mismo criterio que Odin).
PYTHON=""
for c in "$HOME/.odin/tools/python/python.exe" "$HOME/.odin/tools/python/bin/python3" python3 python; do
  if [ -x "$c" ] || command -v "$c" >/dev/null 2>&1; then
    if "$c" -V >/dev/null 2>&1; then PYTHON="$c"; break; fi
  fi
done
[ -n "$PYTHON" ] || { echo "[err] Python no encontrado tras bootstrap de Odin" >&2; exit 1; }

info "Instalando ares-devtool (editable) con $PYTHON ..."
# Índice público por defecto: el corporativo (JFrog) puede servir artefactos
# corruptos (ej. setuptools con hash 0 bytes). Ver doc de Codespace.
export PIP_INDEX_URL="${PIP_INDEX_URL:-https://pypi.org/simple}"
unset PIP_EXTRA_INDEX_URL PIP_NO_INDEX 2>/dev/null || true
"$PYTHON" -m pip install --upgrade pip -i "$PIP_INDEX_URL" >/dev/null 2>&1 || true
"$PYTHON" -m pip install -i "$PIP_INDEX_URL" "setuptools>=68" wheel >/dev/null 2>&1 || true
"$PYTHON" -m pip install -e "$REPO_DIR" -i "$PIP_INDEX_URL" --no-build-isolation
ok "ares-devtool instalado."

# Dejar `ares` en el PATH de esta sesión: el entrypoint queda en el
# Scripts/bin del Python usado. Ojo: en Windows hay que normalizar la ruta a
# formato shell (`/c/Users/...`): con el `:` de la unidad, bash lo tomaría
# como separador de PATH y `command -v ares` no encontraría el comando.
# Lo hace config.path_entry() (helper del propio paquete); el fallback es el
# mismo helper de Horus/Odin en bash puro.
win_to_posix() {
  local p="${1//\\//}"
  if [ "${#p}" -ge 3 ] && [ "${p:1:1}" = ":" ] && [ "${p:2:1}" = "/" ]; then
    local drive
    drive="$(printf '%s' "${p:0:1}" | tr '[:upper:]' '[:lower:]')"
    p="/${drive}${p:2}"
  fi
  printf '%s' "$p"
}

ARES_SCRIPTS="$("$PYTHON" -c "from ares_devtool.config import path_entry; print(path_entry())" 2>/dev/null || true)"
if [ -z "$ARES_SCRIPTS" ]; then
  ARES_SCRIPTS="$("$PYTHON" -c "import sys, pathlib; p = pathlib.Path(sys.executable).parent; print(p / 'Scripts' if p.name != 'bin' else p)" 2>/dev/null || true)"
  ARES_SCRIPTS="$(win_to_posix "$ARES_SCRIPTS")"
fi
case ":$PATH:" in
  *":$ARES_SCRIPTS:"*) ;;
  *) [ -n "$ARES_SCRIPTS" ] && export PATH="$ARES_SCRIPTS:$PATH" ;;
esac
hash -r 2>/dev/null || true

# En Windows, PowerShell/CMD leen el PATH de Usuario del sistema (no
# ~/.bashrc): persistir ahí el Scripts de `ares` para que exista fuera de Bash.
case "$(uname -s 2>/dev/null || echo unknown)" in
  MINGW*|MSYS*|CYGWIN*)
    if [ -n "$ARES_SCRIPTS" ] && command -v powershell.exe >/dev/null 2>&1; then
      _win_dir="$(cygpath -w "$ARES_SCRIPTS" 2>/dev/null || win_to_posix "$ARES_SCRIPTS")"
      powershell.exe -NoProfile -Command "
        \$p = [Environment]::GetEnvironmentVariable('Path', 'User')
        \$parts = @()
        if (\$p) { \$parts = \$p -split ';' | Where-Object { \$_ -ne '' } }
        if (\$parts -notcontains '$_win_dir') {
          [Environment]::SetEnvironmentVariable('Path', ((\$parts + '$_win_dir') -join ';'), 'User')
        }
      " >/dev/null 2>&1 || true
      info "PATH de Usuario de Windows actualizado: $_win_dir"
    fi
    ;;
esac

if command -v ares >/dev/null 2>&1; then
  ok "ares: $(command -v ares)"
else
  warn "ares no quedó en PATH en esta sesión. Revisá $ARES_SCRIPTS."
fi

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
