# Windows installation: avoid OneDrive and long paths

Windows may fail when pip upgrades or installs packages under long, OneDrive-synced repository paths. A typical error is `[Errno 2] No such file or directory` for a deeply nested file in `.venv/Lib/site-packages/`.

## Why

- **Path length.** By default, Windows limits a full file path to 260 characters. The Python environment (`.venv`) holds thousands of files nested several folders deep, especially spaCy and its language model. If the project folder already has a long path (OneDrive folders such as `C:\Users\<you>\OneDrive - <Institution>\Documents\...` often do), some of those files go over the limit and the installation stops partway through. The setup script refuses to install when the project path is longer than 125 characters, which leaves room for these nested files. Long-path support can be turned on in Windows, but that requires administrator rights; a short folder is simpler.
- **OneDrive syncing.** OneDrive starts uploading files while pip is still writing them and can briefly lock them, which interrupts the installation. With Files On-Demand, it can also replace local files with online-only placeholders that Python cannot load. The environment is several hundred megabytes of files that only work on the computer where they were installed, so syncing it has no benefit.

After a run, you can copy the `stages/*/outputs` folders back to OneDrive if you want them synced; only the folder you install and run from needs to be local and short.

1. Extract the full repository ZIP.
2. Open PowerShell in its root folder (where `workflow.py` and `setup/` appear).
3. Copy the repository to a short, non-synced path, **excluding the old `.venv`**:

```powershell
$destination = Join-Path $HOME 'MethodsX_Run'
robocopy (Get-Location).Path $destination /E /XD .venv __pycache__
Set-Location $destination
```

`robocopy` exit codes 0–7 normally indicate success or nonfatal differences.

4. Execute the normal setup from the short path:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup\Setup-Windows.ps1
```

The installer detects Python 3.12, 3.11, or 3.10; it creates `.venv`, installs `setup/requirements-presidio.txt`, installs spaCy `en_core_web_lg`, and verifies the environment. **It does not upgrade pip.**

5. If installation succeeds:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup\Run-Presidio-Windows.ps1
```

Do not include `.venv/` or downloaded models in the GitHub repository. Readers install their own dependencies using these instructions.
