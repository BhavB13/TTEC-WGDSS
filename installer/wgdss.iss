; WGDSS installer (Inno Setup 6). Built by build.ps1.
; Upgrades keep the data. So does removing the program.
#ifndef Version
  #error Use build.ps1, which passes the version
#endif

[Setup]
AppId={{6C1C5E7E-0E0B-4B7C-9E55-3E3E0B9A7D21}
AppName=WGDSS
AppVersion={#Version}
AppPublisher=T&TEC
DefaultDirName={autopf}\WGDSS
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputBaseFilename=WGDSS-Setup-{#Version}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\WGDSS.exe
CloseApplications=no
SetupLogging=yes

[Messages]
FinishedLabel=WGDSS is running and starts with this computer.%n%nThe page that opens next asks for the first administrator, and then for the SCADA connection.

[InstallDelete]
; Files of an older version must not stay beside the new ones.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "build\WGDSS\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[INI]
Filename: "{app}\WGDSS.url"; Section: "InternetShortcut"; Key: "URL"; String: "http://127.0.0.1:8080/"

[Icons]
Name: "{autoprograms}\WGDSS"; Filename: "{app}\WGDSS.url"; IconFilename: "{app}\WGDSS.exe"

[UninstallDelete]
Type: files; Name: "{app}\WGDSS.url"

[Run]
Filename: "http://127.0.0.1:8080/"; Description: "Open WGDSS"; Flags: postinstall shellexec skipifsilent nowait; Check: Works

[Code]
var
  Failed: Boolean;

function Tool(Command: String; var Problem: String): Boolean;
var
  Code: Integer;
  Output: TExecOutput;
  Line: Integer;
begin
  Problem := '';
  Result := ExecAndCaptureOutput(ExpandConstant('{app}\WGDSS.exe'), Command, ExpandConstant('{app}'),
    SW_HIDE, ewWaitUntilTerminated, Code, Output) and (Code = 0);
  if not Result then
    for Line := 0 to GetArrayLength(Output.StdErr) - 1 do
      Problem := Problem + Output.StdErr[Line] + #13#10;
  Log('WGDSS ' + Command + ': ' + IntToStr(Code) + ' ' + Problem);
end;

{ Windows does not let a running program be written to. }
function StillOpen(): Boolean;
var
  Attempt: Integer;
  Stream: TFileStream;
begin
  Result := True;
  for Attempt := 1 to 20 do
  begin
    try
      Stream := TFileStream.Create(ExpandConstant('{app}\WGDSS.exe'), fmOpenReadWrite);
      Stream.Free;
      Result := False;
      Exit;
    except
      Sleep(500);
    end;
  end;
end;

{ The old version must let go of its files before any of them is replaced. }
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Problem: String;
begin
  Result := '';
  if not FileExists(ExpandConstant('{app}\WGDSS.exe')) then
    Exit;
  if not Tool('stop', Problem) then
    Result := 'WGDSS could not be stopped. ' + Problem
  else if StillOpen() then
  begin
    Result := 'WGDSS is still open in another window, such as the practice SCADA. ' +
      'Close it and run this installer again. Nothing was changed.';
    Tool('start', Problem);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Problem: String;
begin
  if CurStep = ssPostInstall then
    if not (Tool('install', Problem) and Tool('start', Problem)) then
    begin
      Failed := True;
      SuppressibleMsgBox('WGDSS was installed but does not work yet.' + #13#10#13#10 + Problem + #13#10 +
        'It tries again every minute. Run this installer again after correcting the problem.',
        mbCriticalError, MB_OK, IDOK);
    end;
end;

function Works(): Boolean;
begin
  Result := not Failed;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if (CurPageID = wpFinished) and Failed then
  begin
    WizardForm.RunList.Visible := False;
    WizardForm.FinishedLabel.Caption := 'WGDSS was installed but does not work yet.' + #13#10#13#10 +
      'Correct the problem that was shown, then run this installer again.';
  end;
end;

function GetCustomSetupExitCode: Integer;
begin
  if Failed then Result := 20 else Result := 0;
end;

function InitializeUninstall(): Boolean;
var
  Problem: String;
begin
  Result := Tool('uninstall', Problem);
  if not Result then
    SuppressibleMsgBox('WGDSS could not be removed. ' + Problem, mbCriticalError, MB_OK, IDOK);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    SuppressibleMsgBox('WGDSS is removed. Its data and backups are still in' + #13#10 +
      ExpandConstant('{commonappdata}\WGDSS') + #13#10#13#10 +
      'Delete that folder only if you no longer need them.', mbInformation, MB_OK, IDOK);
end;
