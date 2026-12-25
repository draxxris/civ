; Windows installer for the export in OUT\windows (tools/release/package.sh). Compile on Windows:
;   iscc /DVersion=1.2.3 /DOut=C:\path\to\out tools\release\installer.iss
; It installs for the current user, so it needs no administrator prompt. Saves and settings live in the user's
; application data and survive upgrades and uninstalling.
#ifndef Version
  #error Pass /DVersion=x.y.z
#endif
#ifndef Out
  #error Pass /DOut=<folder holding windows\>
#endif

[Setup]
; The AppId identifies the game across versions, so an upgrade replaces the old install. Never change it.
AppId={{8E0B4C8A-5D0E-4C3B-9A57-2F6B1D7E4A91}
AppName=Testamenta
AppVersion={#Version}
DefaultDirName={autopf}\Testamenta
DefaultGroupName=Testamenta
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#Out}
OutputBaseFilename=Testamenta-{#Version}-setup
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\Testamenta.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; Flags: unchecked

; An upgrade must not leave files that the new version no longer ships: the game loads every mod it finds.
[InstallDelete]
Type: filesandordirs; Name: "{app}\rules"
Type: filesandordirs; Name: "{app}\mods"
Type: filesandordirs; Name: "{app}\optional-mods"
Type: filesandordirs; Name: "{app}\data_Ariel.Godot_windows_x86_64"

[Files]
Source: "{#Out}\windows\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\Testamenta"; Filename: "{app}\Testamenta.exe"
Name: "{autodesktop}\Testamenta"; Filename: "{app}\Testamenta.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Testamenta.exe"; Description: "Start Testamenta"; Flags: nowait postinstall skipifsilent
