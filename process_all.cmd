@echo off
rem ---------------------------------------------------------------------------
rem  process_all.cmd
rem  Walk every .mkv in this folder and create its translated subtitle with
rem  mkv2subs.py.
rem
rem  Usage:
rem     process_all.cmd                 -> only videos without a translation
rem     process_all.cmd --force         -> redo the ones already translated
rem     process_all.cmd --mux           -> also create a .mkv with the subtitle
rem     process_all.cmd --force --mux
rem     process_all.cmd --lang zh --to es
rem         source subtitle language and target language. When omitted they are
rem         read from languages.txt (source = ... / target = ...).
rem
rem  Output files are <name>.<lang>.srt and <name>.<lang>.ass. Use the .ass
rem  (or the muxed .mkv): it keeps the original position, below the burned-in
rem  Chinese text, instead of overlapping it.
rem ---------------------------------------------------------------------------
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"

set "OPTIONS="
set "FORCE=0"
set "SOURCE_LANG="
set "TARGET_LANG="

:read_args
if "%~1"=="" goto args_done
if /i "%~1"=="--force" (
    set "FORCE=1"
) else if /i "%~1"=="--lang" (
    set "SOURCE_LANG=%~2"
    set "OPTIONS=!OPTIONS! --lang %~2"
    shift
) else if /i "%~1"=="--to" (
    set "TARGET_LANG=%~2"
    set "OPTIONS=!OPTIONS! --to %~2"
    shift
) else (
    set "OPTIONS=!OPTIONS! %~1"
)
shift
goto read_args
:args_done

rem Language arguments for the helper scripts (convert_to_ass.py).
set "LANG_ARGS="
if defined SOURCE_LANG set "LANG_ARGS=--lang %SOURCE_LANG%"
if defined TARGET_LANG set "LANG_ARGS=!LANG_ARGS! --to %TARGET_LANG%"

set /a TOTAL=0
set /a DONE=0
set /a SKIPPED=0
set /a ERRORS=0

if not exist "%~dp0mkv2subs.py" (
    echo [ERROR] mkv2subs.py was not found in this folder.
    goto end
)

echo ============================================================
echo  Translated subtitles for every MKV in:
echo  %~dp0
if not "%OPTIONS%"=="" echo  Extra options:%OPTIONS%
echo ============================================================

echo.

rem If old .srt files have no .ass yet, create the missing ones once.
if "%FORCE%"=="0" if exist "%~dp0convert_to_ass.py" (
    echo Checking subtitle positions ^(.ass^) for existing files...
    python "%~dp0convert_to_ass.py" %LANG_ARGS% >nul 2>&1
)

for %%F in (*.mkv) do (
    call :process "%%~fF"
    if errorlevel 3 (
        set /a ERRORS+=1
        goto summary
    )
)
goto summary

:process
set "FILE=%~1"
set "NAME=%~n1"
set "FULLNAME=%~nx1"

rem Skip MKVs created by this script (name.es.mkv, name.pt.mkv, ...).
rem Only skip when the original video (name.mkv) still exists next to it.
set "LASTEXT="
set "BASEVIDEO="
for %%A in ("%~dpn1") do (
    set "LASTEXT=%%~xA"
    set "BASEVIDEO=%%~dpnA.mkv"
)
for %%L in (es en pt zh ja ko fr de it ru ar th vi id ms tr hi nl pl uk) do (
    if /i "!LASTEXT!"==".%%L" if exist "!BASEVIDEO!" exit /b 0
)

set /a TOTAL+=1

rem Any existing translation (<name>.*.srt) means the video is already done.
set "ALREADY="
for %%S in ("%~dpn1.*.srt") do set "ALREADY=%%~nxS"
if defined ALREADY if "%FORCE%"=="0" (
    echo.
    echo [SKIPPED] !FULLNAME!  ^(already exists: !ALREADY!^)
    set /a SKIPPED+=1
    exit /b 0
)

echo.
echo ------------------------------------------------------------
echo [%TOTAL%] Processing: %~nx1
echo ------------------------------------------------------------
python "%~dp0mkv2subs.py" "%FILE%" %OPTIONS%
if errorlevel 3 (
    echo.
    echo [ERROR] The translation API is not responding. Stopping the batch.
    echo         Finished episodes are kept. Run it again later to continue.
    exit /b 3
)
if errorlevel 1 (
    echo [ERROR] Could not process: !FULLNAME!
    set /a ERRORS+=1
    exit /b 1
)
set /a DONE+=1
exit /b 0

:summary
echo.
echo ============================================================
echo  SUMMARY
echo    MKV found      : %TOTAL%
echo    Processed      : %DONE%
echo    Skipped        : %SKIPPED%
echo    With errors    : %ERRORS%
echo ============================================================
if %TOTAL%==0 echo  There are no .mkv files in this folder.

:end
echo.
pause
endlocal
