#!/usr/bin/env bash
# Ares Devtool — desinstalador (mismo contrato que Horus).
#
# Deshace lo que install.sh + `ares setup` dejaron:
#   - el paquete Python (entrypoint `ares`)
#   - la integración de shell (bloque `# >>> ares >>>` en ~/.bashrc y
#     ~/.bash_profile, y ~/.config/ares/shortcuts.sh)
#   - el registro de consumidor en Odin (GC: borra solo lo que nadie más usa)
#   - el repo clonado, si se ejecuta FUERA del repo (dentro del repo NO
#     elimina el código fuente, para poder reinstalar sin volver a GitHub)
#
# Uso (one-liner, desde cualquier carpeta — p. ej. C:/Development/tools):
#   bash <(curl -fsSL --ssl-no-revoke https://raw.githubusercontent.com/x-aolivares/ares-devtool/master/uninstall.sh)
#
# Uso (dentro del repo):
#   bash uninstall.sh
#
# Variables opcionales:
#   ARES_INSTALL_DIR   Clon a buscar si se corre fuera del repo
#                      (default: $PWD/ares-devtool)
#   ARES_NO_RELOAD=1   no abrir una shell interactiva nueva al final
set -uo pipefail

# --- Colores (sin depender de rich; esto corre antes que el paquete) ---------
if [ -t 1 ]; then
  C_GREEN=$'\033[32m'; C_YELLOW=$'\033[33m'; C_CYAN=$'\033[36m'; C_RESET=$'\033[0m'
else
  C_GREEN=""; C_YELLOW=""; C_CYAN=""; C_RESET=""
fi
info()    { printf '%s[ares]%s %s\n' "$C_CYAN" "$C_RESET" "$*"; }
success() { printf '%s[ok]%s    %s\n' "$C_GREEN" "$C_RESET" "$*"; }
warn()    { printf '%s[warn]%s  %s\n' "$C_YELLOW" "$C_RESET" "$*"; }

ODIN_INSTALL_URL="${ODIN_INSTALL_URL:-https://raw.githubusercontent.com/x-aolivares/odin-devtool/master/install.sh}"
INSTALL_DIR="${ARES_INSTALL_DIR:-$PWD/ares-devtool}"
LEGACY_INSTALL_DIR="$HOME/ares-devtool"

RUNNING_FROM_REPO=0
REPO_DIR=""

# --- Localizar el repo (misma lógica que install.sh / Horus) -----------------
resolve_repo() {
  RUNNING_FROM_REPO=0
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
  if [ -f "./pyproject.toml" ] && grep -q 'ares-devtool' ./pyproject.toml 2>/dev/null; then
    REPO_DIR="$(pwd)"
    RUNNING_FROM_REPO=1
    return
  fi
  # Si no estamos dentro del repo, buscar el clon: en el cwd, en el legacy,
  # en el padre del CWD (p. ej. correr desde ~) y en las raíces legadas
  # conocidas de Windows. Solo se acepta si es ESTE repo (remoto ares-devtool).
  local cand
  for cand in "$INSTALL_DIR" "$LEGACY_INSTALL_DIR" "$(dirname "$PWD")/ares-devtool" "/c/Development/tools/ares-devtool" "/c/Development/ares-devtool"; do
    if [ -d "$cand/.git" ] && [ -f "$cand/pyproject.toml" ] && { git -C "$cand" remote get-url origin 2>/dev/null | grep -q 'ares-devtool'; }; then
      REPO_DIR="$cand"
      RUNNING_FROM_REPO=0
      return
    fi
  done
  REPO_DIR=""
  RUNNING_FROM_REPO=0
}

# --- Utilidades (mismo contrato que install.sh) ------------------------------
win_to_posix() {
  local p="${1//\\//}"
  if [ "${#p}" -ge 3 ] && [ "${p:1:1}" = ":" ] && [ "${p:2:1}" = "/" ]; then
    local drive
    drive="$(printf '%s' "${p:0:1}" | tr '[:upper:]' '[:lower:]')"
    p="/${drive}${p:2}"
  fi
  printf '%s' "$p"
}

find_python() {
  # Preferir el Python de Odin; probar ejecutando -V (el `python3` de Windows
  # suele ser el stub de Microsoft Store: está en el PATH pero no corre).
  local c
  for c in "$HOME/.odin/tools/python/python.exe" "$HOME/.odin/tools/python/bin/python3" python3 python; do
    if [ -x "$c" ] || command -v "$c" >/dev/null 2>&1; then
      if "$c" -V >/dev/null 2>&1; then printf '%s' "$c"; return 0; fi
    fi
  done
  return 1
}

remove_ares_block() {
  # Borra el bloque `# >>> ares >>>` ... `# <<< ares <<<` de un rc file,
  # incluidos los \n que install agregó alrededor (deja el archivo como estaba).
  # $1 = archivo. No toca nada si el marcador no está.
  local file="$1"
  [ -f "$file" ] || return 0
  grep -qF '# >>> ares >>>' "$file" || return 0
  local tmp
  tmp="$(mktemp "${file}.XXXXXX")"
  awk '
    BEGIN { skip=0; prev_blank=0; blank_line="" }
    {
      if (index($0, "# >>> ares >>>") > 0) { skip=1; blank_line=""; prev_blank=0; next }
      if (skip) {
        if (index($0, "# <<< ares <<<") > 0) { skip=0 }
        next
      }
      if (prev_blank) { print blank_line }
      if ($0 == "") { prev_blank=1; blank_line=$0; next }
      prev_blank=0
      print $0
    }
    END { if (prev_blank) print blank_line }
  ' "$file" > "$tmp"
  mv "$tmp" "$file"
  success "Bloque ares eliminado de $file"
}

# --- Desinstalación ----------------------------------------------------------

uninstall_package() {
  local py
  py="$(find_python || true)"
  if [ -z "$py" ]; then
    warn "[pkg] No se encontró un Python usable; se omite pip uninstall (revisá el entrypoint 'ares' si queda)."
    return 0
  fi

  info "[pkg] Desinstalando ares-devtool vía pip ($py) ..."
  if "$py" -m pip uninstall -y ares-devtool >/dev/null 2>&1; then
    success "[pkg] Paquete ares-devtool desinstalado."
  else
    # Falló (p. ej. el embed de Python no trae pip): NO decir que desinstaló.
    warn "[pkg] pip uninstall falló con $py (¿sin pip? ¿paquete no instalado ahí?). Se limpia el entrypoint residual igual."
  fi

  # Limpiar scripts/entrypoints residuales si quedaron (mismo patrón que Horus).
  local scripts_dir
  scripts_dir="$("$py" -c "import sys, pathlib; p = pathlib.Path(sys.executable).parent; print(p / 'Scripts' if p.name != 'bin' else p)" 2>/dev/null || true)"
  if [ -n "$scripts_dir" ]; then
    local name
    for name in ares ares.exe ares.cmd ares-script.py; do
      if [ -e "$scripts_dir/$name" ]; then
        rm -f "$scripts_dir/$name"
        success "[pkg] Entrypoint eliminado: $scripts_dir/$name"
      fi
    done
    # Simétrico a install: quitar el Scripts del PATH de Usuario de Windows.
    case "$(uname -s 2>/dev/null || echo unknown)" in
      MINGW*|MSYS*|CYGWIN*)
        if command -v powershell.exe >/dev/null 2>&1; then
          local win_dir
          win_dir="$(cygpath -w "$scripts_dir" 2>/dev/null || printf '%s' "$scripts_dir" | sed -E 's#^/([A-Za-z])/#\U\1:\\#; s#/#\\#g')"
          if [ -n "$win_dir" ]; then
            powershell.exe -NoProfile -Command "
              \$p = [Environment]::GetEnvironmentVariable('Path', 'User')
              if (\$p) {
                \$parts = \$p -split ';' | Where-Object { \$_ -ne '' -and \$_ -ne '$win_dir' }
                [Environment]::SetEnvironmentVariable('Path', (\$parts -join ';'), 'User')
              }
            " >/dev/null 2>&1 || true
            success "[pkg] PATH de Usuario limpio: $win_dir"
          fi
        fi
        ;;
    esac
  fi
}

uninstall_shell_integration() {
  info "[shell] Quitando bloque de ~/.bashrc / ~/.bash_profile y shortcuts..."
  remove_ares_block "$HOME/.bashrc"
  remove_ares_block "$HOME/.bash_profile"
  rm -f "$HOME/.config/ares/shortcuts.sh"
  success "[shell] Integración de shell eliminada."
}

release_odin_consumer() {
  if [ -n "$REPO_DIR" ] && [ -d "$REPO_DIR/.git" ]; then
    : # el consumidor se registra por servicio, no por repo: alcanza con el --release
  fi
  info "[odin] Liberando consumidor 'ares-devtool' (GC borra lo que nadie más usa) ..."
  local -a _auth=()
  if [ -n "${GITHUB_TOKEN:-}" ]; then _auth=(-H "Authorization: Bearer $GITHUB_TOKEN");
  elif [ -n "${GH_TOKEN:-}" ]; then _auth=(-H "Authorization: Bearer $GH_TOKEN"); fi
  if bash <(curl -fsSL --ssl-no-revoke "${_auth[@]}" "$ODIN_INSTALL_URL") --service ares-devtool --release; then
    success "[odin] Consumidor liberado."
  else
    warn "[odin] --release terminó con advertencias (si Odin no responde, liberá a mano: bash <(curl -fsSL --ssl-no-revoke $ODIN_INSTALL_URL) --service ares-devtool --release)"
  fi
}

maybe_remove_repo() {
  # Regla (igual que Horus):
  # - si se ejecuta DENTRO del repo: NO borrar el código fuente.
  # - si se ejecuta FUERA del repo: borrar el repo clonado por el instalador.
  if [ "${RUNNING_FROM_REPO:-0}" = "1" ]; then
    info "Repo no eliminado (estás dentro del repo)."
    return 0
  fi

  local target="${REPO_DIR:-$INSTALL_DIR}"
  if [ -z "$target" ] || [ ! -d "$target" ]; then
    info "No se detectó repo ares-devtool para eliminar."
    return 0
  fi

  local cwd
  cwd="$(pwd)"
  case "$cwd/" in
    "$target"/*|"$target")
      warn "No se elimina el repo porque es el directorio actual ($target)."
      return 0
      ;;
  esac

  info "Eliminando repo en $target ..."
  rm -rf "$target"
  success "Repo eliminado: $target"
}

verify_clean() {
  info "Verificando desinstalación ..."
  local leftovers=0

  if command -v ares >/dev/null 2>&1; then
    warn "El comando 'ares' todavía existe en PATH: $(command -v ares)"
    leftovers=1
  else
    success "Comando 'ares': no está en PATH"
  fi

  if [ -f "$HOME/.bashrc" ] && grep -qF '# >>> ares >>>' "$HOME/.bashrc"; then
    warn "Queda el bloque ares en ~/.bashrc"; leftovers=1
  else
    success "~/.bashrc: sin bloque ares"
  fi

  if [ -f "$HOME/.bash_profile" ] && grep -qF '# >>> ares >>>' "$HOME/.bash_profile"; then
    warn "Queda el bloque ares en ~/.bash_profile"; leftovers=1
  else
    success "~/.bash_profile: sin bloque ares"
  fi

  if [ -f "$HOME/.config/ares/shortcuts.sh" ]; then
    warn "Queda el archivo de shortcuts: ~/.config/ares/shortcuts.sh"; leftovers=1
  else
    success "shortcuts.sh: eliminado"
  fi

  local target="${REPO_DIR:-$INSTALL_DIR}"
  if [ "$RUNNING_FROM_REPO" != "1" ] && [ -n "$target" ] && [ -d "$target" ]; then
    warn "Queda el repo clonado: $target"; leftovers=1
  else
    success "Repo clonado: eliminado (o conservado: corrido desde dentro)"
  fi

  return $leftovers
}

# --- Main --------------------------------------------------------------------

main() {
  printf '\n%s=== ares-devtool uninstall ===%s\n\n' "$C_CYAN" "$C_RESET"

  resolve_repo
  if [ -n "$REPO_DIR" ]; then
    info "Repo detectado: $REPO_DIR (desde dentro: $RUNNING_FROM_REPO)"
  else
    info "Repo: no detectado (se desinstala paquete + shell + consumidor Odin)"
  fi
  echo

  uninstall_package
  echo
  uninstall_shell_integration
  echo
  release_odin_consumer
  echo
  maybe_remove_repo
  echo

  if verify_clean; then
    success "Desinstalación completa. No quedaron artefactos gestionados por ares."
  else
    warn "Desinstalación terminada con advertencias (revisar arriba)."
  fi

  echo
  # Recargar shell para que el PATH/bloque limpios apliquen en esta terminal.
  if [ -t 0 ] && [ -t 1 ] && [ -z "${ARES_NO_RELOAD:-}" ]; then
    info "Abriendo una nueva shell con el PATH limpio..."
    exec "${SHELL:-bash}" -i
  fi

  echo "Siguientes pasos:"
  echo "  source ~/.bashrc          # recargar PATH en esta terminal"
}

main "$@"
