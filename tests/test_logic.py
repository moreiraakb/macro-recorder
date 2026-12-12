"""Pure-logic tests (no window is created)."""
import json
import tempfile
from pathlib import Path

from macro_recorder import app
from macro_recorder.app import keyboard, mouse


def setup_module(_module=None):
    app.set_language("en", save=False)


# ---------- macro data ----------
def test_new_macro_defaults():
    m = app.new_macro("Test")
    assert m["mode"] == "once" and m["trigger"] is None and m["events"] == []
    assert (m["speed"], m["gap"], m["jitter"], m["loops"], m["infinite"]) == (1.0, 0.0, 0.0, 1, True)
    assert (m["app"], m["relative"], m["background"], m["origin"]) == ("", False, False, None)
    assert m["relmouse"] is False and m["hwkeys"] is True
    assert app.new_macro("A")["id"] != app.new_macro("A")["id"]


def test_clean_opts_clamps_bad_values():
    o = app.clean_opts({"speed": "abc", "gap": -5, "jitter": 500, "loops": 0, "infinite": 0})
    assert o["speed"] == 1.0 and o["gap"] == 0.0 and o["jitter"] == 100 and o["loops"] == 1
    assert o["infinite"] is False
    assert app.clean_opts({"speed": "2,5"})["speed"] == 2.5          # decimal comma


def test_clean_place_validates_origin():
    assert app.clean_place({"origin": {"app": "a.exe", "x": "1", "y": 2}})["origin"] is None
    p = app.clean_place({"app": " Notepad.EXE ", "origin": {"app": "a.exe", "x": 1.7, "y": 2}})
    assert p["app"] == "notepad.exe" and p["origin"] == {"app": "a.exe", "x": 1, "y": 2}


# ---------- triggers and shortcuts ----------
def test_split_tid_and_labels():
    assert app.split_tid("ctrl+shift+key:x") == (["ctrl", "shift"], "key", "x")
    assert app.split_tid("key:vk:65") == ([], "key", "vk:65")
    assert app.split_tid("ctrl+mouse:x1") == (["ctrl"], "mouse", "x1")
    assert app.trigger_label("ctrl+shift+key:x") == "Ctrl + Shift + X"
    assert app.trigger_label("key:x") == "Key X"
    assert app.trigger_label(None) == "No activation button"
    assert app.trigger_short("ctrl+mouse:x1") == "Ctrl+Side 1"
    assert app.hotkey_label("alt+key:Key.f9") == "Alt+F9"


def test_modifier_prefix_is_ordered_and_can_exclude_itself():
    assert app.tid_prefix({"shift", "ctrl"}) == "ctrl+shift+"
    assert app.tid_prefix({"ctrl"}, exclude="ctrl") == ""


def test_key_id_ignores_case_and_control_characters():
    KC = keyboard.KeyCode
    assert app.key_id(KC(vk=88, char="X")) == "x"
    assert app.key_id(KC(vk=88, char="\x18")) == "x"          # Ctrl+X sends a control character
    assert app.key_id(KC(vk=112, char=None)) == "vk:112"
    assert app.key_id(keyboard.Key.f8) == "Key.f8"


def test_default_hotkeys_are_valid_and_distinct():
    hk = app.DEFAULT_HOTKEYS
    assert len(set(hk.values())) == 3 and all(app.valid_hotkey(v) for v in hk.values())
    assert not app.valid_hotkey("mouse:x1") and not app.valid_hotkey(None)


# ---------- events ----------
def test_describe_events():
    assert app.describe({"type": "click", "pressed": True, "button": "x2", "x": 1, "y": 2}) == (
        "Mouse", "▼ side 2 click   (1, 2)")
    assert app.describe({"type": "wait", "secs": 1.5}) == ("Wait", "1.5 s")
    assert app.describe({"type": "rel", "dx": 4, "dy": -2}) == ("Move", "Δ (4, -2)")
    assert app.describe({"type": "text", "text": "hi\n", "t": 0})[1] == "“hi↵”"


def test_wait_duration_counts_only_for_wait_events():
    assert app.dur({"type": "wait", "secs": 2}) == 2.0
    assert app.dur({"type": "key", "key": "a", "pressed": True}) == 0.0


def test_hardware_key_mapping():
    assert app.hw_key_info("Key.enter") == (0x0D, 0)
    assert app.hw_key_info("Key.ctrl_l") == (0xA2, 0)
    assert app.hw_key_info("Key.f8") == (0x77, 0)
    assert app.hw_key_info("vk:65") == (65, 0)


# ---------- settings ----------
def test_settings_roundtrip():
    old = app.SETTINGS_FILE
    app.SETTINGS_FILE = str(Path(tempfile.mkdtemp()) / "settings.json")
    try:
        assert app.get_setting("missing", 7) == 7
        app.set_setting("tray", False)
        app.set_setting("language", "es")
        assert app.get_setting("tray") is False
        assert json.loads(Path(app.SETTINGS_FILE).read_text("utf-8"))["language"] == "es"
        assert app.load_language() == "es"
    finally:
        app.SETTINGS_FILE = old


def test_corrupt_settings_fall_back_to_defaults():
    old = app.SETTINGS_FILE
    path = Path(tempfile.mkdtemp()) / "settings.json"
    path.write_text("{not json", "utf-8")
    app.SETTINGS_FILE = str(path)
    try:
        assert app.load_language() == "en" and app.load_hotkeys() == app.DEFAULT_HOTKEYS
    finally:
        app.SETTINGS_FILE = old


# ---------- background mode (window messages) ----------
class FakeApi:
    def __init__(self):
        self.posts = []

    def find_hwnd(self, exe):
        return 77 if exe == "notepad.exe" else None

    def is_window(self, h):
        return True

    def window_rect(self, h):
        return (300, 250, 900, 700)

    def client_origin(self, h):
        return (308, 281)

    def deepest_child(self, h, cx, cy):
        return (88, cx - 10, cy - 5)

    def focus_hwnd(self, h):
        return 99

    def post(self, h, m, w, lp):
        self.posts.append((h, m, w, lp))
        return True

    def vk_for_char(self, ch):
        return ord(ch.upper()) if ch.isalnum() else 0

    def scan(self, vk):
        return vk + 1


def _sender(origin=None):
    api = FakeApi()
    return api, app.BackgroundSender(api, "notepad.exe", origin or {"app": "notepad.exe", "x": 100, "y": 100})


def test_background_prepare_reports_problems():
    assert app.BackgroundSender(FakeApi(), "other.exe", None).prepare(False) == "window"
    assert app.BackgroundSender(FakeApi(), "notepad.exe", None).prepare(True) == "origin"
    assert app.BackgroundSender(FakeApi(), "notepad.exe", None).prepare(False) is None


def test_background_click_is_translated_to_window_coordinates():
    api, s = _sender()
    assert s.prepare(True) is None
    s.event({"type": "click", "x": 150, "y": 160, "button": "left", "pressed": True})
    s.event({"type": "click", "x": 150, "y": 160, "button": "left", "pressed": False})
    lp = (24 << 16) | 32                      # (150-100-8-10, 160-100-31-5)
    assert api.posts == [(88, 0x200, 0, lp), (88, 0x201, 1, lp), (88, 0x202, 0, lp)]


def test_background_keys_and_unreleased_state():
    api, s = _sender()
    s.prepare(False)
    s.event({"type": "key", "key": "a", "pressed": True})
    assert [(m, w) for _h, m, w, _l in api.posts] == [(0x100, 65), (0x102, 97)]   # key down + WM_CHAR
    s.finish()                                 # releases what is still "down"
    assert api.posts[-1][1] == 0x101


def test_background_ctrl_shortcuts_send_no_character():
    api, s = _sender()
    s.prepare(False)
    for key, pressed in (("Key.ctrl_l", True), ("c", True), ("c", False), ("Key.ctrl_l", False)):
        s.event({"type": "key", "key": key, "pressed": pressed})
    assert not any(m == 0x102 for _h, m, _w, _l in api.posts)
    assert [m for _h, m, _w, _l in api.posts] == [0x100, 0x101]


def test_background_ignores_mouse_without_reference_window():
    api, s = _sender()
    s.origin = None
    s.prepare(False)
    s.event({"type": "move", "x": 1, "y": 1})
    assert api.posts == []


def test_mouse_button_enum_has_side_buttons():
    assert hasattr(mouse.Button, "left") and "x1" in app.BG_BUTTONS
