; Punto8 — Inno Setup installer script
; Build: ISCC.exe installer\Punto8.iss
; Requires dist\Punto8\Punto8.exe (PyInstaller onedir build).

#define MyAppName "Punto8"
#define MyAppExeName "Punto8.exe"
#define MyAppVersion "1.0.0"

[Setup]
AppId={{8E7B2AC4-1F3D-4A6B-9C2E-001122334455}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Punto8
DefaultDirName={autopf}\Punto8
DisableProgramGroupPage=yes
DefaultGroupName=Punto8
OutputDir=..\installer-output
OutputBaseFilename=Punto8-Setup-{#MyAppVersion}
SetupIconFile=..\assets\punto8.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el escritorio"; GroupDescription: "Accesos directos:"; Flags: unchecked

[Files]
Source: "..\dist\Punto8\Punto8.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\Punto8\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Punto8"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\Punto8"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Abrir Punto8"; Flags: nowait postinstall skipifsilent
