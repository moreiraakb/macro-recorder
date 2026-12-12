# Third-party notices

Macro Recorder is released under the MIT License (see `LICENSE`). It uses the following
third-party software. Each component keeps its own license.

| Component | Used for | License |
|-----------|----------|---------|
| [pynput](https://github.com/moses-palmer/pynput) | Global mouse/keyboard listening and input simulation | LGPL-3.0 |
| [pystray](https://github.com/moses-palmer/pystray) | System tray icon (optional) | LGPL-3.0 |
| [Pillow](https://github.com/python-pillow/Pillow) | Image handling for the tray icon (optional) | HPND (MIT-CMU style) |
| Python, Tcl/Tk (`tkinter`) | Runtime and user interface | PSF License / Tcl-Tk License |

Build tools (not distributed as part of the application):
[PyInstaller](https://github.com/pyinstaller/pyinstaller) (GPL-2.0 with an exception that allows
bundled applications to use any license) and [Inno Setup](https://jrsoftware.org/isinfo.php)
(Inno Setup License).

## About the LGPL components

`pynput` and `pystray` are licensed under the GNU Lesser General Public License v3.0. Macro Recorder
uses them as unmodified libraries. You can obtain their complete source code from the links above
and replace them in a source installation (`pip install --upgrade pynput pystray`). The full text of
the license is available at <https://www.gnu.org/licenses/lgpl-3.0.html>.

This notice is provided in good faith and is not legal advice.
