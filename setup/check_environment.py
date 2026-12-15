#!/usr/bin/env python3
"""Fail clearly if the Presidio pipeline cannot run."""
import json,sys,importlib.util
status={'python':sys.version.split()[0]}
for m in ['presidio_analyzer','presidio_anonymizer','spacy','pandas','docx','numpy','matplotlib']:
 status[m]=bool(importlib.util.find_spec(m))
status['en_core_web_lg']=False
if status['spacy']:
 import spacy
 status['spacy_version']=spacy.__version__
 status['en_core_web_lg']='en_core_web_lg' in spacy.util.get_installed_models()
print(json.dumps(status,indent=2))
need=['presidio_analyzer','presidio_anonymizer','spacy','pandas','docx','numpy','matplotlib','en_core_web_lg']
if not all(status[x] for x in need):
 print('NOT READY: run the setup instructions and check Python interpreter/virtual environment.',file=sys.stderr)
 sys.exit(2)
print('READY: all required libraries and the English language model are visible.')
