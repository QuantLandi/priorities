# Copy the hardened Git sync scripts to the always-on host and install them.
# Prompts for the ql-apps SSH passphrase. Never prints secrets.
$ErrorActionPreference = "Stop"
$Key = Join-Path $env:USERPROFILE ".ssh\id_ed25519_ql_apps"
$SshArgs = @("-i", $Key, "-o", "IdentitiesOnly=yes")
$Priorities = Split-Path -Parent $PSScriptRoot
$Accounting = Join-Path (Split-Path -Parent $Priorities) "accounting"
$RemoteDir = "ql-git-sync-install"

ssh @SshArgs ubuntu@ql-apps "mkdir -p `$HOME/$RemoteDir"
scp @SshArgs `
  (Join-Path $PSScriptRoot "ql-git-sync.sh") `
  (Join-Path $PSScriptRoot "commit-vault.sh") `
  (Join-Path $PSScriptRoot "install-git-sync.sh") `
  (Join-Path $Accounting "scripts\commit-accounting.sh") `
  "ubuntu@ql-apps:${RemoteDir}/"
ssh @SshArgs ubuntu@ql-apps "sh `$HOME/$RemoteDir/install-git-sync.sh `$HOME/$RemoteDir"
