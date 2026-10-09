@echo off
set PY=C:\Users\Administrator\.workbuddy\binaries\python\versions\3.13.12\python.exe
set B=C:\Users\Administrator\WorkBuddy\2026-09-20-14-38-06
cd /d %B%
set OUT=.figma\dumps\_spec.log
if exist %OUT% del %OUT%
for %%N in ("遮罩" "header" "top" "Frame 1669" "banner组合" "Group 18" "Frame 22" "Frame 23" "Frame 24" "菜单/设计") do (
  echo ================ %%~N ================>> %OUT%
  %PY% tools\show.py "%%~N" 3 >> %OUT% 2>&1
)
echo DONE>> %OUT%
