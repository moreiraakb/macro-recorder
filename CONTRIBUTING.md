# Contributing to Macro Recorder

Thanks for your interest! This guide explains how to report problems, propose changes and send
code. Please also read the [Code of Conduct](CODE_OF_CONDUCT.md).

## Ways to help

- **Test on real hardware.** Windows 10 / 11, different keyboard layouts, multiple monitors,
  DPI scaling. Tell us what works and what does not.
- **Report bugs** and **suggest features** using the issue templates.
- **Translate** the interface (see below).
- **Fix issues** labelled `good first issue` or `help wanted`, or pick an item from the roadmap in the README.
- **Improve the docs**, add screenshots, or write tests.

## Reporting bugs

Open an issue and include: Windows version, Macro Recorder version (shown in the window title),
how you installed it, the steps to reproduce, what you expected and what happened.
**Never paste recorded macros or logs that contain passwords or other private text.**
For security problems, follow [SECURITY.md](SECURITY.md) instead of opening a public issue.

## Development setup

You need Windows 10/11 and Python 3.10+.

```powershell
git clone <your fork's URL>
cd macro-recorder
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[tray,dev]"
pytest
ruff check src tests
python -m macro_recorder
```

The tests exercise pure logic and do not open a window. They also run on other systems because
`tests/conftest.py` installs lightweight stand-ins for `tkinter` and `pynput` when they are missing.

## Making a change

1. Open an issue first for anything larger than a small fix, so we can agree on the approach.
2. Create a branch from `main` (`fix/short-description` or `feature/short-description`).
3. Keep the change focused. Add or update tests for the behaviour you change.
4. Run `pytest` and `ruff check src tests`; both must pass.
5. Update `CHANGELOG.md` under *Unreleased* for user-visible changes.
6. Open a pull request and fill in the template. Explain *what* and *why*, and how you tested it
   (manual testing on Windows counts, please say which version).

Commit messages: a short imperative summary (`Fix toggle mode stopping twice`), then details if
needed.

## Code style

- Python 3.10+, formatted for a 130-character line length. `ruff` is the linter.
- New code, comments and docstrings are written in **English**. Older parts of `app.py` still
  contain Portuguese comments and strings; you are welcome to translate what you touch.
- Keep UI code and logic separate where possible so logic can be tested without a window.
- Anything that talks to Windows (ctypes) should stay small and isolated so it can be replaced by a
  fake in tests (see `Win32Api` and `BackgroundSender`).
- Do not add network access or telemetry. This is a deliberate privacy promise.

## Translations

User-visible text goes through `T("...")`. The argument is currently the **Portuguese** source text,
used as the key of the table `_TABLE` in `src/macro_recorder/app.py` (a tuple of
`(Portuguese, English, Spanish)`). To add or fix a translation edit that table. Placeholders such as
`{n}` must be identical in all three languages; `tests/test_translations.py` checks this and also
checks that every `T()` call has an entry. Moving the keys to English is on the roadmap.

To add a new language, add it to `LANG_NAMES`, extend each table row, and update
`T()` / `_i18n_constants()`.

## Releases (maintainers)

1. Update `src/macro_recorder/_version.py` and `CHANGELOG.md`.
2. Commit, then create and push a tag: `git tag v0.1.0 && git push origin v0.1.0`.
3. The *Release* workflow builds `MacroRecorder.exe`, the installer and `SHA256SUMS.txt` and
   attaches them to a GitHub Release (tags starting with `v0.` or containing `-` are pre-releases).
