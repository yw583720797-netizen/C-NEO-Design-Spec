@echo off
set CH=C:\Program Files\Google\Chrome\Application\chrome.exe
set B=C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06
set OUT=%B%\.figma\shots
if not exist "%OUT%" mkdir "%OUT%"
del /q "%OUT%\*.png" 2>nul
"%CH%" --headless=new --disable-gpu --no-sandbox --hide-scrollbars --force-device-scale-factor=1 ^
  --allow-file-access-from-files --virtual-time-budget=8000 ^
  --window-size=1920,6860 --screenshot="%OUT%\render.png" "file:///C:/Users/Administrator/WorkBuddy/2026-09-20-14-38-06/site/index.html"
echo EXIT=%ERRORLEVEL%
