"""Guards the translation table: a missing or inconsistent string is caught here, not by users."""
import ast
import re
from pathlib import Path

from macro_recorder import app

SOURCE = Path(app.__file__).read_text(encoding="utf-8")
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def _table():
    return app._TABLE


def test_every_literal_T_call_has_a_translation():
    keys = {row[0] for row in _table()}
    missing = []
    for node in ast.walk(ast.parse(SOURCE)):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "T"
                and node.args and isinstance(node.args[0], ast.Constant)
                and node.args[0].value not in keys):
            missing.append((node.lineno, node.args[0].value))
    assert not missing, f"T() keys missing from the table: {missing}"


def test_translations_are_complete_and_placeholders_match():
    for pt, en, es in _table():
        assert pt and en and es, f"empty translation for {pt!r}"
        assert set(PLACEHOLDER.findall(pt)) == set(PLACEHOLDER.findall(en)) == set(PLACEHOLDER.findall(es)), pt


def test_switching_language():
    try:
        app.set_language("en", save=False)
        assert app.T("Gravar") == "Record"
        app.set_language("es", save=False)
        assert app.T("Gravar") == "Grabar"
        app.set_language("pt", save=False)
        assert app.T("Gravar") == "Gravar"
        app.set_language("xx", save=False)          # unknown -> English
        assert app.LANG == "en"
        assert app.T("{n} ações", n=3) == "3 actions"
    finally:
        app.set_language("en", save=False)


def test_message_follows_custom_global_shortcuts():
    try:
        app.set_language("en", save=False)
        app.apply_hotkeys({"rec": "ctrl+key:Key.f8", "play": "key:Key.f9", "stop": "key:Key.f10"})
        assert app.T("Pronto. Carregue em F8 para gravar.") == "Ready. Press Ctrl+F8 to record."
    finally:
        app.apply_hotkeys(app.DEFAULT_HOTKEYS)
    assert app.T("Pronto. Carregue em F8 para gravar.") == "Ready. Press F8 to record."
