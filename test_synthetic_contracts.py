#!/usr/bin/env python3
"""Run fictional Appendix A positive, negative, role, and level fixtures.

The expected fixture outcomes are program tests, NOT independent human agreement.
"""
import json
from pathlib import Path
from shared_coding import CODES,GATE,shared_thematic_screen,shared_thematic_proposals,screen_interaction

root=Path(__file__).resolve().parent
examples=json.loads((root/'fixtures/codebook/appendix_a_fictional_examples.json').read_text(encoding='utf-8'))

def to_turns(data):
 out=[]
 for i,entry in enumerate(data):
  role,text,*extra=entry
  r={'turn_id':f'TEST-{i+1}','role':role,'text':text,'day':'Day 1','table':'1','source_csv':'test.csv','activity':'Test'}
  if extra and extra[0]=='conflict':r['role_conflict']='true'
  out.append(r)
 return out

n=0
for case in examples['thematic']:
 turns=to_turns(case['turns']);flags,ids,details=shared_thematic_screen(turns)
 for k in case['positive']:
  assert flags[k]==1,(case['name'],k,'expected positive',flags);n+=1
  assert all(x.get('student_turn_id') for x in details[k]),(case['name'],k,'evidence missing')
 for k in case['negative']:
  assert flags[k]==0,(case['name'],k,'expected absent',flags);n+=1
 assert flags['CAIE']<=flags['EA']<=flags['ENG'],(case['name'],'dependencies')
 assert (flags,ids)==shared_thematic_proposals(turns),(case['name'],'shared API')

for case in examples['interaction']:
 turns=to_turns(case['turns']);flags,ev,_=shared_thematic_screen(turns)
 classification=screen_interaction(turns,flags,ev)
 proposed=classification['level']
 if 'level' in case:assert proposed==case['level'],(case['name'],case['level'],proposed,classification)
 if 'max_level' in case:assert proposed!='U' and int(proposed)<=int(case['max_level']),(case['name'],proposed)
 if proposed in ('3','4'):
  assert classification['content_gate']==1 and classification['uptake_proposal']==1
  assert classification['qualifying_uptake_evidence']
 if proposed=='4':assert classification['qualifying_jrd_evidence']
 n+=1
# Explicitly reject crossing an activity boundary for both E and F.
mixed=to_turns([['Teacher','The AI model predicted a result.'],['HS','We should check the source.']]);mixed[1]['activity']='Different activity'
for fn in (shared_thematic_screen,screen_interaction):
 try:fn(mixed)
 except ValueError:pass
 else:raise AssertionError('Cross-activity context was accepted')
 n+=1
print(f'PASS: {len(examples["thematic"])} thematic and {len(examples["interaction"])} interaction fixtures, {n} directed assertions, bounded-context checks')
print('SCOPE: fictional examples; independent researcher classification and reliability remain unperformed')
