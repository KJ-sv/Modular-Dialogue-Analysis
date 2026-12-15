# Fictional transcript inputs

This is the input folder for Stage A. It contains `Day 1/` and `Day 2/`, each with `Table 1/` through `Table 6/` and two timestamped CSV clips per table (24 clips, 924 rows).

The clips are **fictional** speech-to-text exports, not participant data or audio. Whole-room speech heard by every table microphone is included in all six table recordings, mixed in with each table's own discussion, just as it would be in real recordings.

Stage A reads these files and writes checked copies to `stages/A/outputs/transcripts/`, which Stage B then uses. To rebuild this folder from the baseline clips and the fictional conversation scripts, run `python fixtures/generate_synthetic_corpus.py` from the repository root.
