Set fso = CreateObject("Scripting.FileSystemObject")
Set WshShell = CreateObject("WScript.Shell")
projectDir = fso.GetParentFolderName(WScript.ScriptFullName)
WshShell.CurrentDirectory = projectDir
WshShell.Run "powershell.exe -NoProfile -ExecutionPolicy Bypass -File """ & projectDir & "\scripts\launch.ps1""", 0, False
