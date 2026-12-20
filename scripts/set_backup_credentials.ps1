# Store Swiss Backup and restic secrets in Windows Credential Manager.
# Nothing is written to the repository.
#
# Usage:
#   powershell -File scripts/set_backup_credentials.ps1

$ErrorActionPreference = "Stop"

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
using System.Text;

public static class NativeCred {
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
    public static extern bool CredWrite(ref CREDENTIAL credential, int flags);

    public static void Write(string target, string secret) {
        byte[] bytes = Encoding.Unicode.GetBytes(secret);
        IntPtr blob = Marshal.AllocHGlobal(bytes.Length);
        try {
            Marshal.Copy(bytes, 0, blob, bytes.Length);
            CREDENTIAL cred = new CREDENTIAL();
            cred.Type = 1; // CRED_TYPE_GENERIC
            cred.TargetName = target;
            cred.CredentialBlobSize = bytes.Length;
            cred.CredentialBlob = blob;
            cred.Persist = 2; // CRED_PERSIST_LOCAL_MACHINE
            cred.UserName = "priorities";
            if (!CredWrite(ref cred, 0)) {
                throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
            }
        } finally {
            Marshal.FreeHGlobal(blob);
        }
    }
}
"@

function Read-Secret([string]$Prompt) {
    $secure = Read-Host -Prompt $Prompt -AsSecureString
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try {
        return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    }
}

Write-Host "Store backup secrets in Windows Credential Manager."
Write-Host "Leave a prompt empty to keep the value already stored."

$resticPassword = Read-Secret "Restic password for Swiss Backup"
if ($resticPassword) {
    [NativeCred]::Write("priorities/restic/swiss-password", $resticPassword)
}

$accessKey = Read-Secret "Swiss Backup S3 access key"
if ($accessKey) {
    [NativeCred]::Write("priorities/swiss-backup/access-key", $accessKey)
}

$secretKey = Read-Secret "Swiss Backup S3 secret key"
if ($secretKey) {
    [NativeCred]::Write("priorities/swiss-backup/secret-key", $secretKey)
}

Write-Host "Done. Copy scripts/backup_config.example.json to scripts/backup_config.local.json and set the endpoint and bucket from the Infomaniak manager."
