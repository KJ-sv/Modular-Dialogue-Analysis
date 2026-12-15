Stages A–H
Each folder holds one stage of the workflow: its `run.py`, its README and its example outputs.
Stage	What it does
A	Checks exported transcripts
B	De-identifies, merges and removes duplicate whole-room speech
C	Builds conversational turns
D	Counts directed cross-role transitions (with figure)
E	Sentence-based episodes and thematic codes (with figure)
F	Scored windows and interaction levels (with figure)
G	Appendix A rule checks
H	Regression and integrity checks
Run all stages from the repository root with `python workflow.py`, or one stage with `python workflow.py --stage E`.
