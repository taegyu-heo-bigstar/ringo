param(
    [Parameter(Mandatory)] [string]$Config,
    [Parameter(Mandatory)] [string]$Device,
    [string]$Pythonw = "pythonw.exe",
    [string]$FFmpeg = "ffmpeg.exe"
)
$ErrorActionPreference = "Stop"
$configPath = (Resolve-Path -LiteralPath $Config).Path
$pythonPath = (Get-Command $Pythonw -CommandType Application | Select-Object -First 1).Source
$ffmpegPath = (Get-Command $FFmpeg -CommandType Application | Select-Object -First 1).Source
$scriptPath = Join-Path $PSScriptRoot "webcam.py"
if ($Device.Contains('"') -or $Device.EndsWith([string][char]92)) { throw "Invalid DirectShow device ID" }
$arguments = '"{0}" --config "{1}" --device "{2}" --ffmpeg "{3}"' -f $scriptPath, $configPath, $Device, $ffmpegPath
$account = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$name = "Ringo Windows Webcam Publisher"
$action = New-ScheduledTaskAction -Execute $pythonPath -Argument $arguments -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $account
$principal = New-ScheduledTaskPrincipal -UserId $account -LogonType Interactive
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Principal $principal -Settings $settings
Start-ScheduledTask -TaskName $name
