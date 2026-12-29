#!/usr/bin/env python3
"""Independent arithmetic and source fingerprints for the saved grade."""
import collections,hashlib,json,math
from pathlib import Path
P=Path('research/model_continuous/round_194'); o=json.loads((P/'results.json').read_text()); rows=[json.loads(x) for x in (P/'legs.jsonl').read_text().splitlines()]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
s=o['sources']; assert sha('data/real_kalshi_combos.jsonl')==s['index_sha256']; assert sha('research/strategy_lab/cache/kalshi_markets.json')==s['cache_sha256']; assert sha('research/model_continuous/round_18/settlement_refresh.json')==s['refresh_sha256'];assert sha(P/'public_markets.json')==s['public_sha256'];
for p,h in s['legs_file_sha256'].items():assert sha(p)==h,p
assert dict(collections.Counter(x['status'] for x in rows))==o['statuses']
graded=[x for x in rows if x['status']=='graded'];assert len({x['ticket'] for x in graded})==o['graded_tickets']; assert all(x['hit']==(x['side']==x['market_result']) for x in graded)
pair=[x for x in graded if x.get('p') is not None and x.get('ask') is not None];assert len(pair)==o['paired_occurrences'];assert len({(x['ticker'],x['side']) for x in pair})==o['paired_unique_sides']
for v in o['scores']:
 group=collections.defaultdict(list);label=v['split']
 for x in graded:
  if label in ('NBA','NHL','NFL','NCAAB','NCAAF','MLB') and x.get('sport')!=label:continue
  if label in ('YES','NO') and x['side']!=label.lower():continue
  if x.get('sport') and x.get('game') and x.get('p') is not None and 0<x['p']<1:group[(x['ticket'],x['sport'],x['game'])].append(x)
 group={k:a for k,a in group.items() if len(a)>=2};a=[x for g in group.values() for x in g];assert len(a)==v['n_legs'];assert len(group)==v['n_bundles'];assert sum(1-x['hit'] for x in a)==v['misses']
 if not a or v['D'] is None:continue
 def q(x):
  q0=1-x['p'];return 1/(1+math.exp(-math.log(q0/(1-q0))-v['logit_shift']))
 numerator=sum((sum(1-x['hit'] for x in g)-sum(q(x) for x in g))**2 for g in group.values());den=sum(q(x)*(1-q(x)) for x in a); assert abs(numerator/den-v['D'])<1e-12
print('PASS: source fingerprints, occurrence statuses, paired counts and all reported D values')
