#define AppName "TELEPULSE"
#define AppVersion "0.2.0"
#define AppPublisher "TELEPULSE"
#define AppExeName "TELEPULSE.exe"

[Setup]
AppId={{8A92B7B6-60CD-4980-8F23-6F398EADBD78}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={localappdata}\Programs\TELEPULSE
DefaultGroupName=TELEPULSE
DisableProgramGroupPage=yes
OutputDir=dist
OutputBaseFilename=TELEPULSE-Setup
SetupIconFile=assets\telepulse.ico
UninstallDisplayIcon={app}\{#AppExeName}
ArchitecturesInstallIn64BitMode=x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "dist\TELEPULSE\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\TELEPULSE"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\TELEPULSE"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Launch TELEPULSE"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
; Deliberately preserve %LOCALAPPDATA%\TELEPULSE user data on uninstall.
