from pathlib import Path
base=Path('/workspace/master-betting/research/live_snipe')
for name in ('dec29_live','dec29_live80'):
 p=base/name/'build_full.py'
 lines=p.read_text().splitlines()
 moved=lines[10:18]
 assert moved[0]=='initial_pool=dict(initial_pool)'
 moved[0]='pool=dict(initial_pool)'
 lines[10:18]=["initial_pool=json.load(open(D+'pool_markets.json'))"]
 idx=lines.index("pool=json.load(open(D+'pool_markets.json'))")
 lines[idx:idx+1]=moved
 s=chr(10).join(lines)+chr(10)
 compile(s,str(p),'exec')
 tmp=p.with_suffix('.tmp');tmp.write_text(s);tmp.replace(p)
