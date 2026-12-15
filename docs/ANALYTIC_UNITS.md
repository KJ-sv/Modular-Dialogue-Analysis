# Analytic units: Stage E episodes and Stage F windows

Stages D, E and F each start from the Stage C common turn corpus and build their own units independently. Stage E and Stage F units are built differently because they serve different purposes, but both are coded with the same Appendix A rules (see [APPENDIX_A.md](APPENDIX_A.md)).

## Stage E: focal episodes

As described in the article, a focal episode is a bounded, non-overlapping span of consecutive sentences, and each episode is one analytic case. Episodes stay within one day, table, source recording, and activity, and end at:

- a pause of 60 seconds or more,
- a pause of 35 seconds or more with a strong topic shift,
- a task transition, or
- a passage excluded earlier in the workflow.

Up to six preceding and six following turns, limited to 180 seconds on each side and kept within the same day, table, source recording, and activity, are attached as context for interpretation only. Context turns may overlap across adjacent episodes but do not create additional cases. The thematic corpus consists of episodes that contain at least one sentence from a verified high school student; only those episodes are coded.

How the software applies these rules:

| Rule | Implementation (`workflow.py`) |
|---|---|
| Sentences | Turn text is split at `.`, `!` or `?` followed by a new sentence. Sentences keep their turn's timing, speaker and role. |
| Pauses | Measured between the end of one turn and the start of the next. |
| Strong topic shift | The last three sentences before the pause and the first three after it share no content words. |
| Task transition | A sentence such as "let's move on", "next activity" or "time to switch" starts a new episode. |
| Excluded passage | Turns marked `analysis_excluded` (none in the fictional data) end the episode and are not included. |
| Coding | The episode's sentences are grouped back by speaker turn and passed to `shared_thematic_screen()`. |

Output: `stages/E/outputs/thematic_episodes.csv` (one row per episode, with `sentence_ids`, `thematic_eligible` and the eight codes) and `thematic_cases_readable.md` (eligible episodes with dialogue, context and evidence).

## Stage F: candidate windows

As described in the article, each candidate window contains 4-14 consecutive eligible conversational turns, spans no more than 180 seconds, and includes at least one student turn and one mentor turn. Eligible turns are meaning-bearing turns from students, teachers, clinicians, data scientists and facilitators; brief acknowledgments and off-task talk are excluded. Each window receives a screening score (Table 2), and windows scoring 14 or higher become candidates. Candidates are ranked by score, with ties broken by day, table, recording and start time, and retained in that order. A candidate is suppressed when it shares more than half of the smaller window's turns with a higher-scoring retained window from the same recording and activity. Each retained window is then classified using Appendix A.

**Table 2, Panel A. Score components (windows scoring 14 or higher became candidates)**

| Component | Points |
|---|---|
| Role changes between consecutive student, mentor, and lead speaker turns | 1 each |
| Both a student-to-mentor and a mentor-to-student transition | +5 |
| Discourse cue types present (of 6; Panel B) | +2 each |
| Domain cue types present (of 4; Panel B) | +2 each |
| Uptake cue present (bonus) | +3 |
| Distinct roles present, including lead speaker (2-5) | 1 each |

The revision words revise, update, and change count as a discourse cue type (+2) and earn the uptake bonus (+3).

**Table 2, Panel B. Cue types detected by pattern rules**

| Cue type | Kind | Example words or phrases |
|---|---|---|
| Question | Discourse | ?, why, how, what if, could you, should we |
| Explanation | Discourse | because, means, the reason, for example, works by, leads to |
| Build or extend | Discourse | also, building on, add, extend, next, we could, we should |
| Challenge or qualify | Discourse | but, however, actually, not necessarily, what about, unless |
| Verification or testing | Discourse | test, verify, check, compare, source, evidence |
| Revision | Discourse | revise, update, change, adjust, decide, plan, conclusion |
| AI | Domain | AI, chatbot, ChatGPT, model, algorithm, machine learning, Teachable Machine |
| Data science | Domain | data, dataset, graph, analysis, variable, sample, probability |
| STEM reasoning | Domain | measurement, oxygen, pulse, sensor, experiment, CODAP |
| Safety | Domain | safe, risk, bias, privacy, doctor, trust, harm, limitation |
| Uptake | Bonus | your idea, good point, you're right, building on, I hadn't thought, that makes me think |

How the software applies these rules:

| Rule | Implementation (`workflow.py`) |
|---|---|
| Cue lists | The demonstration uses exactly the Panel B words and phrases, including common verb endings (for example test, tests, tested, testing). |
| Mentor | Teacher, clinician (MD) or data scientist. Facilitators (Lead) are eligible speakers and count as a role, but not as the required mentor. |
| Brief acknowledgment | A turn consisting only of a short reply such as "okay", "thank you" or "good work". |
| Off-task talk | Turns about logistics such as snacks, lunch or the Wi-Fi password. |
| Unresolved roles | Turns whose role could not be resolved remain eligible, so that Level U can be assigned when missing role information prevents classification. |

Outputs:

- `stages/F/outputs/candidate_window_screening.csv`: every candidate scoring 14 or more, with its rank, score components, and whether it was retained or suppressed.
- `stages/F/outputs/interaction_windows.csv`: the retained windows, with codes, descriptors, proposed level and level name.
- `stages/F/outputs/interaction_cases_readable.md`: each retained window with dialogue, context and evidence.

## Checks

`python test_analytic_units.py` rebuilds both sets of units from the Stage C corpus and checks every rule above: every sentence belongs to exactly one episode, no episode contains a 60-second pause or crosses a day, table, recording or activity, every window has 4-14 eligible turns within 180 seconds with a student and a mentor, every score is recomputed and is 14 or more, no two retained windows share more than half of the smaller window's turns, and context stays within six turns and 180 seconds on each side.
