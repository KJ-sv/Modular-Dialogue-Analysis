# Run all A-H stages with Presidio de-identification.
$ErrorActionPreference = 'Stop'
if (-not (Test-Path '.\workflow.py')) { throw 'Run from the repository root.' }
$python = Join-Path (Get-Location).Path '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Please run setup/Setup-Windows.ps1 first.' }
& $python setup/check_environment.py
if ($LASTEXITCODE -ne 0) { throw 'Environment check failed' }
& $python workflow.py --stage ALL
if ($LASTEXITCODE -ne 0) { throw 'Full A-H workflow failed. Inspect Stage B outputs and logs.' }
& $python setup/verify_stage_B.py
if ($LASTEXITCODE -ne 0) { throw 'Stage B Presidio verification failed' }
& $python test_structure.py
if ($LASTEXITCODE -ne 0) { throw 'Structure test failed' }
& $python test_synthetic_contracts.py
if ($LASTEXITCODE -ne 0) { throw 'Software contract test failed' }
& $python test_fictional_dialogues.py
if ($LASTEXITCODE -ne 0) { throw 'Fictional dialogue trace test failed' }
& $python test_analytic_units.py
if ($LASTEXITCODE -ne 0) { throw 'Stage E episode or Stage F window tests failed' }
Write-Host 'COMPLETE: Presidio-based A-H run and independent Stage B checks passed.'
Write-Host 'Inspect stages/B/outputs/prepared_clips/privacy_audit_summary.json and stages/H/outputs/summary.json'
