# Copy Swiss Backup and restic secrets from Windows Credential Manager
# to the always-on host. Secrets are sent on SSH stdin and never printed.
#
# Usage:
#   powershell -File scripts/copy_restic_credentials.ps1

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
if (-not (Test-Path $ConfigPath)) {
    throw "Missing $ConfigPath"
}
$config = Get-Content -Path $ConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
$endpoint = $config.swiss.endpoint.TrimEnd("/")
$bucket = $config.swiss.bucket
$access = [NativeCredRead]::Read($config.swiss.access_key_target)
$secret = [NativeCredRead]::Read($config.swiss.secret_key_target)
$password = [NativeCredRead]::Read($config.swiss.password_target)
if (-not $access -or -not $secret -or -not $password) {
    throw "One or more Swiss Backup credentials are empty."
}

$lines = @(
    "AWS_ACCESS_KEY_ID=$access",
    "AWS_SECRET_ACCESS_KEY=$secret",
    "AWS_DEFAULT_REGION=us-east-1",
    "RESTIC_PASSWORD=$password",
    "RESTIC_REPOSITORY=s3:$endpoint/$bucket"
)
$payload = ($lines -join "`n") + "`n"
$remote = @'
set -euo pipefail
mkdir -p "$HOME/.config/ql-apps"
umask 077
tr -d '\r' > "$HOME/.config/ql-apps/restic.env"
chmod 600 "$HOME/.config/ql-apps/restic.env"
echo "restic env written"
'@

$ssh = Get-Command ssh -ErrorAction Stop
$payload | & $ssh.Source -i "$env:USERPROFILE\.ssh\id_ed25519_ql_apps" -o IdentitiesOnly=yes ubuntu@ql-apps $remote
if ($LASTEXITCODE -ne 0) {
    throw "Failed to copy restic credentials to the always-on host."
}
Write-Host "Copied restic credentials to the always-on host."
