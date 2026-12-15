# Stage E: thematic analysis

**Reads:** the Stage C turns.
**Writes:** `outputs/thematic_episodes.csv` and `outputs/thematic_cases_readable.md`.

Stage E splits the dialogue into **focal episodes**: non-overlapping runs of consecutive sentences within one day, table, recording and activity. An episode ends at a pause of 60 seconds or more, a pause of 35 seconds or more with a strong topic shift, a task transition, or an excluded passage. Up to six turns and 180 seconds on each side are shown as context but never coded.

Only episodes with at least one high school student sentence are eligible for thematic codes. The eight Appendix A codes are applied by `shared_thematic_screen()` in `shared_coding.py`, the same function Stage F uses.

See [ANALYTIC_UNITS.md](../../docs/ANALYTIC_UNITS.md) for the full episode rules and [APPENDIX_A.md](../../docs/APPENDIX_A.md) for the codes. All proposed codes are automated illustrations; with real data they require researcher review.

## Figure

![Number of episodes with each Appendix A code (fictional data)](outputs/figures/E_code_counts.png)

Counts are out of the episodes that contain a student sentence. The figure is redrawn from this stage's output each time the stage runs and shows fictional data only. To redraw it on its own: `python plot_figures.py E`.

Run from the repository root:

```bash
python workflow.py --stage E
```

or `python stages/E/run.py`. The files in `outputs/` are example results from the fictional data and are rewritten each time the stage runs.
