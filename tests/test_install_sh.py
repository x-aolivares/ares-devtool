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
    # Modo curl: clona/actualiza en $PWD/ares-devtool.
    assert "ares-devtool.git" in text
    assert "ARES_INSTALL_DIR" in text
    assert "git clone" in text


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


def test_install_sh_activates_shell_and_puts_ares_on_path():
    text = _text()
    # PATH de la sesión para el entrypoint recién instalado.
    assert 'export PATH="$ARES_SCRIPTS:$PATH"' in text
    # Activa la integración (persiste bloque en ~/.bashrc).
    assert "ares setup" in text
    # Recarga interactiva solo si es TTY (nunca via curl|bash).
    assert "ARES_NO_RELOAD" in text
    assert 'exec "${SHELL:-bash}" -i' in text
