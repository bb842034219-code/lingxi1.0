$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
Set-Location -LiteralPath $PSScriptRoot

$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    py -3.11 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Failed to create Python 3.11 virtual environment.' }
}

& $python -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw 'pip upgrade failed.' }
& $python -m pip install -r requirements-build.txt
if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed.' }

$rapidocr = Join-Path $PSScriptRoot '.venv\Scripts\rapidocr.exe'
if (-not (Test-Path -LiteralPath $rapidocr -PathType Leaf)) {
    throw "RapidOCR CLI was not installed: $rapidocr"
}
& $rapidocr download_models
if ($LASTEXITCODE -ne 0) { throw 'RapidOCR model download failed.' }
& $rapidocr check
if ($LASTEXITCODE -ne 0) { throw 'RapidOCR model check failed.' }

& $python -m PyInstaller `
    --noconfirm --clean --windowed `
    --name 'LingxiOCR' `
    --collect-all rapidocr `
    --collect-all onnxruntime `
    --collect-all PySide6 `
    --collect-all cv2 `
    --hidden-import=onnxruntime.capi.onnxruntime_pybind11_state `
    app.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller build failed.' }

& (Join-Path $PSScriptRoot 'build_installer.ps1')
if ($LASTEXITCODE -ne 0) { throw 'Installer packaging script failed.' }
