# purge-20261228.ps1 — ONE-SHOT cleanup approved by Dwi (P1.9, P2.1-P2.4, P2.6).
# Run in an elevated-free normal PowerShell 7 window:
#   pwsh -NoProfile -File C:\Efka Engineering System\scripts\purge-20261228.ps1
# Add -Execute to actually delete. Without it, this prints what WOULD be freed.
# Nothing outside the listed paths is touched. Every path is explicit; no wildcards
# that can widen the blast radius.
[CmdletBinding()]
param(
    [switch]$Execute,
    [ValidateSet('harness', 'design', 'wsl', 'all')]
    [string]$Group = 'all'
)

$ErrorActionPreference = 'Continue'
$targets = @(
    # WSL side: quarantined harnesses, old venvs, caches, orphan clones, backups
    @{ Path = '\\wsl.localhost\Ubuntu-24.04\home\efka\_purge-backup-20261228'; Label = 'WSL quarantine (hermes/opencode/t3/codex/venvs/plinius/backups)'; Group = 'wsl' },

    # Windows: vintage design-app installer collections (parked CAD/fab domain).
    # CONFIRM BEFORE RUNNING: these hold installers for SketchUp/Photoshop/Corel/V-Ray/
    # Aspire/VCarve. Delete only if you no longer need to reinstall those apps.
    @{ Path = "$env:USERPROFILE\Downloads\00_LAINNYA\_FOLDER_UNKLASIFIKASI\Compressed"; Label = 'installer collection: Compressed (12 GB)'; Group = 'design' },
    @{ Path = "$env:USERPROFILE\Downloads\00_LAINNYA\SOFTWARE"; Label = 'installer collection: SOFTWARE (13.5 GB)'; Group = 'design' },
    @{ Path = "$env:USERPROFILE\Downloads\05_CODING_REVERSE_ENGINEERING\_Getintopc.com_IDA_Pro_9.1.250226"; Label = 'duplicate IDA Pro 9.1 unpack'; Group = 'design' },
    @{ Path = "$env:USERPROFILE\Downloads\05_CODING_REVERSE_ENGINEERING\IDA_Pro_9.1.250226"; Label = 'duplicate IDA Pro 9.1 install'; Group = 'design' },

    # Windows: retired AI harnesses and their installers
    @{ Path = "$env:USERPROFILE\Downloads\T3-Code-0.1.17-x64.exe"; Label = 'T3 Code installer'; Group = 'harness' },
    @{ Path = "$env:USERPROFILE\Downloads\GitHub-Copilot-windows-x64-setup.exe"; Label = 'Copilot installer'; Group = 'harness' },
    @{ Path = "$env:LOCALAPPDATA\t3code-updater"; Label = 'T3 Code updater cache'; Group = 'harness' },
    @{ Path = "$env:USERPROFILE\Opencode"; Label = 'OpenCode harness'; Group = 'harness' },
    @{ Path = "$env:USERPROFILE\.omo"; Label = 'omo harness data'; Group = 'harness' },
    @{ Path = "$env:USERPROFILE\.senpi"; Label = 'senpi harness data'; Group = 'harness' },
    @{ Path = "$env:USERPROFILE\.qoder"; Label = 'Qoder harness data'; Group = 'harness' },
    @{ Path = "$env:APPDATA\Qoder"; Label = 'Qoder roaming data'; Group = 'harness' },
    @{ Path = "$env:USERPROFILE\.efka-migration"; Label = 'migration leftovers'; Group = 'harness' },
    @{ Path = "$env:LOCALAPPDATA\hermes"; Label = 'Hermes data (Windows)'; Group = 'harness' }
)

$freed = 0
$rows = @()
foreach ($t in $targets) {
    if ($Group -ne 'all' -and $t.Group -ne $Group) { continue }
    if (-not (Test-Path -LiteralPath $t.Path)) {
        $rows += [pscustomobject]@{ MB = 0; Status = 'absent'; Label = $t.Label }
        continue
    }
    $item = Get-Item -LiteralPath $t.Path -Force -ErrorAction SilentlyContinue
    $mb = 0
    if ($item -and $item.PSIsContainer) {
        $mb = [math]::Round(((Get-ChildItem -LiteralPath $t.Path -Recurse -Force -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum / 1MB), 1)
    } elseif ($item) {
        $mb = [math]::Round($item.Length / 1MB, 1)
    }
    $freed += $mb
    if ($Execute) {
        try {
            Remove-Item -LiteralPath $t.Path -Recurse -Force -ErrorAction Stop
            $rows += [pscustomobject]@{ MB = $mb; Status = 'DELETED'; Label = $t.Label }
        } catch {
            $rows += [pscustomobject]@{ MB = $mb; Status = "FAILED: $($_.Exception.Message)"; Label = $t.Label }
        }
    } else {
        $rows += [pscustomobject]@{ MB = $mb; Status = 'would delete'; Label = $t.Label }
    }
}

$rows | Sort-Object MB -Descending | Format-Table -AutoSize MB, Status, Label
$mode = if ($Execute) { 'DELETED' } else { 'DRY-RUN' }
Write-Output ("{0}: {1:N1} GB total. Mode: {2}" -f $mode, ($freed / 1024), $mode)
if (-not $Execute) { Write-Output 'Re-run with -Execute to apply.' }
