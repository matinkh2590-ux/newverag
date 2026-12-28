#define AppName "وراگ بیزینس"
#define AppVersion "0.1.0"
#define AppPublisher "Verag"
#define AppExeName "VeragBusiness.exe"

[Setup]
AppId={{B1A2E3D4-9C87-4F61-A2D5-73B4C9E80126}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={localappdata}\Programs\Verag Business
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist\installer
OutputBaseFilename=VeragBusiness-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName={#AppName}

[Languages]
Name: "persian"; MessagesFile: "compiler:Languages\Persian.isl"

[Files]
Source: "..\dist\VeragBusiness\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExeName}"

[Run]
Filename: "{app}\{#AppExeName}"; Description: "اجرای وراگ بیزینس"; Flags: nowait postinstall skipifsilent
