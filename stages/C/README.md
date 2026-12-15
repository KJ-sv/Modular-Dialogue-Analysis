# Stage C: turn construction

**Reads:** the Stage B deduplicated utterances (524).
**Writes:** `outputs/common_turn_corpus.csv` (513 turns).

Consecutive utterances become one turn when they share the same speaker, role, recording and activity and are no more than 12 seconds apart. Turns never cross an activity boundary. Stages D, E and F all start from this turn file.

Run from the repository root:

```bash
python workflow.py --stage C
```

or `python stages/C/run.py`. The files in `outputs/` are example results from the fictional data and are rewritten each time the stage runs.
