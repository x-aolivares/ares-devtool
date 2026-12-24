"""Comandos de administración: existen, pero no generan alias corto.

setup/teardown/doctor/update/uninstall.
"""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

from ..config import BASHRC, BASH_PROFILE, SHORTCUTS_FILE, scripts_dir, shell_path, short
from ..registry import command
from ..shell import block, setup as setup_shell, teardown as teardown_shell  # noqa: F401  (block usado por doctor)

ARES_HOME = Path.home() / ".ares"
RELEASE_REPO = os.environ.get("ARES_RELEASE_REPO", "x-aolivares/ares-devtool")


def _reload_shell_after_change(reason: str) -> None:
    """Abre una shell nueva para que el cambio quede cargado (mismo patrón que install)."""
    if os.environ.get("ARES_NO_RELOAD") == "1":
        return
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return
    shell = os.environ.get("SHELL", "bash")
    print(f"[ares] {reason}")
    print("[ares] Abriendo una nueva shell con los cambios aplicados...")
    os.execvp(shell, [shell, "-i"])


def _is_binary_mode() -> bool:
    if getattr(sys, "frozen", False):
        return True
    exe = Path(sys.argv[0]).resolve() if sys.argv and sys.argv[0] else None
    if exe and str(exe).replace("\\", "/").startswith(str(ARES_HOME).replace("\\", "/")):
        return True
    return False


def _release_asset_name() -> str:
    system = platform.system().lower()
    machine = platform.machine().lower()
    if system.startswith("win"):
        os_name, ext = "windows", ".exe"
    elif system == "darwin":
        os_name, ext = "macos", ""
    else:
        os_name, ext = "linux", ""
    arch = "arm64" if machine in ("arm64", "aarch64") else "x64"
    return f"ares-{os_name}-{arch}{ext}"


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


@command("update", "Actualiza el comando ares", shortcut=False)
def update_cmd(a) -> int:
    """Actualiza ares. Binario: descarga release. Pip/dev: flujo anterior."""
    if _is_binary_mode():
        asset = _release_asset_name()
        url = f"https://github.com/{RELEASE_REPO}/releases/latest/download/{asset}"
        bin_dir = ARES_HOME / "bin"
        dest = bin_dir / ("ares.exe" if os.name == "nt" else "ares")
        bin_dir.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".download")
        print(f"ares update: descargando {asset}...")
        try:
            urllib.request.urlretrieve(url, tmp)
        except Exception as e:
            print(f"ares update: no se pudo descargar el binario: {e}", file=sys.stderr)
            return 1
        if os.name == "nt":
            # no se puede reemplazar el exe en ejecución; dejarlo como .new y avisar
            new_path = dest.with_suffix(dest.suffix + ".new")
            try:
                if new_path.exists():
                    new_path.unlink()
            except OSError:
                pass
            tmp.rename(new_path)
            print("ares update: binario descargado.")
            print(f"Para aplicar la actualización en Windows, cerrá esta terminal y ejecutá:")
            print(f'  mv -f "{new_path}" "{dest}"')
            print("O reinstalá con el one-liner.")
            return 0
        # unix: reemplazo directo
        try:
            if dest.exists():
                dest.unlink()
        except OSError:
            pass
        tmp.rename(dest)
        dest.chmod(0o755)
        print("ares actualizado (binario).")
        _reload_shell_after_change("Actualización completa.")
        return 0

    # pip mode (legacy/dev)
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
    _reload_shell_after_change("Actualización completa.")
    return 0


def _clean_bashrc_ares_path() -> None:
    rc = BASHRC
    if not rc.exists():
        return
    try:
        lines = rc.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return
    out = []
    i = 0
    changed = False
    while i < len(lines):
        line = lines[i]
        # bloque simple agregado por instalador binario
        if line.strip() == "# Ares" and i + 1 < len(lines) and ".ares/bin" in lines[i + 1]:
            i += 2
            if i < len(lines) and lines[i].strip() == "":
                i += 1
            changed = True
            continue
        out.append(line)
        i += 1
    if changed:
        try:
            rc.write_text("\n".join(out).rstrip() + "\n", encoding="utf-8")
        except OSError:
            pass


@command("uninstall", "Desinstala ares (binario/config/integración shell)", shortcut=False)
def uninstall_cmd(a) -> int:
    """Desinstala Ares (modo binario/pip)."""
    binary = _is_binary_mode()

    # Quitar integración de shell (silencioso/limpio para binario)
    try:
        block.remove(BASHRC)
        block.remove(BASH_PROFILE)
        SHORTCUTS_FILE.unlink(missing_ok=True)
    except Exception:
        pass
    _clean_bashrc_ares_path()

    # Quitar binario self-contained
    bin_dir = ARES_HOME / "bin"
    for name in ("ares.exe", "ares"):
        p = bin_dir / name
        try:
            if p.exists():
                # en Windows no se puede borrar el exe en ejecución; renombrar
                if os.name == "nt" and getattr(sys, "frozen", False) and p.resolve() == Path(sys.executable).resolve():
                    p.rename(p.with_suffix(p.suffix + ".old"))
                else:
                    p.unlink()
        except OSError:
            pass
    try:
        if bin_dir.exists() and not any(bin_dir.iterdir()):
            bin_dir.rmdir()
    except OSError:
        pass
    # limpiar .old si no hay nada más
    try:
        if ARES_HOME.exists():
            leftovers = list(ARES_HOME.iterdir())
            if leftovers and all(x.name.endswith('.old') or x.name in ('update.log',) for x in leftovers):
                # en ejecución no podemos borrar el .old propio; dejar para próxima vez
                pass
            if not any(ARES_HOME.iterdir()):
                ARES_HOME.rmdir()
    except OSError:
        pass

    # Quitar config generada
    cfg = Path.home() / ".config" / "ares"
    shutil.rmtree(cfg, ignore_errors=True)

    # Si fue instalado por pip (modo legacy), intentar desinstalar paquete
    if not binary:
        subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "ares-devtool"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("ares desinstalado (pip).")
        _reload_shell_after_change("Desinstalación completa.")
        print("Abrí una terminal nueva para refrescar el PATH.")
        return 0

    print("ares desinstalado.")
    _reload_shell_after_change("Desinstalación completa.")
    print("Abrí una terminal nueva para refrescar el PATH.")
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

    bin_candidate = ARES_HOME / "bin" / ("ares.exe" if os.name == "nt" else "ares")
    pip_candidate = scripts_dir() / ("ares.exe" if sys.platform == "win32" else "ares")
    binary_ok = bin_candidate.exists() or pip_candidate.exists()
    shown = bin_candidate if bin_candidate.exists() else pip_candidate
    check(binary_ok, f"binario {short(shown)}", "reinstalá ares")
    if shutil.which("ares") is None:
        print("  aviso  ares no está en el PATH de esta sesión")
    check(block.installed(BASHRC), f"bloque en {short(BASHRC)}", "ares setup")

    profile_ok = block.has_text(BASH_PROFILE, ".bashrc")
    check(profile_ok, f"{short(BASH_PROFILE)} carga .bashrc", "ares setup")
    check(SHORTCUTS_FILE.exists(), f"generado: {short(SHORTCUTS_FILE)}", "ares setup")

    if problems:
        print(f'\n{problems} problema(s). Onboarding:  eval "$(ares setup)"')
        return 1
    print("\ntodo bien.")
    return 0
