[Setup]
AppId=Resoneth.Windows.Player
AppName=Resoneth Player
AppVersion=0.9.0-alpha.4
DefaultDirName={localappdata}\Programs\Resoneth
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.19041
UninstallDisplayIcon={app}\Resoneth.exe
OutputBaseFilename=Resoneth-Setup-x64
Compression=lzma2/fast
SolidCompression=yes
CloseApplications=no
AppMutex=Local\Resoneth.Windows.Player

[Files]
Source: "..\..\preview\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Resoneth"; Filename: "{app}\Resoneth.exe"

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "Resoneth"; Flags: uninsdeletevalue
