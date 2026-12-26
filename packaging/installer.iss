; Inno Setup-skript för Anno Mod Manager
; Byggs med packaging\build_release.ps1 (skickar /DMyAppVersion=<version>).
; Manuellt:  ISCC.exe /DMyAppVersion=1.0.0 packaging\installer.iss

#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif

#define MyAppName "Anno Mod Manager"
#define MyAppShortName "AnnoModManager"
#define MyAppPublisher "Christer Johansson"
#define MyAppExeName "AnnoModManager.exe"

[Setup]
; Unik identifierare för appen (ska vara oförändrad mellan versioner!)
AppId={{7C3E1B5A-2F4D-4E8B-9A61-5D2F8C0B7E34}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
VersionInfoVersion={#MyAppVersion}
VersionInfoProductName={#MyAppName}
VersionInfoDescription={#MyAppName} Setup
VersionInfoProductVersion={#MyAppVersion}
; Installation per användare -> ingen UAC-fråga.
DefaultDirName={autopf}\{#MyAppShortName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\release
OutputBaseFilename=AnnoModManager-Setup-{#MyAppVersion}
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
; Appen håller denna mutex så länge den kör (se anno_mod_manager/gui.py).
AppMutex=AnnoModManagerMutex

[Languages]
Name: "swedish"; MessagesFile: "compiler:Languages\Swedish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\{#MyAppShortName}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Comment: "Anno Mod Manager"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Comment: "Anno Mod Manager"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Tar bara bort app-genererade loggar/cache om de hamnat i installationsmappen (portabelt läge).
; Profiler och data i %LOCALAPPDATA%\AnnoModManager sparas medvetet vid avinstallation.
Type: filesandordirs; Name: "{app}\user_data\logs"
Type: filesandordirs; Name: "{app}\user_data\webview"
Type: filesandordirs; Name: "{app}\user_data\backups"
