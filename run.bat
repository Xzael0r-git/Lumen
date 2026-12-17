@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
if not exist ".venv\Scripts\python.exe" (
  echo Premiere installation : creation de l'environnement...
  %PY% -m venv .venv || (echo Python 3.10+ est requis : https://www.python.org/downloads/ & pause & exit /b 1)
  ".venv\Scripts\python.exe" -m pip install --upgrade pip -q
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || (echo Echec de l'installation des dependances. & pause & exit /b 1)
)
where ffmpeg >nul 2>nul || if not exist "ffmpeg\bin\ffmpeg.exe" (
  echo FFmpeg introuvable. Installation via winget...
  winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements
  echo Si FFmpeg vient d'etre installe, relancez run.bat pour que le PATH soit pris en compte.
)
start "" ".venv\Scripts\pythonw.exe" main.py
