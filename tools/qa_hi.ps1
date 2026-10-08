# 高分辨率渲染 + 比对（渲染 scale 与 Figma 导出图一致，消除降采样模糊）
# 用法: powershell -ExecutionPolicy Bypass -File tools\qa_hi.ps1 [日志名]
param([string]$LogName = "_diff_hi.txt")

$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$root = "C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
$chrome = "C:\Program Files\Google\Chrome\Application\chrome.exe"
$py = "C:\Users\Administrator\.workbuddy\binaries\python\envs\default\Scripts\python.exe"
$out = Join-Path $root ".figma\shots\render@hi.png"
$o = Join-Path $root $LogName

# Figma 参考图导出比例（3064 / 1920）
$S = 1.5958333

$lines = @()
if (Test-Path $out) { Remove-Item $out -Force }
$ts = [DateTimeOffset]::Now.ToUnixTimeMilliseconds()
$url = "file:///C:/Users/Administrator/WorkBuddy/2026-09-20-14-38-06/site/index.html?t=$ts"
$argLine = '--headless=new --disable-gpu --no-sandbox --hide-scrollbars --force-device-scale-factor=' + $S +
           ' --allow-file-access-from-files --virtual-time-budget=8000 --window-size=1920,6860 --screenshot="' + $out + '" "' + $url + '"'
try {
    $p = Start-Process -FilePath $chrome -ArgumentList $argLine -Wait -PassThru -WindowStyle Hidden
    $lines += "CHROME_EXIT=" + $p.ExitCode + "  SCALE=" + $S
} catch { $lines += "CHROME_ERR=" + $_.Exception.Message }
$lines += "SHOT=" + (Test-Path $out)
if (Test-Path $out) {
    $lines += (& $py (Join-Path $root "tools\diff_hi.py") 2>&1 | Out-String)
}
$lines | Out-File -Encoding utf8 $o
$o
