@echo off
setlocal
chcp 65001 >nul
if "%~1"=="" (
  echo Drag and drop a .mkv file onto this .cmd
  echo.
  echo Languages are read from languages.txt  [source = ... / target = ...].
  echo You can also run it from a console:
  echo    make_subtitle.cmd "video.mkv" --lang zh --to es
  echo.
  pause
  exit /b 1
)
python "%~dp0mkv2subs.py" "%~1" %2 %3 %4 %5 %6 %7 %8 %9
echo.
pause
