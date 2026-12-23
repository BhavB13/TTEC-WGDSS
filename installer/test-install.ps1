<#
Installs WGDSS for real, uses it, upgrades it and removes it.

It changes services, the firewall and C:\ProgramData\WGDSS, so it runs only on a
throwaway computer such as a GitHub Actions runner.
#>
param([Parameter(Mandatory = $true)][string]$Installer, [string]$Python = "python")
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
if (-not $env:GITHUB_ACTIONS) { throw "Run this only on a throwaway computer" }

$data = "C:\ProgramData\WGDSS"
$program = "C:\Program Files\WGDSS\WGDSS.exe"
$base = "http://127.0.0.1:8080/api/v1"
$password = [guid]::NewGuid().ToString()
$started = Get-Date
$logs = Join-Path $PSScriptRoot "output"

function Say([string]$Text) {
    Write-Host ("{0,5:N0}s  {1}" -f ((Get-Date) - $started).TotalSeconds, $Text) -ForegroundColor Green
}
function Assert([bool]$Good, [string]$What) {
    if (-not $Good) { throw $What }
    Say $What
}
function Wait-Until([scriptblock]$Check, [string]$What, [int]$Seconds = 120) {
    $until = (Get-Date).AddSeconds($Seconds)
    while ($true) {
        try { if (& $Check) { Say $What; return } } catch { }
        if ((Get-Date) -gt $until) { throw "Not in time: $What" }
        Start-Sleep -Milliseconds 500
    }
}
function Invoke-Setup([string]$File, [string]$Name) {
    $log = Join-Path $logs "$Name.log"
    $run = Start-Process $File -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/LOG=`"$log`"" -Wait -PassThru
    return $run.ExitCode
}
function Send([string]$Method, [string]$Path, $Body) {
    Invoke-RestMethod -Method $Method "$base$Path" -WebSession $script:me -ContentType "application/json" -Body ($Body | ConvertTo-Json -Depth 5)
}
function Get-Live { Invoke-RestMethod "$base/live" -WebSession $script:me }
function Test-Healthy { (Invoke-RestMethod "$base/health" -TimeoutSec 3).status -eq "healthy" }
function Connect {
    $script:me = New-Object Microsoft.PowerShell.Commands.WebRequestSession
    Send POST "/access/sign-in" @{ username = "tester"; password = $password } | Out-Null
}
# Works on the stopped database with the source tree, which can also go back a version.
function Invoke-Database([string]$Code) {
    $script = Join-Path $env:TEMP "wgdss-database.py"
    Set-Content $script $Code -Encoding ascii
    $env:WGDSS_DATA_DIR = $data
    $env:PYTHONPATH = Join-Path $PSScriptRoot "..\backend"
    try {
        $answer = & $Python $script
        if ($LASTEXITCODE -ne 0) { throw "The database script failed" }
        return ($answer | Select-Object -Last 1)
    }
    finally { Remove-Item Env:WGDSS_DATA_DIR, Env:PYTHONPATH }
}
function Get-ServiceProcess { (Get-CimInstance Win32_Service -Filter "Name='WGDSS'").ProcessId }
function Get-Listener { (Get-NetTCPConnection -State Listen -LocalPort 8080).OwningProcess }

try {
    # -- a folder left by an ordinary user is not trusted
    New-Item -ItemType Directory $data | Out-Null
    & icacls.exe $data /setowner "Guest" | Out-Null
    Assert ((Invoke-Setup $Installer "planted") -eq 20) "A planted data folder is refused"
    Remove-Item -Recurse -Force $data

    # -- first installation
    Assert ((Invoke-Setup $Installer "install") -eq 0) "Installed"
    Wait-Until { Test-Healthy } "WGDSS answers"
    $service = Get-CimInstance Win32_Service -Filter "Name='WGDSS'"
    Assert ($service.StartName -eq "NT SERVICE\WGDSS") "It runs under its own account"
    Assert ($service.StartMode -eq "Auto") "It starts with Windows"
    $page = Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:8080/"
    Assert ($page.Content -match 'id="root"') "It serves the web pages"
    $who = (Get-Acl $data).Access.IdentityReference.Value
    Assert (-not ($who -match "Users|Everyone|Authenticated")) "Ordinary users cannot open the data"
    $rule = Get-NetFirewallRule -DisplayName "WGDSS"
    Assert (($rule | Get-NetFirewallPortFilter).LocalPort -eq "8443") "The firewall lets in the encrypted port only"
    $open = Get-NetTCPConnection -State Listen -LocalPort 8080
    Assert (@($open.LocalAddress) -join "," -eq "127.0.0.1") "The plain address is for this computer only"

    # -- first run, as the page does it
    $script:me = New-Object Microsoft.PowerShell.Commands.WebRequestSession
    Send POST "/access/setup" @{ username = "tester"; name = "Install Test"; password = $password } | Out-Null
    Wait-Until { (& curl.exe -sk https://localhost:8443/api/v1/health) -match "healthy" } "The encrypted address answers"
    # From a copy, because a program in use cannot be upgraded.
    $copy = Join-Path $env:TEMP "wgdss-simulator"
    Copy-Item -Recurse "C:\Program Files\WGDSS" $copy
    $simulator = Start-Process "$copy\WGDSS.exe" -ArgumentList "simulator" -PassThru -WindowStyle Hidden
    $scada = @{
        SCADA_API_URL = "http://127.0.0.1:8100/readings"; SCADA_API_AUTH_MODE = "bearer"
        SCADA_API_TOKEN = "simulator-only"
    }
    Wait-Until { (Send POST "/admin/settings/test-scada" @{ changes = $scada }).fields[0].readings -gt 0 } "The connection test reads SCADA"
    $scada.SCADA_API_ENABLED = $true
    Assert ((Send PUT "/admin/settings" @{ changes = $scada }).restarting) "Settings are saved"
    Wait-Until { (Get-Live).state -eq "LIVE" } "Live readings arrive after the restart"
    Wait-Until { (Invoke-RestMethod "$base/map/wind" -WebSession $script:me).Count -gt 0 } "The map has wind"

    # -- it comes back by itself
    $before = Get-Listener
    Stop-Process -Id $before -Force
    Wait-Until { (Test-Healthy) -and (Get-Listener) -ne $before } "Back after WGDSS is killed"
    $before = Get-ServiceProcess
    Stop-Process -Id $before -Force
    Wait-Until { (Test-Healthy) -and (Get-ServiceProcess) -notin 0, $before } "Back after the service is killed"
    Restart-Service WGDSS
    Wait-Until { (Get-Live).state -eq "LIVE" } "Live, and still signed in, after a service restart"

    # -- a start that cannot work is reported
    & $program stop
    $other = New-Object System.Net.Sockets.TcpListener ([System.Net.IPAddress]::Loopback), 8080
    $other.Start()
    $blocked = Start-Process $program -ArgumentList "start" -Wait -PassThru -WindowStyle Hidden -RedirectStandardError "$logs\blocked.txt"
    $other.Stop()
    Assert ($blocked.ExitCode -ne 0) "A start on a taken port is reported as failed"
    Assert ((Get-Content "$logs\blocked.txt" -Raw) -match "Port 8080") "It says which port"
    Wait-Until { Test-Healthy } "WGDSS starts once the port is free"

    # -- backup and restore
    Send POST "/access/accounts" @{ username = "kept"; name = "Kept"; role = "viewer"; password = $password } | Out-Null
    Send POST "/admin/backup" @{ } | Out-Null
    $backup = Get-ChildItem "$data\backups\wgdss-daily-*.zip" | Sort-Object Name | Select-Object -Last 1
    Send POST "/access/accounts" @{ username = "later"; name = "Later"; role = "viewer"; password = $password } | Out-Null
    $refused = Start-Process $program -ArgumentList "restore", "`"$($backup.FullName)`"" -Wait -PassThru -WindowStyle Hidden
    Assert ($refused.ExitCode -ne 0) "Restoring is refused while WGDSS runs"
    & $program stop
    & $program restore $backup.FullName
    Assert ($LASTEXITCODE -eq 0) "Restored a backup"
    & $program start
    Wait-Until { Test-Healthy } "Running on the restored data"
    Connect
    $names = (Invoke-RestMethod "$base/access/accounts" -WebSession $script:me).username
    Assert (($names -contains "kept") -and ($names -notcontains "later")) "The restored data is the backup's"

    # -- upgrade over a running copy
    $open = Start-Process $program -ArgumentList "simulator", "--port", "8101" -PassThru -WindowStyle Hidden
    Start-Sleep -Seconds 5
    Assert ((Invoke-Setup $Installer "in-use") -ne 0) "An upgrade is refused while WGDSS is open in a window"
    Assert (Test-Healthy) "WGDSS still runs after the refusal"
    Stop-Process -Id $open.Id -Force
    $marker = "C:\Program Files\WGDSS\_internal\left-from-old-version.txt"
    Set-Content $marker "old"
    Assert ((Invoke-Setup $Installer "upgrade") -eq 0) "Upgraded"
    Assert (-not (Test-Path $marker)) "No files of the old version are left"
    Wait-Until { (Get-Live).state -eq "LIVE" } "Live after the upgrade, with the same data and sign-in"

    # -- upgrade a database of an older version. The first one does not work.
    & $program stop
    $older = @"
import sqlite3
from alembic import command
from alembic.config import Config
from app.server import backup, schema
config = Config(); config.set_main_option('script_location', str(schema.SCRIPTS))
command.downgrade(config, 'ea773b7eb8f3')
with sqlite3.connect(backup.database_path()) as db:
    db.execute('CREATE TABLE accounts (in_the_way INTEGER)')
    print(db.execute('SELECT count(*) FROM telemetry_raw').fetchone()[0])
"@
    $look = @"
import sqlite3
from app.server import backup
with sqlite3.connect(backup.database_path()) as db:
    print(db.execute('SELECT count(*) FROM telemetry_raw').fetchone()[0],
          db.execute('SELECT version_num FROM alembic_version').fetchone()[0])
"@
    $readings = [int](Invoke-Database $older)
    Assert ($readings -gt 100) "Made a database of the version before, with $readings readings"
    Assert ((Invoke-Setup $Installer "failed-upgrade") -eq 20) "The installer reports an upgrade that fails"
    & $program stop
    Assert ((Invoke-Database $look) -eq "$readings ea773b7eb8f3") "The old database is back as it was"
    $made = @(Get-ChildItem "$data\backups\wgdss-upgrade-*.zip").Count
    Invoke-Database @"
import json, sqlite3
from app.server import backup
with sqlite3.connect(backup.database_path()) as db:
    db.execute('DROP TABLE accounts')
backup.database_path().with_name('upgrading.json').unlink()
print('ready')
"@ | Out-Null
    Assert ((Invoke-Setup $Installer "real-upgrade") -eq 0) "The upgrade works once the fault is gone"
    Assert (@(Get-ChildItem "$data\backups\wgdss-upgrade-*.zip").Count -eq $made + 1) "It made a backup first"
    $script:me = New-Object Microsoft.PowerShell.Commands.WebRequestSession
    Send POST "/access/setup" @{ username = "tester"; name = "Install Test"; password = $password } | Out-Null
    Wait-Until { (Get-Live).state -eq "LIVE" } "Live on the upgraded database"
    & $program stop
    Assert ([int]((Invoke-Database $look) -split " ")[0] -ge $readings) "No reading was lost"
    & $program start
    Assert ($LASTEXITCODE -eq 0) "Started"

    # -- a forgotten password
    $password = [guid]::NewGuid().ToString()
    $password | & $program reset-password tester --from-input
    Assert ($LASTEXITCODE -eq 0) "An administrator can reset a password on the server"
    Connect

    # -- removal and return
    Stop-Process -Id $simulator.Id -Force
    Assert ((Invoke-Setup "C:\Program Files\WGDSS\unins000.exe" "uninstall") -eq 0) "Removed"
    Wait-Until { -not (Test-Path $program) } "The program is gone"
    Assert (-not (Get-Service WGDSS -ErrorAction SilentlyContinue)) "The service is gone"
    Assert (-not (Get-NetFirewallRule -DisplayName "WGDSS" -ErrorAction SilentlyContinue)) "The firewall rule is gone"
    Assert (Test-Path "$data\wgdss.db") "The data is kept"
    Assert ((Invoke-Setup $Installer "reinstall") -eq 0) "Installed again"
    Wait-Until { Test-Healthy } "WGDSS answers again"
    Connect
    Say "The old account still works"

    $text = (Get-ChildItem "$data\logs\*.log*" | Get-Content -Raw) -join ""
    Assert (-not ($text -match "simulator-only") -and -not $text.Contains($password)) "No passwords in the logs"
    $faults = @($text -split "`n" | Where-Object { $_ -match "Traceback" -and $_ -notmatch "WGDSS could not start" })
    if ($faults) { Write-Host "::warning title=Unexpected error::$($faults[0].Substring(0, [Math]::Min(3000, $faults[0].Length)))" }
    Assert (-not $faults) "No errors in the logs but the ones caused on purpose"
    Write-Host "::notice title=Install test::Every step passed in $([int]((Get-Date) - $started).TotalSeconds) s"
}
catch {
    # Logs of a public repository need a sign-in. Annotations do not.
    $where = $_.InvocationInfo.ScriptLineNumber
    Write-Host "::error title=Install test, line $where::$($_.Exception.Message)"
    foreach ($log in Get-ChildItem "$data\logs\*.log" -ErrorAction SilentlyContinue) {
        $tail = ((Get-Content $log -Tail 12) -join " | ") -replace "[\r\n%]", " "
        Write-Host "::warning title=$($log.Name)::$($tail.Substring(0, [Math]::Min(3500, $tail.Length)))"
    }
    foreach ($log in Get-ChildItem "$logs\*.log" -ErrorAction SilentlyContinue) {
        $tail = ((Get-Content $log | Select-String "WGDSS (stop|install|start|uninstall)|rror" | Select-Object -Last 8) -join " | ") -replace "[\r\n%]", " "
        if ($tail) { Write-Host "::warning title=$($log.Name)::$($tail.Substring(0, [Math]::Min(3500, $tail.Length)))" }
    }
    exit 1
}
