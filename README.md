# Modular Dialogue Analysis Workflow (A–H): Synthetic Demonstration Software

**Version 1.0.0 | Python 3.10–3.12 | Fictional data only**

Repository: https://github.com/KJ-sv/Modular-Dialogue-Analysis
Archived release: https://doi.org/10.5281/zenodo.23425475

This repository demonstrates the computational workflow described in the accompanying MethodsX article for analyzing dialogue recorded at team-based events. It runs all eight stages (A–H) on fictional transcripts from six tables over two days. It includes the source programs, control files, example outputs and tests. **It contains no participant data or audio.**

The automated codes and interaction levels it produces are illustrations of how the workflow operates. They are not the researcher-validated results reported in the article.

## Citation

APA 7:

> Jessen Eller, K. (2026). *Modular dialogue analysis workflow (A–H): Synthetic demonstration software* (Version 1.0.0) [Computer software]. Zenodo. https://doi.org/10.5281/zenodo.23425475

In-text: (Jessen Eller, 2026).

Chicago (author-date):

> Jessen Eller, Kathryn. 2026. *Modular Dialogue Analysis Workflow (A–H): Synthetic Demonstration Software*. Version 1.0.0. Zenodo. https://doi.org/10.5281/zenodo.23425475.

In-text: (Jessen Eller 2026). For the Chicago notes-and-bibliography form, see the [citation guide](docs/APA_7_SOFTWARE_CITATION.md); citation details are also in [CITATION.cff](CITATION.cff).

## License

Free for noncommercial use. The code is licensed under [PolyForm Noncommercial 1.0.0](LICENSE); the documentation and fictional data are licensed under [CC BY-NC 4.0](LICENSE-CONTENT.md). Commercial use requires written permission. Installed third-party packages (Presidio, spaCy and others) keep their own licenses. See [LICENSING_AND_CITATION.md](LICENSING_AND_CITATION.md) and [NOTICE](NOTICE).

## The eight stages

| Stage | What it does | Reads | Main output |
|---|---|---|---|
| A | Checks exported transcripts (timestamps, required columns, file layout). Speech-to-text transcription itself is not part of the demonstration. | `transcripts/` (24 fictional clips) | `stages/A/outputs/transcripts/` |
| B | De-identifies with Presidio, applies transcription corrections, forced redactions and an allow-list, merges the clips, attaches activities and speaker roles, and removes duplicate whole-room speech | Stage A output and the control files in `stages/B/inputs/` | `stages/B/outputs/deduplicated/canonical_utterances_deduplicated.csv` |
| C | Builds conversational turns (same speaker, role, recording and activity; gaps of 12 s or less) | Stage B output | `stages/C/outputs/common_turn_corpus.csv` |
| D | Counts directed cross-role transitions for the role network | Stage C turns | `stages/D/outputs/bird_transitions.csv` |
| E | Divides the dialogue into sentence-based episodes and applies the Appendix A thematic codes | Stage C turns | `stages/E/outputs/thematic_episodes.csv` |
| F | Scores candidate windows and classifies interaction levels U and 0–4 | Stage C turns | `stages/F/outputs/interaction_windows.csv` |
| G | Checks that every E and F result obeys the Appendix A rules | Stage E and F outputs | `stages/G/outputs/rule_check_results.csv` |
| H | Runs 11 accounting and consistency checks and writes a SHA-256 manifest of the outputs | Stages A–G | `stages/H/outputs/` |

Stages D, E and F each start from the Stage C turns; they are parallel analyses, not successive steps. Each stage folder has its own README.

**Stages E and F use the same codes.** Both call the same function (`shared_thematic_screen()` in `shared_coding.py`), which applies the eight thematic codes of Appendix A. Stage F also applies the Appendix A interaction descriptors and levels. Stage H confirms that both stages use the one shared module.

**Stage G** in the article is researcher validation and adjudication, which people carry out. The software cannot do that; here, Stage G checks the automated results against the Appendix A rules (for example, CAIE requires EA and ENG, and Level 4 requires joint revision or decision) so that rule errors are caught before researchers review the cases.

## Documentation

| Topic | Document |
|---|---|
| Installation and troubleshooting | [Setup guide](setup/README.md) · [Windows: short path outside OneDrive](setup/WINDOWS_SHORT_PATH_INSTALL.md) |
| Appendix A codes, descriptors and levels (as in the article) | [APPENDIX_A.md](docs/APPENDIX_A.md) |
| How Stage E episodes and Stage F windows are built | [ANALYTIC_UNITS.md](docs/ANALYTIC_UNITS.md) |
| The 14 fictional conversations used as test cases | [FICTIONAL_DIALOGUES.md](docs/FICTIONAL_DIALOGUES.md) |
| Fictional transcript inputs | [transcripts/README.md](transcripts/README.md) |
| Stages A–H | [A](stages/A/README.md) · [B](stages/B/README.md) · [C](stages/C/README.md) · [D](stages/D/README.md) · [E](stages/E/README.md) · [F](stages/F/README.md) · [G](stages/G/README.md) · [H](stages/H/README.md) |

Paths shown as `code` under `stages/*/outputs/` are generated files; they are rewritten each time a stage runs.

## Quick start (Windows PowerShell)

**Install location matters.** Extract the ZIP to a short folder outside OneDrive, such as `C:\Users\<your-user>\MethodsX_Run`. Windows limits file paths to 260 characters by default, and OneDrive can lock files while they are being installed; either can stop the installation partway through. The [Windows guide](setup/WINDOWS_SHORT_PATH_INSTALL.md) explains why and gives a copy command.

1. Install Python 3.12 with the `py` launcher (3.11 and 3.10 also work).
2. Open File Explorer at the folder that contains `workflow.py` and `setup/`, type `powershell` in the address bar and press Enter.
3. Run:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup\Setup-Windows.ps1
powershell -ExecutionPolicy Bypass -File .\setup\Run-Presidio-Windows.ps1
```

The first command creates `.venv` and installs Presidio, spaCy, the `en_core_web_lg` English model (about a 400 MB download), pandas and Matplotlib, then checks the environment. It needs internet access once. The second command runs stages A–H with Presidio, independently verifies Stage B, and runs the tests. Look for `READY`, `PASS A` through `PASS H`, `RESULT: PASS` and `COMPLETE`.

For macOS and Linux, see the [setup guide](setup/README.md).

## Two de-identification modes

| Mode | Command | What it does |
|---|---|---|
| **Presidio (default)** | `python workflow.py` | Detects names and other identifiers with Presidio and the spaCy English model, plus the supplied forced redactions, corrections and allow-list. |
| **Fast mode** | `python workflow.py --deid-engine exact-demo` | Replaces only the names listed in the forced-redaction file and applies the corrections and allow-list. No general entity detection. |

Version 1.0.0 was confirmed to run all eight stages and pass all checks in Presidio mode. The example outputs shipped in this repository were produced in fast mode, without Presidio, because fast mode gives identical results on every computer and does not need the language model. That lets anyone confirm their installation reproduces the shipped outputs byte for byte:

```bash
python workflow.py --deid-engine exact-demo
python verify_reproduction.py
```

Fast mode is suitable only for the fictional data, whose names are all listed. Real transcripts need Presidio (or an equivalent tool) and human privacy review; no software can guarantee complete de-identification.

Presidio is now maintained by Data Privacy Stack (https://presidio.dataprivacystack.org/); it was previously a Microsoft project. The package names (`presidio-analyzer`, `presidio-anonymizer`) are unchanged.

## Running single stages

From the repository root, with the virtual-environment Python (on Windows, prefix commands with `.\.venv\Scripts\python.exe`):

```bash
python workflow.py --stage E
```

or `python stages/E/run.py`. A stage reads the current outputs of the stages before it, so run the earlier stages first (or use the shipped example outputs).

## Reading the results

- `stages/E/outputs/thematic_cases_readable.md` and `stages/F/outputs/interaction_cases_readable.md` show each episode or window as plain dialogue with its proposed codes, level and evidence turns.
- The CSV files hold the same cases with `focal_dialogue`, `context_before`, `context_after` and readable evidence columns. Columns ending in `_json` are the same information in machine-readable form; `[]` means an empty list.
- Stages D, E and F each draw one figure from their own results, saved in `stages/D|E|F/outputs/figures/`: the role-transition network, the number of episodes with each code, and the proposed interaction levels by activity. Each figure is labeled as fictional data and shows only this demonstration's results, not the article's. If Matplotlib is not installed, the stages still run and the figures are skipped.
- Only the focal dialogue is coded. The surrounding context (up to six turns and 180 seconds on each side, within the same recording and activity) is shown to help the reader and is never coded.

## The fictional data

- **24 transcript clips**: six table microphones, two days, two clips per table per day (924 rows).
- **Whole-room speech**: 80 fictional whole-room contributions are captured by all six table microphones. Stage B keeps one copy of each and removes the other 400, leaving 524 utterances and 513 turns.
- **14 fictional conversations** (57 utterances) written to illustrate Level 3 and Level 4 interactions, specific codes (including ECU, AILR, SYS and TC) and two negative controls. Their intended results are stored separately and are never read by Stages A–F; `test_fictional_dialogues.py` compares them with the outputs afterwards.
- **De-identification controls**: 15 fictional transcription corrections, 38 forced-redaction names and 11 allow-list terms.

All names, schools and dialogue are invented. The duplicate-removal decisions are supplied as fictional review decisions in `stages/B/inputs/WHOLE_ROOM_DUPLICATE_GOLD.csv`; with real data, researchers would review the proposed duplicate groups.

To rebuild the 24 transcript clips from the scripts in `fixtures/`, run `python fixtures/generate_synthetic_corpus.py`. The generator writes transcripts only; it never assigns codes or levels.

## Checks and tests

| Command | What it checks |
|---|---|
| `python workflow.py --stage H` | 11 checks: row accounting from A to D, duplicate accounting, export format, all six activities present, shared coding module, Appendix A rules, the 30 Appendix A test cases, E and F unit construction, and the 14 fictional conversations traced through E and F |
| `python test_structure.py` | File layout and corpus counts |
| `python test_synthetic_contracts.py` | 30 fictional Appendix A cases (20 thematic, 10 interaction) |
| `python test_analytic_units.py` | Stage E episode and Stage F window rules |
| `python test_fictional_dialogues.py` | The 14 fictional conversations reach their intended codes and levels |
| `python setup/verify_stage_B.py` | Stage B results in Presidio mode |
| `python verify_reproduction.py` | Byte-for-byte match with the shipped outputs (fast mode) |

These checks show that the software behaves as specified on fictional examples. They are not evidence of validity for real data; the article reports the researcher validation.
