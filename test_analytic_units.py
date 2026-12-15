#!/usr/bin/env python3
"""Check that Stage E episodes and Stage F windows follow the rules in the article.

Stage E: non-overlapping spans of consecutive sentences within one day, table,
recording and activity, ending at a pause of 60 s or more, a pause of 35 s or more
with a strong topic shift, a task transition, or an excluded passage.

Stage F: 4-14 eligible turns within 180 s, at least one student and one mentor,
screening score of 14 or more, ranked retention with suppression of candidates
that share more than half of the smaller window's turns with a higher-scoring
retained window from the same recording and activity.
"""
from __future__ import annotations
import csv,json,collections
from pathlib import Path
import workflow as W

ROOT=Path(__file__).resolve().parent
def read(p):
 with (ROOT/p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

turns=read('stages/C/outputs/common_turn_corpus.csv')
by_id={t['turn_id']:t for t in turns}
es=read('stages/E/outputs/thematic_episodes.csv')
fs=read('stages/F/outputs/interaction_windows.csv')
cands=read('stages/F/outputs/candidate_window_screening.csv')

def check_context(r,focal_ids):
 focal=[by_id[t] for t in focal_ids]
 root=W.UNIT(focal[0]);before=after=0
 for tid in filter(None,r['context_turn_ids'].split('|')):
  c=by_id[tid]
  assert W.UNIT(c)==root,'context crosses day/table/recording/activity'
  assert tid not in focal_ids,'context turn is also focal'
  if float(c['start_seconds'])<float(focal[0]['start_seconds']):
   assert float(focal[0]['start_seconds'])-float(c['end_seconds'])<=180;before+=1
  else:
   assert float(c['start_seconds'])-float(focal[-1]['end_seconds'])<=180;after+=1
 assert before<=6 and after<=6

def check_evidence(r,focal_ids):
 js=json.loads(r['coding_evidence_json']);assert set(js)==set(W.CODES)
 for code,items in js.items():
  for item in items:assert item['student_turn_id'] in focal_ids,'evidence outside the coded unit'
  if items:assert code+':' in r['coding_evidence_readable']

# ---------------- Stage E ----------------
all_sentences=[f"{t['turn_id']}-S{n:02}" for t in turns for n,_ in enumerate(W.split_sentences(t['text']),1)]
episode_sentences=[s for e in es for s in e['sentence_ids'].split('|')]
assert len(episode_sentences)==len(set(episode_sentences)),'episodes overlap'
assert set(episode_sentences)==set(all_sentences),'not every sentence belongs to exactly one episode'
rebuilt=W.episode_segments(turns)
assert [[s['sentence_id'] for s in ep] for ep in rebuilt]==[e['sentence_ids'].split('|') for e in es],'episode boundaries differ from the rule'
for e,ep in zip(es,rebuilt):
 assert len({W.UNIT(s['turn']) for s in ep})==1,'episode crosses day/table/recording/activity'
 for a,b in zip(ep,ep[1:]):
  if a['turn'] is not b['turn']:
   assert float(b['turn']['start_seconds'])-float(a['turn']['end_seconds'])<W.EPISODE_PAUSE,'60-second pause inside an episode'
 has_student=any(s['turn']['role']=='HS' for s in ep)
 assert e['thematic_eligible']==str(int(has_student))
 if not has_student:assert all(e[k]=='0' for k in W.CODES)
 ids=e['turn_ids'].split('|')
 check_context(e,ids);check_evidence(e,ids)
# consecutive episodes in the same unit are separated by one of the stated boundaries
for a,b in zip(rebuilt,rebuilt[1:]):
 if W.UNIT(a[-1]['turn'])!=W.UNIT(b[0]['turn']):continue
 gap=float(b[0]['turn']['start_seconds'])-float(a[-1]['turn']['end_seconds']) if a[-1]['turn'] is not b[0]['turn'] else 0
 import re
 assert (gap>=W.EPISODE_PAUSE or (gap>=W.TOPIC_SHIFT_PAUSE and W.strong_topic_shift(a,b))
         or re.search(W.TASK_TRANSITION,b[0]['text'],re.I) or a[-1]['excluded'] or b[0]['excluded']),'episode boundary without a stated reason'
print(f'PASS Stage E: {len(es)} non-overlapping sentence-based episodes cover all {len(all_sentences)} sentences; '
      f"{sum(e['thematic_eligible']=='1' for e in es)} thematic-eligible")

# ---------------- Stage F ----------------
eligible=collections.defaultdict(list)
for t in sorted(turns,key=lambda x:(float(x['start_seconds']),x['turn_id'])):
 if W.eligible_for_windows(t):eligible[W.UNIT(t)].append(t['turn_id'])
retained_by_unit=collections.defaultdict(list)
for f in fs:
 ids=f['turn_ids'].split('|');ws=[by_id[t] for t in ids]
 assert W.WINDOW_MIN<=len(ids)<=W.WINDOW_MAX,'window length outside 4-14 turns'
 assert float(ws[-1]['end_seconds'])-float(ws[0]['start_seconds'])<=W.WINDOW_SECONDS,'window longer than 180 seconds'
 roles={t['role'] for t in ws}
 assert 'HS' in roles and roles&W.MENTOR_ROLES,'window needs a student and a mentor'
 seq=eligible[W.UNIT(ws[0])];k=seq.index(ids[0])
 assert seq[k:k+len(ids)]==ids,'window is not a run of consecutive eligible turns'
 sc=W.window_score(ws)
 assert int(f['screening_score'])==sc['screening_score']>=W.CANDIDATE_SCORE,'screening score'
 assert f['proposed_level'] in W.LEVEL_NAMES and f['proposed_level_name']==W.LEVEL_NAMES[f['proposed_level']]
 check_context(f,ids);check_evidence(f,ids)
 retained_by_unit[W.UNIT(ws[0])].append(set(ids))
for unit,sets in retained_by_unit.items():
 for i,a in enumerate(sets):
  for b in sets[i+1:]:
   assert len(a&b)<=min(len(a),len(b))/2,'retained windows share more than half of the smaller window'
ranks=[int(c['rank']) for c in cands];assert ranks==sorted(ranks)
retained_ranks={int(c['rank']) for c in cands if c['status']=='retained'}
assert len(retained_ranks)==len(fs)
for c in cands:
 if c['status']=='suppressed':assert int(c['suppressed_by_rank'])<int(c['rank']) and int(c['suppressed_by_rank']) in retained_ranks
for stage,fname,rows,field in (('E','thematic_cases_readable.md',[e for e in es if e['thematic_eligible']=='1'],'episode_id'),('F','interaction_cases_readable.md',fs,'window_id')):
 text=(ROOT/'stages'/stage/'outputs'/fname).read_text(encoding='utf-8')
 assert text.count('\n## ')==len(rows)
print(f'PASS Stage F: {len(fs)} retained windows from {len(cands)} candidates scoring 14 or more; all 4-14 turns, <=180 s, student and mentor present, overlap rule respected')
print('PASS context: <=6 turns and <=180 s on each side, same day/table/recording/activity, never coded')
