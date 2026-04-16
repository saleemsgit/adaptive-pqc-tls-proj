#!/usr/bin/env python3
import subprocess, json

cmd = ['python3', 'scripts/adaptive_select_improved.py', '--force-candidate-id', 'classical_x25519', '--security-mode', 'l1', '--json', '--execution-engine', 'script']
result = subprocess.run(cmd, capture_output=True, text=True, timeout=10, cwd='/home/saleem/pqc_bench')

print('Return code:', result.returncode)
print('Stdout lines:', len(result.stdout.split('\n')))
print()

lines = result.stdout.split('\n')
print('First 5 lines:')
for i, line in enumerate(lines[:5]):
    print(f'  {i}: {repr(line[:100])}')
print()

# Extract JSON
json_start = None
for i, line in enumerate(lines):
    if line.strip().startswith('{'):
        json_start = i
        print(f'JSON starts at line {i}')
        break

if json_start is not None:
    json_str = ''
    brace_count = 0
    for i in range(json_start, min(json_start+200, len(lines))):
        line = lines[i]
        json_str += line + '\n'
        brace_count += line.count('{') - line.count('}')
        if brace_count == 0 and line.count('}') > 0:
            print(f'JSON ends at line {i} (brace_count=0)')
            break
    
    print(f'JSON string length: {len(json_str)}')
    print(f'Braces in final string: {{{json_str.count("{")} }}{json_str.count("}")}')
    
    try:
        output = json.loads(json_str)
        print('✓ JSON parsed successfully')
        print(f'  chosen_mode: {output.get("chosen_mode")}')
        print(f'  chosen_group: {output.get("chosen_group")}')
    except json.JSONDecodeError as e:
        print(f'✗ JSON parse error: {e}')
        print(f'  Error at position {e.pos}')
        print(f'  Around: {repr(json_str[max(0,e.pos-50):e.pos+50])}')
