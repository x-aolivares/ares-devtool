from ares_devtool.shell import generate, install


def test_reload_regenera_shortcuts(tmp_path, monkeypatch):
    monkeypatch.setattr(generate, "CONFIG_DIR", tmp_path)
    target = tmp_path / "shortcuts.sh"
    monkeypatch.setattr(generate, "SHORTCUTS_FILE", target)

    assert install.reload() == 0

    content = target.read_text(encoding="utf-8")
    assert "gaw()" in content
    assert "ares-reload()" in content


def test_shortcuts_no_sombran_builtins(tmp_path, monkeypatch):
    """Ningún shortcut puede llamarse como un builtin de bash.

    El caso real: `local()` sombaba el builtin `local` y cada prompt
    (git ps1, odin(), perfiles) que hacía `local var=...` terminaba
    llamando a `ares local var=...` con errores de regex/parsing.
    `ares local` sigue existiendo; solo se omite el alias pelado.
    """
    monkeypatch.setattr(generate, "CONFIG_DIR", tmp_path)
    target = tmp_path / "shortcuts.sh"
    monkeypatch.setattr(generate, "SHORTCUTS_FILE", target)

    names = generate.generate()

    content = target.read_text(encoding="utf-8")
    fn_lines = content.splitlines()
    for reserved in generate.RESERVED_SHELL_NAMES:
        # Anclado al inicio de línea: `mlocal()` contiene `local()` como
        # substring pero no es la función `local`.
        assert not any(line.startswith(f"{reserved}()") for line in fn_lines), reserved
        assert reserved not in names
    assert not any(line.startswith("local()") for line in fn_lines)
    # El alias no reservado del mismo comando sí se genera.
    assert "mlocal() {" in content
    assert "mlocal" in names
