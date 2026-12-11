"""Genera ~/.config/ares/shortcuts.sh - 100% derivado, nunca se edita a mano."""
from __future__ import annotations

from ..config import CONFIG_DIR, SHORTCUTS_FILE, shell_path
from ..registry import COMMANDS

HEADER = """\
# generado por ares-devtool - no editar a mano
# regenerar con:  ares-reload   (o  ares reload && . ~/.config/ares/shortcuts.sh)
"""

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
        names.append(cmd.name)
        if cmd.bash:
            lines.append(f"{cmd.name}() {{ {cmd.bash} ; }}")
        else:
            lines.append(f'{cmd.name}() {{ ares {cmd.name} "$@" ; }}')
        # Alias viejos (compatibilidad): mismo cuerpo, nombre anterior.
        for alias in cmd.aliases:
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