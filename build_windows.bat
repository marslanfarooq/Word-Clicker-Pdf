@echo off
setlocal
REM Builds WordClicker.exe (folder dist\WordClicker) and, if Inno Setup is installed, the installer.
REM Uses Python 3.12, 3.11 or 3.10 only. Python 3.13 causes the "python313.dll" error, so it is never used.

if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist .venv rmdir /s /q .venv

set PY=
for %%V in (3.12 3.11 3.10) do (
  if not defined PY (
    py -%%V --version >nul 2>&1 && set PY=py -%%V
  )
)
if not defined PY (
  echo.
  echo Python 3.10, 3.11 or 3.12 was not found on this computer.
  echo Python 3.13 is not used because it causes the "python313.dll" error.
  echo.
  echo Trying to install Python 3.12 automatically...
  winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements
  echo.
  echo If the install finished, CLOSE this window and run build_windows.bat again.
  echo If it did not work, install Python 3.12 from python.org ^(tick "Add python.exe to PATH"^) and run this file again.
  pause
  exit /b 1
)
echo Using: %PY%
%PY% --version
%PY% -m venv .venv || goto :err
call .venv\Scripts\activate || goto :err
python --version
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller || goto :err
pyinstaller --noconfirm --clean --windowed --name WordClicker --icon assets\icon.ico --add-data "assets;assets" main.py || goto :err
echo.
echo Python DLL inside the app:
dir /b dist\WordClicker\_internal\python3*.dll
echo.
echo App built: dist\WordClicker\WordClicker.exe  (keep the _internal folder next to the exe)
set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist %ISCC% (
  %ISCC% installer.iss && echo Installer built in the installer_output folder.
) else (
  echo To make the Setup.exe, install Inno Setup 6 from jrsoftware.org and run this file again.
)
pause
exit /b 0
:err
echo.
echo Something failed - copy the message above and ask for help.
pause
exit /b 1
