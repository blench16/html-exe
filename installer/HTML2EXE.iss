#define AppVersion "0.7.0"

[Setup]
AppId={{E7A145E2-59CF-4B3B-9CF1-67C2C712B40D}
AppName=HTML2EXE
AppVersion={#AppVersion}
AppPublisher=blench16
AppPublisherURL=https://github.com/blench16/html-exe
DefaultDirName={autopf}\HTML2EXE
DisableDirPage=no
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
UninstallDisplayIcon={app}\HTML2EXE.exe
SetupIconFile=..\assets\html2exe.ico
OutputDir=..\dist\installer
OutputBaseFilename=HTML2EXE-Setup-v{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
RestartApplications=no

[Languages]
Name: "chinesesimp"; MessagesFile: "ChineseSimplified.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopTask}"; GroupDescription: "{cm:ShortcutGroup}"; Flags: unchecked
Name: "startmenuicon"; Description: "{cm:StartMenuTask}"; GroupDescription: "{cm:ShortcutGroup}"; Flags: unchecked

[CustomMessages]
chinesesimp.ShortcutGroup=快捷方式
chinesesimp.DesktopTask=创建桌面快捷方式
chinesesimp.StartMenuTask=创建开始菜单快捷方式
english.ShortcutGroup=Shortcuts
english.DesktopTask=Create a desktop shortcut
english.StartMenuTask=Create a Start menu shortcut

[Files]
Source: "..\dist\HTML2EXE.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "INNO-LICENSE.txt"; DestDir: "{app}\licenses"; Flags: ignoreversion

[Icons]
Name: "{autodesktop}\HTML2EXE"; Filename: "{app}\HTML2EXE.exe"; Tasks: desktopicon
Name: "{autoprograms}\HTML2EXE"; Filename: "{app}\HTML2EXE.exe"; Tasks: startmenuicon
