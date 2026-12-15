#!/usr/bin/env python3
"""Independent verification of a Presidio-mode synthetic Stage B run.

Not a substitute for human privacy review, and deliberately rejects exact-demo outputs.
"""
from pathlib import Path
import csv,json,re,collections,hashlib,sys
ROOT=Path(__file__).resolve().parents[1]
A=ROOT/'stages/A/outputs/transcripts'
B=ROOT/'stages/B/outputs'
SRC=B/'prepared_clips'
CTL=ROOT/'stages/B/inputs/controls'

def load(path):
 with Path(path).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def report(o):
 dest=B/'PRESIDIO_INDEPENDENT_VERIFICATION.json'
 dest.write_text(json.dumps(o,indent=2,sort_keys=True)+'\n',encoding='utf-8')
 for k,v in o['checks'].items():print(('PASS' if v else 'FAIL'),k)
 print('RESULT:',o['status'],'REPORT:',dest)
 return 0 if o['status']=='PASS' else 1

def main():
 checks={}
 info={}
 summary_file=B/'summary.json'
 if not summary_file.exists():
  return report({'status':'FAIL','checks':{'stage_B_outputs_exist':False},'reason':'Run python workflow.py --stage B with Presidio first'})
 summ=json.loads(summary_file.read_text(encoding='utf-8'))
 checks['presidio_mode_used']=summ.get('deidentification_engine')=='presidio'
 mf=SRC/'run_manifest.json';pa=SRC/'privacy_audit_summary.json'
 checks['presidio_generated_audit_files']=mf.exists() and pa.exists()
 if not all(checks.values()):
  return report({'status':'FAIL','checks':checks,'reason':'Stage B is not a verified Presidio run; exact-demo is insufficient'})
 manifest=json.loads(mf.read_text(encoding='utf-8'))
 audit=json.loads(pa.read_text(encoding='utf-8'))
 checks['privacy_audit_PASS']=audit.get('overall_status')=='PASS'
 checks['deidentification_program_hash_recorded']=bool(manifest.get('script_sha256'))
 program=ROOT/'stages/B/tools/deidentify_transcript_corpus_publication_ready_v3.py'
 checks['deidentification_program_hash_matches']=manifest.get('script_sha256')==hashlib.sha256(program.read_bytes()).hexdigest()
 checks['all_source_day_table_paths_recognized']=not manifest.get('files_with_unrecognized_table_or_day')
 files=sorted(A.rglob('*.csv'))
 checks['only_six_table_recording_paths']=len(files)==24 and all(re.search(r'Day [12]/Table [1-6]/',f.relative_to(A).as_posix()) for f in files)
 in_byid={};out_byid={};missing=[];struct=[];textlist=[];checks['all_24_output_clips_exist']=True
 for file in files:
  rel=file.relative_to(A); dest=SRC/rel
  if not dest.exists():missing.append(str(rel));continue
  ir=load(file);orr=load(dest)
  if len(ir)!=len(orr):struct.append(str(rel))
  for x,y in zip(ir,orr):
   for k in ('utterance_id','recording_id','day','table','activity','start_seconds','end_seconds','speaker_id'):
    if x.get(k)!=y.get(k):struct.append(str(rel)+':'+k)
   in_byid[x['utterance_id']]=x['text']
   out_byid[y['utterance_id']]=y['text']
   textlist.append(y['text'])
 checks['all_24_output_clips_exist']=not missing
 checks['all_924_source_rows_preserved']=not struct and len(in_byid)==len(out_byid)==924
 text='\n'.join(textlist)
 def visible(term):return bool(re.search(r'(?<!\w)'+re.escape(term)+r'(?!\w)',text,re.I))
 checks['38_fictional_person_names_not_exposed']=not [r['term'] for r in load(CTL/'force_redact.csv') if visible(r['term'])]
 checks['all_misrecognition_forms_absent']=not [r['incorrect'] for r in load(CTL/'corrections.csv') if visible(r['incorrect'])]
 checks['all_11_allow_list_terms_preserved']=all(visible(r['term']) for r in load(CTL/'allow_list.csv'))
 # 80 fictional shared utterances x six table mics; test their de-identified text is unchanged across mics.
 idgroups=collections.defaultdict(list)
 for uid,t in out_byid.items():
  if '_COPY_' in uid:idgroups[uid.split('_COPY_',1)[1]].append(t)
 checks['80_shared_speech_events_preserved_across_six_tables']=len(idgroups)==80 and all(len(t)==6 for t in idgroups.values())
 checks['shared_speech_redacted_consistently']=all(len(set(t))==1 for t in idgroups.values())
 merged=load(B/'merge/canonical_utterances_all_rows.csv') if (B/'merge/canonical_utterances_all_rows.csv').exists() else []
 retained=load(B/'deduplicated/canonical_utterances_deduplicated.csv') if (B/'deduplicated/canonical_utterances_deduplicated.csv').exists() else []
 removed=load(B/'deduplicated/removed_duplicate_utterances.csv') if (B/'deduplicated/removed_duplicate_utterances.csv').exists() else []
 checks['merged_924_utterances']=len(merged)==924
 checks['400_constructed_duplicates_removed']=len(removed)==400
 checks['524_distinct_utterances_retained']=len(retained)==524
 checks['no_unrecognized_speaker_or_activity']=bool(merged) and all(r['role'] not in ('','Unresolved') and r.get('activity') for r in merged)
 info.update({'input_clips':len(files),'input_rows':len(in_byid),'outputs':len(out_byid),'duplicate_clusters':len(idgroups),'merged':len(merged),'removed':len(removed),'retained':len(retained),'privacy_status':audit.get('overall_status'),'missing_clips':missing,'structural_differences':struct[:20]})
 status='PASS' if all(checks.values()) else 'FAIL'
 return report({'status':status,'checks':checks,'counts':info,
 'note':'Synthetic controls and structural behavior only; real participant PII still needs independent privacy review.'})
if __name__=='__main__':sys.exit(main())
