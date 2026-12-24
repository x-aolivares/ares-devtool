"""Comandos de administración: existen, pero no generan alias corto.

setup/teardown/doctor. El resto (listar, versión, crear comandos,
regenerar aliases) ya lo cubren `ares --help`, `ares --version`,
`ares-reload` (función de shell generada) y el scaffold directo:
no se mantienen comandos propios para eso.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from ..config import BASHRC, BASH_PROFILE, SHORTCUTS_FILE, scripts_dir, shell_path, short
from ..registry import command
from ..shell import block, setup as setup_shell, teardown as teardown_shell  # noqa: F401  (block usado por doctor)


@command("setup", "Instala la integración con Git Bash", shortcut=False)
def setup_cmd(a) -> int:
    return setup_shell()


@command("teardown", "Deshace setup (bloques, archivo y aliases)", shortcut=False)
def teardown_cmd(a) -> int:
    return teardown_shell()


def _editable_repo_root() -> Path | None:
    """Raíz del clon si ares está instalado editable (modo desarrollo)."""
    pkg_dir = Path(__file__).resolve().parent.parent  # .../ares_devtool
    for cand in pkg_dir.parents:
        if "site-packages" in cand.parts:
            continue
        marker = cand / "pyproject.toml"
        if marker.is_file() and "ares-devtool" in marker.read_text(encoding="utf-8", errors="ignore"):
            return cand
    return None


@command("update", "Actualiza el comando ares (pip desde master; editable si hay clon)", shortcut=False)
def update_cmd(a) -> int:
    """Reinstala ares y refresca la integración de shell.

    Empaquetado (one-liner, sin clon): pip install --force-reinstall desde
    GitHub @master. Editable (clon de desarrollo): git pull + reinstall
    editable. Al final corre setup para regenerar bloque/aliases.

    En Windows el propio `ares.exe` en ejecución bloquea su reemplazo
    (WinError 32 al desinstalar el paquete viejo): por eso, salvo en el
    proceso hijo ya desprendido (ARES_UPDATE_INNER=1), acá solo se lanza
    el updater en segundo plano y este proceso sale enseguida.
    """
    if sys.platform == "win32" and os.environ.get("ARES_UPDATE_INNER") != "1":
        log_dir = Path.home() / ".ares"
        log_dir.mkdir(parents=True, exist_ok=True)
        log = log_dir / "update.log"
        env = dict(os.environ, ARES_UPDATE_INNER="1")
        with open(log, "w", encoding="utf-8") as lf:
            subprocess.Popen(
                [sys.executable, "-m", "ares_devtool.cli", "update"],
                stdout=lf,
                stderr=subprocess.STDOUT,
                env=env,
                creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
                close_fds=True,
            )
        print(f"ares update: actualizando en segundo plano (log: {log})")
        print("En unos segundos, reabrí la terminal (o `ares-reload`) y listo.")
        return 0
    root = _editable_repo_root()
    if root is not None:
        print(f"ares update: modo desarrollo (editable en {root})")
        pull = subprocess.run(["git", "pull", "--ff-only"], cwd=str(root))
        if pull.returncode != 0:
            print("ares update: git pull falló, se continúa con el código actual", file=sys.stderr)
        cmd = [sys.executable, "-m", "pip", "install", "-e", str(root), "--no-build-isolation"]
    else:
        url = os.environ.get(
            "ARES_GIT_URL", "git+https://github.com/x-aolivares/ares-devtool.git@master"
        )
        print("ares update: modo empaquetado (pip desde GitHub @master, sin clon)")
        cmd = [sys.executable, "-m", "pip", "install", "--force-reinstall", "--upgrade", url]
    rc = subprocess.run(cmd).returncode
    if rc != 0:
        print(f"ares update: pip falló (rc={rc})", file=sys.stderr)
        return rc
    setup_shell()
    from importlib.metadata import version

    print(f"ares {version('ares_devtool')} actualizado")
    return 0


@command("uninstall", "Desinstala ares (binario/config/integración shell)", shortcut=False)
def uninstall_cmd(a) -> int:
    """Desinstala Ares (modo binario/pip)."""
    # Quitar integración de shell
    try:
        teardown_shell()
    except Exception as e:
        print(f"ares uninstall: warning al limpiar shell: {e}", file=sys.stderr)

    # Quitar binario self-contained
    ares_home = Path.home() / ".ares"
    bin_dir = ares_home / "bin"
    for name in ("ares.exe", "ares"):
        p = bin_dir / name
        try:
            if p.exists():
                # en Windows no se puede borrar el exe en ejecución; renombrar
                if os.name == "nt" and getattr(sys, "frozen", False):
                    try:
                        p.rename(p.with_suffix(p.suffix + ".old"))
                    except OSError:
                        pass
                else:
                    p.unlink()
        except OSError:
            pass
    try:
        if bin_dir.exists() and not any(bin_dir.iterdir()):
            bin_dir.rmdir()
    except OSError:
        pass
    try:
        if ares_home.exists() and not any(ares_home.iterdir()):
            ares_home.rmdir()
    except OSError:
        pass

    # Quitar config generada
    cfg = Path.home() / ".config" / "ares"
    shutil.rmtree(cfg, ignore_errors=True)

    # Si fue instalado por pip (modo legacy), intentar desinstalar paquete
    if not getattr(sys, "frozen", False):
        subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "ares-devtool"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # limpiar PATH añadido por instalador binario en bashrc
    rc = BASHRC
    if rc.exists():
        try:
            lines = rc.read_text(encoding="utf-8", errors="ignore").splitlines()
            out = []
            i = 0
            while i < len(lines):
                line = lines[i]
                if line.strip() == "# Ares" and i + 1 < len(lines) and ".ares/bin" in lines[i + 1]:
                    i += 2
                    if i < len(lines) and lines[i].strip() == "":
                        i += 1
                    continue
                out.append(line)
                i += 1
            rc.write_text("\n".join(out).rstrip() + "\n", encoding="utf-8")
        except OSError:
            pass

    print("ares desinstalado. Abrí una terminal nueva para refrescar el PATH.")
    return 0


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
