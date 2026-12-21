# Регистрирует File Integrity Monitor как задачу Windows Task Scheduler,
# которая запускается при входе пользователя в систему и работает в фоне
# в режиме watch (реальное время).
#
# Запускать из PowerShell, из корня проекта:
#   .\autostart\register_windows_task.ps1

$ProjectDir = (Get-Location).Path
$VenvPython = Join-Path $ProjectDir "venv\Scripts\pythonw.exe"
$MainScript = Join-Path $ProjectDir "main.py"

if (-not (Test-Path $VenvPython)) {
    Write-Host "Не найден venv\Scripts\pythonw.exe — сначала создай виртуальное окружение (python -m venv venv) и установи зависимости." -ForegroundColor Red
    exit 1
}

$Action = New-ScheduledTaskAction -Execute $VenvPython -Argument "`"$MainScript`" watch" -WorkingDirectory $ProjectDir
$Trigger = New-ScheduledTaskTrigger -AtLogOn
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

Register-ScheduledTask -TaskName "FileIntegrityMonitor" -Action $Action -Trigger $Trigger -Settings $Settings -Description "Мониторинг целостности критичных файлов в реальном времени"

Write-Host "Задача 'FileIntegrityMonitor' зарегистрирована. Проверить: Task Scheduler -> Task Scheduler Library." -ForegroundColor Green
Write-Host "Удалить задачу: Unregister-ScheduledTask -TaskName 'FileIntegrityMonitor' -Confirm:`$false" -ForegroundColor Yellow
