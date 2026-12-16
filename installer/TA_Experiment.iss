; Inno Setup script: builds a Windows installer (TA_Experiment-Setup-windows.exe).
; Run after PyInstaller, from the repo root:
;     iscc /DMyAppVersion=1.0.0 installer\TA_Experiment.iss
; The installer copies the app to Documents\TA_Experiment (a folder the user can write to,
; because the app reads media\ and writes Responses\ next to TA_Experiment.exe).

#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif

[Setup]
AppId={{6F0B2D2E-5B3A-4C8E-9C5D-7A1E4F2B9D31}
AppName=TA Experiment
AppVersion={#MyAppVersion}
AppPublisher=OBrienBenjamin
DefaultDirName={userdocs}\TA_Experiment
DefaultGroupName=TA Experiment
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=Output
OutputBaseFilename=TA_Experiment-Setup-windows
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\TA_Experiment.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\TA_Experiment\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\README_APP.txt"; DestDir: "{app}"; DestName: "README.txt"; Flags: ignoreversion

[Dirs]
Name: "{app}\media\Audio"
Name: "{app}\media\Video"
Name: "{app}\media\AV"
Name: "{app}\media\Volume"

[Icons]
Name: "{autoprograms}\TA Experiment"; Filename: "{app}\TA_Experiment.exe"
Name: "{autodesktop}\TA Experiment"; Filename: "{app}\TA_Experiment.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\README.txt"; Description: "Open the README (where to put the stimuli)"; Flags: postinstall shellexec skipifsilent unchecked
; media\ and Responses\ are not listed in [Files], so uninstalling never deletes the stimuli or the data.
