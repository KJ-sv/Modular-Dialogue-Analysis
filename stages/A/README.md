# Stage A: transcript export checks

**Reads:** `transcripts/Day 1/` and `transcripts/Day 2/` (24 fictional clips, 924 rows).
**Writes:** checked copies in `outputs/transcripts/` and `outputs/export_qa.csv`.

Stage A checks that each exported transcript has the expected file layout, columns and timestamps. Speech-to-text transcription (Azure AI Speech in the article) is not part of the demonstration; the fictional clips stand in for its exported files.

Run from the repository root:

```bash
python workflow.py --stage A
```

or `python stages/A/run.py`. The files in `outputs/` are example results from the fictional data and are rewritten each time the stage runs.
