<p align="center">
  <img src="assets/logo_256.png" alt="Macro Recorder logo" width="160">
</p>

<h1 align="center">Macro Recorder</h1>

<p align="center">
  Record, edit and replay mouse and keyboard actions on Windows.<br>
  Dark UI, per-macro triggers, an action editor, and English / Português / Español.
</p>

> **Status: beta (v0.1.x).** The logic is covered by automated tests, but the app is still being
> tested on real Windows machines. Expect rough edges and please
> [report them](../../issues/new/choose).

<!-- Add screenshots here, e.g.:
![Recorder tab](docs/images/recorder.png)
![Macros tab](docs/images/macros.png)
-->

## Features

**Recording and playback**
- Record mouse moves, clicks (including side buttons), scroll and keyboard input. Record mouse
  and keyboard, mouse only, or keyboard only.
- Replay with per-macro speed, pause between repetitions, repetition count or endless looping,
  and an optional random delay to make timing less mechanical.
- Pause and resume a running macro.

**Macro library and triggers**
- Keep many macros and switch between them.
- Start each macro with its own trigger: a key, a key combination such as `Ctrl+Shift+X`,
  a mouse button or a mouse side button.
- Run modes: **once**, **repeat while held**, or **toggle** (start / stop with the same trigger).
- Global shortcuts (default `F8` record, `F9` play/pause, `F10` stop) can be changed in Settings.

**Action editor**
- Edit, add, duplicate, delete and reorder actions; select several at once; undo / redo.
- Extra actions: **wait**, **type text**, **relative mouse move**.
- Import / export single macros as JSON files.

**Targeting a window**
- Run a macro only when a given application is in focus.
- Positions relative to an application window, so macros follow the window when it moves.
- Background mode: send input directly to a window instead of using the real mouse and keyboard
  (works with many classic Windows apps, see [Limitations](#limitations)).

**Games and 3D apps**
- Relative mouse movement and hardware scancodes for keys, because many programs ignore
  absolute cursor positions and Unicode key events.

**Application**
- System tray icon, optional start with Windows, single instance, "restart as administrator".
- Resizable window, full-screen mode (`F11`), English / Português / Español.

## Requirements

- Windows 10 or 11 (the app uses Windows APIs; Linux and macOS are not supported).
- To run from source: Python 3.10 or newer with `tkinter` (included in the python.org installer).

## Installation

### Option 1: installer (recommended)

1. Open the **Releases** page of this repository and download
   `MacroRecorder-<version>-Setup.exe` (or the portable `MacroRecorder.exe`).
2. Run the installer. It installs for the current user and does not need administrator rights.
3. Search for **Macro Recorder** in the Start menu.

Windows SmartScreen may warn that the app is unrecognised because the executable is not
code-signed yet. Verify the download against `SHA256SUMS.txt` from the same release, then choose
*More info → Run anyway*. Some antivirus programs also flag any tool that listens to the keyboard;
the full source code is here so you can inspect it or build it yourself.

### Option 2: from source

```powershell
git clone https://github.com/moreiraakb/macro-recorder.git
cd macro-recorder
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[tray]"
macro-recorder          # or: python -m macro_recorder
```

## Usage

### Quick start
1. Press **F8** (or the *Record* button) and perform some actions.
2. Press **F8** again to stop. The actions appear in the *Recorded actions* panel.
3. Press **F9** (or *Play*) to replay. Press **F9** again to pause, **F10** to stop.

### Trigger a macro with a key combination
1. Open the **Macros** tab and select a macro.
2. Next to *Activation* click **Set** and press, for example, `Ctrl+Shift+X`.
3. Choose a mode: *Run once*, *Repeat while held* or *Toggle on / off*.
4. Switch to any application and press the combination.

### Run only in one application
In the macro details, fill in **Application** (for example `notepad.exe`) or click
**Capture (3 s)** and focus the window. The trigger will only start the macro while that
application is in focus.

### Edit a recording
Select rows in the *Recorded actions* panel, change the form on the right and use **Apply to
selected**, **Add after**, **Duplicate**, **Delete**, **Move up / down**. `Ctrl+Z` / `Ctrl+Y`
undo and redo. Use the *Type* list to insert **Wait**, **Type text** (`\n` = Enter) or
**Move mouse (relative)** actions.

### Move or resize windows safely
Turn on **Positions relative to the window**, record (the first click defines the reference
window) or use **Pin now (3 s)** on an existing macro. Playback follows the window.

## Where your data lives

| What | Where |
|------|-------|
| Macros | `%APPDATA%\MacroRecorder\macros_library.json` |
| Settings (language, shortcuts, tray options) | `%APPDATA%\MacroRecorder\settings.json` |

Everything stays on your computer. **Macro Recorder does not use the network and has no
telemetry.** Be careful: a recording contains every key you pressed, including passwords, and is
stored as plain JSON. Do not share macro files or recordings you made while typing secrets.

## Limitations

- **Games.** Many 3D games read the mouse and keyboard directly from the system. Turn on
  *Relative mouse movement* and keep *Keyboard as hardware* enabled. Online games with
  anti-cheat can ignore or flag simulated input, and automation may break their rules.
  Use at your own risk; this project does not try to bypass anti-cheat systems.
- **Background mode** sends window messages. It works with many classic Windows programs, only
  partially with browsers and Electron apps, and not with games. `Ctrl` / `Alt` shortcuts do not
  work in this mode.
- **Elevated programs.** A normal-privilege Macro Recorder cannot control programs running as
  administrator; use *Restart as administrator* in Settings.
- Window-relative positions compensate for movement only, not for resizing or a different display
  scale.

## Responsible use

Use automation only on systems and software where it is allowed. Do not use macros to cheat in
games, to violate a service's terms, or to access accounts that are not yours. You are responsible
for how you use this tool.

## Development

```powershell
pip install -e ".[tray,dev]"
pytest                      # run the tests
ruff check src tests        # lint
installer\build_windows.bat # build MacroRecorder.exe and the installer (needs Inno Setup)
```

```
src/macro_recorder/   application code (currently a single large module, see the roadmap)
tests/                automated tests (pure logic; no window is created)
installer/            PyInstaller entry point, Inno Setup script, local build script
assets/               logo and icons
.github/              CI, release workflow, issue and pull request templates
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the full workflow.

## Roadmap

- Split `app.py` into modules (core, UI, Windows layer, i18n) and use English as the source
  language of the translation table with translations in separate files.
- Error log, automatic library backup, floating recording indicator.
- Code signing for the Windows executable.
- Manual test matrix on Windows 10 / 11 and different DPI settings.

Contributions toward any of these are very welcome.

## Contributing

Bug reports, ideas, translations and pull requests are welcome. Please read
[CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). Report security
problems privately as described in [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE) © 2026 Guilherme Moreira. Third-party components are listed in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
