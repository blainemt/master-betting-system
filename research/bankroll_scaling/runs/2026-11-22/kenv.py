import os,re
for l in open('/workspace/master-betting/config.env'):
    m=re.match(r'\s*(?:export\s+)?(KALSHI_[A-Z_]+)\s*=\s*(.*)\s*$',l)
    if m and m.group(1) not in os.environ:
        v=m.group(2).strip()
        if len(v)>1 and v[0]==v[-1] and v[0] in '"\'': v=v[1:-1]
        os.environ[m.group(1)]=v
exec(open('/tmp/kq.py').read().split('import sys')[0])
