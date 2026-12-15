# Stage B: de-identification and transcript reconciliation

**Reads:** the Stage A clips and the control files in `inputs/`: transcription corrections, forced redactions, allow-list, source inventory, activity boundaries, speaker roles and the fictional duplicate-review decisions.
**Writes:** de-identified clips with a privacy audit (`outputs/prepared_clips/`), all merged rows (`outputs/merge/canonical_utterances_all_rows.csv`), duplicate-review files, and the deduplicated utterances (`outputs/deduplicated/canonical_utterances_deduplicated.csv`).

Steps:

1. **De-identify** each clip with Presidio and the spaCy `en_core_web_lg` model (`tools/deidentify_transcript_corpus_publication_ready_v3.py`), applying the transcription corrections, forced redactions and allow-list.
2. **Merge** the clips, keeping every source row, and attach activities and speaker roles (`tools/merge_transcripts_attach_activities.py`).
3. **Remove duplicate whole-room speech** (`tools/deduplicate_whole_room_speech.py`). The 80 fictional whole-room contributions are captured by all six table microphones; Stage B keeps one copy of each and removes the other 400, leaving 524 utterances. The removal decisions come from the fictional review file `inputs/WHOLE_ROOM_DUPLICATE_GOLD.csv`; with real data, researchers review the proposed duplicate groups.

**Fast mode:** `python workflow.py --stage B --deid-engine exact-demo` replaces only the listed fictional names (no Presidio). It is used for the byte-for-byte reproduction check and is not suitable for real transcripts. In Presidio mode, run `python setup/verify_stage_B.py` afterwards for an independent check of the Stage B results.

The four scripts in `fixtures/shared_speech_source_reference/` supply the whole-room contributions when the fictional clips are generated; they are not read as recordings.

Run from the repository root:

```bash
python workflow.py --stage B
```

or `python stages/B/run.py`. The files in `outputs/` are example results from the fictional data and are rewritten each time the stage runs.
