#!/usr/bin/env python3
"""
Syntax check for dashboard
Run: python3 check_syntax.py
"""
import py_compile
import sys
from pathlib import Path

files_to_check = [
    "scripts/ipd_dashboard.py",
]

errors = []
for file in files_to_check:
    filepath = Path(__file__).parent / file
    try:
        py_compile.compile(str(filepath), doraise=True)
        print(f"✓ {file}")
    except py_compile.PyCompileError as e:
        print(f"✗ {file}")
        errors.append(str(e))

if errors:
    print("\n❌ Syntax errors found:")
    for e in errors:
        print(f"  {e}")
    sys.exit(1)
else:
    print("\n✅ All files have valid syntax!")
