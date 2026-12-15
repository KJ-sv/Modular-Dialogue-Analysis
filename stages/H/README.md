# Stage H: regression and integrity checks

**Reads:** the outputs and summaries of Stages A–G.
**Writes:** `outputs/regression_checks.csv`, `outputs/summary.json` and a SHA-256 manifest of the outputs.

Stage H runs 11 checks: row accounting from A to D, duplicate accounting, that Stage A reads exported transcripts, that all six activities are present, that Stages E and F use the same coding module, the Stage G rule check, the 30 fictional Appendix A test cases, the Stage E and F unit rules, and the 14 fictional conversations traced through E and F. These are technical checks on fictional examples, not evidence of validity for real data.

Run from the repository root:

```bash
python workflow.py --stage H
```

or `python stages/H/run.py`. The files in `outputs/` are example results from the fictional data and are rewritten each time the stage runs.
