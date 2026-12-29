@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
echo ==========================================
echo       Lingxi OCR - 环境安装
echo ==========================================
where py >nul 2>nul
if errorlevel 1 (
  echo 未检测到 Python Launcher。请先安装 Python 3.11 x64，并勾选 Add Python to PATH。
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  py -3.11 -m venv .venv
  if errorlevel 1 (
    echo 创建虚拟环境失败，请确认已安装 Python 3.11。
    pause
    exit /b 1
  )
)
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo 依赖安装失败。请检查网络连接和 Python 版本。
  pause
  exit /b 1
)

rapidocr download_models
if errorlevel 1 (
  echo OCR 模型下载失败，请检查网络后重新运行 install.bat。
  pause
  exit /b 1
)

rapidocr check
if errorlevel 1 (
  echo OCR 模型检查未通过，请查看上方错误。可在网络正常时重新运行 install.bat。
  pause
  exit /b 1
)
echo 安装完成。现在可以双击 启动灵犀OCR.bat
echo.
pause
