$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
Set-Location -LiteralPath $PSScriptRoot

$root = $PSScriptRoot
$distDir = Join-Path $root 'dist\LingxiOCR'
$appExe = Join-Path $distDir 'LingxiOCR.exe'
$issFile = Join-Path $root 'installer.iss'
$outputDir = Join-Path $root 'installer'
$buildSupportDir = Join-Path $root 'build_support'
$languageFile = Join-Path $buildSupportDir 'ChineseSimplified.isl'
$logFile = Join-Path $outputDir 'innosetup-compile.log'
$expectedSetup = Join-Path $outputDir 'LingxiOCR-Setup-Windows-x64.exe'

New-Item -ItemType Directory -Force -Path $outputDir | Out-Null
New-Item -ItemType Directory -Force -Path $buildSupportDir | Out-Null

Write-Host '== Lingxi OCR installer build diagnostics ==' -ForegroundColor Cyan
Write-Host "Project root : $root"
Write-Host "App folder   : $distDir"
Write-Host "Installer out: $outputDir"

if (-not (Test-Path -LiteralPath $appExe -PathType Leaf)) {
    throw "PyInstaller output is missing: $appExe. Build the app first and verify dist\LingxiOCR\LingxiOCR.exe exists."
}
if (-not (Test-Path -LiteralPath $issFile -PathType Leaf)) {
    throw "Inno Setup script is missing: $issFile"
}

# Find Inno Setup 6/7 instead of assuming one fixed installation folder.
$programFilesRoots = @(
    [Environment]::GetEnvironmentVariable('ProgramFiles(x86)'),
    [Environment]::GetEnvironmentVariable('ProgramFiles'),
    [Environment]::GetEnvironmentVariable('ProgramW6432')
) | Where-Object { $_ } | Select-Object -Unique

$isccCandidates = @()
foreach ($programFilesRoot in $programFilesRoots) {
    foreach ($innoFolder in @('Inno Setup 7', 'Inno Setup 6')) {
        $candidate = Join-Path $programFilesRoot (Join-Path $innoFolder 'ISCC.exe')
        if (Test-Path -LiteralPath $candidate -PathType Leaf) { $isccCandidates += $candidate }
    }
}

$isccCommand = Get-Command 'ISCC.exe' -ErrorAction SilentlyContinue
if ($isccCommand -and $isccCommand.Source) { $isccCandidates += $isccCommand.Source }
$iscc = $isccCandidates | Select-Object -First 1
if (-not $iscc) {
    throw 'Cannot find ISCC.exe. Install Inno Setup 6.5+ or 7, then rerun the installer build.'
}

$compilerVersion = (Get-Item -LiteralPath $iscc).VersionInfo.ProductVersion
Write-Host "ISCC         : $iscc"
Write-Host "ISCC version : $compilerVersion"

# Inno Setup versions before 6.5 do not bundle Simplified Chinese. Keep the
# language resource with the project so the build does not depend on that
# particular compiler installation. It is the official Inno Setup translation.
$validLanguageFile = $false
$downloaded = $false
if (Test-Path -LiteralPath $languageFile -PathType Leaf) {
    $languageText = Get-Content -LiteralPath $languageFile -Raw -ErrorAction SilentlyContinue
    $validLanguageFile = ($languageText -match '\[LangOptions\]' -and $languageText -match '\[Messages\]' -and (Get-Item $languageFile).Length -gt 5000)
}

if (-not $validLanguageFile) {
    $languageUrl = 'https://raw.githubusercontent.com/jrsoftware/issrc/main/Files/Languages/ChineseSimplified.isl'
    Write-Host 'Preparing official Simplified Chinese installer language...'
    $downloaded = $false
    for ($attempt = 1; $attempt -le 3 -and -not $downloaded; $attempt++) {
        try {
            Invoke-WebRequest -Uri $languageUrl -OutFile $languageFile -UseBasicParsing -TimeoutSec 30
            $languageText = Get-Content -LiteralPath $languageFile -Raw
            $downloaded = ($languageText -match '\[LangOptions\]' -and $languageText -match '\[Messages\]' -and (Get-Item $languageFile).Length -gt 5000)
            if (-not $downloaded) { throw 'Downloaded language file did not pass validation.' }
        }
        catch {
            Write-Warning "Language download attempt $attempt failed: $($_.Exception.Message)"
            Remove-Item -LiteralPath $languageFile -Force -ErrorAction SilentlyContinue
            if ($attempt -lt 3) { Start-Sleep -Seconds 2 }
        }
    }
}

# If the translation cannot be fetched, still produce a working English installer
# instead of failing with a misleading generic Inno Setup error.
$issToCompile = $issFile
if (-not $downloaded -and -not $validLanguageFile) {
    Write-Warning 'Simplified Chinese translation unavailable; compiling with built-in English messages.'
    $fallbackIss = Join-Path $root 'installer.english-fallback.iss'
    $issText = [System.IO.File]::ReadAllText($issFile)
    $chineseEntry = 'Name: "chinesesimp"; MessagesFile: "build_support\ChineseSimplified.isl"'
    $englishEntry = 'Name: "english"; MessagesFile: "compiler:Default.isl"'
    if (-not $issText.Contains($chineseEntry)) {
        throw 'The expected Simplified Chinese [Languages] entry was not found in installer.iss.'
    }
    $issText = $issText.Replace($chineseEntry, $englishEntry)
    [System.IO.File]::WriteAllText($fallbackIss, $issText, [System.Text.UTF8Encoding]::new($true))
    $issToCompile = $fallbackIss
}

# Remove stale artifacts so a failed compile cannot leave an old EXE looking current.
Remove-Item -LiteralPath $expectedSetup -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath $logFile -Force -ErrorAction SilentlyContinue

Write-Host 'Running Inno Setup compiler...' -ForegroundColor Cyan
& $iscc "/O$outputDir" $issToCompile 2>&1 | Tee-Object -FilePath $logFile
$compilerExitCode = $LASTEXITCODE

if ($compilerExitCode -ne 0) {
    Write-Host "Inno Setup failed with exit code $compilerExitCode. Last compiler output:" -ForegroundColor Red
    if (Test-Path -LiteralPath $logFile) {
        Get-Content -LiteralPath $logFile -Tail 100 | ForEach-Object { Write-Host $_ }
    }
    throw "Inno Setup compilation failed (exit code $compilerExitCode). Full log: $logFile"
}

if (-not (Test-Path -LiteralPath $expectedSetup -PathType Leaf)) {
    if (Test-Path -LiteralPath $logFile) { Get-Content -LiteralPath $logFile -Tail 100 | ForEach-Object { Write-Host $_ } }
    throw "Compiler returned success, but expected installer was not created: $expectedSetup"
}

$setupSize = (Get-Item -LiteralPath $expectedSetup).Length
if ($setupSize -lt 1MB) {
    throw "Installer file is unexpectedly small ($setupSize bytes): $expectedSetup. Check bundled application files and OCR models."
}

Write-Host ''
Write-Host 'Installer build succeeded.' -ForegroundColor Green
Write-Host "Output : $expectedSetup"
Write-Host "Size   : $([math]::Round($setupSize / 1MB, 2)) MB"
Write-Host "Log    : $logFile"
