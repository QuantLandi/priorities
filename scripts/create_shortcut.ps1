$ProjectRoot = Split-Path -Parent $PSScriptRoot
$ws = New-Object -ComObject WScript.Shell
$desktop = [Environment]::GetFolderPath("Desktop")
$shortcut = $ws.CreateShortcut("$desktop\Life Priorities.lnk")
$shortcut.TargetPath = "$ProjectRoot\run.vbs"
$shortcut.WorkingDirectory = "$ProjectRoot"
$shortcut.IconLocation = "$ProjectRoot\scripts\compass.ico,0"
$shortcut.Description = "Launch Life Priorities Dashboard"
$shortcut.Save()
Write-Host "Shortcut created on Desktop"
