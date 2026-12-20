# Restore a few files from Swiss Backup into a temporary folder and check they match the live vault.
# Credentials stay in Windows Credential Manager. Nothing is written over the live vault.
#
# Usage:
#   powershell -File scripts/restore_test.ps1

$ErrorActionPreference = "Stop"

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

function Get-ResticExe {
    $cmd = Get-Command restic -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $winget = Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Packages\restic.restic_Microsoft.Winget.Source_8wekyb3d8bbwe\restic_0.20.0_windows_amd64.exe"
    if (Test-Path $winget) { return $winget }
    throw "restic was not found. Install it with: winget install restic.restic"
}

function ConvertTo-ResticPath([string]$WindowsPath) {
    $full = [System.IO.Path]::GetFullPath($WindowsPath)
    if ($full -notmatch '^[A-Za-z]:\\') {
        throw "Expected an absolute Windows path: $WindowsPath"
    }
    $drive = $full.Substring(0, 1).ToUpperInvariant()
    $rest = $full.Substring(2).TrimStart("\") -replace "\\", "/"
    return "/$drive/$rest"
}

if (-not (Test-Path $ConfigPath)) {
    throw "Missing $ConfigPath."
}

$config = Get-Content -Path $ConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
$restic = Get-ResticExe
$endpoint = $config.swiss.endpoint.TrimEnd("/")
$env:RESTIC_REPOSITORY = "s3:$endpoint/$($config.swiss.bucket)"
$env:RESTIC_PASSWORD = [NativeCredRead]::Read($config.swiss.password_target)
$env:AWS_ACCESS_KEY_ID = [NativeCredRead]::Read($config.swiss.access_key_target)
$env:AWS_SECRET_ACCESS_KEY = [NativeCredRead]::Read($config.swiss.secret_key_target)
$env:AWS_DEFAULT_REGION = "us-east-1"

$liveFiles = @(
    (Join-Path $ProjectRoot "vault\_data\actions.json"),
    (Join-Path $ProjectRoot "vault\AGENTS.md")
)
$includes = @($liveFiles | ForEach-Object { ConvertTo-ResticPath $_ })
$picturesRestic = ConvertTo-ResticPath (Join-Path $env:USERPROFILE "Pictures")
$dest = Join-Path $env:TEMP "restore-test-swiss"

function Clear-RestoreFolder([string]$Path) {
    if (-not (Test-Path $Path)) { return }
    # restic restores the original C:\Users ACL, which the current user cannot delete.
    cmd /c "icacls `"$Path`" /grant ${env:USERNAME}:(OI)(CI)F /T /C /Q" | Out-Null
    cmd /c "attrib -R `"$Path\*`" /S /D" | Out-Null
    Remove-Item -LiteralPath $Path -Recurse -Force
}

try {
    Write-Host "Latest snapshot:"
    & $restic snapshots --latest 1
    if ($LASTEXITCODE -ne 0) { throw "restic snapshots failed with exit code $LASTEXITCODE" }

    $pictures = & $restic ls latest $picturesRestic
    if ($LASTEXITCODE -ne 0) { throw "restic ls failed with exit code $LASTEXITCODE" }
    $icloud = @($pictures | Where-Object { $_ -like "*iCloud Photos*" })
    if ($icloud.Count -gt 0) {
        throw "iCloud Photos is still present in the latest snapshot."
    }
    Write-Host "iCloud Photos is absent from the latest snapshot."

    Clear-RestoreFolder $dest
    New-Item -ItemType Directory -Path $dest | Out-Null

    $restoreArgs = @("restore", "latest", "--target", $dest)
    foreach ($include in $includes) {
        $restoreArgs += @("--include", $include)
    }
    & $restic @restoreArgs
    # restic can exit 1 on Windows when it cannot rewrite a parent-folder timestamp.
    # The file checks below decide whether the restore actually worked.
    if ($LASTEXITCODE -gt 1) { throw "restic restore failed with exit code $LASTEXITCODE" }

    for ($i = 0; $i -lt $liveFiles.Count; $i++) {
        $live = $liveFiles[$i]
        $include = $includes[$i]
        $relative = $include.TrimStart("/") -replace "/", "\"
        $restored = Join-Path $dest $relative
        if (-not (Test-Path $restored)) {
            throw "Restored file missing: $restored"
        }
        $liveText = Get-Content -Path $live -Raw -Encoding UTF8
        $restoredText = Get-Content -Path $restored -Raw -Encoding UTF8
        if ($liveText -ne $restoredText) {
            throw "Restored file differs from the live file: $live"
        }
        Write-Host "Restored and matched: $live"
    }

    Write-Host "Restore test passed. Files are in $dest"
} finally {
    Remove-Item Env:RESTIC_PASSWORD -ErrorAction SilentlyContinue
    Remove-Item Env:AWS_ACCESS_KEY_ID -ErrorAction SilentlyContinue
    Remove-Item Env:AWS_SECRET_ACCESS_KEY -ErrorAction SilentlyContinue
    Remove-Item Env:RESTIC_REPOSITORY -ErrorAction SilentlyContinue
}
