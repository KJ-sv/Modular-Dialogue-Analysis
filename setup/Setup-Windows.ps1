# Run from the repository root using PowerShell:
# powershell -ExecutionPolicy Bypass -File .\setup\Setup-Windows.ps1
# Use a short, local folder (e.g., C:\Users\<you>\MethodsX_Run), not OneDrive.
$ErrorActionPreference = 'Stop'
$repoRoot = (Get-Location).Path
if (-not (Test-Path '.\workflow.py')) {
    throw 'Run this script from the extracted repository root (the folder containing workflow.py).'
}
if ($repoRoot.Length -gt 125 -or $repoRoot -like '*\OneDrive\*') {
    throw ('Move or copy the repository to a short, non-OneDrive path before installing (example: ' +
      [System.IO.Path]::Combine($HOME, 'MethodsX_Run') + '). Current location: ' + $repoRoot)
}
try {
    $installed = (& py -0p 2>&1 | Out-String)
} catch {
    throw 'The Windows Python launcher (py) was not found. Install Python 3.12 with the py launcher enabled.'
}
if ($LASTEXITCODE -ne 0) { throw 'Unable to list Python installations using py -0p.' }
$selected = $null
foreach ($candidate in @('3.12', '3.11', '3.10')) {
    if ($installed -match ('(?<![0-9])' + [regex]::Escape($candidate) + '(?![0-9])')) {
        $selected = $candidate
        break
    }
}
if (-not $selected) {
    throw ('No supported Python version found (requires 3.10–3.12). Detected: ' + $installed.Trim())
}
Write-Host "Using Python $selected to create .venv"
& py "-$selected" -m venv .venv
if ($LASTEXITCODE -ne 0) { throw "Python $selected virtual-environment creation failed." }
$python = Join-Path $repoRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Virtual-environment Python not found.' }
& $python -m pip --version
if ($LASTEXITCODE -ne 0) { throw 'The virtual-environment pip installation is not working.' }
# Deliberately do not upgrade pip: the bundled version is sufficient and
# upgrading can fail due to Windows file-path length and OneDrive sync locks.
& $python -m pip install -r .\setup\requirements-presidio.txt
if ($LASTEXITCODE -ne 0) { throw 'Presidio dependency installation failed.' }
& $python -m spacy download en_core_web_lg
if ($LASTEXITCODE -ne 0) { throw 'spaCy English language-model download failed.' }
& $python .\setup\check_environment.py
if ($LASTEXITCODE -ne 0) { throw 'Presidio dependency verification failed.' }
Write-Host 'Setup complete. Next run: powershell -ExecutionPolicy Bypass -File .\setup\Run-Presidio-Windows.ps1'
