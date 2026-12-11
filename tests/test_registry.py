from ares_devtool.cli import build_parser
from ares_devtool.registry import COMMANDS


def test_comandos_de_admin_no_generan_alias():
    for name in ("setup", "teardown", "doctor"):
        assert COMMANDS[name].shortcut is False


def test_alias_son_los_shortcuts_nomas():
    aliases = [c.name for c in COMMANDS.values() if c.shortcut]
    assert "pull" in aliases
    assert "setup" not in aliases


def test_pull_con_rama_y_flag():
    ns = build_parser().parse_args(["pull", "develop", "--checkout"])
    assert ns.source_branch == "develop"
    assert ns.checkout is True
    assert ns.remote == "origin"


def test_pull_sin_args_usa_defaults():
    ns = build_parser().parse_args(["pull"])
    assert ns.source_branch is None
    assert ns.checkout is False


def test_alias_viejos_siguen_funcionando():
    # Compatibilidad: los nombres anteriores resuelven al mismo comando.
    for old, new in (("gfp", "pull"), ("mrun", "run"), ("mbump", "version"),
                     ("gaw-all", "worktrees"), ("gsync-all", "sync")):
        assert COMMANDS[old] is COMMANDS[new]


def test_sin_relleno():
    # Fuera por diseño: lo cubren git, `ares --help/--version` o `odin open`.
    # ("version" quedó libre: hoy es el verbo de poms, no la versión instalada.)
    for gone in ("gcp", "gco", "list", "new", "reload"):
        assert gone not in COMMANDS
    assert COMMANDS["version"].help.startswith("actualiza versiones")



