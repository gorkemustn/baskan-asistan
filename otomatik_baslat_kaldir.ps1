# ---------------------------------------------------------------------------
# Başkan Sesli Asistan - Otomatik Başlatmayı Kaldırma
# ---------------------------------------------------------------------------
# Otomatik başlatma kaydını (Görev Zamanlayıcı görevini) kaldırır.
# PowerShell'i yönetici olarak açıp çalıştırın:
#   powershell -ExecutionPolicy Bypass -File otomatik_baslat_kaldir.ps1
# ---------------------------------------------------------------------------

$ErrorActionPreference = "SilentlyContinue"

$mevcut = Get-ScheduledTask -TaskName "BaskanSesliAsistan" -ErrorAction SilentlyContinue
if ($mevcut) {
    Unregister-ScheduledTask -TaskName "BaskanSesliAsistan" -Confirm:$false
    Write-Host "Otomatik baslatma kaldirildi." -ForegroundColor Green
} else {
    Write-Host "Zaten kurulu bir otomatik baslatma gorevi bulunamadi." -ForegroundColor Yellow
}
