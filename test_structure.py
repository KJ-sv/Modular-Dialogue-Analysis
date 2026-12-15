#!/usr/bin/env python3
"""Check physical six-table fixture and interwoven whole-room reference utterances."""
from workflow import read,path
from pathlib import Path
import collections,sys
root=Path(__file__).resolve().parent
transcripts=root/'transcripts'
assert sorted(p.name for p in transcripts.iterdir() if p.is_dir())==['Day 1','Day 2']
for day in ('Day 1','Day 2'):
 assert sorted(p.name for p in (transcripts/day).iterdir() if p.is_dir())==[f'Table {n}' for n in range(1,7)]
 for n in range(1,7):
  assert len(list((transcripts/day/f'Table {n}').glob('*.csv')))==2
assert not (root/'stages/A/inputs/transcripts').exists(), 'Legacy duplicate source transcripts found'
clips=list(transcripts.rglob('*.csv'))
assert len(clips)==24 and all('WholeRoom' not in str(f) and 'Table 7' not in str(f) for f in clips)
rows=[r for f in clips for r in read(f)]
assert len(rows)==924
ref=list((root/'fixtures/shared_speech_source_reference').glob('*.csv'))
assert len(ref)==4
references=[r for f in ref for r in read(f)]
assert len(references)==80
copies=collections.defaultdict(list)
for r in rows:
 if '_COPY_' in r['utterance_id']:copies[r['utterance_id'].split('_COPY_',1)[1]].append(r)
assert len(copies)==80 and all(len(v)==6 for v in copies.values())
assert all({r['table'] for r in v}==set('123456') for v in copies.values())
ref_text={r['utterance_id']:r['text'] for r in references}
assert all(all(x['text']==ref_text[k] for x in v) for k,v in copies.items())
assert len(read(root/'stages/B/inputs/WHOLE_ROOM_DUPLICATE_GOLD.csv'))==400
assert sum(r['utterance_id'].startswith('FX-') for r in rows)==57
assert len(read(root/'stages/B/inputs/controls/force_redact.csv'))==38
assert len(read(root/'stages/B/inputs/controls/corrections.csv'))==15
assert len(read(root/'stages/B/inputs/controls/allow_list.csv'))==11
assert not any('A guest voice in our made-up transcript said' in r['text'] for r in rows)
print('PASS 24 table clips, 924 source utterances, 57 fictional-dialogue utterances, 80 shared events, 400 duplicate copies, 15 corrections')
