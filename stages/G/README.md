# Stage G: Appendix A rule checks

**Reads:** the Stage E episodes and Stage F windows.
**Writes:** `outputs/rule_check_results.csv` and `outputs/summary.json`.

In the article, Stage G is researcher validation and adjudication, which people carry out. This stage does the part software can do: it confirms that every automated result obeys the Appendix A rules before researchers review the cases.

- CAIE requires EA, and EA requires ENG.
- Thematic codes appear only on episodes with a student sentence.
- Levels 2–4 require a student turn.
- Levels 3–4 require the content gate (STEM, CAIE, AILR, SYS or TC) and cross-role uptake.
- Level 4 requires joint revision or decision (JRD).

Any violation is listed in `rule_check_results.csv` and stops the run.

Run from the repository root:

```bash
python workflow.py --stage G
```

or `python stages/G/run.py`. The files in `outputs/` are example results from the fictional data and are rewritten each time the stage runs.
