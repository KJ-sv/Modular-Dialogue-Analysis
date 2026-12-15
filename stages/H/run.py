#!/usr/bin/env python3
"""Run this stage with `python run.py` from the extracted repository."""
import sys
from pathlib import Path
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root))
from workflow import FUNCTIONS
stage=Path(__file__).resolve().parent.name
print(FUNCTIONS[stage]())
