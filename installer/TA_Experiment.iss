; Inno Setup script for the TA_Experiment Windows installer.
; Built by GitHub Actions:
;     ISCC /DMyAppVersion=1.0.0 installer\TA_Experiment.iss
; Expects, relative to this file:
;     ..\dist\TA_Experiment\     PyInstaller --onedir output
;     vc_redist.x64.exe            downloaded by CI into installer\

#ifndef MyAppVersion
  #define MyAppVersion "0.0.0-dev"
#endif
#define MyAppName "TA_Experiment"
#define MyAppExeName "TA_Experiment.exe"

[Setup]
AppId={{REPLACE-WITH-A-NEW-GUID-FOR-TA-EXPERIMENT}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=TA_Experiment project
PrivilegesRequired=lowest
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\installer_output
OutputBaseFilename=TA_Experiment-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#MyAppExeName}

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Dirs]
Name: "{app}\media"
Name: "{app}\Responses"

[Files]
Source: "..\dist\TA_Experiment\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "vc_redist.x64.exe"; DestDir: "{tmp}"; Flags: dontcopy

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autoprograms}\{#MyAppName} - stimuli folder (media)"; Filename: "{win}\explorer.exe"; Parameters: """{app}\media"""
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{tmp}\vc_redist.x64.exe"; Parameters: "/install /quiet /norestart"; StatusMsg: "Installing the Microsoft Visual C++ runtime..."; Check: VCRedistNeedsInstall; Flags: shellexec waituntilterminated
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent

[Code]
function VCRedistNeedsInstall: Boolean;
var
  Installed: Cardinal;
begin
  Result := not (RegQueryDWordValue(HKLM, 'SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64',
                                    'Installed', Installed) and (Installed = 1));
  if Result then
    ExtractTemporaryFile('vc_redist.x64.exe');
end;
