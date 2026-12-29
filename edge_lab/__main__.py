"""Run: MB_DATA_DIR=/workspace/master-betting/data python3 -m edge_lab.

Caches under research/edge_lab/cache, never mutates shared data. Delete a cache
explicitly to rebuild; manifest fingerprints source DB and preregistration.
"""
import hashlib
import json
import os
import pickle
import sqlite3
from collections import defaultdict
from pathlib import Path
from statistics import median
import numpy as np
from odds_hist.eval import contracts, SPORTS, STATS, decimal, devig
from .context import context, season
from .stats import profit, clustered, bh, earlier

OUT = Path(__file__).resolve().parents[1]/'research/edge_lab'
ROOT = Path(os.environ.get('MB_DATA_DIR','/workspace/master-betting/data'))
DESCRIPTIONS = {
    'A1':'Distribution shape by fixed line bucket', 'A2':'Prior-season empirical skew',
    'A3':'Low-minute NBA bigs', 'B1':'Favorite-longshot price asymmetry',
    'C1':'Star unders in strength-proxy blowouts', 'D1':'Rest and cross-zone travel',
    'E1':'Salient line anchors and neighbors', 'F1':'Last-game extreme reversal',
    'F3':'Last-three extreme reversal', 'G1':'Walk-forward own-book calibration bias',
    'O1':'Early-season sticky priors', 'O2':'Late-season rotation uncertainty',
    'O3':'Prior-line prominence proxy', 'O4':'Within-player scoring composition'}



def panel():
    cache = OUT/'cache'; cache.mkdir(exist_ok=True)
    source = ROOT/'odds_hist.db'
    fingerprint = hashlib.sha256((str(source.stat().st_size)+str(source.stat().st_mtime_ns)+(OUT/'HYPOTHESES.md').read_text()+Path(__file__).read_text()+Path(__file__).with_name('context.py').read_text()).encode()).hexdigest()
    cp = cache/(fingerprint+'.pickle')
    if cp.exists():
        print('Loading cached panel', flush=True)
        return pickle.loads(cp.read_bytes())
    db = sqlite3.connect(f'file:{source}?mode=ro',uri=True)
    allrows = []; coverage = {}
    for sport, lg in SPORTS.items():
        print('Matching',lg,flush=True)
        _, rows, cov = contracts(db,ROOT,sport,list(STATS[lg]),include_pushes=True,include_quotes=True)
        coverage[lg] = {k:v for k,v in cov.items() if k!='unmatched'}
        print('Pregame features',lg,len(rows),flush=True)
        features = context(ROOT,lg)
        for r in rows:
            r['lg']=lg; r['season']=season(r['date'],lg)
            r.update(features.get((r['gid'],r['pid'],r['market']),{}))
        allrows.extend(rows)
    db.close()
    # Prior-season line prominence, minimum ten observations, across player means.
    grouped = defaultdict(list)
    for r in allrows: grouped[r['lg'],r['market']].append(r)
    for rows in grouped.values():
        for year in sorted({r['season'] for r in rows}):
            prior = defaultdict(list)
            for r in rows:
                if earlier(r['season'],year): prior[r['pid']].append(r['line'])
            means = {p:float(np.mean(v)) for p,v in prior.items() if len(v)>=10}
            threshold = np.quantile(list(means.values()),.9) if means else float('inf')
            for r in rows:
                if r['season']==year:r['prominent']=means.get(r['pid'],-1)>=threshold
        prev = {}
        for r in sorted(rows,key=lambda x:x['date']):
            r['line_change'] = r['line']-prev[r['pid']] if r['pid'] in prev else None
            prev[r['pid']]=r['line']
    peers = {(r['event_id'],r['pid'],r['market']):r['line'] for r in allrows if r['lg']=='nba'}
    for r in allrows:
        pt = peers.get((r['event_id'],r['pid'],'player_points'),0)
        th = peers.get((r['event_id'],r['pid'],'player_threes'))
        r['composition'] = 3*th/pt if pt>0 and th is not None else None
    result = allrows,coverage
    cp.write_bytes(pickle.dumps(result)); (cache/'manifest.json').write_text(json.dumps(dict(fingerprint=fingerprint,source=str(source),read_only=True),indent=2))
    return result


def bet(r,side,book=None):
    quotes = [q for q in r['quotes'] if book is None or q['book']==book]
    if not quotes:return None
    ds = [decimal(q[side+'_price']) for q in quotes]
    if any(d<=1 for d in ds):return None
    push = r['actual']==r['line']; over=side=='over'
    prob = np.mean([devig(q['over_price'],q['under_price']) for q in quotes])
    return dict(event_id=r['event_id'],season=r['season'],best=profit(r['actual'],r['line'],side,max(ds)),
        median=profit(r['actual'],r['line'],side,median(ds)),push=push,
        hit=None if push else int(bool(r['y'])==over), implied=float(prob if over else 1-prob),
        effect=None if push else float(int(bool(r['y'])==over)-(prob if over else 1-prob)),
        line_change=r.get('line_change'))


def summarize(bets):
    events=[b['event_id'] for b in bets]
    best=clustered([b['best'] for b in bets],events)
    med=clustered([b['median'] for b in bets],events)
    effects=[b['effect'] for b in bets if b['effect'] is not None]
    return dict(n=len(bets),games=len(set(events)),pushes=sum(b['push'] for b in bets),effect=float(np.mean(effects)) if effects else None,
        hit_rate=float(np.mean([b['hit'] for b in bets if not b['push']])) if effects else None, implied=float(np.mean([b['implied'] for b in bets if not b['push']])) if effects else None,
        roi=best['roi'],ci=best['ci'],median_roi=med['roi'],median_ci=med['ci'],p=best['p'],p_two=best['p_two'])


def tests(rows):
    by=defaultdict(list)
    for r in rows:by[r['lg'],r['market']].append(r)
    for (lg,mk), rs in sorted(by.items()):
        def test(id,variant,side,pred,book=None):
            bs=[bet(r,side,book) for r in rs if pred(r)]
            return dict(id=id,variant=variant,market=lg+':'+mk,side=side,book=book,bets=[b for b in bs if b is not None])
        yards=lg=='nfl' and mk.endswith('_yds')
        buckets = [(str(lo)+'-'+str(hi),lambda r,lo=lo,hi=hi:lo<=r['line']<hi) for lo,hi in [(0,25),(25,50),(50,75),(75,100),(100,float('inf'))]] if yards else [
            (str(v),lambda r,v=v:r['line']==v) for v in (.5,1.5,2.5)] + [
            ('other-half-low',lambda r:r['line']%1==.5 and r['line']<10 and r['line'] not in (.5,1.5,2.5)),
            ('other-half-high',lambda r:r['line']%1==.5 and r['line']>=10),
            ('integer',lambda r:r['line']%1==0),('fractional',lambda r:r['line']%1 not in (0,.5))]
        for name,pred in buckets:
            for frac in (['half','other'] if yards else ['any']):
                for side in ('over','under'):
                    yield test('A1',name+':'+frac,side,lambda r:pred(r) and (frac=='any' or (r['line']%1==.5)==(frac=='half')))
        yield test('A2','prior-skew','under',lambda r:r.get('skew',False) and r['line']>=r['prior_median'])
        if lg=='nba' and mk in ('player_points','player_rebounds'):
            yield test('A3','low-role-big','under',lambda r:r.get('low_role',False))
        for side in ('over','under'):
            for name,lo,hi in [('heavy',1,1+100/150),('medium',1+100/150,1+100/130),('light',1+100/130,2),('plus',2,float('inf'))]:
                yield test('B1',name,side,lambda r,lo=lo,hi=hi:(lo<median([decimal(q[side+'_price']) for q in r['quotes']])<hi if hi==2 else lo<median([decimal(q[side+'_price']) for q in r['quotes']])<=hi if hi<2 else lo<=median([decimal(q[side+'_price']) for q in r['quotes']])<hi))
        if lg=='nba':yield test('C1','strength-proxy','under',lambda r:r.get('star',False) and r.get('blowout',False))
        if lg in ('nba','nhl'):
            for variant in ('b2b','three4','travel'):
                yield test('D1',variant,'under',lambda r:r.get(variant,False))
        anchors = [19.5,24.5,29.5] if lg=='nba' and mk=='player_points' else [49.5,99.5] if yards else [2.5,3.5] if lg=='nhl' and mk=='player_shots_on_goal' else []
        if anchors:
            for variant in ('salient','neighbor'):
                for side in ('over','under'):
                    yield test('E1',variant,side,lambda r:r['line'] in (anchors if variant=='salient' else {x+d for x in anchors for d in (-1,1)}))
        for id,suffix in [('F1',''),('F3','3')]:
            for direction,side in [('hot','under'),('cold','over')]:
                yield test(id,direction,side,lambda r:r.get(direction+suffix,False))
        books=sorted({q['book'] for r in rs for q in r['quotes']})
        for book in books:
            for side in ('over','under'):
                eligible=set()
                for year in sorted({r['season'] for r in rs}):
                    train=[bet(r,side,book) for r in rs if earlier(r['season'],year)]
                    effects=[b['effect'] for b in train if b and b['effect'] is not None]
                    if len(effects)>=100 and np.mean(effects)>=.03:eligible.add(year)
                yield test('G1',book,side,lambda r:r['season'] in eligible,book)
        yield test('O1','early-calendar','under',lambda r: r['date'][5:7]==('09' if lg=='nfl' else '10') and int(r['date'][8:10])<=30)
        yield test('O2','late-calendar','under',lambda r:r['date'][5:7]==('01' if lg=='nfl' else '04'))
        yield test('O3','prior-line-prominence','under',lambda r:r.get('prominent',False))
        if lg=='nba' and mk in ('player_points','player_threes'):
            yield test('O4','composition','under',lambda r:r['composition'] is not None and (r['composition']>=.5 if mk=='player_points' else r['composition']<=.15))


def main():
    rows, coverage=panel(); results=[]
    # Cache each result independently, making long bootstrap runs resumable.
    fingerprint=json.loads((OUT/'cache/manifest.json').read_text())['fingerprint']
    for i,t in enumerate(tests(rows)):
        key=hashlib.sha256((fingerprint+json.dumps({k:v for k,v in t.items() if k!='bets'},sort_keys=True)+Path(__file__).with_name('stats.py').read_text()).encode()).hexdigest()
        cp=OUT/'cache'/('test-'+key+'.json')
        if cp.exists(): result=json.loads(cp.read_text())
        else:
            bets=t.pop('bets'); result=dict(t,**summarize(bets))
            result['oos']=summarize([b for b in bets if b['season']>=2025])
            result['seasons']={str(y):summarize([b for b in bets if b['season']==y]) for y in sorted({b['season'] for b in bets})}
            changes=[b['line_change'] for b in bets if b['line_change'] is not None]
            result['mean_line_change']=float(np.mean(changes)) if changes else None
            cp.write_text(json.dumps(result,allow_nan=False))
        results.append(result)
        if i%20==0:print('Completed tests',i,flush=True)
    qs=bh([r['p'] for r in results]); qtwos=bh([r['p_two'] for r in results])
    for r,q,qt in zip(results,qs,qtwos):
        r['q']=q;r['q_two']=qt
        r['description']=DESCRIPTIONS[r['id']]
        powered=r['n']>=100 and r['games']>=30 and r['oos']['n']>=100 and r['oos']['games']>=30
        r['verdict']='SURVIVES' if powered and q<=.1 and r['oos']['roi']>0 and r['oos']['ci'][0]>0 else 'rejected' if powered else 'underpowered'
        r['kept']=r['verdict']=='SURVIVES'
    out=dict(protocol='HYPOTHESES.md',bootstrap_reps=9999,coverage=coverage,tests=results,
        line_frequencies={lg+':'+mk:{str(v):sum(r['line']==v for r in rows if r['lg']==lg and r['market']==mk) for v in sorted({r['line'] for r in rows if r['lg']==lg and r['market']==mk})} for lg,mk in sorted({(r['lg'],r['market']) for r in rows})})
    (OUT/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False))
    write(out)
    print('DONE',len(results),'tests;',sum(r['kept'] for r in results),'survivors',flush=True)


def pct(v):return '—' if v is None else f'{100*v:.2f}%'
def interval(ci):return '['+', '.join(pct(x) for x in ci)+']'
def strongest(out):
    eligible=[r for r in out['tests'] if r['n']>=100 and r['games']>=30]
    if not eligible:return 'No population has 100 bets and 30 games.'
    r=min(eligible,key=lambda r:r['p'])
    return (f"Strongest raw result (selected descriptively across the whole family): {r['id']} {r['market']} {r['variant']} {r['side']}; "
        f"best ROI {pct(r['roi'])} {interval(r['ci'])}, median {pct(r['median_roi'])}; "
        f"2025+ {pct(r['oos']['roi'])} {interval(r['oos']['ci'])}; p={r['p']:.4g}, global q={r['q']:.4g}. Verdict: {r['verdict']}.")


def write(out):
    lines=['# Edge Lab results','',f"{len(out['tests'])} registered hypothesis × market × side/variant tests; global BH q=.10. " + str(sum(r['kept'] for r in out['tests']))+' survivors.','',
        'One unit per modal player/game/market contract. Best and median actual same-strike decimal prices; vig retained. G1 uses only the named book for both columns. Push refunds included. All inference clusters entire event_id games (9,999 bootstrap draws, seed 21021). Two-sided p and BH q, per-season statistics, pushes, coverage, line frequencies and recency line changes are in results.json. No price is an assumed -110 payout.', '',
        'Clean OOS denotes season-start 2025+, with only earlier seasons used for fitting; these seasons were previously examined elsewhere and are not fresh blind validation. Structural tests use all seasons. Blowout uses expanding prior-results differential, not a bookmaker spread. Cached outcome histories are reconstructed and not vintage-verified publication archives. Schedule travel uses static venue zones; DST differences and international venues are not modeled. DNPs and ambiguous/missing boxes abstain. The optional helper preserves pushes; source coverage counts pushes in matched as well as its separate push field for this invocation.', '',
        '| ID / variant / side | Market | N / games | Hit−implied | Best ROI [95% CI] | Median ROI [95% CI] | 2025+ ROI [95% CI] | p / q | Verdict |','|---|---|---:|---:|---|---|---|---|---|']
    for r in out['tests']:
        lines.append(f"| {r['id']} {r['variant']} {r['side']} | {r['market']} | {r['n']}/{r['games']} | {pct(r['effect'])} | {pct(r['roi'])} {interval(r['ci'])} | {pct(r['median_roi'])} {interval(r['median_ci'])} | {pct(r['oos']['roi'])} {interval(r['oos']['ci'])} | {r['p']:.4g}/{r['q']:.4g} | {r['verdict']} |")
    lines[4:4] = [
        f"{sum(r['verdict']=='rejected' for r in out['tests'])} rejected and {sum(r['verdict']=='underpowered' for r in out['tests'])} underpowered. No live tags or probability changes.", '',
        f"Two-sided net-ROI BH rejects zero for {sum(r['q_two']<=.1 for r in out['tests'])} tests; all are negative ROI. This tests net returns after vig, so a significant loss is not evidence of exploitable mispricing in the opposite direction. Both sides were independently registered where applicable.", '',
        strongest(out), '']
    (OUT/'RESULTS.md').write_text('\n'.join(lines)+'\n')
    neg=OUT.parent/'NEGATIVE_RESULTS.md'; text=neg.read_text(); marker='\n## Edge Lab — 2026-10-21\n'
    if marker in text:text=text.split(marker)[0]
    text+=marker+'\nRegistered closing-price tests; event-cluster inference, global BH. Full definitions and per-season evidence: [edge_lab/RESULTS.md](edge_lab/RESULTS.md).\n\n| ID / variant / side | Market | N / games | Best ROI | 2025+ ROI | p / q | Verdict |\n|---|---|---:|---:|---:|---|---|\n'
    for r in out['tests']:
        if not r['kept']:text+=f"| {r['id']} {r['variant']} {r['side']} | {r['market']} | {r['n']}/{r['games']} | {pct(r['roi'])} | {pct(r['oos']['roi'])} | {r['p']:.4g}/{r['q']:.4g} | {r['verdict']} |\n"
    neg.write_text(text)

if __name__=='__main__':main()
