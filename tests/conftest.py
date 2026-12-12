"""Test setup.

* Never touches the real user data: APPDATA points to a temporary folder.
* If tkinter / pynput cannot be imported (headless Linux CI, minimal Python builds...), light
  stand-ins are installed so the pure-logic tests can still run. On Windows the real modules are used.
"""
import enum
import os
import sys
import tempfile
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="macro_recorder_test_")


def _install_stubs():
    class W:
        def __init__(self, *a, **k):
            self.kw = dict(k)

        def configure(self, *a, **k):
            self.kw.update(k)

        config = configure

        def cget(self, name):
            return self.kw.get(name, "#101010")

        def __getattr__(self, name):
            if name.startswith("__"):
                raise AttributeError(name)
            return lambda *a, **k: 0

    class Var:
        def __init__(self, value=None, **k):
            self.v = value

        def get(self):
            return self.v

        def set(self, v):
            self.v = v

        def trace_add(self, *a):
            pass

    tk = types.ModuleType("tkinter")
    for name in ("Canvas", "Frame", "Label", "Tk", "Toplevel", "Entry", "Listbox", "PhotoImage"):
        setattr(tk, name, type(name, (W,), {}))
    tk.StringVar = tk.BooleanVar = Var
    tk.TclError = type("TclError", (Exception,), {})
    ttk = types.ModuleType("tkinter.ttk")
    for name in ("Entry", "Combobox", "Spinbox", "Treeview", "Scrollbar", "Checkbutton", "Style"):
        setattr(ttk, name, type(name, (W,), {}))
    font = types.ModuleType("tkinter.font")
    font.Font = type("Font", (W,), {"measure": lambda self, t: 7 * len(t)})
    fd, mb = types.ModuleType("tkinter.filedialog"), types.ModuleType("tkinter.messagebox")
    tk.ttk, tk.font, tk.filedialog, tk.messagebox = ttk, font, fd, mb
    sys.modules.update({"tkinter": tk, "tkinter.ttk": ttk, "tkinter.font": font,
                        "tkinter.filedialog": fd, "tkinter.messagebox": mb})

    names = ("f1 f2 f3 f4 f5 f6 f7 f8 f9 f10 f11 f12 esc enter tab space backspace delete insert home "
             "end page_up page_down left right up down caps_lock num_lock scroll_lock print_screen "
             "pause menu shift shift_l shift_r ctrl ctrl_l ctrl_r alt alt_l alt_r alt_gr cmd cmd_l "
             "cmd_r").split()
    Key = enum.Enum("Key", {n: i for i, n in enumerate(names)})

    class KeyCode:
        def __init__(self, vk=None, char=None, **k):
            self.vk, self.char = vk, char

        @classmethod
        def from_vk(cls, vk, **k):
            return cls(vk=vk)

        @classmethod
        def from_char(cls, char, **k):
            return cls(char=char)

    class Idle:
        def __init__(self, *a, **k):
            pass

        def start(self):
            pass

        def stop(self):
            pass

    Button = enum.Enum("Button", "left right middle x1 x2")
    kb, ms = types.ModuleType("pynput.keyboard"), types.ModuleType("pynput.mouse")
    kb.Key, kb.KeyCode, kb.Controller, kb.Listener = Key, KeyCode, Idle, Idle
    ms.Button, ms.Controller, ms.Listener = Button, Idle, Idle
    pk = types.ModuleType("pynput")
    pk.keyboard, pk.mouse = kb, ms
    sys.modules.update({"pynput": pk, "pynput.keyboard": kb, "pynput.mouse": ms})


try:
    import tkinter  # noqa: F401
    from pynput import keyboard, mouse  # noqa: F401
except Exception:
    _install_stubs()
