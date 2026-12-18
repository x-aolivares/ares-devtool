"""Genera ~/.config/ares/shortcuts.sh - 100% derivado, nunca se edita a mano."""
from __future__ import annotations

from ..config import CONFIG_DIR, SHORTCUTS_FILE, shell_path
from ..registry import COMMANDS

HEADER = """\
# generado por ares-devtool - no editar a mano
# regenerar con:  ares-reload   (o  ares reload && . ~/.config/ares/shortcuts.sh)
"""

# Nombres que NUNCA se generan como función de shell: sombran builtins de
# bash y rompen todo lo que los usa por dentro — el prompt de git
# (`local ps1pc_start=...`), `odin()`, scripts de perfil. El caso real:
# `local()` delegaba a `ares local`, y cada prompt explotaba con el
# patrón/variables internas como argumento. Esos comandos se siguen
# invocando como `ares <nombre>`; solo se omite el alias pelado.
RESERVED_SHELL_NAMES = frozenset({
    ".", ":", "alias", "bg", "bind", "break", "builtin", "caller", "cd",
    "command", "continue", "declare", "dirs", "disown", "echo", "enable",
    "eval", "exec", "exit", "export", "false", "fc", "fg", "getopts",
    "hash", "help", "history", "jobs", "kill", "let", "local", "logout",
    "mapfile", "popd", "printf", "pushd", "pwd", "read", "readarray",
    "readonly", "return", "set", "shift", "shopt", "source", "suspend",
    "test", "times", "trap", "true", "type", "typeset", "ulimit", "umask",
    "unalias", "unset", "wait",
})

RELOAD_FN = f"""
ares-reload() {{
  ares reload || return $?
  . "{shell_path(SHORTCUTS_FILE)}"
  echo "shortcuts recargados"
}}
"""


def generate() -> list[str]:
    """Escribe shortcuts.sh y devuelve los nombres de las functions creadas."""
    names: list[str] = []
    lines = [HEADER]

    seen: set[str] = set()
    for name in sorted(COMMANDS):
        cmd = COMMANDS[name]
        if cmd.name in seen:
            continue  # alias: se genera a partir del nombre canónico
        seen.add(cmd.name)
        if not cmd.shortcut:
            continue
        # El nombre canónico puede ser un builtin (ej. `local`): se omite su
        # función pero los alias no reservados (ej. `mlocal`) sí se generan.
        if cmd.name not in RESERVED_SHELL_NAMES:
            names.append(cmd.name)
            if cmd.bash:
                lines.append(f"{cmd.name}() {{ {cmd.bash} ; }}")
            else:
                lines.append(f'{cmd.name}() {{ ares {cmd.name} "$@" ; }}')
        # Alias viejos (compatibilidad): mismo cuerpo, nombre anterior.
        for alias in cmd.aliases:
            if alias in RESERVED_SHELL_NAMES:
                continue
            names.append(alias)
            if cmd.bash:
                lines.append(f"{alias}() {{ {cmd.bash} ; }}")
            else:
                lines.append(f'{alias}() {{ ares {cmd.name} "$@" ; }}')

    lines.append(RELOAD_FN)

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    # newline="\n": bash no banca CRLF (Git for Windows lo tolera a medias,
    # pero `eval "$(ares reload)"` se rompe con el \r adentro de la ruta)
    with SHORTCUTS_FILE.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines))
    return names