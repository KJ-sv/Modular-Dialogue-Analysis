# Fictional conversations used as test cases

The fictional transcripts include 14 short conversations (FX-01 to FX-14, 57 utterances in all) written to show how the workflow handles specific kinds of dialogue. They are spread across the six tables and the six fictional activities, alongside the ordinary fictional event speech.

| Intended result | Conversations |
|---|---|
| Level 3 (reciprocal learning) | 5 |
| Level 4 (reciprocal learning with joint revision or decision) | 7 |
| Negative controls (no qualifying uptake or conditional reliance) | 2 (FX-06 and FX-14) |

Together they exercise the codes ENG, EA, STEM, CAIE, ECU, AILR, SYS and TC. Each conversation begins with a short neutral prompt from the table's teacher (or the event lead for FX-07 and FX-08), so that it sits inside a realistic stretch of dialogue that Stage F can screen as a 4–14-turn window.

**Where they come from.** `fixtures/generate_synthetic_corpus.py` rebuilds the 24 transcript clips in `transcripts/` from the baseline clips and the scripts in `fixtures/codebook/fictional_dialogue_scripts.json`, and updates the transcript inventory, source lineage and speaker-role map. The generator writes transcripts only; it never assigns codes or levels.

**Intended results.** `fixtures/codebook/fictional_dialogue_expected_labels.csv` records what each conversation was written to show. Stages A–F never read this file. Afterwards, `test_fictional_dialogues.py` traces each conversation from its source utterances through the Stage C turns, the Stage E episode and the Stage F window, and checks that:

- each conversation falls within one Stage E episode carrying the intended codes;
- each Level 3 or Level 4 conversation is covered by exactly one Stage F window at that level, carrying the same codes;
- no window touching a negative control reaches Level 3 or 4 or shows uptake.

These are design intentions written by the author, not researcher-adjudicated labels. Passing the test shows the software behaves as specified on these examples; it is not empirical validation.
