#!/usr/bin/env python3
"""Generate the complete, extended fictional input corpus for MethodsX.

Run from repository root: python fixtures/generate_synthetic_corpus.py
Regenerates the source transcript CSVs, merge inventory, known fictional speaker
assignments, and independent design expectations. Stage E/F do not read design
expectations. No source-analysis or de-identification script is patched.
"""
from pathlib import Path
import shutil,csv,json,collections,sys
root=Path(__file__).resolve().parents[1]
base=root/'fixtures/base_export_clips'
original=root/'transcripts'
config_base=root/'fixtures/base_merge_config'
if not base.is_dir() or not config_base.is_dir():
 raise FileNotFoundError('Bundled baseline fictional clips or configuration are missing')
# Build source inputs cleanly and deterministically from the complete
# baseline fictional inputs and documented dialogue scripts. Never edit a
# de-identified output or apply a row-level classification override.
if original.exists():shutil.rmtree(original)
shutil.copytree(base,original)
# This explanatory file belongs to the generated source folder, so preserve
# the same navigable structure whenever the fixture corpus is rebuilt.
(original/'README.md').write_text("""# Fictional transcript inputs

This is the input folder for Stage A. It contains `Day 1/` and `Day 2/`, each with `Table 1/` through `Table 6/` and two timestamped CSV clips per table (24 clips, 924 rows).

The clips are **fictional** speech-to-text exports, not participant data or audio. Whole-room speech heard by every table microphone is included in all six table recordings, mixed in with each table's own discussion, just as it would be in real recordings.

Stage A reads these files and writes checked copies to `stages/A/outputs/transcripts/`, which Stage B then uses. To rebuild this folder from the baseline clips and the fictional conversation scripts, run `python fixtures/generate_synthetic_corpus.py` from the repository root.
""", encoding='utf-8')
config=root/'stages/B/inputs/merge_config' 
if config.exists():shutil.rmtree(config)
shutil.copytree(config_base,config)
# Conversation lines use explicit speaker assignments: 2 HS, 3 MD, 4 DS, 1 Teacher, 7 Lead.
# Scripted examples were designed from Appendix A and contain intentionally nonqualifying cases.
STORIES=[
('FX-01',1,1,1,1420,'Exploration and Evidence Evaluation','4',['STEM','AILR','ECU','TC'],[
(2,'We compared the AI model predictions by age because older patients were excluded from training data. The false negatives were higher for older patients.'),
(4,'Those older patients could be missed because the model learned mostly from younger cases. We could compare false-negative rates by age and test the prediction threshold.'),
(2,'We decided to combine the false-negative comparison with a revised test plan and require clinician review of uncertain AI predictions before using them for treatment.'),
(3,'Our revised test plan includes the clinician review, and we will explain why age differences matter for patient safety.')]),
('FX-02',1,2,1,1450,'Exploration and Evidence Evaluation','3',['SYS','AILR'],[
(2,'Our AI model prediction may be biased because rural patients were underrepresented. Should hospital policy require a clinician to review denied care decisions?'),
(3,'Hospital policy should require clinician review because a mistaken rural patient prediction could deny care. The hospital could audit denied cases and require an appeal process.'),
(2,'I understand how hospital accountability extends beyond whether the model is accurate.')]),
('FX-03',1,3,1,1480,'Exploration and Evidence Evaluation','4',['TC','STEM','CAIE'],[
(2,'We compared the AI diagnosis with the clinician notes because its recommendation differed for this patient. We should verify the record before relying on AI advice for treatment.'),
(3,'The diagnosis difference matters because missing symptoms can reverse the AI recommendation. We could compare the patient record with the prediction and require clinical review.'),
(2,'We decided to combine the diagnosis comparison with a revised test plan and clinician review before using that AI recommendation for treatment.')]),
('FX-04',1,4,1,1510,'Exploration and Evidence Evaluation','3',['ECU','STEM'],[
(2,'The pulse oximeter measures oxygen by comparing light absorption because blood changes the sensor signal. Motion can make the reading inaccurate.'),
(4,'The light absorption signal changes with hand motion because the sensor receives less stable light; we could test the oxygen reading again while the hand stays still.'),
(2,'That helps me explain why movement affected our oxygen measurement.')]),
('FX-05',1,5,1,1540,'Exploration and Evidence Evaluation','4',['AILR','CAIE','STEM'],[
(2,'I checked the AI chatbot citation against the library database because its invented reference did not exist. The model hallucinated a source because its training data omitted that reference.'),
(4,'Your citation check uncovered a hallucinated source because the chatbot predicted plausible text instead of consulting real references. We could compare three answers against the library database.'),
(2,'We decided to revise our evidence test plan by comparing three chatbot answers with actual sources and rejecting invented citations before reporting results.')]),
('FX-06',1,6,1,1570,'Exploration and Evidence Evaluation','2',['STEM'],[
(2,'We compared two AI model predictions because our graph showed different error rates across samples.'),
(1,'Good work.'),
(2,'Thank you.')]),
('FX-07',1,1,2,6450,'High School Panel: Questions We Ask AI','3',['TC','AILR','CAIE','ECU'],[
(2,'I checked the AI diagnosis against the hospital record because it omitted an allergy. This is a patient safety risk because missed allergies can cause harm. I would not rely on the recommendation until a clinician reviews it.'),
(3,'The omitted allergy is a safety risk because medication recommendations depend on patient history. We could verify the diagnosis against the record before treatment.'),
(2,'The AI prediction depends on the patient information available. If an allergy is missing from the record, the model cannot account for that risk. That explains why the advice needs an independent clinical check.')]),
('FX-08',1,2,2,10100,'Lightning Talk and Q&A: Confident Answers, Uncertain Evidence','4',['SYS','TC'],[
(2,'Our AI model offers a confident health recommendation, but school policy requires staff review before student health decisions. How should we explain that reliance boundary?'),
(1,'The school health policy matters because staff remain responsible for student care. We could create a checklist for AI recommendations with independent nurse confirmation.'),
(2,'We decided to combine the school policy with a revised checklist in our recommendation, requiring nurse review before any high-stakes health decision.')]),
('FX-09',2,3,1,2250,'Poster Synthesis and Mentor Review','4',['ECU','AILR','STEM'],[
(2,'We tested the AI classifier with rare cases because the training set omitted many examples. A high threshold caused more false negatives for those cases.'),
(4,'Those rare cases change the false-negative balance because a higher classification threshold can miss sick patients. We could compare two thresholds and calculate sensitivity.'),
(2,'We revised our test plan to compare both classification thresholds and explain the false-negative tradeoff in the final poster.')]),
('FX-10',2,4,1,2350,'Poster Synthesis and Mentor Review','3',['SYS','AILR'],[
(2,'Insurance should not automatically deny care based on an AI recommendation because a biased prediction could exclude patients from underrepresented neighborhoods.'),
(3,'Insurance denial decisions need an appeal process because underrepresented patients might otherwise lose access to care, so hospital staff should review disputed cases.'),
(2,'That shows an equity consequence beyond model accuracy.')]),
('FX-11',2,5,1,8250,'Cross-Table Evidence Exchange','4',['TC','CAIE','STEM'],[
(2,'We compared the chatbot answer with the clinician guideline because its AI recommendation gave a different medication dose. I would only rely on it after checking the guideline.'),
(3,'The medication dose difference could cause harm because the guideline uses patient weight. We could verify the dose against measured weight and consult the clinician.'),
(2,'We decided to combine the weight comparison and clinician review in our revised treatment recommendation before accepting any AI answer.')]),
('FX-12',2,6,1,8400,'Cross-Table Evidence Exchange','3',['ECU','STEM'],[
(2,'Our AI model classifies images by learned patterns rather than medical understanding because training labels provide examples. We tested an image and its prediction changed.'),
(4,'That image prediction changes because lighting conditions differ from the labeled training examples; we could compare images under consistent lighting to test the model.'),
(2,'That suggests the presentation should explain the effect of lighting on image predictions.')]),
('FX-13',2,1,2,19000,'End-of-Event Poster Presentations','4',['SYS','TC','CAIE'],[
(2,'We checked the AI diagnosis against clinician notes because its prediction missed an allergy. Hospital policy should require clinical review before treatment, and I would only rely on the AI recommendation after a clinician checks the patient record.'),
(3,'The missed allergy could affect patient safety because clinical records contain details the AI diagnosis omitted. We could add a two-step review procedure.'),
(2,'We decided to combine the patient record check with a revised review procedure in our poster recommendation, requiring clinician confirmation before treatment.')]),
('FX-14',2,2,2,19100,'End-of-Event Poster Presentations','1',[],[
(2,'I always trust the AI model for everything.'),
(1,'Please describe a specific test or evidence before making that claim.'),
(2,'Okay.')]),
]

# Each conversation opens with a short, neutral prompt from the table teacher
# (Speaker 1) or, for whole-room panel and lightning-talk sessions, the
# facilitator (Speaker 7). The prompts carry no topic content, so they cannot
# create thematic evidence or uptake; they give each exchange the four-turn
# minimum that a Stage F candidate window requires.
OPENERS={
 'FX-01':(1,'Who wants to share what your group worked on?'),
 'FX-02':(1,'Can someone from this table start us off?'),
 'FX-03':(1,'Tell me where your group landed so far.'),
 'FX-04':(1,'What did your table notice during this round?'),
 'FX-05':(1,'Walk me through what your group did.'),
 'FX-06':(1,'Which pair would like to go next?'),
 'FX-07':(7,"Let's take the next question from this side."),
 'FX-08':(7,'We have time for one more question from the floor.'),
 'FX-09':(1,'Show me where your poster draft stands now.'),
 'FX-10':(1,'What is the main message on your poster so far?'),
 'FX-11':(1,'Which team would like to report back?'),
 'FX-12':(1,"Let's hear from the next table."),
 'FX-13':(1,'Please introduce your poster for the group.'),
 'FX-14':(1,'Who is presenting for this team today?')}
OPENER_LEAD=17
STORIES=[(label,day,table,clip,start-OPENER_LEAD,activity,level,codes,[OPENERS[label],*turns])
         for label,day,table,clip,start,activity,level,codes,turns in STORIES]

def rows(path):
 with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def save(path,items,keys=None):
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open('w',newline='',encoding='utf-8-sig') as f:
  w=csv.DictWriter(f,fieldnames=keys or list(items[0]),extrasaction='ignore');w.writeheader();w.writerows(items)

def ts(sec):
 h=int(sec//3600);m=int(sec%3600//60);s=sec-h*3600-m*60
 return f'{h:02}:{m:02}:{s:06.3f}'

gold=[];inserted=collections.defaultdict(list)
for label,day,table,clip,start,activity,level,codes,turns in STORIES:
 f=original/f'Day {day}'/f'Table {table}'/f'Day{day}_Table{table}_clip{clip}.csv'
 orig=rows(f)
 assert orig and any(q['activity']==activity for q in orig)
 assert not any(abs(float(q['start_seconds'])-(start+idx*15))<10 for idx in range(len(turns)) for q in orig)
 ids=[]
 for idx,(speaker,dialogue) in enumerate(turns,1):
  st=start+(idx-1)*17
  rec=orig[0]['recording_id']
  uid=f'{label}-U{idx:02}'
  ids.append(uid)
  inserted[f].append({'utterance_id':uid,'recording_id':rec,'day':str(day),'table':str(table),'activity':activity,'start_seconds':f'{st:.2f}','end_seconds':f'{st+9:.2f}','speaker_id':f'Speaker {speaker}','text':dialogue})
 gold.append({'conversation_id':label,'day':day,'table':table,'source_file':f.name,'activity':activity,'first_start_seconds':start,'expected_level':level,'expected_content_codes':'|'.join(codes),'utterance_ids':'|'.join(ids),'description':'Fictional Appendix A designed example; independent expectations are NOT autocoder inputs'})
for f,new in inserted.items():
 rs=rows(f)+new
 rs.sort(key=lambda r:(float(r['start_seconds']),float(r['end_seconds']),r['utterance_id']))
 save(f,rs)
# Update input configuration metadata from the actual source clips (no row-level role overrides).
config=root/'stages/B/inputs/merge_config'
inv=rows(config/'transcript_inventory.csv')
lineage=rows(config/'source_lineage.csv')
roles=rows(config/'speaker_role_map.csv')
for r in inv:
 f=original/f'Day {r["Day"]}'/f'Table {r["Table"]}'/r['Source CSV']
 rr=rows(f)
 r['Rows']=str(len(rr));r['First timestamp']=ts(float(rr[0]['start_seconds']));r['Last timestamp']=ts(float(rr[-1]['end_seconds']))
 r['Activities']=' | '.join(dict.fromkeys(x['activity'] for x in rr))
save(config/'transcript_inventory.csv',inv)
for r in lineage:
 f=original/r['path_in_package']; rr=rows(f)
 r['row_count']=str(len(rr));r['first_utterance_id']=rr[0]['utterance_id'];r['last_utterance_id']=rr[-1]['utterance_id']
save(config/'source_lineage.csv',lineage)
key={(r['Day'],r['Table'],r['Source CSV'],r['Original Speaker']):r for r in roles}
for f,new in inserted.items():
 m=__import__('re').search(r'Day(\d+)_Table(\d+)_clip\d+\.csv',f.name)
 day,table=m.group(1),m.group(2)
 for r in new:
  k=(day,table,f.name,r['speaker_id'])
  if k not in key:
   from importlib.util import spec_from_file_location,module_from_spec
   import re
   n=int(re.search(r'\d+',r['speaker_id']).group())
   role={1:'Teacher',2:'HS',3:'MD',4:'DS',5:'HS',6:'HS',7:'Lead'}[n]
   index={2:1,5:2,6:3}.get(n,1)
   pid=f'T{table}_{role}-{(int(table)-1)*3+index if role=="HS" else 1 if role=="Lead" else int(table)}'
   entry={'Day':day,'Table':table,'Source CSV':f.name,'Original Speaker':r['speaker_id'],'Assigned Case ID':pid,'Role':role,'Confidence':'Known fictional fixture','Basis':'Synthetic fixture speaker assignment','Turns':'0','Words':'0'}
   roles.append(entry);key[k]=entry
  key[k]['Turns']=str(int(key[k]['Turns'])+1)
  key[k]['Words']=str(int(key[k]['Words'])+len(r['text'].split()))
save(config/'speaker_role_map.csv',roles)
goldpath=root/'fixtures/codebook/fictional_dialogue_expected_labels.csv'
save(goldpath,gold)
# These canonical conversation scripts live in the parent generator, not an output override.
# Keep a separate JSON manifest of the story scripts for reader traceability.
script_manifest=[]
for label,day,table,clip,start,activity,level,codes,turns in STORIES:
 script_manifest.append({'conversation_id':label,'day':day,'table':table,'clip':clip,'activity':activity,'start_seconds':start,'turns':[{'speaker':f'Speaker {k}','text':t} for k,t in turns]})
(root/'fixtures/codebook/fictional_dialogue_scripts.json').write_text(json.dumps(script_manifest,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
print('DEST',root,'stories',len(gold),'new rows',sum(map(len,inserted.values())),'total',sum(len(rows(x)) for x in original.rglob('*.csv')))
