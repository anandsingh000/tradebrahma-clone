@echo off
setlocal
cd /d "%~dp0"
if not exist "frontend\dist\index.html" (
  echo Frontend build not found. Run: cd frontend ^&^& npm install ^&^& npm run build
  exit /b 1
)
py backend\main.py
