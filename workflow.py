#!/usr/bin/env python3
"""Runnable fictional-data MethodsX demonstration, stages A-H.

This is a SYNTHETIC SOFTWARE DEMONSTRATION, not a reproducer of participant
results. Stage E/F illustrative evidence rules are NOT research-validated.
"""
from __future__ import annotations
import argparse,csv,json,os,re,sys,subprocess,shutil,hashlib,collections,math,itertools
from shared_coding import CODES, GATE, LEVEL_NAMES, shared_thematic_proposals, shared_thematic_screen, screen_interaction
from pathlib import Path
from plot_figures import draw as draw_figure
ROOT=Path(__file__).resolve().parent
STAGES=ROOT/'stages'
FOCAL={'HS','Teacher','MD','DS'}


def read(p):
 with Path(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(p,rows,keys=None):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
 keys=keys or (list(rows[0]) if rows else ['empty'])
 with p.open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=keys,extrasaction='ignore');w.writeheader();w.writerows(rows)
def dump(p,obj):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj,indent=2,sort_keys=True)+'\n',encoding='utf-8')
def path(stage,kind=''):return STAGES/stage/kind if kind else STAGES/stage
def run_cmd(*parts, timeout=200):
 s=subprocess.run([str(x) for x in parts],capture_output=True,text=True,timeout=timeout)
 if s.returncode:raise RuntimeError('COMMAND FAILED: '+' '.join(map(str,parts))+'\n'+s.stdout+'\n'+s.stderr)
 return s.stdout+s.stderr

def role_for(speaker,table):
 try:n=int(re.search(r'\d+',speaker).group())
 except (AttributeError,ValueError):return ('Unresolved','','')
 if n < 10 and table!='7':
  r={1:'Teacher',2:'HS',3:'MD',4:'DS',5:'HS',6:'HS',7:'Lead'}.get(n,'Unresolved')
  if r=='Unresolved':return(r,'','')
  idx={'HS':{2:1,5:2,6:3},'Teacher':{1:1},'MD':{3:1},'DS':{4:1}}.get(r,{7:1}).get(n,1)
  return r, f'T{table}_{r}-{(int(table)-1)*3+idx if r=="HS" else int(table) if r!="Lead" else 1}', 'Synthetic fixture speaker assignment'
 # whole-room speaker ids, also heard by table recorders.
 canonical={31:('Lead','Lead-1'),32:('HS','HS-1'),33:('HS','HS-5'),34:('HS','HS-9'),35:('HS','HS-10'),36:('HS','HS-16'),
 41:('Lead','Lead-1'),42:('DS','DS-3'),43:('HS','HS-7'),44:('MD','MD-2'),45:('HS','HS-4'),
 51:('Lead','Lead-2'),61:('Lead','Lead-2')}
 if n in canonical:return (*canonical[n],'Synthetic whole-room fixture')
 # speaker identities in whole-room exchanges may need their own verification;
 # these are explicit fixture roles, not guesses about study participants.
 if 50<=n<70:
  r='HS' if n%3==2 else 'Teacher' if n%3==0 else 'DS'
  return (r,f'WR_{r}_{n}','Synthetic whole-room fixture')
 if n>=70:
  return ('HS',f'WR_HS_{n}','Synthetic presentation fixture')
 return ('Unresolved','','')

def A():
 """Quality-check fictional timestamped diarized export; no Azure audio transcription."""
 inp=ROOT/'transcripts';out=path('A');out.mkdir(exist_ok=True,parents=True)
 if not inp.is_dir() or not any(inp.rglob('*.csv')):raise FileNotFoundError('Stage A requires fictional source CSVs in the repository root: transcripts/Day 1/ and transcripts/Day 2/.')
 target=out/'outputs'/'transcripts';shutil.rmtree(target,ignore_errors=True);target.mkdir(parents=True)
 results=[];ids=set();all_rows=0
 for file in sorted(inp.rglob('*.csv')):
  rows=read(file)
  req={'utterance_id','speaker_id','start_seconds','end_seconds','text','recording_id','day','table'}
  if not rows or not req.issubset(rows[0]):raise ValueError('A missing required columns: '+str(file))
  bad=0
  for r in rows:
   if r['utterance_id'] in ids:raise ValueError('duplicate synthetic utterance ID '+r['utterance_id'])
   ids.add(r['utterance_id'])
   if float(r['start_seconds'])>=float(r['end_seconds']) or not r['text'].strip() or not r['speaker_id'].strip():bad+=1
  if bad:raise ValueError('A invalid timestamps/text: '+str(file))
  p=target/file.relative_to(inp);p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(file,p)
  results.append({'source_file':file.name,'day':rows[0]['day'],'table':rows[0]['table'],'rows':len(rows),'qa_status':'PASS'});all_rows+=len(rows)
 write(out/'outputs'/'export_qa.csv',results)
 summary={'files':len(results),'utterances':all_rows,'unique_source_ids':len(ids),'qa':'PASS','audio_transcription_performed':False}
 dump(out/'outputs'/'summary.json',summary);return summary

def exact_demo_controls(input_root,output_root,controls):
 """Deterministic exact-expression control demonstration. NOT full Presidio NER."""
 correction=read(controls/'corrections.csv');people=read(controls/'force_redact.csv');allow=read(controls/'allow_list.csv')
 aliases={r['term'].lower():f"<{r['entity_type']}>" for r in people}
 # One-pass correction against original string prevents cascading substitutions.
 candidates=sorted(correction,key=lambda x:-len(x['incorrect']))
 corr_pattern=re.compile(r'(?<!\w)(?:'+'|'.join(re.escape(r['incorrect']) for r in candidates)+r')(?!\w)',re.I)
 cp={r['incorrect'].casefold():r['correct'] for r in candidates}
 # Normalize after correction, globally throughout the SYNTHETIC event, so parallel
 # captures stay text-identical (real participant mappings require separate review).
 npat=re.compile(r'(?<!\w)(?:'+'|'.join(re.escape(r['term']) for r in sorted(people,key=lambda x:-len(x['term'])))+r')(?!\w)',re.I)
 converted=collections.Counter();hits=collections.Counter();source_rows=0
 for f in sorted(input_root.rglob('*.csv')):
  rows=read(f)
  for r in rows:
   original=r['text']
   r['text']=corr_pattern.sub(lambda m: (converted.update([m.group(0).casefold()]) or cp[m.group(0).casefold()]),original)
   r['text']=npat.sub(lambda m:(hits.update([m.group(0).casefold()]) or aliases[m.group(0).casefold()]),r['text'])
   source_rows+=1
  write(output_root/f.relative_to(input_root),rows,list(rows[0]))
 return {'transcripts':len(list(input_root.rglob('*.csv'))),'rows':source_rows,'correction_families_exercised':len(converted),'names_replaced':sum(hits.values()),'allow_list_count':len(allow),'scope':'synthetic exact-expression demonstration only; not general entity recognition'}

def prepare_gold_reviews(merged,candidate_dir,goldfile,out):
 rows=read(merged);members=read(candidate_dir/'duplicate_group_members.csv');groups=read(candidate_dir/'duplicate_groups.csv');truth=read(goldfile)
 look={(r['source_csv'],r['source_row']):json.loads(r['raw_row_json'])['utterance_id'] for r in rows}
 truth_by={}
 for r in truth:
  truth_by[r['master_utterance_id']]=r['master_utterance_id'];truth_by[r['copy_utterance_id']]=r['master_utterance_id']
 bucket=collections.defaultdict(list)
 for m in members:bucket[m['duplicate_group_id']].append((m,look[(m['source_csv'],m['source_row'])]))
 decisions=[]
 for g in groups:
  gid=g['duplicate_group_id'];cases=bucket[gid];masters={truth_by.get(oid) for _,oid in cases}
  accept=len(masters)==1 and None not in masters and len(cases)>1
  best=next((m['utterance_id'] for m,_ in cases if 'HighSchoolPanel' in m['source_csv'] or 'LightningTalk' in m['source_csv'] or 'CrossTableExchange' in m['source_csv'] or 'PosterPresentations' in m['source_csv']),cases[0][0]['utterance_id']) if accept else ''
  decisions.append({'duplicate_group_id':gid,'decision':'accept' if accept else 'reject','canonical_utterance_id':best,'reviewer':'PREDEFINED SYNTHETIC TRUTH, NOT EMPIRICAL REVIEW','review_date':'','notes':'Ground-truth fixture for reproducible demonstration'})
 write(out,decisions,['duplicate_group_id','decision','canonical_utterance_id','reviewer','review_date','notes'])
 return collections.Counter(x['decision'] for x in decisions)

def run_presidio_deidentification(inp,formatted,controls,source):
 """Run the Presidio de-identification program; fail rather than silently fall back."""
 try:
  import presidio_analyzer, spacy
  from spacy.util import get_installed_models
 except ImportError as exc:
  raise RuntimeError('Stage B requires Presidio and spaCy. Run setup/Setup-Windows.ps1 (Windows) or setup/install.sh (macOS/Linux). For the explicit non-Presidio teaching example use --deid-engine exact-demo.') from exc
 if 'en_core_web_lg' not in get_installed_models():
  raise RuntimeError('Stage B requires spaCy model en_core_web_lg; run python -m spacy download en_core_web_lg. No automatic substitution is permitted.')
 script=source/'deidentify_transcript_corpus_publication_ready_v3.py'
 count=len(list(inp.rglob('*.csv')))
 cmd=[sys.executable,script,inp,formatted,'--corrections',controls/'corrections.csv',
  '--force-redact',controls/'force_redact.csv','--allow-list',controls/'allow_list.csv',
  '--expected-file-count',str(count),'--text-columns','text',
  '--participant-role-prefixes','HS','DS','MD','Teacher','Lead','--overwrite']
 log=run_cmd(*cmd,timeout=1800)
 audit_file=formatted/'privacy_audit_summary.json'
 manifest_file=formatted/'run_manifest.json'
 if not audit_file.exists() or not manifest_file.exists():
  raise RuntimeError('Presidio de-identification did not produce its required audit and manifest.')
 audit=json.loads(audit_file.read_text(encoding='utf-8'))
 manifest=json.loads(manifest_file.read_text(encoding='utf-8'))
 if audit.get('overall_status')!='PASS':
  raise RuntimeError('Presidio audit did not report PASS; inspect outputs/prepared_clips/privacy_audit_summary.json before proceeding.')
 if manifest.get('files_with_unrecognized_table_or_day'):
  raise RuntimeError('Presidio did not recognize all day/table paths: '+str(manifest['files_with_unrecognized_table_or_day']))
 if manifest.get('role_overrides_csv') is not None or manifest.get('role_override_count') != 0:
  raise RuntimeError('Synthetic Presidio run unexpectedly used study role overrides.')
 for f in inp.rglob('*.csv'):
  got=formatted/f.relative_to(inp)
  if not got.exists() or len(read(f))!=len(read(got)):
   raise RuntimeError('Presidio output missing or source row count changed: '+str(f.relative_to(inp)))
 return {'mode':'presidio','audit_status':audit['overall_status'],'source_clips':count,
  'source_rows':sum(len(read(x)) for x in inp.rglob('*.csv')),
  'redaction_manifest':str(manifest_file.relative_to(ROOT)),
  'privacy_audit':str(audit_file.relative_to(ROOT))}

def B(deid_engine='presidio'):
 """Presidio first; exact-expression implementation is an explicit teaching-only alternative."""
 inp=path('A')/'outputs'/'transcripts';out=path('B')/'outputs';out.mkdir(exist_ok=True,parents=True)
 controls=path('B','inputs')/'controls';config=path('B','inputs')/'merge_config';source=path('B','tools')
 if not (path('A')/'outputs'/'summary.json').exists():raise FileNotFoundError('Stage A outputs absent')
 # Fail before deleting any existing output when Presidio is unavailable.
 if deid_engine=='presidio':
  try:
   import presidio_analyzer,spacy
  except ImportError as exc:
   raise RuntimeError('Presidio is required. Run setup/Setup-Windows.ps1 or setup/install.sh before Stage B; no automatic fallback.') from exc
  if 'en_core_web_lg' not in spacy.util.get_installed_models():
   raise RuntimeError('Missing spaCy en_core_web_lg. Run python -m spacy download en_core_web_lg.')
 formatted=out/'prepared_clips';shutil.rmtree(formatted,ignore_errors=True);formatted.mkdir(parents=True)
 if deid_engine=='presidio':
  prep=run_presidio_deidentification(inp,formatted,controls,source)
 elif deid_engine=='exact-demo':
  prep=exact_demo_controls(inp,formatted,controls)
  prep['mode']='exact-demo';prep['note']='Presidio not used: only the listed names, corrections and allow-list terms are applied (no general entity detection)'
 else:raise ValueError('Unknown de-identification engine: '+deid_engine)
 merge=out/'merge';shutil.rmtree(merge,ignore_errors=True)
 log1=run_cmd(sys.executable,source/'merge_transcripts_attach_activities.py',formatted,
  '--config-dir',config,'--output-dir',merge,'--timestamp-column','start_seconds',
  '--end-column','end_seconds','--numeric-time-unit','seconds','--no-docx','--strict')
 (out/'merge_run.log').write_text(log1,encoding='utf-8')
 # Record repository-relative paths, not the folder of the computer that ran it.
 prefix=str(ROOT)+os.sep
 for f in [out/'merge_run.log',merge/'merge_summary.json',merge/'source_merge_audit.csv']:
  if f.exists():
   enc='utf-8-sig' if f.read_bytes()[:3]==b'\xef\xbb\xbf' else 'utf-8'
   t=f.read_text(encoding=enc)
   t=t.replace(prefix.replace('\\','\\\\'),'').replace(prefix,'')
   f.write_text(t,encoding=enc)
 master=merge/'canonical_utterances_all_rows.csv';r=read(master)
 for row in r:
  role,pid,basis=role_for(row['original_speaker'],row['table'])
  if row['role']!=role or row['assigned_case_id']!=pid:
   raise AssertionError('B speaker map does not match fictional role-provenance fixture')
  row['source_path']=row['source_csv']
 write(master,r,list(r[0]))
 review=out/'dedup_review';shutil.rmtree(review,ignore_errors=True)
 log2=run_cmd(sys.executable,source/'deduplicate_whole_room_speech.py',master,
  '--output-dir',review,'--mode','review','--min-words','3','--min-characters','10')
 (out/'duplicate_screen.log').write_text(log2,encoding='utf-8')
 decision_file=out/'synthetic_review_decisions.csv'
 dc=prepare_gold_reviews(master,review,path('B','inputs')/'WHOLE_ROOM_DUPLICATE_GOLD.csv',decision_file)
 final=out/'deduplicated';shutil.rmtree(final,ignore_errors=True)
 log3=run_cmd(sys.executable,source/'deduplicate_whole_room_speech.py',master,
  '--output-dir',final,'--mode','decisions','--decisions',decision_file,
  '--min-words','3','--min-characters','10')
 (out/'duplicate_apply.log').write_text(log3,encoding='utf-8')
 retained=read(final/'canonical_utterances_deduplicated.csv');removed=read(final/'removed_duplicate_utterances.csv')
 if len(retained)+len(removed)!=len(r):raise AssertionError('B dedup row accounting mismatch')
 summary={'deidentification_engine':deid_engine,'merged_rows':len(r),'retained_utterances':len(retained),
  'removed_duplicates':len(removed),'synthetic_review':dict(dc),'controls':prep,
  'role_counts':dict(collections.Counter(x['role'] for x in retained)),
  'duplicate_decisions':'fictional review decisions supplied in stages/B/inputs/WHOLE_ROOM_DUPLICATE_GOLD.csv'}
 dump(out/'summary.json',summary);return summary

def C():
 """Stable role-attributed turn construction, time/activity barriers, frozen corpus."""
 src=path('B')/'outputs'/'deduplicated'/'canonical_utterances_deduplicated.csv'
 if not src.exists():raise FileNotFoundError('Stage B output absent')
 out=path('C')/'outputs';out.mkdir(parents=True,exist_ok=True)
 rows=read(src)
 # Activity mapping was attached by merge; this stage verifies preservation.
 bounds={(r['Day'],r['Table'],r['Source CSV'],r['Activity']) for r in read(path('B','inputs')/'merge_config'/'activity_boundaries.csv')}
 for r in rows:
  if (r['day'],r['table'],r['source_csv'],r['activity']) not in bounds:raise AssertionError('C unmapped activity')
 grouped=collections.defaultdict(list)
 for r in rows:grouped[(r['day'],r['table'],r['source_csv'],r['activity'])].append(r)
 turns=[];turn_id=0
 for key,items in sorted(grouped.items()):
  items.sort(key=lambda x:(float(x['timestamp_seconds']),float(x['end_seconds']),x['utterance_id']))
  current=[]
  def finalize():
   nonlocal turn_id,current
   if not current:return
   turn_id+=1;first=current[0];last=current[-1]
   turns.append({'turn_id':f'TURN{turn_id:06}','day':first['day'],'table':first['table'],'source_csv':first['source_csv'],'activity':first['activity'],
     'speaker_id':first['original_speaker'],'participant_id':first['assigned_case_id'],'role':first['role'],
     'start_seconds':first['timestamp_seconds'],'end_seconds':last['end_seconds'],
     'utterance_ids':'|'.join(x['utterance_id'] for x in current),
     'raw_utterance_ids':'|'.join(json.loads(x['raw_row_json'])['utterance_id'] for x in current),
     'utterance_count':len(current),'text':' '.join(x['text'] for x in current)})
   current=[]
  for r in items:
   if current and (current[-1]['assigned_case_id']!=r['assigned_case_id'] or current[-1]['original_speaker']!=r['original_speaker'] or float(r['timestamp_seconds'])-float(current[-1]['end_seconds'])>12 or float(r['timestamp_seconds'])<float(current[-1]['timestamp_seconds'])):
    finalize()
   current.append(r)
  finalize()
 turns.sort(key=lambda r:(r['day'],r['table'],r['activity'],float(r['start_seconds'])))
 write(out/'common_turn_corpus.csv',turns)
 assert sum(t['utterance_count'] for t in turns)==len(rows)
 report={'input_utterances':len(rows),'turns':len(turns),'activity_boundary_violations':0,'unique_activities':len(set((r['day'],r['activity']) for r in turns)),'known_focal_turns':sum(r['role'] in FOCAL for r in turns)}
 dump(out/'summary.json',report);return report

def D():
 """Directed inter-role transitions within activity/source, <=90 seconds."""
 rows=read(path('C')/'outputs'/'common_turn_corpus.csv');out=path('D')/'outputs';out.mkdir(parents=True,exist_ok=True)
 grouped=collections.defaultdict(list)
 for r in rows:grouped[(r['day'],r['table'],r['source_csv'],r['activity'])].append(r)
 edges=[]
 for key,rs in grouped.items():
  rs.sort(key=lambda x:float(x['start_seconds']))
  for a,b in zip(rs,rs[1:]):
   dt=float(b['start_seconds'])-float(a['end_seconds'])
   if a['role'] in FOCAL and b['role'] in FOCAL and a['role']!=b['role'] and -2<=dt<=90 and min(len(a['text'].split()),len(b['text'].split()))>=3:
    edges.append({'from_turn':a['turn_id'],'to_turn':b['turn_id'],'day':a['day'],'table':a['table'],'activity':a['activity'],'from_role':a['role'],'to_role':b['role'],'gap_seconds':round(dt,3)})
 write(out/'bird_transitions.csv',edges,['from_turn','to_turn','day','table','activity','from_role','to_role','gap_seconds'])
 counts=collections.Counter((x['from_role'],x['to_role']) for x in edges)
 write(out/'role_network_edges.csv',[{'source_role':a,'target_role':b,'weight':w} for (a,b),w in sorted(counts.items())],['source_role','target_role','weight'])
 draw_figure('D')
 summ={'turns_examined':len(rows),'directed_cross_role_transitions':len(edges),'weighted_network_edges':len(counts)};dump(out/'summary.json',summ);return summ

# Thematic coding rules live ONLY in shared_coding.py, and both E and F use them.
# E and F build different analytic units from the Stage C corpus:
#   E: sentence-based, non-overlapping focal episodes (see episode_segments)
#   F: scored 4-14-turn candidate windows (see candidate_windows)

UNIT=lambda t:(t['day'],t['table'],t['source_csv'],t['activity'])
MENTOR_ROLES={'Teacher','MD','DS'}
WINDOW_ROLES={'HS','Teacher','MD','DS','Lead'}

# ---- Stage E: sentence-based focal episodes -------------------------------
EPISODE_PAUSE=60          # a pause of 60 s or more always ends an episode
TOPIC_SHIFT_PAUSE=35      # a pause of 35 s or more ends an episode when the topic shifts
TASK_TRANSITION=r"\b(?:let'?s move on|moving on to|next (?:activity|task|part|section)|time to (?:move|switch|start)|let'?s (?:switch|turn) to)\b"
TOPIC_WINDOW=3            # sentences compared on each side of a pause

def split_sentences(text):
 parts=re.split(r'(?<=[.!?])\s+(?=[A-Z0-9<"\'(])',str(text).strip())
 return [p.strip() for p in parts if p.strip()]

def _content_words(sentences):
 from shared_coding import _concepts
 words=set()
 for s in sentences:words|=_concepts(s['text'])
 return words

def strong_topic_shift(before,after):
 """No shared content words between the last sentences before a pause and the first after it."""
 a=_content_words(before[-TOPIC_WINDOW:]);b=_content_words(after[:TOPIC_WINDOW])
 return bool(a and b and not (a&b))

def episode_segments(turns):
 """Non-overlapping spans of consecutive sentences within one day/table/recording/activity.

 An episode ends at a pause of 60 s or more, a pause of 35 s or more with a strong
 topic shift, a task-transition statement, or a passage excluded earlier.
 """
 grouped=collections.defaultdict(list)
 for t in turns:grouped[UNIT(t)].append(t)
 episodes=[]
 for key,rs in sorted(grouped.items()):
  rs.sort(key=lambda x:(float(x['start_seconds']),x['turn_id']))
  sentences=[]
  for t in rs:
   for n,s in enumerate(split_sentences(t['text']),1):
    sentences.append({'sentence_id':f"{t['turn_id']}-S{n:02}",'turn':t,'text':s,'excluded':str(t.get('analysis_excluded','')).lower() in ('1','yes','true')})
  # turn-level pauses (sentences within one turn have no measurable pause)
  current=[]
  for i,s in enumerate(sentences):
   if s['excluded']:
    if current:episodes.append(current)
    current=[];continue
   if current:
    prev=current[-1];gap=0.0
    if prev['turn'] is not s['turn']:gap=float(s['turn']['start_seconds'])-float(prev['turn']['end_seconds'])
    ahead=[x for x in sentences[i:i+TOPIC_WINDOW] if not x['excluded']]
    if (gap>=EPISODE_PAUSE or (gap>=TOPIC_SHIFT_PAUSE and strong_topic_shift(current,ahead))
        or re.search(TASK_TRANSITION,s['text'],re.I)):
     episodes.append(current);current=[]
   current.append(s)
  if current:episodes.append(current)
 return episodes

def episode_fragments(sentences):
 """Focal content grouped back by turn, so coding sees each speaker's own words."""
 frags=[]
 for s in sentences:
  if frags and frags[-1]['turn_id']==s['turn']['turn_id']:frags[-1]['text']+=' '+s['text']
  else:frags.append({**s['turn'],'text':s['text']})
 return frags

# ---- Stage F: scored candidate windows -------------------------------------
WINDOW_MIN,WINDOW_MAX,WINDOW_SECONDS,CANDIDATE_SCORE=4,14,180,14
ACKNOWLEDGMENT=r"^(?:hi|hello|thanks|thank you|yes|yeah|yep|no|okay|ok|sure|great|good|good work|nice|right|exactly|uh.huh|mm.hmm|cool|wow|bye|see you|good morning)[!?.,]*$"
OFF_TASK=r"\b(?:snacks?|lunch|bathroom|restroom|parking|wi-?fi password|what time is it)\b"
def _cue(words):return r'(?:'+'|'.join(words)+r')'
DISCOURSE_CUES={
 'question':r"\?|\b"+_cue([r'why',r'how',r'what if',r'could you',r'should we'])+r"\b",
 'explanation':r"\b"+_cue([r'because',r'means',r'the reason',r'for example',r'works by',r'leads? to'])+r"\b",
 'build_extend':r"\b"+_cue([r'also',r'building on',r'add(?:s|ed|ing)?',r'extend(?:s|ed|ing)?',r'next',r'we could',r'we should'])+r"\b",
 'challenge_qualify':r"\b"+_cue([r'but',r'however',r'actually',r'not necessarily',r'what about',r'unless'])+r"\b",
 'verification_testing':r"\b"+_cue([r'test(?:s|ed|ing)?',r'verif(?:y|ies|ied|ying)',r'check(?:s|ed|ing)?',r'compar(?:e|es|ed|ing)',r'sources?',r'evidence'])+r"\b",
 'revision':r"\b"+_cue([r'revis(?:e|es|ed|ing)',r'updat(?:e|es|ed|ing)',r'chang(?:e|es|ed|ing)',r'adjust(?:s|ed|ing)?',r'decid(?:e|es|ed|ing)',r'plan(?:s|ned|ning)?',r'conclusions?'])+r"\b"}
DOMAIN_CUES={
 'ai':r"\b"+_cue([r'ai',r'chatbots?',r'chatgpt',r'models?',r'algorithms?',r'machine learning',r'teachable machine'])+r"\b",
 'data_science':r"\b"+_cue([r'data',r'datasets?',r'graphs?',r'analysis',r'variables?',r'samples?',r'probability'])+r"\b",
 'stem_reasoning':r"\b"+_cue([r'measurements?',r'oxygen',r'pulse',r'sensors?',r'experiments?',r'codap'])+r"\b",
 'safety':r"\b"+_cue([r'safe(?:ty)?',r'risks?',r'bias(?:ed)?',r'privacy',r'doctors?',r'trust',r'harms?',r'limitations?'])+r"\b"}
UPTAKE_CUE=r"\b"+_cue([r'your idea',r'good point',r"you(?:'re| are) right",r'building on',r"i hadn'?t thought",r'that makes me think',r'revis(?:e|es|ed|ing)',r'updat(?:e|es|ed|ing)',r'chang(?:e|es|ed|ing)'])+r"\b"

def eligible_for_windows(t):
 """Meaning-bearing turns from students, mentors, facilitators, or speakers awaiting role resolution."""
 text=str(t.get('text','')).strip()
 if not text or re.match(ACKNOWLEDGMENT,text,re.I) or re.search(OFF_TASK,text,re.I):return False
 return t.get('role') in WINDOW_ROLES|{'Unresolved'}

def window_score(ws):
 roles=[t['role'] for t in ws]
 text=' '.join(t['text'] for t in ws)
 role_changes=sum(a!=b for a,b in zip(roles,roles[1:]))
 s_to_m=any(a=='HS' and b in MENTOR_ROLES for a,b in zip(roles,roles[1:]))
 m_to_s=any(a in MENTOR_ROLES and b=='HS' for a,b in zip(roles,roles[1:]))
 discourse=sorted(k for k,rx in DISCOURSE_CUES.items() if re.search(rx,text,re.I))
 domain=sorted(k for k,rx in DOMAIN_CUES.items() if re.search(rx,text,re.I))
 uptake=bool(re.search(UPTAKE_CUE,text,re.I))
 distinct=len({r for r in roles if r in WINDOW_ROLES})
 score=role_changes+(5 if s_to_m and m_to_s else 0)+2*len(discourse)+2*len(domain)+(3 if uptake else 0)+distinct
 return {'screening_score':score,'role_changes':role_changes,'both_directions_bonus':5 if s_to_m and m_to_s else 0,
  'discourse_cue_types':'|'.join(discourse),'domain_cue_types':'|'.join(domain),'uptake_bonus':3 if uptake else 0,'distinct_roles':distinct}

def candidate_windows(turns):
 """All scored 4-14-turn windows (<=180 s, >=1 student and >=1 mentor), then rank-based
 retention that suppresses a window sharing more than half of the smaller window's
 turns with a higher-scoring retained window from the same recording and activity."""
 grouped=collections.defaultdict(list)
 for t in turns:
  if eligible_for_windows(t):grouped[UNIT(t)].append(t)
 candidates=[]
 for key,rs in sorted(grouped.items()):
  rs.sort(key=lambda x:(float(x['start_seconds']),x['turn_id']))
  for i in range(len(rs)):
   for j in range(i+WINDOW_MIN,min(len(rs),i+WINDOW_MAX)+1):
    ws=rs[i:j]
    if float(ws[-1]['end_seconds'])-float(ws[0]['start_seconds'])>WINDOW_SECONDS:break
    roles={t['role'] for t in ws}
    if 'HS' not in roles or not roles&MENTOR_ROLES:continue
    sc=window_score(ws)
    if sc['screening_score']>=CANDIDATE_SCORE:candidates.append({'turns':ws,'unit':key,**sc})
 candidates.sort(key=lambda c:(-c['screening_score'],int(c['unit'][0]),int(c['unit'][1]),c['unit'][2],float(c['turns'][0]['start_seconds']),len(c['turns'])))
 retained=[];by_unit=collections.defaultdict(list)
 for rank,c in enumerate(candidates,1):
  c['rank']=rank;ids={t['turn_id'] for t in c['turns']}
  blocker=next((r for r in by_unit[c['unit']] if len(ids&r['ids'])>min(len(ids),len(r['ids']))/2),None)
  if blocker:c['status']='suppressed';c['suppressed_by_rank']=blocker['rank'];continue
  c['status']='retained';c['suppressed_by_rank']='';c['ids']=ids
  retained.append(c);by_unit[c['unit']].append(c)
 retained.sort(key=lambda c:(int(c['unit'][0]),int(c['unit'][1]),c['unit'][2],float(c['turns'][0]['start_seconds'])))
 return retained,candidates

def format_focal_turn(turn):
 """Role-identified dialogue for a reader; never used to decide codes."""
 speaker=turn.get('participant_id') or turn.get('speaker_id') or 'Unknown speaker'
 role=turn.get('role') or 'Unresolved'
 return f"{turn['turn_id']} | {role} ({speaker}): {turn.get('text','')}"


def readable_case_context(focal, corpus, max_each_side=6, max_distance_seconds=180):
 """Read-only surrounding context constrained to the same day/table/source/activity.

 Context does not enter the shared thematic screening or interaction-level rules.
 """
 group=sorted((r for r in corpus if UNIT(r)==UNIT(focal[0])),
              key=lambda r:(float(r['start_seconds']),r['turn_id']))
 index={r['turn_id']:i for i,r in enumerate(group)}
 first=index[focal[0]['turn_id']]; last=index[focal[-1]['turn_id']]
 # Stage F windows contain eligible turns only, so a brief acknowledgment inside
 # the span is neither focal nor context. Stage E episodes may begin or end
 # part-way through a turn; that turn is shown only in its focal portion.
 focal_ids={r['turn_id'] for r in focal}
 left=[r for r in group[max(0,first-max_each_side):first]
       if r['turn_id'] not in focal_ids and float(focal[0]['start_seconds'])-float(r['end_seconds'])<=max_distance_seconds]
 right=[r for r in group[last+1:last+1+max_each_side]
        if r['turn_id'] not in focal_ids and float(r['start_seconds'])-float(focal[-1]['end_seconds'])<=max_distance_seconds]
 focal_text='\n'.join(format_focal_turn(r) for r in focal)
 before='\n'.join(format_focal_turn(r) for r in left)
 after='\n'.join(format_focal_turn(r) for r in right)
 sections=[]
 if before:sections.extend(['[SURROUNDING CONTEXT - BEFORE; NOT CODED]',before,''])
 sections.extend(['[FOCAL TURNS - CODED]',focal_text])
 if after:sections.extend(['','[SURROUNDING CONTEXT - AFTER; NOT CODED]',after])
 return {'focal_dialogue':focal_text,'context_before':before,'context_after':after,
         'focal_with_context':'\n'.join(sections),
         'context_turn_ids':'|'.join(r['turn_id'] for r in left+right)}


def readable_evidence_ids(evidence):
 """Compact code-to-turn references with no JSON brackets in reviewer CSVs."""
 pairs=[code+': '+', '.join(ids) for code in CODES
        if (ids:=evidence.get(code,[]))]
 return '; '.join(pairs) if pairs else 'No thematic evidence turns proposed.'


def readable_code_evidence(details):
 """Human-readable explanation of Python coding evidence (without raw JSON arrays)."""
 lines=[]
 for code in CODES:
  items=details.get(code,[])
  if not items:continue
  lines.append(code+':')
  for item in items:
   tid=item.get('student_turn_id','')
   excerpt=item.get('student_excerpt','').strip()
   lines.append('  - '+tid+': '+excerpt)
 return '\n'.join(lines) if lines else 'No thematic evidence proposed in the focal turns.'


def readable_interaction_evidence(proposal):
 """Present the proposed linked-turn decisions for qualitative inspection."""
 lines=[f"Proposed level: {proposal['level']} - {LEVEL_NAMES[proposal['level']]} (researcher review required)"]
 if proposal.get('content_gate'):lines.append('Content gate: satisfied by focal student evidence')
 for key,title in [('qualifying_uptake_evidence','S to M: student-to-mentor uptake'),
                   ('qualifying_jrd_evidence','JRD: joint revision or decision')]:
  for item in proposal.get(key,[]):
   ids=[item.get(field) for field in ('student_turn_id','mentor_turn_id','return_turn_id')]
   lines.append(title+': '+' -> '.join(v for v in ids if v))
   for excerpt_key in ('student_excerpt','mentor_excerpt','joint_output_excerpt'):
    if item.get(excerpt_key):lines.append('  '+excerpt_key.replace('_',' ')+': '+item[excerpt_key])
 if not proposal.get('qualifying_uptake_evidence'):
  lines.append('No qualifying student-to-mentor uptake (S to M) proposed.')
 if not proposal.get('qualifying_jrd_evidence'):
  lines.append('No qualifying joint revision or decision (JRD) proposed.')
 return '\n'.join(lines)


def write_readable_review(out_file, cases, case_id_field, kind):
 """Export a navigable, plain-Markdown review alongside the CSV."""
 lines=['# '+kind+' - complete fictional focal dialogue and context',
        '', 'Automated classifications are proposals requiring researcher review.',
        'The context shown outside each focal sequence is for interpretation only;',
        'only focal turns contribute to the computed flags/levels.', '']
 for row in cases:
  cid=row[case_id_field]
  lines.extend(['## '+cid+' | '+row['activity'],
                '', '**Day '+str(row['day'])+', Table '+str(row['table'])+' | '+row['source_csv']+'**',
                '', '```text',row['focal_with_context'],'```','',
                '**Thematic evidence identified by Python**', '',
                '```text',row['coding_evidence_readable'],'```',''])
  if kind=='Interaction windows':
   lines.extend(['**Interaction evidence identified by Python**','','```text',row['interaction_evidence_readable'],'```',''])
 out_file.write_text('\n'.join(lines),encoding='utf-8')

def E():
 """Sentence-based focal episodes, thematic eligibility, and episode-level thematic screening."""
 rows=read(path('C')/'outputs'/'common_turn_corpus.csv');out=path('E')/'outputs';out.mkdir(parents=True,exist_ok=True)
 episodes=episode_segments(rows);result=[]
 for i,ep in enumerate(episodes,1):
  frags=episode_fragments(ep)
  eligible=any(s['turn']['role']=='HS' for s in ep)
  if eligible:flags,evidence,details=shared_thematic_screen(frags)
  else:flags,evidence,details={k:0 for k in CODES},{k:[] for k in CODES},{k:[] for k in CODES}
  r={'episode_id':f'EP-SYN-{i:04}','day':ep[0]['turn']['day'],'table':ep[0]['turn']['table'],'source_csv':ep[0]['turn']['source_csv'],'activity':ep[0]['turn']['activity'],
     'start_turn':frags[0]['turn_id'],'end_turn':frags[-1]['turn_id'],'turn_ids':'|'.join(x['turn_id'] for x in frags),
     'sentence_ids':'|'.join(s['sentence_id'] for s in ep),'sentence_count':len(ep),
     'student_present':int(eligible),'thematic_eligible':int(eligible),
     'student_evidence_ids':readable_evidence_ids(evidence),
     'student_evidence_ids_json':json.dumps(evidence,sort_keys=True),
     **readable_case_context(frags,rows),
     'coding_evidence_readable':readable_code_evidence(details) if eligible else 'Not thematic-eligible: the episode contains no sentence from a verified high school student.',
     'coding_evidence_json':json.dumps(details,sort_keys=True,ensure_ascii=False),
     'classification_status':'ILLUSTRATIVE_REVIEW_REQUIRED' if eligible else 'NOT_ELIGIBLE'}
  r.update(flags);result.append(r)
 write(out/'thematic_episodes.csv',result,['episode_id','day','table','source_csv','activity','start_turn','end_turn','turn_ids','sentence_ids','sentence_count','student_present','thematic_eligible','focal_dialogue','context_before','context_after','focal_with_context','context_turn_ids','coding_evidence_readable','student_evidence_ids','student_evidence_ids_json','coding_evidence_json','classification_status',*CODES])
 write_readable_review(out/'thematic_cases_readable.md',[r for r in result if r['thematic_eligible']],'episode_id','Thematic episodes')
 prev={k:sum(x[k] for x in result) for k in CODES}
 summ={'episodes':len(result),'thematic_eligible_episodes':sum(r['thematic_eligible'] for r in result),
       'sentences':sum(r['sentence_count'] for r in result),'proposed_code_frequencies':prev,
       'shared_coding_module':'shared_coding.py','evidence_status':'Appendix A-aligned screening indicators; no independent semantic adjudication or researcher validation'}
 draw_figure('E')
 dump(out/'summary.json',summ);return summ

def F():
 """Scored candidate windows and interaction classification (Levels U, 0-4)."""
 rows=read(path('C')/'outputs'/'common_turn_corpus.csv');out=path('F')/'outputs';out.mkdir(parents=True,exist_ok=True)
 retained,candidates=candidate_windows(rows)
 SCORE_KEYS=['screening_score','role_changes','both_directions_bonus','discourse_cue_types','domain_cue_types','uptake_bonus','distinct_roles']
 write(out/'candidate_window_screening.csv',
  [{'rank':c['rank'],'status':c['status'],'suppressed_by_rank':c['suppressed_by_rank'],'day':c['unit'][0],'table':c['unit'][1],'source_csv':c['unit'][2],'activity':c['unit'][3],
    'turn_count':len(c['turns']),'turn_ids':'|'.join(t['turn_id'] for t in c['turns']),**{k:c[k] for k in SCORE_KEYS}} for c in candidates],
  ['rank','status','suppressed_by_rank','day','table','source_csv','activity','turn_count','turn_ids',*SCORE_KEYS])
 result=[]
 for i,c in enumerate(retained,1):
  ws=c['turns']
  flags,ev,details=shared_thematic_screen(ws)
  proposal=screen_interaction(ws,flags,ev)
  rec={'window_id':f'WIN-SYN-{i:04}','day':ws[0]['day'],'table':ws[0]['table'],'source_csv':ws[0]['source_csv'],'activity':ws[0]['activity'],
   'turn_ids':'|'.join(x['turn_id'] for x in ws),'turn_count':len(ws),
   'span_seconds':round(float(ws[-1]['end_seconds'])-float(ws[0]['start_seconds']),2),
   'screening_rank':c['rank'],**{k:c[k] for k in SCORE_KEYS},'student_present':proposal['student_present'],
   **readable_case_context(ws,rows),
   'coding_evidence_readable':readable_code_evidence(details),
   'interaction_evidence_readable':readable_interaction_evidence(proposal),
   'student_evidence_ids':readable_evidence_ids(ev),
   'student_evidence_ids_json':json.dumps(ev,sort_keys=True),'coding_evidence_json':json.dumps(details,sort_keys=True,ensure_ascii=False),
   'content_gate':proposal['content_gate'],'uptake_proposal':proposal['uptake_proposal'],
   'joint_revision_proposal':proposal['joint_revision_proposal'],
   'role_resolution_review':proposal['role_resolution_review'],
   'descriptor_evidence_json':json.dumps(proposal['descriptor_evidence'],sort_keys=True,ensure_ascii=False),
   'qualified_uptake_evidence_json':json.dumps(proposal['qualifying_uptake_evidence'],sort_keys=True,ensure_ascii=False),
   'joint_development_evidence_json':json.dumps(proposal['qualifying_jrd_evidence'],sort_keys=True,ensure_ascii=False),
   'proposed_level':proposal['level'],'proposed_level_name':LEVEL_NAMES[proposal['level']],'requires_researcher_review':'yes',
   'classification_status':proposal['decision_status']}
  rec.update(flags);result.append(rec)
 keys=['window_id','day','table','source_csv','activity','turn_ids','turn_count','span_seconds','screening_rank',*SCORE_KEYS,'student_present',*CODES,'focal_dialogue','context_before','context_after','focal_with_context','context_turn_ids','coding_evidence_readable','interaction_evidence_readable','student_evidence_ids','student_evidence_ids_json','coding_evidence_json',
  'content_gate','uptake_proposal','joint_revision_proposal','role_resolution_review','descriptor_evidence_json',
  'qualified_uptake_evidence_json','joint_development_evidence_json','proposed_level','proposed_level_name','requires_researcher_review','classification_status']
 write(out/'interaction_windows.csv',result,keys)
 write_readable_review(out/'interaction_cases_readable.md',result,'window_id','Interaction windows')
 summ={'candidate_windows_scoring_14_or_more':len(candidates),'windows':len(result),
   'suppressed_overlapping_candidates':sum(c['status']=='suppressed' for c in candidates),
   'proposed_level_counts':dict(sorted(collections.Counter(str(x['proposed_level']) for x in result).items())),
   'shared_coding_module':'shared_coding.py','evidence_status':'Illustrative Appendix A screening; descriptors and levels require researcher-verified substantive uptake/joint-development evidence'}
 draw_figure('F')
 dump(out/'summary.json',summ);return summ

def G():
 """Check every automated proposal against the Appendix A rules.

 Researcher validation and adjudication are carried out by people and are not
 part of this software. Stage G checks that the automated proposals obey the
 Appendix A dependency rules and level requirements before results are used.
 """
 es=read(path('E')/'outputs'/'thematic_episodes.csv');fs=read(path('F')/'outputs'/'interaction_windows.csv');out=path('G')/'outputs';out.mkdir(parents=True,exist_ok=True)
 problems=[];checked=collections.Counter()
 for e in es:
  checked['thematic_episodes']+=1
  if e['CAIE']=='1' and (e['EA']!='1' or e['ENG']!='1'):problems.append('E: CAIE requires EA and ENG '+e['episode_id'])
  if e['EA']=='1' and e['ENG']!='1':problems.append('E: EA requires ENG '+e['episode_id'])
  if e['thematic_eligible']!='1' and any(e[k]=='1' for k in CODES):problems.append('E: codes on an episode with no student sentence '+e['episode_id'])
 for f in fs:
  checked['interaction_windows']+=1
  if f['CAIE']=='1' and (f['EA']!='1' or f['ENG']!='1'):problems.append('F: CAIE requires EA and ENG '+f['window_id'])
  if f['EA']=='1' and f['ENG']!='1':problems.append('F: EA requires ENG '+f['window_id'])
  level=f['proposed_level']
  if level not in LEVEL_NAMES:problems.append('F: invalid level '+f['window_id'])
  if level in ('2','3','4') and f['student_present']!='1':problems.append('F: Levels 2-4 require a student turn '+f['window_id'])
  if level in ('3','4') and (f['content_gate']!='1' or f['uptake_proposal']!='1' or not json.loads(f['qualified_uptake_evidence_json'])):
   problems.append('F: Levels 3-4 require the content gate and cross-role uptake '+f['window_id'])
  if level=='4' and (f['joint_revision_proposal']!='1' or not json.loads(f['joint_development_evidence_json'])):
   problems.append('F: Level 4 requires joint revision or decision (JRD) '+f['window_id'])
 write(out/'rule_check_results.csv',[{'unit':'thematic_episode' if p.startswith('E') else 'interaction_window','problem':p} for p in problems],['unit','problem'])
 summ={'thematic_episodes_checked':checked['thematic_episodes'],'interaction_windows_checked':checked['interaction_windows'],
  'rule_violations':len(problems),'errors':problems[:20],
  'rules_checked':['CAIE requires EA and ENG','EA requires ENG','thematic codes only on episodes with a student sentence',
   'Levels 2-4 require a student turn','Levels 3-4 require the content gate (STEM, CAIE, AILR, SYS or TC) and cross-role uptake',
   'Level 4 requires joint revision or decision (JRD)'],
  'researcher_validation':'Not performed by software; see Appendix B of the article for the empirical validation'}
 dump(out/'summary.json',summ)
 if problems:raise AssertionError('G rule check failed: '+str(problems[:4]))
 return summ

def H():
 """Cross-stage deterministic consistency and SHA-256 manifest."""
 out=path('H')/'outputs';out.mkdir(parents=True,exist_ok=True)
 sums={k:json.loads((path(k)/'outputs'/'summary.json').read_text()) for k in 'ABCDEFG'}
 tests={
 'A_to_B_row_preservation':sums['A']['utterances']==sums['B']['merged_rows'],
 'B_dedup_accounting':sums['B']['merged_rows']==sums['B']['retained_utterances']+sums['B']['removed_duplicates'],
 'B_to_C_utterance_accounting':sums['B']['retained_utterances']==sums['C']['input_utterances'],
 'C_to_D_turn_denominator':sums['C']['turns']==sums['D']['turns_examined'],
 'A_is_export_not_Azure':not sums['A']['audio_transcription_performed'],
 'all_six_activities':sums['C']['unique_activities']==6,
 'E_and_F_use_the_same_coding_module':sums['E'].get('shared_coding_module')==sums['F'].get('shared_coding_module')=='shared_coding.py',
 'G_Appendix_A_rule_check':sums['G']['rule_violations']==0,
 'Appendix_A_fictional_cases':'PASS:' in run_cmd(sys.executable,ROOT/'test_synthetic_contracts.py',timeout=40),
 'E_and_F_unit_construction':'PASS Stage F' in run_cmd(sys.executable,ROOT/'test_analytic_units.py',timeout=60),
 'fictional_conversations_traced_through_E_and_F':'PASS fictional dialogue trace' in run_cmd(sys.executable,ROOT/'test_fictional_dialogues.py',timeout=40),
 }
 hashes=[]
 for k in 'ABCDEFG':
  for f in sorted((path(k)/'outputs').rglob('*')):
   if f.is_file() and (f.suffix in {'.csv','.json','.log','.md'}):
    hashes.append({'path':str(f.relative_to(ROOT)),'sha256':hashlib.sha256(f.read_bytes()).hexdigest()})
 write(out/'sha256_manifest.csv',hashes,['path','sha256'])
 write(out/'regression_checks.csv',[{'check':k,'status':'PASS' if v else 'FAIL'} for k,v in tests.items()],['check','status'])
 summary={'checks':len(tests),'passed':sum(tests.values()),'failed':sum(not v for v in tests.values()),'status':'PASS' if all(tests.values()) else 'FAIL','note':'Technical checks on synthetic examples only; no empirical validity established'}
 dump(out/'summary.json',summary)
 if not all(tests.values()):raise AssertionError('H regression failure')
 return summary

FUNCTIONS={'A':A,'B':B,'C':C,'D':D,'E':E,'F':F,'G':G,'H':H}

def main():
 p=argparse.ArgumentParser(description='MethodsX A-H modular fictional-data demonstration')
 p.add_argument('--stage',choices=[*FUNCTIONS,'ALL'],default='ALL')
 p.add_argument('--deid-engine',choices=['presidio','exact-demo'],default='presidio',
  help='Presidio is the default. exact-demo (fast mode) replaces only the listed fictional names and is used for the byte-for-byte reproduction check.')
 a=p.parse_args()
 stages=list(FUNCTIONS) if a.stage=='ALL' else [a.stage]
 for s in stages:
  print('RUNNING STAGE',s,flush=True)
  summary=B(deid_engine=a.deid_engine) if s=='B' else FUNCTIONS[s]()
  print('PASS',s,json.dumps(summary)[:1400],flush=True)
if __name__=='__main__':main()
