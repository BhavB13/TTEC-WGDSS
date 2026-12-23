<#
Installs WGDSS for real, uses it, upgrades it and removes it.

It changes services, the firewall and C:\ProgramData\WGDSS, so it runs only on a
throwaway computer such as a GitHub Actions runner.
#>
param([Parameter(Mandatory = $true)][string]$Installer)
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
    $simulator = Start-Process $program -ArgumentList "simulator" -PassThru -WindowStyle Hidden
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
    $marker = "C:\Program Files\WGDSS\_internal\left-from-old-version.txt"
    Set-Content $marker "old"
    Assert ((Invoke-Setup $Installer "upgrade") -eq 0) "Upgraded"
    Assert (-not (Test-Path $marker)) "No files of the old version are left"
    Wait-Until { (Get-Live).state -eq "LIVE" } "Live after the upgrade, with the same data and sign-in"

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
    Assert (-not ($text -match "Traceback")) "No errors in the logs"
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
