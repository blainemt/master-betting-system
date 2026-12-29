#!/usr/bin/env python3
"""BUG-028 check: count running research/stall_watchdog.sh instances (read-only; ps only).
Exit 0 if <=1, 2 if duplicates. Usage: check_stall_watchdog_singleton.py [--ps-file F]"""
import re, subprocess, sys
PAT = re.compile(r'^(?:/(?:usr/)?bin/)?bash\s+(?:\S*/)?research/stall_watchdog\.sh\b')
def instances(ps_text):
    out = []
    for ln in ps_text.splitlines():
        parts = ln.strip().split(None, 2)
        if len(parts) == 3 and parts[0].isdigit() and PAT.match(parts[2]):
            out.append((int(parts[0]), parts[1], parts[2]))
    return out
def main(argv):
    if '--ps-file' in argv:
        txt = open(argv[argv.index('--ps-file') + 1]).read()
    else:
        txt = subprocess.run(['ps', '-eo', 'pid=,etime=,args='], capture_output=True, text=True).stdout
    inst = instances(txt)
    for pid, et, a in inst: print(f'stall_watchdog pid {pid} up {et}: {a}')
    if len(inst) > 1:
        print(f'DUPLICATE: {len(inst)} instances. Apply research/bugs/stall_watchdog_singleton.patch and stop the newer one (protected: Grok Bot only).')
        return 2
    print('OK: %d instance(s)' % len(inst)); return 0
if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
