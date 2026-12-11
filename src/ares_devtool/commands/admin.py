"""Comandos de administración: existen, pero no generan alias corto.

setup/teardown/doctor. El resto (listar, versión, crear comandos,
regenerar aliases) ya lo cubren `ares --help`, `ares --version`,
`ares-reload` (función de shell generada) y el scaffold directo:
no se mantienen comandos propios para eso.
"""
from __future__ import annotations

import shutil
import sys

from ..config import BASHRC, BASH_PROFILE, SHORTCUTS_FILE, scripts_dir, shell_path, short
from ..registry import command
from ..shell import block, setup as setup_shell, teardown as teardown_shell  # noqa: F401  (block usado por doctor)


@command("setup", "Instala la integración con Git Bash", shortcut=False)
def setup_cmd(a) -> int:
    return setup_shell()


@command("teardown", "Deshace setup (bloques, archivo y aliases)", shortcut=False)
def teardown_cmd(a) -> int:
    return teardown_shell()


@command("doctor", "Diagnóstico de la instalación", shortcut=False)
def doctor_cmd(a) -> int:
    problems = 0

    def check(ok: bool, label: str, fix: str = "") -> None:
        nonlocal problems
        print(f"  {'OK   ' if ok else 'FALLO'} {label}")
        if not ok:
            problems += 1
            if fix:
                print(f"         -> {fix}")

    check(shutil.which("git") is not None, "git en el PATH", "instalá git")
    check(sys.version_info >= (3, 14), f"python {sys.version.split()[0]} (>= 3.14)")

    binary = scripts_dir() / ("ares.exe" if sys.platform == "win32" else "ares")
    check(binary.exists(), f"binario {short(binary)}", "pip install -e .")
    if shutil.which("ares") is None:
        print("  aviso  no está en el PATH de Windows; en Git Bash sí lo está")
        print(f"         (el bloque agrega {shell_path(scripts_dir())})")
    check(block.installed(BASHRC), f"bloque en {short(BASHRC)}", "ares setup")

    profile_ok = block.has_text(BASH_PROFILE, ".bashrc")
    check(profile_ok, f"{short(BASH_PROFILE)} carga .bashrc", "ares setup")
    check(SHORTCUTS_FILE.exists(), f"generado: {short(SHORTCUTS_FILE)}", "ares setup")

    if problems:
        print(f'\n{problems} problema(s). Onboarding:  eval "$(ares setup)"')
        return 1
    print("\ntodo bien.")
    return 0
