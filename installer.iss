; Inno Setup script - makes VerbaPage-Setup.exe from the PyInstaller output
#define AppName "VerbaPage"
#ifndef AppVersion
  #define AppVersion "2.0.0"
#endif

[Setup]
AppId={{B6F2A1D2-6E0B-4C1B-9A57-3C1E5E1B7A11}
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={autopf}\VerbaPage
DefaultGroupName={#AppName}
OutputDir=installer_output
OutputBaseFilename=VerbaPage-Setup
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\VerbaPage.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "assoc"; Description: "Add VerbaPage to the ""Open with"" list for PDF files"; GroupDescription: "File types:"; Flags: unchecked

[InstallDelete]
; Upgrading from "Word Clicker": remove the old program file and old shortcuts.
; The user's data lives in %APPDATA%\VerbaPage and is NEVER touched by the installer or uninstaller.
Type: files; Name: "{app}\WordClicker.exe"
Type: files; Name: "{autodesktop}\Word Clicker.lnk"
Type: filesandordirs; Name: "{autoprograms}\Word Clicker"

[Files]
Source: "dist\VerbaPage\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\VerbaPage.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\VerbaPage.exe"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Classes\VerbaPage.pdf"; ValueType: string; ValueData: "PDF Document"; Tasks: assoc; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\VerbaPage.pdf\shell\open\command"; ValueType: string; ValueData: """{app}\VerbaPage.exe"" ""%1"""; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\.pdf\OpenWithProgids"; ValueType: string; ValueName: "VerbaPage.pdf"; ValueData: ""; Tasks: assoc; Flags: uninsdeletevalue

[Run]
Filename: "{app}\VerbaPage.exe"; Description: "Start VerbaPage"; Flags: nowait postinstall skipifsilent
Filename: "{app}\VerbaPage.exe"; Flags: nowait; Check: WizardSilent
