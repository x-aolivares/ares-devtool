"""install.sh es el bootstrap: debe poder correrse como one-liner (curl|bash <(...)).

Estos tests fijan ese contrato para que no vuelva a romperse en silencio:
con `bash <(curl ...)` el BASH_SOURCE es /dev/fd/NN y el script tiene que
resolver el repo clonando, no asumiendo que vive dentro del repo.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
INSTALL_SH = REPO_ROOT / "install.sh"


def _text():
    return INSTALL_SH.read_text(encoding="utf-8")


def test_install_sh_resolves_repo_for_curl_mode():
    text = _text()
    assert "resolve_repo()" in text
    # Modo curl = EMPAQUETADO: pip desde GitHub (@master), sin clonar nada.
    # El usuario de día a día solo necesita el comando `ares`.
    assert "PACKAGED_MODE=1" in text
    assert "ARES_GIT_URL" in text
    assert "git+https://github.com/x-aolivares/ares-devtool.git@master" in text
    assert "git clone" not in text


def test_install_sh_works_from_repo_and_cwd():
    text = _text()
    # Dentro del repo (BASH_SOURCE real) y desde el cwd del repo.
    assert 'grep -q \'ares-devtool\' "$script_dir/pyproject.toml"' in text
    assert "ares-devtool' ./pyproject.toml" in text


def test_install_sh_does_not_break_on_dev_fd_source():
    """El bug original: SCRIPT_DIR="..." con BASH_SOURCE=/dev/fd/63 resolvía
    a /dev/fd y `pip install -e /dev/fd` explotaba."""
    text = _text()
    assert 'SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"' not in text
    assert 'REPO_DIR="$SCRIPT_DIR"' not in text


def test_install_sh_probes_python_candidates():
    """En Windows `python3` puede ser el stub de Microsoft Store: hay que
    probar ejecutando `-V`, no solo `command -v`."""
    text = _text()
    assert '"$c" -V >/dev/null 2>&1' in text
    assert ".odin/tools/python/python.exe" in text


def test_install_sh_normalizes_scripts_path_for_shell():
    """Findings P1 de Codex (PR #11): en Git Bash, prependir `C:\\...` al PATH
    rompe el comando porque bash toma el `:` como separador. La ruta tiene
    que venir normalizada de config.path_entry() (formato /c/...); el
    fallback usa win_to_posix en bash puro (sin expansiones bash-4)."""
    text = _text()
    assert "from ares_devtool.config import path_entry" in text
    assert "win_to_posix()" in text
    assert r"${1//\\//}" in text
    # Nada de `${var,,}` (bash 4): con `env -i`/sh cae a error aritmético.
    assert ",," not in text.split("ARES_SCRIPTS=")[-1].split("\n")[0]


UNINSTALL_SH = REPO_ROOT / "uninstall.sh"


def test_uninstall_sh_exists_and_is_runnable():
    assert UNINSTALL_SH.is_file()
    text = UNINSTALL_SH.read_text(encoding="utf-8")
    assert "uninstall" in text.lower()


def test_uninstall_sh_resolves_repo_like_horus():
    text = UNINSTALL_SH.read_text(encoding="utf-8")
    assert "resolve_repo()" in text
    assert "RUNNING_FROM_REPO" in text
    # Fuera del repo: detecta el clon en el cwd o el legacy en ~.
    assert 'INSTALL_DIR="${ARES_INSTALL_DIR:-$PWD/ares-devtool}"' in text
    assert 'LEGACY_INSTALL_DIR="$HOME/ares-devtool"' in text


def test_uninstall_sh_deletes_clone_outside_repo_only():
    """La regla de Horus: fuera del repo se borra el clon; dentro, no."""
    text = UNINSTALL_SH.read_text(encoding="utf-8")
    body = text.split("maybe_remove_repo() {", 1)[1].split("\n}\n", 1)[0]
    assert 'RUNNING_FROM_REPO:-0' in body and '"1"' in body  # no borra dentro
    assert 'rm -rf "$target"' in body  # sí borra fuera
    # Nunca borra si el objetivo ES el cwd actual.
    assert '"$target")' in body or '"$target"/*' in body


def test_uninstall_sh_undoes_install_artifacts():
    text = UNINSTALL_SH.read_text(encoding="utf-8")
    # Paquete Python (entrypoint `ares`).
    assert "pip uninstall" in text and "ares-devtool" in text
    # Integración de shell (los dos rc + el archivo generado).
    assert 'remove_ares_block "$HOME/.bashrc"' in text
    assert 'remove_ares_block "$HOME/.bash_profile"' in text
    assert 'rm -f "$HOME/.config/ares/shortcuts.sh"' in text
    # Consumidor en Odin (GC).
    assert "--service ares-devtool --release" in text


def test_install_sh_activates_shell_and_puts_ares_on_path():
    text = _text()
    # PATH de la sesión para el entrypoint recién instalado.
    assert 'export PATH="$ARES_SCRIPTS:$PATH"' in text
    # Activa la integración (persiste bloque en ~/.bashrc).
    assert "ares setup" in text
    # Recarga interactiva solo si es TTY (nunca via curl|bash).
    assert "ARES_NO_RELOAD" in text
    assert 'exec "${SHELL:-bash}" -i' in text
