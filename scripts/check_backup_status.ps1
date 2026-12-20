# Report whether backups are fresh. Exit 1 when Swiss Backup is stale.
# SSD targets stay "deferred" until the SSD step enables them.
#
# Usage:
#   powershell -File scripts/check_backup_status.ps1
#   powershell -File scripts/check_backup_status.ps1 -Notify

param(
    [switch]$Notify
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$vaultStatus = Join-Path $ProjectRoot "vault\_data\backup_status.json"
$outputStatus = Join-Path $ProjectRoot "output\backup_status.json"
$statusPath = if (Test-Path $vaultStatus) { $vaultStatus } else { $outputStatus }

function Get-AgeDays($entry) {
    if (-not $entry -or -not $entry.finished_at -or $entry.state -ne "ok") {
        return $null
    }
    return ((Get-Date) - [datetime]$entry.finished_at).TotalDays
}

$problems = @()

if (-not (Test-Path $statusPath)) {
    $problems += "No backup status file yet."
} else {
    $status = Get-Content -Path $statusPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $swissAge = Get-AgeDays $status.swiss
    if ($null -eq $swissAge) {
        $problems += "Swiss Backup has no successful run yet."
    } elseif ($swissAge -gt 2) {
        $problems += ("Swiss Backup is {0:N1} days old." -f $swissAge)
    } else {
        Write-Host ("Swiss Backup: ok, {0:N1} days old." -f $swissAge)
    }

    foreach ($name in @("ssd", "kdrive_mirror")) {
        $entry = $status.$name
        $state = if ($entry) { $entry.state } else { "deferred" }
        if ($state -eq "deferred" -or $state -eq "not set up") {
            Write-Host "$name`: deferred"
            continue
        }
        $age = Get-AgeDays $entry
        if ($null -eq $age -or $age -gt 10) {
            $problems += "$name is stale or failed."
        } else {
            Write-Host ("{0}: ok, {1:N1} days old." -f $name, $age)
        }
    }
}

if ($problems.Count -gt 0) {
    $text = $problems -join " "
    Write-Host $text
    if ($Notify) {
        Add-Type -AssemblyName System.Windows.Forms
        $notify = New-Object System.Windows.Forms.NotifyIcon
        $notify.Icon = [System.Drawing.SystemIcons]::Warning
        $notify.Visible = $true
        $notify.ShowBalloonTip(8000, "Backup check", $text, [System.Windows.Forms.ToolTipIcon]::Warning)
        Start-Sleep -Seconds 9
        $notify.Dispose()
    }
    exit 1
}

exit 0
