@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo 首次运行，请先安装运行环境…
  call install.bat
  if errorlevel 1 exit /b 1
)
call ".venv\Scripts\activate.bat"
python app.py
if errorlevel 1 (
  echo.
  echo 程序退出时出现错误，请查看上方信息或运行 install.bat 更新依赖。
  pause
)
