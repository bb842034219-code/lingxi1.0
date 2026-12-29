#define MyAppName "灵犀 OCR"
#define MyAppVersion "0.1.2"
#define MyAppPublisher "LingxiTools"
#define MyAppExeName "LingxiOCR.exe"

[Setup]
AppId={{D0A3F1A6-2B19-4D18-9E45-6C1AA3F81520}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\Lingxi OCR
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
; x64-compatible also allows x64 apps to run on Windows 11 ARM emulation.
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
OutputDir=installer
OutputBaseFilename=LingxiOCR-Setup-Windows-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#MyAppExeName}

[Languages]
Name: "chinesesimp"; MessagesFile: "build_support\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加选项："; Flags: unchecked

[Files]
Source: "dist\LingxiOCR\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "启动灵犀 OCR"; Flags: postinstall nowait skipifsilent
