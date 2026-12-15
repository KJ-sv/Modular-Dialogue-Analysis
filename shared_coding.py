#!/usr/bin/env python3
"""Shared Appendix A coding rules used by BOTH Stage E and Stage F.

Stage E (thematic episodes) and Stage F (interaction windows) call the same
function, shared_thematic_screen(), so both stages apply the same eight
thematic codes from Appendix A.1 with the same rules. Stage F additionally
applies the Appendix A.2 directional and interaction descriptors and proposes
an Appendix A.3 interaction classification level.

These deterministic pattern rules produce traceable proposals on fictional
speech. They implement part of each operational definition (see
docs/APPENDIX_A.md) and do not replace researcher judgment.

Unit boundaries are supplied by the caller. Adult speech in the same unit is used
only to interpret a student's own contribution and never by itself triggers a
student thematic code.
"""
from __future__ import annotations
import re
from collections import defaultdict

CODES = ('ENG','STEM','EA','CAIE','ECU','AILR','SYS','TC')
GATE = ('STEM','CAIE','AILR','SYS','TC')
MENTOR = {'Teacher','MD','DS','Lead'}
# Appendix A.3 interaction classification levels.
LEVEL_NAMES = {
 'U':'Unresolved',
 '0':'No meaningful cross-role learning interaction',
 '1':'Participation or instructional exposure',
 '2':'Application, collaboration, or procedural scaffolding',
 '3':'Reciprocal learning',
 '4':'Reciprocal learning with joint knowledge construction'}
# Appendix A.1 STEM: a student report of what the model produced, linked to a reason or condition.
MODEL_OUTPUT = r"\b(?:it said|it says|it thinks|it thought|it came out as|it classified|it predicted|classified (?:it|them) as)\b|\d+(?:\.\d+)?\s?%|\bpercent\b"
OUTPUT_REASON = r"\b(?:because|probably|took up|only trained on|trained on|since|due to)\b"

AI = r'\b(?:ai|chatgpt|claude|algorithm|machine.learning|model|automated|ai.generated|prediction|chatbot|classifier)\b'
TASK = r'\b(?:data|dataset|measurements?|readings?|oxygen|oximeter|patient|clinical|diagnos\w*|output|results?|predictions?|samples?|graphs?|chart|plot|test|trials?|evidence|sources?|model|prompt|training|classif\w*|decision|insurance|bias|school|hospital|ai|chatbot)\b'
ACTION = r'\b(?:measure[ds]?|test(?:ed|ing)?|compar\w*|graph\w*|plot\w*|calibrat\w*|verif\w*|validat\w*|check\w*|interpret\w*|revis\w*|chang\w*|train\w*|sample[ds]?|calculat\w*|question\w*|examin\w*|retrain\w*|repeat\w*|investigat\w*|record\w*|collect\w*|troubleshoot\w*|evaluat\w*)\b'
REASON = r'\b(?:because|since|so that|therefore|which means|suggests?|indicates?|as a result|rather than|but|however|due to|based on|compared with|against|instead of|only trained|missing|insufficient|contradict\w*)\b'
GENERIC_OFFTASK = r'^(?:hi|hello|thanks|thank you|yes|okay|ok|sure|great|right|yeah|uh.huh|good morning|bye|see you|where are the snacks|what time is lunch)[!?. ]*$'
PREFERENCE = r'\b(?:rather|prefer|like|favorite)\b.*\b(?:chart|table|model|tool|graph|ai)\b'


def has(text,regex): return bool(re.search(regex,text,re.I))
def txt(row): return str(row.get('text','')).strip()
def identity(row): return str(row.get('turn_id',''))
def verified_student(row):
 if row.get('role') != 'HS': return False
 if str(row.get('role_conflict','')).strip().lower() in ('1','yes','true','conflict'): return False
 if str(row.get('role_status','')).strip().lower() in ('unresolved','provisional','contradicted'): return False
 return True

def _validate_unit(turns):
 # Prevent interpretive context crossing recording/activity/day/table barriers.
 for field in ('day','table','source_csv','activity'):
  values={str(t[field]) for t in turns if field in t and t[field] not in (None,'')}
  if len(values)>1: raise ValueError('Shared coding unit crosses '+field+' boundary: '+repr(values))

def _nearby_ai_referent(turns,index):
 s=txt(turns[index]);
 if has(s,AI):return True, identity(turns[index])
 # Bounded to two immediately adjacent preceding turns within the SAME unit.
 for j in range(index-1,max(-1,index-3),-1):
  if has(txt(turns[j]),AI):return True,identity(turns[j])
 return False,''

def _signals(turns,index):
 s=txt(turns[index]);t=s.lower();ref,ctx=_nearby_ai_referent(turns,index)
 if not t or has(t,GENERIC_OFFTASK):return {},ctx
 # Meaningful participation is NOT a word-count threshold, nor a topic mention.
 action=has(t,ACTION);subject=has(t,TASK)
 shaping=bool(has(t,r'\b(?:why|how|what if|would it|could we|should we|i propose|we should|let.s|i suggest|instead we|our next step)\b') and subject)
 practice=bool(has(t,r'\b(?:measur\w*|calculat\w*|calibrat\w*|graphed|plotted|compared|testing|tested|sampled|collect\w*|train\w*|revis\w*|repeat\w*|troubleshoot\w*|checked|checking|verify|verifying|counted)\b') and subject)
 # Appendix A.1: reporting what the model produced and linking it to a reason counts as STEM.
 if has(t,MODEL_OUTPUT) and has(t,OUTPUT_REASON):practice=True
 # A named tool/chart alone or a bare tool preference is not an enacted practice.
 if has(t,PREFERENCE) and not has(t,r'\b(?:because|tested|measured|compared|plotted|to see whether)\b'):practice=False;shaping=False
 if has(t,r'\btest both\b') and any(has(txt(q),r'\b(?:two|both|each|different)\b.*\b(?:model|output|condition|sample|measurement)\b') for q in turns[max(0,index-2):index]): practice=shaping=True
 descriptive=has(t,r'\b(?:because|means that|works by|depends on|the result shows|we found|this indicates|we noticed)\b') and subject
 # Specific evaluation of a particular AI referent WITH evidence or reason.
 critical=bool(ref and has(t,r'\b(?:check\w*|verif\w*|compar\w*|test\w*|question\w*|reject\w*|evaluat\w*|misdiagnos\w*|incorrect|wrong|implausible|source\w*|contradict\w*|revise\w*|fail\w*)\b')
  and has(t,r'\b(?:output|prediction|result|claim|diagnosis|recommendation|dataset|model|ai|algorithm|answer|measurement|it|that)\b')
  and has(t,REASON+r'|\b(?:evidence shows|reference contradicts|record shows|database shows|source says|source showed|source differs|observed|clinical test|training data|different response)\b')
  and not has(t,r'^(?:we should|let.s|i want to) (?:check|verify|test) (?:the |an? )?(?:ai|model|output)\.?$')
  and not has(t,r'\b(?:unless (?:a |the )?(?:clinician|doctor)|before (?:using|we use)|not use it for)\b'))
 # Mechanistic or causal concept explanation (plausibility remains human judgment).
 conceptual=bool(subject and has(t,r'\b(?:works by|depends on|is trained on|trained on|means that|because|causes|measures|classifies|produces|influences|affects)\b')
  and has(t,r'\b(?:training|labels?|classif\w*|measure\w*|sensor|light|oxygen|sampling|variables?|patterns?|prediction|threshold|bias|output|data|device|model|accuracy|calibration)\b')
  and len(t.split())>=7)
 # Specific AI limitation, not the bare words 'bias'/'risk' or generic dislike.
 detailed_risk=bool(ref and (
  (has(t,r'\b(?:bias(?:ed)?|risks?|wrong|inaccurate|hallucinat\w*|unsafe|privacy|overconfident|unreliable|uncertainty|limited|limitation)\b')
   and has(t,r'\b(?:because|due to|omitted|excluded|underrepresent\w*|rare cases|training data|without consent|expos\w*|misdiagnos\w*|harm|not represented|missing context|inconsistent|false positive|false negative|personal records|identifiers|patients?|consequence|incorrectly)\b'))
  or has(t,r'\b(?:training (?:data|set) (?:omitted|excluded|misses)|unrepresentative (?:data|sample)|hallucinates? (?:a |the )?(?:source|reference|citation)|misdiagnos\w* (?:patients?|cases?)|shares? (?:private|personal|identifying)|false (?:positive|negative)s?)\b')))
 # Explicit system/institution consequence, authority or policy; institution alone excluded.
 institution=has(t,r'\b(?:hospital|clinic|school|government|insurer|insurance|policy|regulat\w*|institution|population|public health|resource allocat\w*|liabilit\w*|accountab\w*|employment|access to care|equity|district)\b')
 impact=has(t,r'\b(?:deny|denies|denied|cover\w*|reimburs\w*|decid\w*|responsib\w*|overrid\w*|approv\w*|restrict\w*|ban|regulat\w*|policy|allocat\w*|access|equity|liabilit\w*|accountab\w*|pay\w*|staff\w*|appeal|require\w*|must|should|rules?)\b')
 systems=bool(ref and institution and impact and (has(t,REASON) or has(t,r'\b(?:policy|regulat\w*|denied|responsib\w*|overrid\w*|liabilit\w*|accountab\w*|access|equity|insurance|allocat\w*)\b')))
 # Student can explicitly respond to adult-introduced system issue while the context supplies institution.
 if ref and not systems and has(t,r'\b(?:that|it) means\b|\b(?:should|must|need to)\b') and impact:
  prev=' '.join(txt(q) for q in turns[max(0,index-2):index]);systems=bool(has(prev,r'\b(?:hospital|school|insurance|government|policy|hospital administration)\b') and has(prev,AI))
 # Explicit task/evidence-based boundary of reliance, not unconditional trust or attitudes.
 reliant=has(t,r'\b(?:trust|rely|reliance|depend on|use|accept|follow|starting point|final answer)\b')
 bounded=bool(has(t,r'\b(?:unless|until|only if|provided that|after|before|without|but not|rather than|instead of|not for|only for|when|if|as a starting point|second opinion|double.check|human review)\b')
  and has(t,r'\b(?:clinician|doctor|nurse|teacher|expert|source|evidence|verif\w*|check\w*|review\w*|confirm\w*|high.stakes|medical|diagnos\w*|health|patients?|decisions?|treatment|accuracy|reliability|risk|advice|second opinion)\b'))
 tc=bool(ref and reliant and bounded and not has(t,r'\b(?:trust ai for everything|always trust|never trust ai because it is bad|do not trust ai because it lies)\b'))
 # Conditional boundary can be stated as 'check before use' without the word trust.
 tc=tc or bool(ref and has(t,r'\b(?:check|verify|confirm|review|double.check)\b') and has(t,r'\b(?:before (?:using|use|relying|accepting|acting|following)|prior to (?:using|relying)|before we decide)\b') and has(t,r'\b(?:source|clinician|doctor|expert|evidence|record|accuracy)\b'))
 # Broad ENG requires an identifiable student contribution, not a bare topical phrase.
 eng=bool(practice or shaping or (descriptive and len(t.split())>=7) or critical or conceptual or detailed_risk or systems or tc
   or (action and subject and has(t,r'\b(?:we|i|our|this|the)\b')))
 if has(t,GENERIC_OFFTASK) or (has(t,PREFERENCE) and not practice and not shaping and not descriptive):eng=False
 agency=bool(shaping and (action or has(t,r'\b(?:why|what if|next step|missing|rather than|evidence|compare|how)\b'))
  or critical or (practice and has(t,r'\b(?:because|instead|to determine|to see whether|what if|we should|i suggest|why)\b')))
 if has(t,r'^we should (?:check|verify) (?:the |an? )?(?:ai(?: model)?|model)\.?$'):agency=False
 flags={'ENG':eng,'STEM':practice,'EA':agency,'CAIE':critical,'ECU':conceptual,'AILR':detailed_risk,'SYS':systems,'TC':tc}
 # Dependency is local to the SAME student's evidence, not adult speech.
 if critical:flags['EA']=flags['ENG']=True
 if flags['EA']:flags['ENG']=True
 return {k:bool(v) for k,v in flags.items()},ctx


def shared_thematic_screen(turns):
 """Return 8 proposed binary flags, turn-ID evidence, and auditable suggestion details.

 No output is a verified qualitative classification. Context IDs indicate the
 bounded adult/peer speech used to interpret a focal student's own words.
 """
 _validate_unit(turns)
 flags={k:0 for k in CODES};ids={k:[] for k in CODES};details={k:[] for k in CODES}
 for i,row in enumerate(turns):
  if not verified_student(row):continue
  found,ctx=_signals(turns,i)
  for k in CODES:
   if found.get(k):
    tid=identity(row);flags[k]=1;ids[k].append(tid)
    details[k].append({'student_turn_id':tid,'student_excerpt':txt(row),
      'context_turn_id':ctx if ctx!=tid else '',
      'basis':'Appendix A rule-based screening indicator; verify substantive meaning and exclusions',
      'decision_status':'PROPOSED_REVIEW_REQUIRED'})
 assert flags['CAIE']<=flags['EA']<=flags['ENG']
 return flags,ids,details


def shared_thematic_proposals(turns):
 """Backward-compatible shared E/F API for synthetic screening indicators."""
 flags,ids,_=shared_thematic_screen(turns)
 return flags,ids

STOP={'the','and','with','that','this','those','these','then','some','have','were','would','should','could','their','which','there','where','what','when','from','also','into','about','because','means','must','will','need','said','think','doing','done','yes','okay','good','great','thanks','right','just','they','your','ours','model','data','system','using','we','you','for','our','theirs','they','it','they','ai','use','used','check','test','idea','results','output','again','let','compare','comparison','repeat','repeated','going','point','please','more','first','only'}
def _concepts(t):
 return {w.rstrip('s') for w in re.findall(r'[a-z]{4,}',t.lower()) if w not in STOP}

def _linked(s,m):
 return bool(_concepts(txt(s))&_concepts(txt(m)))

def _developed(m,s):
 t=txt(m)
 new=_concepts(t)-_concepts(txt(s))
 # Require either meaningful new content linked to the student's referent or a
 # causal/developmental contribution. Repetition and praise never suffice.
 return (len(t.split())>=7
  and has(t,r'\b(?:because|therefore|instead|if we|we could|we should|we can|this suggests|that suggests|which means|so we|revise|adapt|add|modify|compare|test|verify|interpret|explain|likely due to|requires|would make|then we need|leads to)\b')
  and len(new)>=2 and not has(t,r'^(?:yes|good|great|right|okay|exactly)[!,. ]*$'))

def _s_to_m(turns):
 pairs=[]
 for i,s in enumerate(turns):
  if not verified_student(s):continue
  for j in range(i+1,min(len(turns),i+4)):
   m=turns[j]
   if m.get('role') not in MENTOR:continue
   if _linked(s,m) and _developed(m,s):
    pairs.append({'student_turn_id':identity(s),'mentor_turn_id':identity(m),
      'student_excerpt':txt(s),'mentor_excerpt':txt(m),
      'basis':'Same-thread lexical linkage and mentor elaboration are indicated; human verification required'})
 return pairs

def _m_to_s(turns):
 pairs=[]
 for i,m in enumerate(turns):
  if m.get('role') not in MENTOR:continue
  for j in range(i+1,min(len(turns),i+4)):
   s=turns[j]
   if verified_student(s) and _linked(m,s) and (has(txt(s),ACTION) or has(txt(s),REASON)):
    pairs.append({'mentor_turn_id':identity(m),'student_turn_id':identity(s),
      'basis':'Student substantive response to mentor contribution; review required'})
 return pairs

def _joint_development(turns,uptake):
 proposals=[]
 for pair in uptake:
  ix=next((k for k,t in enumerate(turns) if identity(t)==pair['mentor_turn_id']),-1)
  if ix<0:continue
  original=next((t for t in turns if identity(t)==pair['student_turn_id']),{})
  mentor=turns[ix]
  for later in turns[ix+1:]:
   if later.get('role') not in MENTOR|{'HS'}:continue
   t=txt(later)
   if len(t.split())<8 or not has(t,r'\b(?:we (?:revised|changed|combined|decided|agreed|updated|adapted|added)|our (?:revised|combined|new)|together we|after comparing|based on both|incorporat\w*|joint(?:ly)?)\b'):continue
   if not has(t,r'\b(?:test|plan|measurement|evidence|interpretation|prediction|recommendation|decision|protocol|source|comparison|strategy|result|explanation|model|prompt|method)\b'):continue
   if not _linked(later,original) and not _linked(later,mentor):continue
   proposals.append({'student_turn_id':identity(original),'mentor_turn_id':identity(mentor),
     'return_turn_id':identity(later),'joint_output_excerpt':t,
     'basis':'Later shared-output language linked to earlier turns; independent review required'})
 return proposals

def _descriptor_screen(turns):
 uptake=_s_to_m(turns);scaffolding=_m_to_s(turns);joint=_joint_development(turns,uptake)
 col=[{'turn_id':identity(r),'excerpt':txt(r)} for r in turns if has(txt(r),r'\b(?:you (?:can|will|should)|i.ll|i will|let.s split|we each|you graph|i check|divide the tasks)\b') and has(txt(r),r'\b(?:we|you|i|each|team)\b')]
 if len({x.get('role') for x in turns if x.get('role') not in (None,'Unresolved')})<2:col=[]
 it=[{'turn_id':identity(r),'excerpt':txt(r)} for r in turns if has(txt(r),r'\b(?:clinical|patient|diagnos\w*|hospital|health|medicine)\b') and has(txt(r),r'\b(?:model|ai|algorithm|data|bias|legal|law|policy|probability)\b') and has(txt(r),REASON)]
 return {'COL':col,'S_to_M':uptake,'M_to_S':scaffolding,'IT':it,'JRD':joint}


def screen_interaction(turns,flags=None,evidence=None):
 """Propose U/0/1/2/3/4 without converting heuristics into validated judgments."""
 _validate_unit(turns)
 if flags is None or evidence is None:flags,evidence,_=shared_thematic_screen(turns)
 ds=_descriptor_screen(turns)
 stud=[i for i,r in enumerate(turns) if verified_student(r)];mentor=[i for i,r in enumerate(turns) if r.get('role') in MENTOR]
 unknown=[i for i,r in enumerate(turns) if r.get('role') in ('Unresolved','Adult role unresolved','Speaker unclear','') or str(r.get('role_conflict','')).lower() in ('yes','1','true','conflict')]
 gate=any(flags[k] for k in GATE)
 gate_students={v for k in GATE for v in evidence[k]}
 # The gate and a meaningful contribution must attach to the uptake STUDENT,
 # not simply another student's unrelated comment within the same window.
 qualifying_uptake=[p for p in ds['S_to_M'] if p['student_turn_id'] in gate_students and flags['ENG']]
 qualifying_jrd=[j for j in ds['JRD'] if any(p['student_turn_id']==j['student_turn_id'] and p['mentor_turn_id']==j['mentor_turn_id'] for p in qualifying_uptake)]
 substantive=bool(any(flags.values()) or any(has(txt(t),ACTION) and has(txt(t),TASK) for t in turns))
 # Unknown roles are material only if active in substantive exchange with one
 # known side, or themselves hold contradictory focal identity.
 unknown_material=any(has(txt(turns[i]),TASK) and (stud or mentor) for i in unknown)
 conflicted=any(str(r.get('role_conflict','')).lower() in ('yes','1','true','conflict') and has(txt(r),TASK) for r in turns)
 if (unknown_material and not (stud and mentor)) or conflicted:level='U'
 elif qualifying_jrd:level='4'
 elif qualifying_uptake:level='3'
 elif stud and substantive and (flags['ENG'] or ds['COL'] or ds['M_to_S']):level='2'
 elif substantive or (stud and mentor and any(has(txt(t),TASK) for t in turns)):level='1'
 else:level='0'
 if not stud and level not in ('U','0','1'):raise AssertionError('No student: max level 1')
 return {'level':level,'content_gate':int(gate),'student_present':int(bool(stud)),
  'role_resolution_review':int(bool(unknown)),
  'uptake_proposal':int(bool(qualifying_uptake)),
  'joint_revision_proposal':int(bool(qualifying_jrd)),
  'descriptor_evidence':ds,'qualifying_uptake_evidence':qualifying_uptake,
  'qualifying_jrd_evidence':qualifying_jrd,
  'decision_status':'ILLUSTRATIVE_REVIEW_REQUIRED'}
