$ws = New-Object -ComObject WScript.Shell
$desktop = [Environment]::GetFolderPath("Desktop")
$shortcut = $ws.CreateShortcut("$desktop\Life Priorities.lnk")
$shortcut.TargetPath = "$PSScriptRoot\run.vbs"
$shortcut.WorkingDirectory = "$PSScriptRoot"
$shortcut.IconLocation = "$PSScriptRoot\assets\compass.ico,0"
$shortcut.Description = "Launch Life Priorities Dashboard"
$shortcut.Save()
Write-Host "Shortcut created on Desktop"
