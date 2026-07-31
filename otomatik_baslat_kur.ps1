# ---------------------------------------------------------------------------
# Başkan Sesli Asistan - Otomatik Başlatma Kurulumu
# ---------------------------------------------------------------------------
# Bu script, bilgisayar açılıp oturum açıldığında (login) Başkan'ı arka
# planda, konsol penceresi göstermeden (pythonw.exe ile) otomatik olarak
# başlatacak bir Görev Zamanlayıcı (Task Scheduler) görevi oluşturur.
#
# Kullanım:
#   1) Bu klasördeki tüm dosyaları kalıcı olacağı bir klasöre koyun
#      (örn: C:\BaskanAsistan) - kurulumdan sonra bu klasörü taşımayın.
#   2) PowerShell'i YÖNETİCİ OLARAK çalıştırın.
#   3) Şu komutu çalıştırın:
#        powershell -ExecutionPolicy Bypass -File otomatik_baslat_kur.ps1
# ---------------------------------------------------------------------------

$ErrorActionPreference = "Stop"

$pythonwCmd = Get-Command pythonw.exe -ErrorAction SilentlyContinue
if (-not $pythonwCmd) {
    Write-Host "HATA: pythonw.exe bulunamadi." -ForegroundColor Red
    Write-Host "Python kurulu oldugundan ve kurulum sirasinda 'Add python.exe to PATH' kutucugunun isaretlendiginden emin olun." -ForegroundColor Yellow
    exit 1
}
$pythonw = $pythonwCmd.Source

$scriptPath = Join-Path $PSScriptRoot "baskan_asistan.py"
if (-not (Test-Path $scriptPath)) {
    Write-Host "HATA: baskan_asistan.py bu klasorde bulunamadi: $PSScriptRoot" -ForegroundColor Red
    exit 1
}

$action = New-ScheduledTaskAction -Execute $pythonw -Argument "`"$scriptPath`"" -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopOnIdleEnd -ExecutionTimeLimit 0 -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)

Register-ScheduledTask -TaskName "BaskanSesliAsistan" `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Description "Görkem'in Türkçe sesli asistanı - oturum açılışında arka planda otomatik başlar." `
    -Force | Out-Null

Write-Host "Kuruldu! Bilgisayarini yeniden baslattiginda (ya da oturum actiginda) Baskan otomatik olarak arka planda calismaya baslayacak." -ForegroundColor Green
Write-Host "Simdi hemen baslatmak icin: Start-ScheduledTask -TaskName 'BaskanSesliAsistan'" -ForegroundColor Cyan
