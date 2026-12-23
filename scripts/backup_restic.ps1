# Encrypted restic backup of Documents, Pictures, Desktop, and Downloads.
# iCloud Photos is excluded: that library already lives in iCloud.
# Target "swiss" writes to Infomaniak Swiss Backup over the S3-compatible API.
# Target "ssd" writes to a restic repository on the external SSD, once that target is enabled.
#
# Usage:
#   powershell -File scripts/backup_restic.ps1 -Target swiss
#   powershell -File scripts/backup_restic.ps1 -Target swiss -Init
#   powershell -File scripts/backup_restic.ps1 -Target ssd

param(
    [ValidateSet("swiss", "ssd")]
    [string]$Target = "swiss",
    [switch]$Init,
    [string]$LimitUpload = ""
)

$ErrorActionPreference = "Stop"

$FetchScripts = @(
    @{ Name = "Uber"; Path = (Join-Path $PSScriptRoot "fetch_uber_receipts.py") },
    @{ Name = "Amazon"; Path = (Join-Path $PSScriptRoot "fetch_amazon_receipts.py") }
)
foreach ($fetch in $FetchScripts) {
    try {
        $uv = Get-Command uv -ErrorAction SilentlyContinue
        if (-not $uv) {
            throw "uv was not found; skipped $($fetch.Name) receipt capture."
        }
        & $uv.Source run python $fetch.Path
        if ($LASTEXITCODE -ne 0) {
            throw "$($fetch.Name) receipt capture failed with exit code $LASTEXITCODE"
        }
    } catch {
        Write-Warning $_.Exception.Message
    }
}

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;

public static class NativeCredRead {
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    public struct CREDENTIAL {
        public int Flags;
        public int Type;
        public string TargetName;
        public string Comment;
        public System.Runtime.InteropServices.ComTypes.FILETIME LastWritten;
        public int CredentialBlobSize;
        public IntPtr CredentialBlob;
        public int Persist;
        public int AttributeCount;
        public IntPtr Attributes;
        public string TargetAlias;
        public string UserName;
    }

    [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    public static extern bool CredRead(string target, int type, int flags, out IntPtr credential);

    [DllImport("advapi32.dll")]
    public static extern void CredFree(IntPtr cred);

    public static string Read(string target) {
        IntPtr ptr;
        if (!CredRead(target, 1, 0, out ptr)) {
            throw new InvalidOperationException("Missing Windows credential: " + target);
        }
        try {
            CREDENTIAL cred = (CREDENTIAL)Marshal.PtrToStructure(ptr, typeof(CREDENTIAL));
            if (cred.CredentialBlobSize == 0) { return ""; }
            return Marshal.PtrToStringUni(cred.CredentialBlob, cred.CredentialBlobSize / 2);
        } finally {
            CredFree(ptr);
        }
    }
}
"@

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$ConfigPath = Join-Path $PSScriptRoot "backup_config.local.json"
$ExamplePath = Join-Path $PSScriptRoot "backup_config.example.json"

function Get-ResticExe {
    $cmd = Get-Command restic -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $winget = Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Packages\restic.restic_Microsoft.Winget.Source_8wekyb3d8bbwe\restic_0.20.0_windows_amd64.exe"
    if (Test-Path $winget) { return $winget }
    throw "restic was not found. Install it with: winget install restic.restic"
}

function Get-StatusPath {
    $vaultData = Join-Path $ProjectRoot "vault\_data"
    if (Test-Path $vaultData) {
        return Join-Path $vaultData "backup_status.json"
    }
    $output = Join-Path $ProjectRoot "output"
    if (-not (Test-Path $output)) {
        New-Item -ItemType Directory -Path $output | Out-Null
    }
    return Join-Path $output "backup_status.json"
}

function Read-Status([string]$Path) {
    if (Test-Path $Path) {
        return Get-Content -Path $Path -Raw -Encoding UTF8 | ConvertFrom-Json
    }
    return [pscustomobject]@{
        swiss = [pscustomobject]@{ state = "never"; finished_at = $null; message = "" }
        ssd = [pscustomobject]@{ state = "deferred"; finished_at = $null; message = "" }
        kdrive_mirror = [pscustomobject]@{ state = "deferred"; finished_at = $null; message = "" }
    }
}

function Write-Status([string]$Name, [string]$State, [string]$Message) {
    $path = Get-StatusPath
    $status = Read-Status $path
    $entry = [pscustomobject]@{
        state = $State
        finished_at = (Get-Date).ToString("o")
        message = $Message
    }
    $status | Add-Member -NotePropertyName $Name -NotePropertyValue $entry -Force
    $json = $status | ConvertTo-Json -Depth 5
    $utf8NoBom = New-Object System.Text.UTF8Encoding $false
    [System.IO.File]::WriteAllText($path, $json, $utf8NoBom)
}

function Get-CredentialSecret([string]$TargetName) {
    return [NativeCredRead]::Read($TargetName)
}

function Get-Config {
    if (-not (Test-Path $ConfigPath)) {
        throw "Missing $ConfigPath. Copy backup_config.example.json to backup_config.local.json and fill in the Swiss Backup endpoint and bucket."
    }
    return Get-Content -Path $ConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
}

$restic = Get-ResticExe
$config = $null
try {
    $config = Get-Config
} catch {
    if ($Target -eq "ssd") {
        Write-Status "ssd" "deferred" $_.Exception.Message
        exit 0
    }
    Write-Status "swiss" "failed" $_.Exception.Message
    throw
}

$sources = @(
    (Join-Path $env:USERPROFILE "Documents"),
    (Join-Path $env:USERPROFILE "Pictures"),
    (Join-Path $env:USERPROFILE "Desktop"),
    (Join-Path $env:USERPROFILE "Downloads")
) | Where-Object { Test-Path $_ }

$exclude = @(
    "--exclude", ".venv",
    "--exclude", "__pycache__",
    "--exclude", ".pytest_cache",
    "--exclude", ".ruff_cache",
    "--exclude", "kDrive",
    "--exclude", "iCloud Photos"
)

if ($Target -eq "ssd") {
    if (-not $config.ssd.enabled) {
        Write-Status "ssd" "deferred" "SSD target is not configured yet."
        Write-Host "SSD target is deferred."
        exit 0
    }
    $volume = Get-Volume | Where-Object { $_.FileSystemLabel -eq $config.ssd.volume_label } | Select-Object -First 1
    if (-not $volume) {
        Write-Status "ssd" "failed" "SSD volume $($config.ssd.volume_label) is not connected."
        throw "SSD volume $($config.ssd.volume_label) is not connected."
    }
    $repo = Join-Path ($volume.DriveLetter + ":") $config.ssd.repository
    $env:RESTIC_REPOSITORY = $repo
    $env:RESTIC_PASSWORD = Get-CredentialSecret $config.ssd.password_target
} else {
    $endpoint = $config.swiss.endpoint.TrimEnd("/")
    $env:RESTIC_REPOSITORY = "s3:$endpoint/$($config.swiss.bucket)"
    $env:RESTIC_PASSWORD = Get-CredentialSecret $config.swiss.password_target
    $env:AWS_ACCESS_KEY_ID = Get-CredentialSecret $config.swiss.access_key_target
    $env:AWS_SECRET_ACCESS_KEY = Get-CredentialSecret $config.swiss.secret_key_target
    $env:AWS_DEFAULT_REGION = "us-east-1"
}

try {
    if ($Init) {
        & $restic init
        if ($LASTEXITCODE -ne 0) { throw "restic init failed with exit code $LASTEXITCODE" }
    }

    # Stale locks stay in the repository after a killed restic process.
    # backup can still run, but forget needs an exclusive lock and then fails.
    & $restic unlock
    if ($LASTEXITCODE -ne 0) { throw "restic unlock failed with exit code $LASTEXITCODE" }

    $backupArgs = @("backup") + $sources + $exclude
    if ($LimitUpload) {
        $backupArgs += @("--limit-upload", $LimitUpload)
    }
    & $restic @backupArgs
    if ($LASTEXITCODE -ne 0) { throw "restic backup failed with exit code $LASTEXITCODE" }

    & $restic forget --keep-daily 14 --keep-weekly 8 --keep-monthly 12 --prune
    if ($LASTEXITCODE -ne 0) { throw "restic forget failed with exit code $LASTEXITCODE" }

    Write-Status $Target "ok" "Backup completed."
    Write-Host "Backup to $Target completed."
} catch {
    Write-Status $Target "failed" $_.Exception.Message
    throw
} finally {
    Remove-Item Env:RESTIC_PASSWORD -ErrorAction SilentlyContinue
    Remove-Item Env:AWS_ACCESS_KEY_ID -ErrorAction SilentlyContinue
    Remove-Item Env:AWS_SECRET_ACCESS_KEY -ErrorAction SilentlyContinue
    Remove-Item Env:RESTIC_REPOSITORY -ErrorAction SilentlyContinue
}
