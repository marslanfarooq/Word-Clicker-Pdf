; Inno Setup script - makes WordClicker-Setup.exe from the PyInstaller output
#define AppName "Word Clicker"
#ifndef AppVersion
  #define AppVersion "1.2.0"
#endif

[Setup]
AppId={{B6F2A1D2-6E0B-4C1B-9A57-3C1E5E1B7A11}
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={autopf}\Word Clicker
DefaultGroupName={#AppName}
OutputDir=installer_output
OutputBaseFilename=WordClicker-Setup
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\WordClicker.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "assoc"; Description: "Add Word Clicker to the ""Open with"" list for PDF files"; GroupDescription: "File types:"; Flags: unchecked

[Files]
Source: "dist\WordClicker\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\WordClicker.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\WordClicker.exe"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Classes\WordClicker.pdf"; ValueType: string; ValueData: "PDF Document"; Tasks: assoc; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\WordClicker.pdf\shell\open\command"; ValueType: string; ValueData: """{app}\WordClicker.exe"" ""%1"""; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\.pdf\OpenWithProgids"; ValueType: string; ValueName: "WordClicker.pdf"; ValueData: ""; Tasks: assoc; Flags: uninsdeletevalue

[Run]
Filename: "{app}\WordClicker.exe"; Description: "Start Word Clicker"; Flags: nowait postinstall skipifsilent
Filename: "{app}\WordClicker.exe"; Flags: nowait; Check: WizardSilent
