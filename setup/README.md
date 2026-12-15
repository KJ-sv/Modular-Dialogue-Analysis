# Setup and verification

Use these instructions from the **repository root** (the folder containing `workflow.py`, `setup/` and `stages/`). By default, Stage B uses **Presidio** (maintained by Data Privacy Stack, formerly Microsoft) with spaCy's `en_core_web_lg` English model. These are not included in the repository and must be downloaded once.

## 1. Windows: install Python and choose a short folder

Install Python **3.12** with the Windows `py` launcher; 3.11 or 3.10 also work. To see installed versions, type `py -0p` in PowerShell. The setup picks 3.12 first, then 3.11, then 3.10; it does not use 3.13.

**Do not create `.venv` under OneDrive or a very long path.** Windows limits file paths to 260 characters by default, and OneDrive can lock or offload files while they are being installed; either can stop the installation partway through. Extract or copy the repository to a location such as `C:\Users\<your-user>\MethodsX_Run`. [`WINDOWS_SHORT_PATH_INSTALL.md`](WINDOWS_SHORT_PATH_INSTALL.md) explains why and gives the exact copy command. In File Explorer, open `MethodsX_Run`, select its address bar, type `powershell`, and press Enter. Verify:

```powershell
Test-Path .\setup\Setup-Windows.ps1
```

It must return `True`. If it returns `False`, you are not at the repository root.

## 2. Windows: install Presidio and the spaCy English model

Run this once, from the root:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup\Setup-Windows.ps1
```

This creates the project's local `.venv`, installs `presidio-analyzer`, `presidio-anonymizer`, spaCy, pandas, python-docx and Matplotlib (for the Stage D, E and F figures), then downloads `en_core_web_lg` (~400 MB). The installer does not require a pip upgrade. The first installation needs an internet connection and can take several minutes. It does not overwrite your system Python.

The final message should say **`READY: all required libraries and the English language model are visible.`**

To check the installation separately:

```powershell
.\.venv\Scripts\python.exe .\setup\check_environment.py
.\.venv\Scripts\python.exe -m spacy validate
```

## 3. Windows: run all eight stages and tests

```powershell
powershell -ExecutionPolicy Bypass -File .\setup\Run-Presidio-Windows.ps1
```

This runs stages A–H with Presidio, independently verifies the Stage B results (privacy audit, program hash, row and duplicate accounting), and runs the tests. It does **not** perform speech-to-text transcription or researcher validation of the codes.

Look for **`PASS A` ... `PASS H`**, **`RESULT: PASS`**, and **`COMPLETE`**. Review these machine-readable reports:

```text
stages/B/outputs/prepared_clips/privacy_audit_summary.json
stages/B/outputs/PRESIDIO_INDEPENDENT_VERIFICATION.json
stages/H/outputs/summary.json
```

To rebuild the fictional transcript clips before running A–H, use `python fixtures/generate_synthetic_corpus.py`. It rebuilds the clips and the fictional speaker inventory, not any codes or levels.

The privacy report should show `overall_status: PASS` and `force_redact_plaintext_leaks: 0`; Stage H should show `failed: 0`. These checks establish software operation **on fictional fixtures**, not guaranteed privacy on actual participant data.

## 4. Windows: rerun individual modules

```powershell
.\.venv\Scripts\python.exe .\workflow.py --stage B
.\.venv\Scripts\python.exe .\workflow.py --stage C
.\.venv\Scripts\python.exe .\workflow.py --stage H
```

A single stage reads the current outputs of the stages before it. Stages D, E and F each read the Stage C turns; G reads E and F; H checks all outputs.

## 5. macOS/Linux

From the extracted repository root:

```bash
sh setup/install.sh
.venv/bin/python workflow.py --stage ALL
.venv/bin/python setup/verify_stage_B.py
.venv/bin/python test_structure.py
.venv/bin/python test_synthetic_contracts.py
.venv/bin/python test_analytic_units.py
.venv/bin/python test_fictional_dialogues.py
```

The setup uses an installed Python 3.12, 3.11 or 3.10 and downloads the English language model.

## 6. Fast mode and the reproduction check

Fast mode skips Presidio and replaces only the fictional names listed in the forced-redaction file. Because its results are identical on every computer, it is used to confirm that an installation reproduces the shipped example outputs byte for byte:

```bash
python workflow.py --deid-engine exact-demo
python verify_reproduction.py
```

Fast mode needs only Python and python-docx (plus Matplotlib if you want the figures), not the language model. It is not suitable for real transcripts.

## Troubleshooting

- **`The argument ...Setup-Windows.ps1 ... does not exist`**: open PowerShell in the folder containing `workflow.py`; test with `Test-Path .\setup\Setup-Windows.ps1`.
- **`No suitable Python runtime found`**: run `py -0p`. Install Python 3.12 with the launcher enabled.
- **`[Errno 2] No such file or directory` during pip install or upgrade**: avoid long OneDrive-synced directories; copy the project to a short local folder excluding `.venv`, then rerun setup. Do not upgrade pip just because it prints an update notice.
- **`No module named presidio_analyzer` or `en_core_web_lg`**: run `Setup-Windows.ps1` and use `.\.venv\Scripts\python.exe`, not a system Python.
- **Slow spaCy download**: allow the ~400 MB model download to finish; `Successfully installed` and `spacy validate` confirm completion.
- **A stage fails**: stop at that stage; open `stages/<LETTER>/outputs/summary.json` where available. Stage B privacy and verification results are under `stages/B/outputs/`.

