[Setup]
AppId=Htojk.Xianyubao
AppName=闲鱼宝
AppVersion=0.14.4
DefaultDirName={localappdata}\Programs\Xianyubao
DefaultGroupName=闲鱼宝
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=闲鱼宝-Setup-0.14.4-x64
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\闲鱼宝.exe
CloseApplications=no

[Languages]
Name: "zh"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Files]
Source: "..\dist\0.14.4\闲鱼宝\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"

[Icons]
Name: "{autoprograms}\闲鱼宝"; Filename: "{app}\闲鱼宝.exe"
Name: "{autodesktop}\闲鱼宝"; Filename: "{app}\闲鱼宝.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\闲鱼宝.exe"; Description: "启动闲鱼宝"; Flags: postinstall nowait skipifsilent
