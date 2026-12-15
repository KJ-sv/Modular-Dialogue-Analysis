# Stages A–H

Each folder holds one stage of the workflow: its `run.py`, its README and its example outputs.

| Stage | What it does |
|---|---|
| [A](A/README.md) | Checks exported transcripts |
| [B](B/README.md) | De-identifies, merges and removes duplicate whole-room speech |
| [C](C/README.md) | Builds conversational turns |
| [D](D/README.md) | Counts directed cross-role transitions (with figure) |
| [E](E/README.md) | Sentence-based episodes and thematic codes (with figure) |
| [F](F/README.md) | Scored windows and interaction levels (with figure) |
| [G](G/README.md) | Appendix A rule checks |
| [H](H/README.md) | Regression and integrity checks |

Run all stages from the repository root with `python workflow.py`, or one stage with `python workflow.py --stage E`.
