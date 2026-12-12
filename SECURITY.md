# Security policy

## Supported versions

Only the latest release receives security fixes.

## Reporting a vulnerability

Please **do not open a public issue** for security problems. Use GitHub's private reporting:
open the **Security** tab of this repository and choose **Report a vulnerability**. Include the
affected version, steps to reproduce and the impact. You will get an answer as soon as possible
and credit in the release notes if you want it.

## What to know about this kind of software

Macro Recorder listens to global keyboard and mouse input in order to record macros, and it can
simulate input. That is its purpose, but it has security and privacy implications:

- **Recordings can contain secrets.** Every key pressed while recording is saved in plain text
  JSON in `%APPDATA%\MacroRecorder\macros_library.json`. Do not record while typing passwords and
  do not share macro files you have not reviewed.
- **No network, no telemetry.** The application does not make network connections.
- **Start with Windows** writes a value under `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`
  (current user only) when you enable it, and removes it when you disable it.
- **Administrator mode** is only used when you click *Restart as administrator*.
- **Antivirus warnings.** Programs that hook the keyboard are often flagged heuristically. The
  source code is public; verify releases with `SHA256SUMS.txt` or build from source.

## In scope

Bugs that let a local attacker abuse Macro Recorder (for example, loading a crafted macro file that
executes code), leak data recorded by the user, or escalate privileges.
