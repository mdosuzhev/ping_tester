#define AppVersion "1.0.0"
[Setup]
AppId=local.PingTest
AppName=Ping Test
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\Ping Test
DefaultGroupName=Ping Test
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no
OutputDir=dist
OutputBaseFilename=PingTest-Windows-x64-Setup
SetupIconFile=branding\PingTest.ico
UninstallDisplayIcon={app}\PingTest.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Files]
Source: "dist\PingTest.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Ping Test"; Filename: "{app}\PingTest.exe"

[Run]
Filename: "{app}\PingTest.exe"; Description: "Открыть Ping Test"; Flags: postinstall nowait skipifsilent

