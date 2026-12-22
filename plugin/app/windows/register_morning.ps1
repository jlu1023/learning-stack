# Register (or remove) the daily "Study Desk morning" task on Windows.
#
#   powershell -ExecutionPolicy Bypass -File register_morning.ps1 [-Folder <study folder>] [-At 09:00] [-Port <n>]
#   powershell -ExecutionPolicy Bypass -File register_morning.ps1 -Remove
#
# Every day at -At (default 09:00) it opens Study Desk for -Folder (default: the
# folder this is run from), or brings an open Study Desk window forward. The page
# then opens the morning review on the General tab with the command typed in
# (config.json "morning"; default /learn:quiz mixed 20). Nothing is sent until you
# press Enter, so no usage is spent unattended.
#
# It runs only while you are logged on. If the computer was asleep or off at that
# time it runs as soon as you are back; it cannot wake a computer that is off or
# hibernated. Windows may flash the taskbar button instead of bringing the window
# forward. Running this again replaces the task. Run it again after a plugin
# update too, since the plugin's folder can move.
param(
    [string]$Folder = (Get-Location).Path,
    [string]$At = '09:00',
    [int]$Port = 0,
    [switch]$Remove
)
$ErrorActionPreference = 'Stop'
$name = 'Study Desk morning'
if ($Remove) {
    Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue
    "Removed '$name'."
    return
}
if ($At -notmatch '^([01]?\d|2[0-3]):[0-5]\d$') { throw "-At must be a time such as 09:00, not '$At'." }
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Folder = (Resolve-Path -LiteralPath $Folder).Path
$arguments = "`"$(Join-Path $here 'launch.vbs')`" `"$Folder`""
if ($Port -gt 0) { $arguments += " $Port" }
$arguments += ' -Morning'
$action = New-ScheduledTaskAction -Execute (Join-Path $env:WINDIR 'System32\wscript.exe') -Argument $arguments -WorkingDirectory $Folder
$trigger = New-ScheduledTaskTrigger -Daily -At $At
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 5) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings `
    -Description "Opens Study Desk on the morning review at $At. Sends nothing." -Force | Out-Null
Get-ScheduledTask -TaskName $name | Get-ScheduledTaskInfo | Select-Object TaskName, NextRunTime
