#requires -Version 5.1
<#
  optimize-20261228.ps1 — laptop tuning approved by Dwi (2026-12-28).

  Scope: cut idle RAM/CPU/disk churn. NEVER touches: Defender, WSL service, Print Spooler
  (EPSON L120 is installed), Windows Update, network stack, or any dev toolchain.

  Data-driven on purpose: every action is a row in $plan, applied by an explicit switch.
  Scriptblocks are NOT used for apply/undo, because a PowerShell foreach variable is captured
  by reference and deferred scriptblocks would all act on the loop's final value.

  Usage:
    pwsh -NoProfile -File optimize-20261228.ps1                     # dry-run
    pwsh -NoProfile -File optimize-20261228.ps1 -Execute            # apply (admin for services)
    pwsh -NoProfile -File optimize-20261228.ps1 -Restore            # undo from newest backup
    ... -DisableSearch        # opt-in: stop the Windows Search indexer
    ... -DisableHibernate     # opt-in: free hiberfil.sys (needs admin)
#>
[CmdletBinding()]
param(
    [switch]$Execute,
    [switch]$Restore,
    [switch]$DisableSearch,
    [switch]$DisableHibernate
)

$ErrorActionPreference = 'Continue'
$repoRoot = Split-Path $PSScriptRoot -Parent
$logDir = Join-Path $repoRoot 'logs\optimize'
if (-not (Test-Path $logDir)) { New-Item -ItemType Directory -Path $logDir -Force | Out-Null }

function New-RegRow([string]$Area, [string]$Path, [string]$Name, $Value, [string]$Why) {
    [pscustomobject]@{ Kind = 'reg'; Area = $Area; Path = $Path; Name = $Name; Value = $Value; Why = $Why; Label = "$Area : $Name" }
}
function New-SvcRow([string]$Name, [string]$Want) {
    [pscustomobject]@{ Kind = 'svc'; Name = $Name; Want = $Want; Why = 'tidak dipakai untuk kerja engineering/RE'; Label = "service : $Name -> $Want" }
}
function New-MoveRow([string]$From, [string]$To, [string]$Why) {
    [pscustomobject]@{ Kind = 'move'; From = $From; To = $To; Why = $Why; Label = "startup : $(Split-Path $From -Leaf)" }
}
function New-HibRow {
    [pscustomobject]@{ Kind = 'hib'; Why = 'membebaskan ruang sebesar RAM'; Label = 'power : hiberfil.sys off' }
}

# ---------------- plan ----------------
$plan = New-Object System.Collections.ArrayList

$runKey = 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run'
$chromeKeys = @((Get-ItemProperty $runKey -ErrorAction SilentlyContinue).PSObject.Properties |
    Where-Object { $_.Name -like 'GoogleChromeAutoLaunch_*' } | ForEach-Object { $_.Name })
foreach ($k in $chromeKeys) {
    [void]$plan.Add((New-RegRow 'startup' 'HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Run' $k $null 'Chrome memulai diri saat login dan tinggal di tray'))
}

$comet = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Startup\Comet.lnk'
if (Test-Path -LiteralPath $comet) {
    [void]$plan.Add((New-MoveRow $comet (Join-Path $logDir 'Comet.lnk.parked') 'Browser Comet ikut autostart'))
}

$edgePol = 'HKCU:\SOFTWARE\Policies\Microsoft\Edge'
foreach ($n in @('StartupBoostEnabled', 'BackgroundModeEnabled')) {
    [void]$plan.Add((New-RegRow 'edge' 'HKCU\SOFTWARE\Policies\Microsoft\Edge' $n 0 'Edge tetap bisa dipakai, hanya tidak preload/tinggal di background'))
}

$adv = 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Advanced'
foreach ($n in @('TaskbarDa', 'TaskbarMn')) {
    [void]$plan.Add((New-RegRow 'shell' 'HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Advanced' $n 0 'Widgets/feed memakai msedgewebview2'))
}

[void]$plan.Add((New-RegRow 'uwp' 'HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications' 'GlobalUserDisabled' 1 'Aplikasi Store tidak jalan di latar belakang'))

$cdm = 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager'
foreach ($n in @('SilentInstalledAppsEnabled', 'SoftLandingEnabled')) {
    [void]$plan.Add((New-RegRow 'uwp' 'HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\ContentDeliveryManager' $n 0 'Instalasi otomatis + saran konten'))
}

$svcWanted = [ordered]@{
    MapsBroker       = 'Disabled'
    XboxGipSvc       = 'Disabled'
    XblAuthManager   = 'Disabled'
    XblGameSave      = 'Disabled'
    XboxNetApiSvc    = 'Disabled'
    RetailDemo       = 'Disabled'
    WalletService    = 'Disabled'
    PhoneSvc         = 'Disabled'
    WMPNetworkSvc    = 'Disabled'
    dmwappushservice = 'Disabled'
    WerSvc           = 'Manual'
}
if ($DisableSearch) { $svcWanted['WSearch'] = 'Disabled' }
foreach ($k in $svcWanted.Keys) {
    if (Get-Service -Name $k -ErrorAction SilentlyContinue) { [void]$plan.Add((New-SvcRow $k $svcWanted[$k])) }
}
if ($DisableHibernate) { [void]$plan.Add((New-HibRow)) }

# ---------------- restore ----------------
if ($Restore) {
    $latest = Get-ChildItem $logDir -Filter 'backup-*.json' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $latest) { Write-Output 'Restore: no backup found'; exit 1 }
    $state = Get-Content -LiteralPath $latest.FullName -Raw | ConvertFrom-Json
    Write-Output "Restore dari $($latest.Name)"
    foreach ($s in $state) {
        switch ($s.Kind) {
            'reg' {
                $plain = $s.Path -replace '^HKCU:', 'HKCU' -replace '^HKLM:', 'HKLM'
                if ($s.Existed) {
                    & reg.exe add $plain /v $s.Name /t REG_DWORD /d $s.PrevValue /f | Out-Null
                } else {
                    & reg.exe delete $plain /v $s.Name /f | Out-Null
                }
            }
            'svc' { Set-Service -Name $s.Name -StartupType $s.PrevStart -ErrorAction SilentlyContinue }
            'move' { if (Test-Path -LiteralPath $s.To) { Move-Item -LiteralPath $s.To -Destination $s.From -Force } }
            'hib' { & powercfg.exe /hibernate on }
        }
    }
    Write-Output 'Restore selesai. Reboot sekali.'
    exit 0
}

# ---------------- dry-run ----------------
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
$needsAdmin = @($plan | Where-Object { $_.Kind -in 'svc', 'hib' }).Count

if (-not $Execute) {
    Write-Output "DRY-RUN — $($plan.Count) perubahan, belum ada yang diterapkan:"
    $plan | Select-Object Kind, Label, Why | Format-Table -AutoSize -Wrap | Out-String -Width 165
    Write-Output "Butuh Administrator untuk $needsAdmin item (service/hibernate). Status shell: $(if ($isAdmin) { 'ADMIN' } else { 'bukan admin' })"
    Write-Output 'Jalankan dengan -Execute untuk menerapkan.'
    exit 0
}

# ---------------- apply ----------------
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$backupPath = Join-Path $logDir "backup-$stamp.json"
$record = New-Object System.Collections.ArrayList

foreach ($row in $plan) {
    switch ($row.Kind) {
        'reg' {
            $existing = $null
            $prevType = 'String'
            $existed = $false
            if (Test-Path $row.Path) {
                $existing = (Get-ItemProperty -Path $row.Path -Name $row.Name -ErrorAction SilentlyContinue).$($row.Name)
                if ($null -ne $existing) {
                    $existed = $true
                    $prevType = (Get-Item -Path $row.Path).GetValueKind($row.Name).ToString()
                }
            }
            [void]$record.Add([pscustomobject]@{ Kind = 'reg'; Path = $row.Path; Name = $row.Name; Existed = $existed; PrevValue = $existing; PrevType = $prevType })
        }
        'svc'  { [void]$record.Add([pscustomobject]@{ Kind = 'svc'; Name = $row.Name; PrevStart = (Get-Service $row.Name).StartType.ToString() }) }
        'move' { [void]$record.Add([pscustomobject]@{ Kind = 'move'; From = $row.From; To = $row.To }) }
        'hib'  { [void]$record.Add([pscustomobject]@{ Kind = 'hib' }) }
    }
}
$record | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $backupPath -Encoding UTF8
Write-Output "Backup: $backupPath"

foreach ($row in $plan) {
    if ($row.Kind -in 'svc', 'hib' -and -not $isAdmin) { Write-Output ("SKIP     {0} (butuh Administrator)" -f $row.Label); continue }
    try {
        switch ($row.Kind) {
            'reg' {
                # reg.exe instead of New-ItemProperty: the registry PS provider throws
                # "IDynamicPropertyCmdletProvider is not implemented" when it must create
                # the key (Policies\Microsoft\Edge) and write the value in one call.
                $plain = $row.Path -replace '^HKCU:', 'HKCU' -replace '^HKLM:', 'HKLM'
                if ($null -eq $row.Value) {
                    & reg.exe delete $plain /v $row.Name /f | Out-Null
                    Write-Output ("OK       {0} (dihapus)" -f $row.Label)
                } else {
                    $out = & reg.exe add $plain /v $row.Name /t REG_DWORD /d $row.Value /f 2>&1
                    if ($LASTEXITCODE -ne 0) { throw ("reg.exe add gagal (exit $LASTEXITCODE): " + (($out | Out-String).Trim())) }
                    Write-Output ("OK       {0} = {1}" -f $row.Label, $row.Value)
                }
            }
            'svc' {
                Set-Service -Name $row.Name -StartupType $row.Want -ErrorAction Stop
                if ($row.Want -eq 'Disabled' -and (Get-Service $row.Name).Status -eq 'Running') { Stop-Service -Name $row.Name -Force -ErrorAction SilentlyContinue }
                Write-Output ("OK       {0}" -f $row.Label)
            }
            'move' { Move-Item -LiteralPath $row.From -Destination $row.To -Force -ErrorAction Stop; Write-Output ("OK       {0}" -f $row.Label) }
            'hib'  { & powercfg.exe /hibernate off | Out-Null; Write-Output 'OK       power : hibernate off' }
        }
    } catch {
        $msg = $_.Exception.Message
        if ($msg -match 'Access is denied') {
            Write-Output ("SKIP     {0} (ACL terkunci: butuh Administrator)" -f $row.Label)
        } else {
            Write-Output ("FAILED   {0} :: {1}" -f $row.Label, $msg)
        }
    }
}

if (-not $isAdmin -and $needsAdmin -gt 0) {
    Write-Output ''
    Write-Output 'Item service/hibernate masih tertunda. Jalankan sekali sebagai Administrator:'
    Write-Output ('  pwsh -NoProfile -File "' + $PSCommandPath + '" -Execute')
}
Write-Output ''
Write-Output 'Reboot sekali supaya perubahan service + registry aktif penuh.'
