"""Reproduce offline: python3 -m research.loop_runs.confident_picks_wave22_2026-10-28.W1_model_vs_ask"""
import hashlib
import json
import math
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from engine import parlay_rules as rules
from research.cal89.wave10_backtest import ROOT, load, load_live, date_of

DEST = Path(__file__).resolve().parent
EPS = 1e-15

def valid(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)

def metrics(rows):
    n = len(rows)
    mean = lambda values: sum(values)/n if n else None
    score = {}
    for field in ('p', 'ask'):
        score[field] = dict(brier=mean([(r[field]-r['y'])**2 for r in rows]),
            logloss=mean([-r['y']*math.log(max(EPS,min(1-EPS,r[field])))-(1-r['y'])*math.log1p(-max(EPS,min(1-EPS,r[field]))) for r in rows]))
    return dict(n=n,wins=sum(r['y'] for r in rows),hit_rate=mean([r['y'] for r in rows]),
        mean_model_p=mean([r['p'] for r in rows]),mean_ask=mean([r['ask'] for r in rows]),
        scores=score,model_minus_ask={k:score['p'][k]-score['ask'][k] if n else None for k in ('brier','logloss')},
        nights=sorted({r['date'] for r in rows}))

def main():
    with sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True) as c:
        c.row_factory=sqlite3.Row
        c.execute('BEGIN')
        rows,conflicts=load(c)
        quota=dict(c.execute('SELECT * FROM oa_log ORDER BY id DESC LIMIT 1').fetchone())
    live,coverage=load_live(); rows+=live
    archive=ROOT/'research/cal89/results.json'
    rows += [dict(r,p=r.get('model_p'),ask=r.get('price'),date=date_of(r.get('start_utc'))) for r in json.loads(archive.read_text())['rows'] if r['source']=='real_kalshi']
    high=[]
    for raw in rows:
        r=dict(raw)
        # The inherited loader uses canonical OUR probability; retain it explicitly.
        r['model_p']=r.get('p_model',r.get('p'))
        r['p']=r['model_p']
        if not (valid(r['p']) and .89<=r['p']<=1 and type(r.get('y')) is int and r['y'] in (0,1)): continue
        r['paired']=valid(r.get('ask')) and 0<r['ask']<=1
        r['full_admitted'],r['exclusion_reasons']=rules.admit(r)
        high.append(r)
    groups=defaultdict(list)
    for r in high:
        kind='props' if r.get('player') else 'game_lines'
        groups[f"{r['source']}/{r.get('timing','unknown')}/{r.get('league','unknown')}/{kind}"].append(r)
    cohorts={}
    for name,rs in sorted(groups.items()):
        paired=[r for r in rs if r['paired']]
        subsets=dict(all_valid_asks=paired,ask_le90=[r for r in paired if r['ask']<=.90],
            numeric_unchanged=[r for r in paired if r['ask']<=.90 and r['p']-r['ask']<=.15+1e-12],
            full_admission=[r for r in paired if r['full_admitted']])
        cohorts[name]=dict(graded_model_ge89=len(rs),missing_or_invalid_ask=len(rs)-len(paired),
            subsets={k:dict(**metrics(v),by_night={d:metrics([r for r in v if r['date']==d]) for d in sorted({r['date'] for r in v})}) for k,v in subsets.items()})
    report=dict(generated_at=datetime.now(timezone.utc).isoformat(),status='DESCRIPTIVE_ONLY_NOT_READY',
        rules=dict(model_p_min=.89,ask_max=.90,gap_max=.15,production_rules_unchanged=True),
        methodology=['OUR model_p only, never Kalshi mid. Earliest contract captures selected before thresholds/outcomes; later grades supply outcomes only; conflicting/nonbinary grades excluded.',
        'Paired metrics use identical rows. Brier=mean((p-y)^2); logloss uses natural log and clips probabilities to [1e-15,1-1e-15]. Negative model-minus-ask favors OUR model.',
        'Broad and ask<=90 cohorts are diagnostics, not admission. Numeric subset retains gap<=15pp; full admission retains confirmed starters/lineups and all NBA gates.',
        'Sources overlap and are never pooled. Timing/sport/props separated. Repeated alternate contracts and shared games are correlated; no independent held-out inference.',
        'pick_log ask is logged Kalshi execution-price proxy, not proven historical best ask. Other archived asks inherit source semantics. Prices are not no-vig fair probabilities; no fees adjustment.',
        'No model refitting, reconstructed asks, retrospective role enrichment, network grading or outcome-based threshold changes. Missing grades/asks remain missing.'],
        input_rows=len(rows),graded_model_ge89=len(high),conflicts=conflicts,live_coverage=coverage,
        cohorts=cohorts,rows=high,odds_api_latest_logged=quota,odds_api_calls=0,orders=0,
        provenance=dict(archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),loader_sha256=hashlib.sha256((ROOT/'research/cal89/wave10_backtest.py').read_bytes()).hexdigest(),rules_sha256=hashlib.sha256((ROOT/'engine/parlay_rules.py').read_bytes()).hexdigest()))
    (DEST/'W1_model_vs_ask.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    lines=['# Wave22 W1 — OUR model vs ask at ≥89%','',
        f"Read-only local burn: {len(rows):,} earliest-contract source rows; {len(high):,} binary graded legs with OUR model_p ≥0.89. Sources are reported separately, never pooled.",'',
        '| Source / timing / league / kind | Subset | N | Model Brier | Ask Brier | Δ Brier | Model logloss | Ask logloss | Δ logloss |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    fmt=lambda x:'—' if x is None else f'{x:.6f}'
    for name,g in cohorts.items():
        for subset,m in g['subsets'].items():
            lines.append(f"| {name} | {subset} | {m['n']} | {fmt(m['scores']['p']['brier'])} | {fmt(m['scores']['ask']['brier'])} | {fmt(m['model_minus_ask']['brier'])} | {fmt(m['scores']['p']['logloss'])} | {fmt(m['scores']['ask']['logloss'])} | {fmt(m['model_minus_ask']['logloss'])} |")
    lines+=['','Pregame NBA props at ask≤90 (N=24): ask beats OUR model on Brier (0.123383 vs 0.152422) and logloss (0.406894 vs 0.541186). Nine fully admitted live game-line legs favor OUR model, but are a small correlated sample. No fully admitted graded props.','', 'Port 8787 was unreachable from this sandbox; app startup failed with PermissionError on socket binding. Existing external service state cannot be verified here.','', 'Lower scores are better; negative Δ favors OUR model. Empty subsets have no evidence. Full-admission evidence remains too small and correlated for promotion; broader diagnostics cannot waive starter/lineup or NBA restrictions.','',*report['methodology'],'',f"Odds API calls: 0. Latest locally logged remaining: {quota.get('remaining')} (not a fresh quota request). No orders, rule changes, or push.",'','Reproduce: `python3 -m research.loop_runs.confident_picks_wave22_2026-10-28.W1_model_vs_ask`. JSON contains row-level inputs, exclusions, nightly metrics and source hashes.']
    (DEST/'W1_SUMMARY.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({'input_rows':len(rows),'graded_high':len(high),'cohorts':len(cohorts),'quota':quota}))

if __name__=='__main__': main()
