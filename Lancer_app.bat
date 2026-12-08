@echo off
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python n'est pas installe. Installe-le depuis https://www.python.org/downloads/
  echo en cochant "Add python.exe to PATH", puis relance ce fichier.
  pause
  exit /b
)
if not exist ".venv\Scripts\streamlit.exe" (
  echo Premiere utilisation : installation des composants, quelques minutes...
  python -m venv .venv
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
)
echo Lancement de l'app... garde cette fenetre ouverte.
start "" http://localhost:8501
".venv\Scripts\streamlit.exe" run app/streamlit_app.py --server.port 8501 --server.headless true
pause
