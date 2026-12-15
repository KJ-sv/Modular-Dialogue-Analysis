#!/usr/bin/env python3
"""Compare fast-mode outputs byte for byte with the shipped reference hashes."""
import csv,hashlib,sys
from pathlib import Path
root=Path(__file__).resolve().parent
report=[]
with (root/'EXPECTED_OUTPUT_SHA256.csv').open(newline='',encoding='utf-8') as f:
 expected=list(csv.DictReader(f))
import json
mode=json.loads((root/'stages/B/outputs/summary.json').read_text()).get('deidentification_engine','unknown')
if mode!='exact-demo':
 print('SKIP exact-demo-only SHA-256 references; current Stage B uses',mode)
 print('Use setup/verify_stage_B.py plus the Stage H integrity checks for Presidio.')
 sys.exit(0)
for entry in expected:
 f=root/entry['path']
 actual=hashlib.sha256(f.read_bytes()).hexdigest() if f.exists() else 'MISSING'
 status='PASS' if actual==entry['sha256'] else 'FAIL'
 report.append((entry['path'],status))
 print(status,entry['path'])
print(f'REPRODUCTION: {sum(x[1]=="PASS" for x in report)}/{len(report)} byte-matched portable outputs')
if any(x[1]!='PASS' for x in report):sys.exit(1)
