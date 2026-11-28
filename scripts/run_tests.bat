@echo off
rem ============================================================
rem  Deadzone object pooling study - automated test runs
rem  3 modes x 4 wave sizes x 20 repetitions = 240 runs
rem  Put this file in C:\DZBuild and double-click it.
rem ============================================================

set GAME=C:\DZBuild\Windows
set EXE=%GAME%\DeadzoneResearch.exe
set CSV=%GAME%\DeadzoneResearch\Saved\Profiling\CSV
set LOG=%GAME%\DeadzoneResearch\Saved\Logs\DeadzoneResearch.log
set OUT=C:\DZBuild\results
set ARGS=-windowed -ResX=1920 -ResY=1080 -ExecCmds="r.VSync 0, t.MaxFPS 0" -LogCmds="LogGarbage Log"

if not exist "%EXE%" (
  echo ERROR: game not found at %EXE%
  pause
  exit /b
)

mkdir "%OUT%" 2>nul
mkdir "%OUT%\_old" 2>nul

rem --- move any old CSV files out of the way ---
for %%F in ("%CSV%\*.csv") do move "%%F" "%OUT%\_old\" >nul

rem --- warm-up runs (shader cache), results discarded ---
echo === Warm-up runs (not recorded) ===
for %%M in (Spawn Control Pool) do (
  echo Warm-up %%M
  start /wait "" "%EXE%" -Mode=%%M -Wave=200 %ARGS%
  timeout /t 5 >nul
)
for %%F in ("%CSV%\*.csv") do move "%%F" "%OUT%\_old\" >nul

rem --- main runs; modes and wave sizes interleaved ---
echo %date% %time% START >> "%OUT%\progress.txt"
for /L %%i in (1,1,20) do (
  for %%W in (25 50 100 200) do (
    for %%M in (Spawn Control Pool) do (
      mkdir "%OUT%\%%M_%%W" 2>nul
      echo === Run %%i of 20 : %%M, wave %%W ===
      start /wait "" "%EXE%" -Mode=%%M -Wave=%%W %ARGS%
      for %%F in ("%CSV%\*.csv") do move "%%F" "%OUT%\%%M_%%W\run%%i.csv" >nul
      copy /y "%LOG%" "%OUT%\%%M_%%W\run%%i.log" >nul
      echo %date% %time% done %%M_%%W run%%i >> "%OUT%\progress.txt"
      timeout /t 5 >nul
    )
  )
)
echo %date% %time% FINISHED >> "%OUT%\progress.txt"
echo.
echo ===== ALL 240 RUNS FINISHED =====
pause
