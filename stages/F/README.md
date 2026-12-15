# Stage F: interaction classification

**Reads:** the Stage C turns.
**Writes:** `outputs/candidate_window_screening.csv` (every scored candidate), `outputs/interaction_windows.csv` (the retained windows) and `outputs/interaction_cases_readable.md`.

1. **Candidate windows** are runs of 4 to 14 consecutive meaning-bearing turns, lasting 180 seconds or less, with at least one student and one mentor.
2. **Screening score** (Table 2 of the article): role changes, +5 if the student-to-mentor and mentor-to-student directions both occur, +2 for each discourse cue type and each domain cue type, +3 for uptake, plus the number of distinct roles. Windows scoring 14 or more become candidates.
3. **Overlap:** candidates are ranked by score; a candidate is set aside if more than half of its turns are already in a higher-ranked window from the same recording and activity.
4. **Classification:** each retained window gets the Appendix A codes (the same `shared_thematic_screen()` function used by Stage E), the descriptors COL, S to M, M to S, IT and JRD, and a proposed level U or 0–4. Only Levels 3 and 4 count as reciprocal learning, and Level 4 requires joint revision or decision.

See [ANALYTIC_UNITS.md](../../docs/ANALYTIC_UNITS.md) for the full window rules and [APPENDIX_A.md](../../docs/APPENDIX_A.md) for the descriptors and levels. All proposed levels are automated illustrations; with real data they require researcher review.

## Figure

![Proposed interaction levels by activity (fictional data)](outputs/figures/F_levels_by_activity.png)

Each bar is one activity; the shades show how many windows received each proposed level. The figure is redrawn from this stage's output each time the stage runs and shows fictional data only. To redraw it on its own: `python plot_figures.py F`.

Run from the repository root:

```bash
python workflow.py --stage F
```

or `python stages/F/run.py`. The files in `outputs/` are example results from the fictional data and are rewritten each time the stage runs.
