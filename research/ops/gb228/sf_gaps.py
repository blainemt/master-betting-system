import json, glob, collections, sys
def load_legs(p):
    d=json.load(open(p))
    if isinstance(d,dict):
        for k in ('legs','pool','kept'):
            if isinstance(d.get(k),list): return d[k]
        return []
    return d
src=sys.argv[1:]
legs=[]
for p in src:
    if p.endswith('.jsonl'):
        for l in open(p):
            if '"combo_fill"' not in l: continue
            r=json.loads(l)
            if str(r.get('slate_date') or r.get('ts_pt') or '').startswith('2026-12-30'): legs+=r.get('legs') or []
    else:
        legs+=load_legs(p)
seen={}
for l in legs: seen.setdefault((l.get('ticker'),l.get('side')),l)
rows=[]
for l in seen.values():
    sf=l.get('side_first') or {}
    if sf.get('projection') is None or sf.get('main_line') is None: continue
    t=str(l.get('ticker')); ser=t.split('-')[0]
    gap=float(sf['projection'])-float(sf['main_line'])
    rows.append((ser, round(gap,2), sf.get('main_line_edge'), sf.get('source'), t))
print(len(seen), 'with side_first', len(rows))
by=collections.defaultdict(list)
for r in rows: by[r[0]].append(abs(r[1]))
for k,v in sorted(by.items()):
    v.sort(); print(k, len(v), 'median %.2f p90 %.2f max %.2f'%(v[len(v)//2], v[int(len(v)*.9)], v[-1]))
for r in sorted(rows, key=lambda r: -abs(r[1]))[:15]: print(r)
e=[r for r in rows if r[2] is not None]
print('edge>=0.20', sum(1 for r in e if r[2]>=0.20), 'of', len(e))
