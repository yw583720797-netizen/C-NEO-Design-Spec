# 渲染 + 像素比对 一键脚本
# 用法: powershell -ExecutionPolicy Bypass -File tools\qa.ps1 [输出日志名]
param([string]$LogName = "_diff_cur.txt")

$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$root = "C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06"
$chrome = "C:\Program Files\Google\Chrome\Application\chrome.exe"
$py = "C:\Users\Administrator\.workbuddy\binaries\python\envs\default\Scripts\python.exe"
$out = Join-Path $root ".figma\shots\render.png"
$o = Join-Path $root $LogName

$lines = @()
if (Test-Path $out) { Remove-Item $out -Force }
$ts = [DateTimeOffset]::Now.ToUnixTimeMilliseconds()
$url = "file:///C:/Users/Administrator/WorkBuddy/2026-09-20-14-38-06/site/index.html?t=$ts"
$argLine = '--headless=new --disable-gpu --no-sandbox --hide-scrollbars --force-device-scale-factor=1 --force-prefers-reduced-motion --allow-file-access-from-files --virtual-time-budget=8000 --window-size=1920,6860 --screenshot="' + $out + '" "' + $url + '"'
try {
    $p = Start-Process -FilePath $chrome -ArgumentList $argLine -Wait -PassThru -WindowStyle Hidden
    $lines += "CHROME_EXIT=" + $p.ExitCode
} catch { $lines += "CHROME_ERR=" + $_.Exception.Message }
$lines += "SHOT=" + (Test-Path $out)

if (Test-Path $out) {
    $lines += (& $py (Join-Path $root "tools\diff.py") 2>&1 | Out-String)
    if ($args.Count -ge 2) {
        $lines += "---- 区段 " + $args[0] + ".." + $args[1] + " ----"
        $lines += (& $py (Join-Path $root "tools\diff.py") $args[0] $args[1] 2>&1 | Out-String)
    }
}
$lines | Out-File -Encoding utf8 $o
$o
