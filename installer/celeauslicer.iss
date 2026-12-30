; Windows installer, built by CI after build_exe.py:  ISCC /DAppVersion=x.y.z installer\celeauslicer.iss
; Per user, without administrator rights. The settings (AppData\Roaming\CeleauTech\CeleauSlicer) are never touched, not even by the removal.
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{0BFA537F-FBAC-4285-A707-FC6B9954AF9F}
AppName=CeleauSlicer
AppVersion={#AppVersion}
AppPublisher=CeleauTech
AppCopyright=Copyright (c) 2026 Antoine Navarro EI
DefaultDirName={autopf}\CeleauSlicer
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no
ChangesAssociations=yes
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=..\dist\setup.ico
; English, whatever Windows speaks. The application asks for its own language when it updates itself (/LANG=fr).
LanguageDetectionMethod=none
ShowLanguageDialog=no
OutputDir=..\dist
OutputBaseFilename=CeleauSlicer-Windows-x64-setup
UninstallDisplayIcon={app}\CeleauSlicer.exe

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[InstallDelete]
; A file that the new version no longer has must not stay beside it.
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\licenses"

[Files]
Source: "..\dist\CeleauSlicer\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\CeleauSlicer"; Filename: "{app}\CeleauSlicer.exe"
Name: "{autodesktop}\CeleauSlicer"; Filename: "{app}\CeleauSlicer.exe"; Tasks: desktopicon

[Registry]
; A double-click opens a series. Models and G-code keep their program: CeleauSlicer is only added to “Open with”.
Root: HKA; Subkey: "Software\Classes\.celeau"; ValueType: string; ValueData: "CeleauSlicer.series"; Flags: uninsdeletevalue uninsdeletekeyifempty
Root: HKA; Subkey: "Software\Classes\CeleauSlicer.series"; ValueType: string; ValueData: "CeleauSlicer series"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\CeleauSlicer.series\DefaultIcon"; ValueType: string; ValueData: "{app}\CeleauSlicer.exe,0"
Root: HKA; Subkey: "Software\Classes\CeleauSlicer.series\shell\open\command"; ValueType: string; ValueData: """{app}\CeleauSlicer.exe"" ""%1"""
Root: HKA; Subkey: "Software\Classes\Applications\CeleauSlicer.exe"; ValueType: string; ValueName: "FriendlyAppName"; ValueData: "CeleauSlicer"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\Applications\CeleauSlicer.exe\shell\open\command"; ValueType: string; ValueData: """{app}\CeleauSlicer.exe"" ""%1"""
Root: HKA; Subkey: "Software\Classes\Applications\CeleauSlicer.exe\SupportedTypes"; ValueType: string; ValueName: ".celeau"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Applications\CeleauSlicer.exe\SupportedTypes"; ValueType: string; ValueName: ".stl"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Applications\CeleauSlicer.exe\SupportedTypes"; ValueType: string; ValueName: ".3mf"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Applications\CeleauSlicer.exe\SupportedTypes"; ValueType: string; ValueName: ".obj"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Applications\CeleauSlicer.exe\SupportedTypes"; ValueType: string; ValueName: ".step"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Applications\CeleauSlicer.exe\SupportedTypes"; ValueType: string; ValueName: ".stp"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Applications\CeleauSlicer.exe\SupportedTypes"; ValueType: string; ValueName: ".gcode"; ValueData: ""

[Run]
Filename: "{app}\CeleauSlicer.exe"; Description: "{cm:LaunchProgram,CeleauSlicer}"; Flags: nowait postinstall skipifsilent
; Asked by the application when it updates itself: see src/updates.py.
Filename: "{app}\CeleauSlicer.exe"; Flags: nowait; Check: Relaunch

[Code]
function Relaunch: Boolean;
begin
  Result := ExpandConstant('{param:RELAUNCH|0}') = '1';
end;
