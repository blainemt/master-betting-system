"""Read-only real-line model/clue diagnostics and global BH correction.
Run after pulls: MB_DATA_DIR=... python3 -m odds_hist.report
Each sport uses its own subprocess because legacy model pickles use local modules.
"""
import argparse
import json
import math
import os
import sqlite3
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from .eval import SPORTS, STATS, ROOT, contracts, calibration, paper, write_report, norm
from .pull import data_dir


def bh(pvalues):
    """Benjamini-Hochberg adjusted q values in input order."""
    if not pvalues:return []
    order=sorted(range(len(pvalues)),key=pvalues.__getitem__)
    q=[1.]*len(pvalues);running=1.
    for rank in range(len(order),0,-1):
        i=order[rank-1];running=min(running,pvalues[i]*len(order)/rank);q[i]=running
    return q


def comparison(rows, candidate='model_p', reference='market_p'):
    """One-sided paired date-cluster t-test on logloss improvements.
    Clusters rather than player/contracts are the inferential unit.
    """
    import numpy as np
    from scipy.stats import ttest_1samp
    daily=defaultdict(list)
    for r in rows:
        if r.get(candidate) is None or r.get(reference) is None:continue
        y=r['y'];p=min(1-1e-9,max(1e-9,r[candidate]));b=min(1-1e-9,max(1e-9,r[reference]))
        daily[r['date']].append(-math.log(b if y else 1-b)+math.log(p if y else 1-p))
    v=np.array([np.mean(x) for x in daily.values()])
    if len(v)<10 or np.std(v)<1e-12:return dict(clusters=len(v),n=sum(map(len,daily.values())),lift=float(np.mean(v)) if len(v) else None,p_value=1.,ci95=None)
    test=ttest_1samp(v,0,alternative='greater')
    from scipy.stats import t
    h=float(t.ppf(.975,len(v)-1)*np.std(v,ddof=1)/np.sqrt(len(v)))
    return dict(clusters=len(v),n=sum(map(len,daily.values())),lift=float(np.mean(v)),p_value=float(test.pvalue),ci95=[float(np.mean(v)-h),float(np.mean(v)+h)])


def summarize(rows,modal,market):
    r=[x for x in rows if x['market']==market]
    models=[x for x in r if x.get('model_p') is not None]
    m=[x for x in modal if x['market']==market and x.get('model_p') is not None]
    oos=[x for x in m if x.get('oos')]
    edge_buckets={}
    for lo,hi in [(0,.025),(.025,.05),(.05,.1),(.1,.2),(.2,1.01)]:
        z=[x for x in oos if lo<=abs(x['model_p']-x['market_p'])<hi]
        edge_buckets[str(lo)+'..'+str(hi)]=paper(z)
    return dict(market=calibration(r),model=calibration(models,'model_p'),model_matched_market=calibration(models),paper=paper(m),edge5=paper(m,.05),post_selection_temporal=dict(market=calibration(oos),model=calibration(oos,'model_p'),paper=paper(oos),edge5=paper(oos,.05),edge_buckets=edge_buckets,paired_loss=comparison(oos)),by_season={s:dict(market=calibration([x for x in r if season(x['date'])==s]),paper=paper([x for x in m if season(x['date'])==s])) for s in sorted({season(x['date']) for x in r})})


def season(day):
    # Calendar buckets are explicit in output; full market scope crosses sports.
    return str(int(day[:4])-(int(day[5:7])<7))


def worker(sport):
    from .models import forecast
    root=data_dir();db=sqlite3.connect(root/'odds_hist.db');lg=SPORTS[sport]
    rows,modal,coverage=contracts(db,root,sport,list(STATS[lg]))
    diagnostics=forecast(lg,rows,clues=True)
    tests=[]
    # All tests and all signs count in the common BH family, not only winners.
    for market in STATS[lg]:
        base=[r for r in modal if r['market']==market and r.get('oos') and r.get('model_p') is not None]
        if not base:continue
        tests.append(dict(sport=lg,market=market,name='production family vs closing market',kind='model',**comparison(base)))
        for clue in sorted({c for r in base for c in r.get('clues',{})}):
            z=[dict(r,clue_p=r['clues'][clue]) for r in base if clue in r.get('clues',{})]
            ref='angle_control' if clue.startswith('angle:') else 'model_p'
            test=comparison(z,'clue_p',ref)
            market_test=comparison(z,'clue_p','market_p')
            tests.append(dict(sport=lg,market=market,name=clue,kind='clue_incremental',reference=ref,**test))
            tests.append(dict(sport=lg,market=market,name=clue+' vs closing market',kind='clue_vs_market',**market_test))
    result=dict(sport=sport,coverage=coverage,models=diagnostics,markets={mk:summarize(rows,modal,mk) for mk in STATS[lg] if any(r['market']==mk for r in rows)},tests=tests,untestable=['historical late injury/vacated usage: no verified publication timestamps','confirmed starting goalie/backup: no pregame confirmation timestamps','line movement: only one requested snapshot','referee assignments: no historical announcement timestamp','routes/air-yard trend beyond frozen feature registry: not added after OOS'])
    folder=root/'iteration';folder.mkdir(parents=True,exist_ok=True)
    (folder/('odds_hist_eval_'+lg+'.json')).write_text(json.dumps(result,indent=2,allow_nan=False))


def ledger_summary(db):
    db.row_factory=sqlite3.Row
    rows=[dict(r) for r in db.execute('SELECT * FROM ledger ORDER BY id')]
    out={}
    for sport,lg in SPORTS.items():
        r=[x for x in rows if '/'+sport+'/' in x['endpoint']]
        listings=[x for x in r if '/odds?' not in x['endpoint']]
        odds=[x for x in r if '/odds?' in x['endpoint']]
        out[lg]=dict(spent=sum(x['cost'] for x in r),listing_credits=sum(x['cost'] for x in listings),listing_calls=len(listings),odds_credits=sum(x['cost'] for x in odds),odds_calls=len(odds),observed_odds_costs=sorted(set(x['cost'] for x in odds)),failed_calls=[dict(endpoint=x['endpoint'],status=x['status'],cost=x['cost']) for x in r if x['status']!=200])
    return dict(sports=out,total_spent=sum(x['cost'] for x in rows),remaining=rows[-1]['remaining'] if rows else None,last_header_at=rows[-1]['ts'] if rows else None)


def main():
    p=argparse.ArgumentParser();p.add_argument('--worker',choices=list(SPORTS));p.add_argument('--reuse-workers',action='store_true');args=p.parse_args()
    if args.worker:return worker(args.worker)
    root=data_dir();folder=root/'iteration';logs=root/'logs/odds_hist';logs.mkdir(parents=True,exist_ok=True)
    sports={}
    for sport,lg in SPORTS.items():
        if not args.reuse_workers:
            print('Evaluating',lg,flush=True)
            env=dict(os.environ,OPENBLAS_NUM_THREADS='2',OMP_NUM_THREADS='2')
            with (logs/('eval_'+lg+'.log')).open('w') as log:
                subprocess.run([sys.executable,'-m','odds_hist.report','--worker',sport],env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
        sports[lg]=json.loads((folder/('odds_hist_eval_'+lg+'.json')).read_text())
    tests=[r for d in sports.values() for r in d['tests']]
    for r,q in zip(tests,bh([r['p_value'] for r in tests])):
        r['q_value']=q;r['bh_pass_05']=q<=.05 and (r['lift'] or 0)>0;r['bh_pass_10']=q<=.1 and (r['lift'] or 0)>0
    with sqlite3.connect(root/'odds_hist.db') as db:ledger=ledger_summary(db)
    result=dict(ledger=ledger,sports=sports,fdr=dict(method='Benjamini-Hochberg globally across model vs market, every clue incremental, and clue vs market tests; one-sided paired date-cluster logloss, temporal post-selection seasons only. All attempted testable signs retained.',tests=len(tests),q_threshold=.05,winners=[r for r in tests if r['bh_pass_05']],closing_market_winners=[r for r in tests if r['bh_pass_05'] and r['kind'] in ('model','clue_vs_market')],all_tests=tests),caveat='Historical refits are prior-only but families/specifications and final seasons were previously examined. These are retrospective OOS diagnostics, not fresh blind tests or shipping authorization.')
    write_report(root,'odds_hist_report',result)
    # A compact human report accompanies the complete machine-readable diagnostics.
    md=['# Historical prop-line report','',f"Credits: {ledger['total_spent']:,} spent; {ledger['remaining']:,} remaining (last header {ledger['last_header_at']}).",'', '| Sport | Market | Games | Book rows | Match rate | Market Brier | Model Brier | OOS paper ROI | OOS edge >=5pp ROI |','|---|---|---:|---:|---:|---:|---:|---:|---:|']
    def fmt(v,percent=False):return 'n/a' if v is None else (f'{v:.1%}' if percent else f'{v:.4f}')
    with sqlite3.connect(root/'odds_hist.db') as db:
        for lg,s in sports.items():
            for mk,m in s['markets'].items():
                counts=db.execute('SELECT COUNT(DISTINCT event_id),COUNT(*) FROM prop_lines WHERE sport=? AND market=?',(s['sport'],mk)).fetchone()
                o=m['post_selection_temporal'];md.append(f"| {lg} | {mk} | {counts[0]} | {counts[1]} | {fmt(s['coverage']['markets'][mk]['match_rate'],True)} | {fmt(m['market'].get('brier'))} | {fmt(m['model'].get('brier'))} | {fmt(o['paper']['roi'],True)} | {fmt(o['edge5']['roi'],True)} |")
    md+=['',f"Global FDR: {len(result['fdr']['winners'])} of {len(tests)} tests passed q <= .05; {len(result['fdr']['closing_market_winners'])} passed against the closing-market benchmark.",'']
    for r in result['fdr']['winners']:md.append(f"- {r['sport']} {r['market']}: {r['name']} ({r['kind']}); logloss lift {r['lift']:.5f}, q={r['q_value']:.4g}, n={r['n']}, date clusters={r['clusters']}.")
    if not result['fdr']['winners']:md.append('No model or tested clue beat its comparator after global FDR correction.')
    for lg,s in sports.items():
        c=s['coverage'];md+=['',f"{lg.upper()}: {c['games']} games; {c['raw_rows']} valid book rows; {c['excluded_unsafe_rows']} late rows excluded from {c['excluded_unsafe_events']} events (valid earlier repairs can retain those events); {c['matched']} non-push matched contracts; {c['pushes']} pushes; {len(c['unmatched'])} unmatched contracts / {len({norm(x['player']) for x in c['unmatched']})} unique names. Books: "+', '.join(f"{k} ({v['rows']} rows/{v['games']} games)" for k,v in c['books'].items())+'.']
    # Reuse detailed methodological caveats without embedding the large JSON in Markdown.
    generic=(folder/'odds_hist_report.md').read_text().split('```json')[0].split('\n\n',1)[1]
    md+=['',generic,'See odds_hist_report.json for calibration bins, edge buckets, Wilson CIs, consensus and quoted-price ROI, all FDR tests, coverage and unmatched contracts.']
    (folder/'odds_hist_report.md').write_text('\n'.join(md)+'\n')
    print(json.dumps(dict(ledger=ledger,tests=len(tests),winners=result['fdr']['winners']),indent=2))


if __name__=='__main__':main()
