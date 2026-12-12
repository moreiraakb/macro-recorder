; Inno Setup script. Build with:  iscc /DAppVersion=0.1.0 installer\installer.iss
; (run installer\build_windows.bat first, or let the GitHub "Release" workflow do everything)
#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif
#define AppName "Macro Recorder"
#define AppExe "MacroRecorder.exe"

[Setup]
; Keep this GUID unchanged between versions so that upgrades replace the old installation.
AppId={{B7A1D6F2-5C3E-4E8A-9D21-3F6A7C0E9B14}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Macro Recorder contributors
; Per-user installation: no administrator password needed.
PrivilegesRequired=lowest
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=MacroRecorder-{#AppVersion}-Setup
SetupIconFile=..\assets\logo.ico
LicenseFile=..\LICENSE
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "portuguese"; MessagesFile: "compiler:Languages\Portuguese.isl"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[CustomMessages]
english.DesktopIcon=Create a desktop shortcut
english.OpenApp=Launch Macro Recorder
portuguese.DesktopIcon=Criar atalho no Ambiente de trabalho
portuguese.OpenApp=Abrir o Macro Recorder
spanish.DesktopIcon=Crear un acceso directo en el escritorio
spanish.OpenApp=Abrir Macro Recorder

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopIcon}"; Flags: unchecked

[Files]
Source: "..\dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\THIRD_PARTY_NOTICES.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
; The Start menu shortcut is what makes the app show up in Windows Search.
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:OpenApp}"; Flags: nowait postinstall skipifsilent
