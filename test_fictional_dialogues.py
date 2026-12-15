#!/usr/bin/env python3
"""Trace the 14 fictional design conversations from raw clips through Stages E and F.

Expected labels are stored separately and never passed to shared_coding.py.
These are software fixture checks, not estimates of coder reliability.
"""
from pathlib import Path
import csv,collections
ROOT=Path(__file__).resolve().parent

def get(rel):
 with (ROOT/rel).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

gold=get('fixtures/codebook/fictional_dialogue_expected_labels.csv')
assert len(gold)==14
raw={r['utterance_id']:r for f in (ROOT/'transcripts').rglob('*.csv') for r in get(f.relative_to(ROOT))}
turns=get('stages/C/outputs/common_turn_corpus.csv')
turn_by_raw={oid:t for t in turns for oid in t['raw_utterance_ids'].split('|')}
episodes=get('stages/E/outputs/thematic_episodes.csv')
windows=get('stages/F/outputs/interaction_windows.csv')
seen=collections.Counter()
for g in gold:
 cid=g['conversation_id'];ids=g['utterance_ids'].split('|')
 assert all(u in raw and u in turn_by_raw for u in ids),(cid,'missing source or turn')
 tids={turn_by_raw[u]['turn_id'] for u in ids}
 assert {turn_by_raw[u]['source_csv'] for u in ids}=={g['source_file']}
 codes=[c for c in g['expected_content_codes'].split('|') if c]
 # Stage E: the whole conversation lies in one thematic episode carrying the expected codes.
 eps=[e for e in episodes if tids&set(e['turn_ids'].split('|'))]
 assert len(eps)==1,(cid,'conversation split across thematic episodes')
 e=eps[0];assert e['activity']==g['activity'] and e['thematic_eligible']=='1'
 for c in codes:assert e[c]=='1',(cid,c,'not proposed in Stage E')
 # Stage F
 full=[w for w in windows if tids<=set(w['turn_ids'].split('|'))]
 touching=[w for w in windows if tids&set(w['turn_ids'].split('|'))]
 if g['expected_level'] in ('3','4'):
  assert len(full)==1,(cid,'expected one interaction window containing the whole conversation',len(full))
  w=full[0];assert w['activity']==g['activity']
  assert w['proposed_level']==g['expected_level'],(cid,g['expected_level'],w['proposed_level'])
  for c in codes:assert w[c]=='1',(cid,c,'not proposed in Stage F')
  seen[w['proposed_level']]+=1
 else:
  # Negative controls: praise or unconditional trust never reaches Levels 3-4.
  assert all(w['proposed_level'] not in ('3','4') and w['uptake_proposal']=='0' for w in touching),(cid,'negative control reached Level 3 or 4')
  seen['negative']+=1
 if cid=='FX-07':
  student_last=turn_by_raw[ids[-1]]['turn_id']
  assert e['ECU']=='1' and full[0]['ECU']=='1','FX-07 student explanation must be ECU in both E and F'
  assert student_last in e['student_evidence_ids'] and student_last in full[0]['student_evidence_ids'],'FX-07 ECU evidence turn missing'
 if cid=='FX-14':assert e['TC']=='0','Unconditional AI trust must not count as trust calibration'
assert seen=={'3':5,'4':7,'negative':2},seen
counts={c:sum(x[c]=='1' for x in episodes) for c in ('ECU','AILR','SYS','TC')}
assert all(n>0 for n in counts.values()),counts
print('PASS fictional dialogue trace: 14 conversations from raw clips through E and F; 5 Level 3, 7 Level 4, 2 negative controls; E and F propose the same expected codes')
