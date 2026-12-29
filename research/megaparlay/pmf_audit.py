"""Audit the probability definition behind the 85% -> 71% pooled transform.

Saved PMFs are never regenerated historically. Both the native contract and
the forecast must exist before start. This evaluates marginals, not historical
entry prices at the later of those two clocks.
"""
import argparse
from collections import Counter, defaultdict
import math
from pathlib import Path
import sys
import numpy as np

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from research.megaparlay.common import ROOT, HERE, digest, key, read, stamp, write
from research.megaparlay.calibrate import summary, game_units


def run(source,out):
    rows=read(Path(source)/'rows.json.gz');out=Path(out);matched=[];excluded=Counter();preds={};hashes={}
    cfg=read(ROOT/'research/codex_nov4_mega/model_inputs.json')['data/iteration/cal_blend_v1.json']
    for r in rows:
        if r['sport']!='nba' or r['selection']!='over':continue
        day=r['day'];p=ROOT/f'data/predictions/nba_{day}.json'
        if day not in preds:
            preds[day]=read(p) if p.exists() else {}
            if p.exists():hashes[str(p.relative_to(ROOT))]=digest(p)
        d=preds[day]
        if not stamp(d.get('generated')) or stamp(d['generated'])>=stamp(r['start']):
            excluded['forecast_not_saved_before_start']+=1;continue
        pl=next((p for p in d.get('players',{}).values() if key(p['display'])==key(r['player'])),None)
        market=r['market'].removeprefix('PROP:');m=(pl or {}).get('markets',{}).get(market)
        if not m or r.get('line') is None or not m.get('pmf'):
            excluded['no_exact_saved_player_stat_pmf']+=1;continue
        if str(pl['event_id'])!=str(r['event_id']) or m.get('features_asof',day)>=day or (m.get('training_cutoff') or '1900')>=day:
            excluded['event_or_training_scope_mismatch']+=1;continue
        raw=max(0.,min(1.,1-sum(m['pmf'][:max(0,math.floor(r['line'])+1)])))
        a,b=cfg['platt']['over|nba'];q=min(1-1e-6,max(1e-6,raw));cal=1/(1+math.exp(-(a+b*math.log(q/(1-q)))))
        matched.append(dict(r,saved_pmf_p=raw,legacy_transform_p=cal,forecast_generated=d['generated'],
               forecast_model_version=d.get('model_version'),pmf_family=m.get('family'),
               log_p_minus_pmf=r['p']-raw,model_mean=m.get('mean')))
    a,b=cfg['platt']['over|nba']
    results=dict(pooled_map=dict(intercept=a,slope=b,
             raw85_transformed=1/(1+math.exp(-(a+b*math.log(.85/.15))))),
             matched=len(matched),excluded=dict(excluded),source_hashes=hashes,
             original_logged_model_versions=dict(Counter(str(r['model_version']) for r in rows)),
             logged_p_histogram={str(i):sum(i/10<=r['p']<(i+1)/10 for r in rows if r['sport']=='nba' and r['selection']=='over') for i in range(10)},
             mean_abs_logged_p_vs_saved_pmf=float(np.mean([abs(r['log_p_minus_pmf']) for r in matched])) if matched else None,
             by_window={},by_family=[],
             interpretation='Pooled coefficients were fitted to logged selected-side Model probabilities, not necessarily the exact current native-strike PMFs. A different probability definition/model version requires its own calibration.',
             limitations='This is a retrospective diagnostic on already inspected outcomes. Broad pooled maps and tiny exact tail samples do not establish a 90%+ current-model subset or priced edge.')
    for window,lo,hi in [('earlier','2026-10-21','2026-10-30'),('later','2026-10-31','2026-11-04')]:
        rr=[r for r in matched if lo<=r['day']<=hi]
        results['by_window'][window]={}
        for name,rs in [('all',rr),('saved_pmf85',[r for r in rr if r['saved_pmf_p']>=.85]),
               ('saved_pmf85_90',[r for r in rr if .85<=r['saved_pmf_p']<.90]),
               ('logged85',[r for r in rr if r['p']>=.85]),
               ('low_rung_rebounds',[r for r in rr if r['market']=='PROP:player_rebounds' and r['line']<=3.5 and r['saved_pmf_p']>=.90])]:
            results['by_window'][window][name]=dict(raw_pmf=summary(rs,'saved_pmf_p'),
                   pooled_transform=summary(rs,'legacy_transform_p'),game_units=summary(game_units(rs),'saved_pmf_p'))
    for family in sorted({r['market'] for r in matched}):
        rr=[r for r in matched if r['market']==family and r['day']>='2026-10-31' and r['saved_pmf_p']>=.85]
        results['by_family'].append(dict(market=family,**summary(rr,'saved_pmf_p'),game_units=summary(game_units(rr),'saved_pmf_p')))
    write(out/'matched.json.gz',matched);write(out/'results.json',results)
    print({k:v for k,v in results.items() if k not in ('source_hashes','by_window','by_family')},flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--calibration',required=True);ap.add_argument('--out',required=True)
    a=ap.parse_args();run(a.calibration,a.out)
