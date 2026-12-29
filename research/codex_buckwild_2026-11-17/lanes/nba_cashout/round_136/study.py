#!/usr/bin/env python3
"""Reproduce a selected, previously reported sale case; no network or DB access."""
from decimal import Decimal as D
from pathlib import Path
import hashlib, json, subprocess

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/codex_buckwild_2026-11-17/lanes/nba_cashout/round_136'
source = ROOT / 'research/grok_work/blaine_nfl_ml_2026-11-24/REPORT.md'
raw = source.read_bytes()
txt = raw.decode()
rows = [
    ('10-leg ML', '1,000', '2.10', '7.91', '19.56', '11.65'),
    ('12-leg ML', '1,014.49', '2.00', '6.94', '18.90', '11.95'),
    ('Mixed 12-leg', '2,608.69', '0.75', '5.86', '18.21', '12.34'),
]
assert all(all(x in txt for x in row) for row in rows)
prereg = '63dca07c6'
assert subprocess.run(['git','cat-file','-e', prereg + ':research/codex_buckwild_2026-11-17/lanes/nba_cashout/round_136/PREREG.md'], cwd=ROOT).returncode == 0

def f(x): return float(x)
results=[]
for name,n,exit_cents,cost,sale,profit in rows:
    n=D(n.replace(',','')); b=D(exit_cents)/100; c=D(cost); s=D(sale)
    stress_b=max(D('0'), b-D('.01'))
    stress_sale=n*(stress_b-D('.07')*stress_b*(1-stress_b))
    stress_cost=c+D('.01')*n
    results.append(dict(name=name, contracts=f(n), source_gross_sale_price=f(b), cost=f(c), net_sale=f(s),
        source_reported_profit=f(D(profit)), arithmetic_profit=f(s-c), observed_roi=f((s-c)/c), net_exit_threshold=f(s/n),
        hindsight_sale_minus_hold_per_contract=f(s/n), entry_stress_cost=f(stress_cost),
        entry_stress_roi=f((s-stress_cost)/stress_cost), exit_stress_bid=f(stress_b),
        exit_stress_proxy_net=f(stress_sale), exit_stress_proxy_roi=f((stress_sale-c)/c)))
result={'source':str(source.relative_to(ROOT)), 'source_sha256':hashlib.sha256(raw).hexdigest(),
 'prereg_commit':prereg,'positions':results,
 'portfolio':{'contracts':f(sum(D(str(v['contracts'])) for v in results)),
 'entry_cost':f(sum(D(str(v['cost'])) for v in results)),
 'net_sale':f(sum(D(str(v['net_sale'])) for v in results)),
 'arithmetic_profit':f(sum(D(str(v['arithmetic_profit'])) for v in results)),
 'reported_profit':f(sum(D(str(v['source_reported_profit'])) for v in results)),
 'source_reported_total_net_sale':56.66, 'source_reported_total_profit':35.94,
 'hold_proceeds':0,'independent_slate_clusters':1},
 'economic_generalization_tests_planned':2,'economic_generalization_tests_run':0,
 'forward_sample':0,'historical_survivor_finality_verified':False}
(OUT/'results.json').write_text(json.dumps(result,indent=2)+'\n')
# Read and inventory every requested top-level prior report, without traversing sealed data.
paths = sorted((ROOT/'research/codex_buckwild_2026-11-17').glob('round_*/REPORT.md'))
context = [ROOT/'BLAINE_STANDING_ORDERS.md', ROOT/'research/self_loop/BLAINE.md', ROOT/'research/COACH_LOG.md',ROOT/'research/grok_work/2026-11-16_overnight.md', ROOT/'research/NEGATIVE_RESULTS.md',ROOT/'research/MODEL_VS_MARKET.md',ROOT/'research/codex_buckwild_2026-11-17/NEXT_FOCUS.md',ROOT/'research/codex_buckwild_2026-11-17/COACH_AS_BLAINE.md',ROOT/'research/codex_buckwild_2026-11-17/FEATURE_LOG.md',ROOT/'research/codex_buckwild_2026-11-17/IDEAS_BANK.md',ROOT/'research/codex_buckwild_2026-11-17/lanes/nba_cashout/MISSION.md',ROOT/'research/codex_buckwild_2026-11-17/lanes/nba_cashout/round_135/REPORT.md',source]
inv=[]
for p in paths+context:
    b=p.read_bytes(); inv.append({'path':str(p.relative_to(ROOT)),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
(OUT/'prior_reports_inventory.json').write_text(json.dumps({'top_level_reports':len(paths),'entries':inv},indent=2)+'\n')
print(json.dumps(result,indent=2)); print('top_level_reports_read:',len(paths))
