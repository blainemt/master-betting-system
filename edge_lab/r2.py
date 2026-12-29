"""Run frozen R2: MB_DATA_DIR=... OPENBLAS_NUM_THREADS=1 python3 -m edge_lab.r2."""
import hashlib
import json
import math
import os
import pickle
import sqlite3
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
from odds_hist.eval import SPORTS,STATS,contracts,decimal,devig,norm,utc
from odds_hist.edge_search import fit_residual
from .context import season
from .stats import profit,clustered,bh,earlier
from .r2_data import load,prior
from .r2_features import features

OUT=Path(__file__).resolve().parents[1]/'research/edge_lab'
ROOT=Path(os.environ.get('MB_DATA_DIR','/workspace/master-betting/data'))
MARKETS={lg:tuple(m for m in STATS[lg] if m!='player_points_rebounds_assists') for lg in SPORTS.values()}
FAMILIES={'R-NBA':['nba'],'R-NHL':['nhl'],'R-NFL':['nfl'],'R-DVP':list(MARKETS),'R-PACE':['nba'],'R-VOL':list(MARKETS),'R-DIST':list(MARKETS),'R-BLOW':['nba'],'R-STALE':list(MARKETS),'R-ROLE':list(MARKETS),'R-RINK':['nhl'],'R-LADDER':list(MARKETS),'R-JOINT':['nba','nhl']}


def registry():
    return [dict(id=f'{f}:{lg}:{mk}:{v}',family=f,sport=lg,market=mk,variant=v,side='over' if f=='R-JOINT' else 'under' if f=='R-VOL' else 'both') for f,lgs in FAMILIES.items() for lg in lgs for mk in MARKETS[lg] for v in (('cv25','cv40') if f=='R-VOL' else ('j02','j05') if f=='R-JOINT' else ('e03','e05'))]


def price(r,side,best=False):
    quotes=sorted((decimal(q[side+'_price']),q['book']) for q in r['quotes'])
    return quotes[-1][0] if best else quotes[(len(quotes)-1)//2][0]


def settle(r,side):
    p=r['market_p'] if side=='over' else 1-r['market_p'];push=r['actual']==r['line'];hit=None if push else int((r['actual']>r['line'])==(side=='over'))
    quotes=sorted((decimal(q[side+'_price']),q['book']) for q in r['quotes'])
    return dict(event_id=r['lg']+':'+r['event_id'],season=r['season'],median=profit(r['actual'],r['line'],side,price(r,side)),best=profit(r['actual'],r['line'],side,price(r,side,True)),push=push,effect=None if push else hit-p,hit=hit,implied=p,pid=r['pid'],book=quotes[(len(quotes)-1)//2][1],side=side)


def summary(bets):
    events=[b['event_id'] for b in bets];values=[b['median'] for b in bets];s=clustered(values,events)
    guard=len(set(events))<30 or len(set(values))<2
    if guard:s['p']=1.
    effects=[b['effect'] for b in bets if b['effect'] is not None]
    concentration={key:dict(Counter(str(b[key]) for b in bets).most_common(10)) for key in ('pid','book','event_id')}
    return dict(n=len(bets),games=len(set(events)),pushes=sum(b['push'] for b in bets),effect=float(np.mean(effects)) if effects else None,median_roi=s['roi'],median_ci=s['ci'],best_roi=float(np.mean([b['best'] for b in bets])) if bets else None,p=s['p'],inference_safeguard=guard,concentration=concentration,sides=dict(Counter(b.get('side','over') for b in bets)))


def forecast(rows,family):
    predictions=[];folds=[]
    for yr in sorted({r['season'] for r in rows}):
        train=[r for r in rows if earlier(r['season'],yr) and family in r['features'] and r.get('graded',True) and r['actual']!=r['line']]
        val=[r for r in rows if r['season']==yr and family in r['features']]
        fold=dict(season=yr,train_n=len(train),train_games=len({r['event_id'] for r in train}),eligible=len(val),predicted=0)
        if len(train)>=500 and fold['train_games']>=50 and val:
            try:
                pp=fit_residual([r['features'][family] for r in train],[r['y'] for r in train],[r['market_p'] for r in train],[r['features'][family] for r in val],[r['market_p'] for r in val],penalty=20.)
                predictions.extend((r,float(np.clip(p,1e-6,1-1e-6))) for r,p in zip(val,pp));fold['predicted']=len(val)
                assert max(r['season'] for r in train)<yr
            except RuntimeError as e:fold['failure']=str(e)
        folds.append(fold)
    return predictions,folds


def scores(predictions):
    z=[(r,p) for r,p in predictions if r.get('graded',True) and r['actual']!=r['line']]
    if not z:return dict(n=0,model_log_loss=None,consensus_log_loss=None,model_brier=None,consensus_brier=None,reliability=[])
    def ll(y,p):return -y*math.log(max(p,1e-6))-(1-y)*math.log(max(1-p,1e-6))
    rel=[]
    for lo in np.arange(0,1,.1):
        a=[(r,p) for r,p in z if lo<=p<lo+.1]
        if a:rel.append(dict(lower=float(lo),n=len(a),model_p=float(np.mean([p for r,p in a])),hit=float(np.mean([r['y'] for r,p in a]))))
    crps=[r['distribution_crps'] for r,p in predictions if r.get('graded',True) and 'distribution_crps' in r]
    return dict(n=len(z),model_log_loss=float(np.mean([ll(r['y'],p) for r,p in z])),consensus_log_loss=float(np.mean([ll(r['y'],r['market_p']) for r,p in z])),model_brier=float(np.mean([(r['y']-p)**2 for r,p in z])),consensus_brier=float(np.mean([(r['y']-r['market_p'])**2 for r,p in z])),reliability=rel,distribution_crps=float(np.mean(crps)) if crps else None)


def ladder(db,sport,rows):
    from sklearn.isotonic import IsotonicRegression
    from scipy.special import logit
    # Only synchronized snapshots; no fabricated simultaneous cross-book offers.
    raw=defaultdict(list)
    for q in db.execute('SELECT * FROM prop_lines WHERE sport=?',(sport,)):
        q=dict(q)
        if valid(q):raw[q['event_id'],norm(q['player']),q['market'],q['snapshot_ts']].append(q)
    index=defaultdict(list)
    for (eid,player,mk,stamp),qs in raw.items():index[eid,player,mk].append((stamp,qs))
    for r in rows:
        cutoff=min(q['snapshot_ts'] for q in r['quotes']);name=norm(r['quotes'][0]['player'])
        candidates=[]
        for stamp,qs in index[r['event_id'],name,r['market']]:
            if utc(stamp)>utc(cutoff):continue
            groups=defaultdict(list)
            for q in qs:groups[q['line']].append(devig(q['over_price'],q['under_price']))
            if len(groups)>=3:candidates.append((stamp,groups))
        if not candidates:continue
        stamp,groups=max(candidates,key=lambda a:a[0]);xs=sorted(x for x in groups if x!=r['line'])
        if not xs or not xs[0]<r['line']<xs[-1]:continue
        yy=IsotonicRegression(increasing=False).fit_transform(xs,[np.mean(groups[x]) for x in xs]);p=float(np.interp(r['line'],xs,yy))
        r['features']['R-LADDER']=[float(logit(np.clip(p,1e-6,1-1e-6))-logit(r['market_p']))]


def valid(q):
    try:return all(math.isfinite(decimal(q[k])) and decimal(q[k])>1 for k in ('over_price','under_price')) and (utc(q['commence_time'])-utc(q['snapshot_ts'])).total_seconds()>=300
    except (ValueError,TypeError,ZeroDivisionError):return False


def restore_ungraded(rows,latest,ctx,lg,cov):
    """Keep ungraded offers in prior-line references and pregrade pair ranking.

    Unknown identities block that event/market's pairs: we cannot safely rank
    the complete quoted teammate set. A missing grade never shifts pairs.
    """
    records,history,_,_=ctx
    identities=defaultdict(set)
    for a in records:identities[norm(a['name'])].add(a['pid'])
    event_games=defaultdict(set)
    for r in rows:event_games[r['event_id']].add(r['gid'])
    known={(r['event_id'],r['market'],norm(q['player'])) for r in rows for q in r['quotes']}
    groups=defaultdict(lambda:defaultdict(list))
    for q in latest.values():groups[q['event_id'],q['market'],norm(q['player'])][q['line']].append(q)
    blocked=set();restored=0
    for (eid,mk,name),strikes in groups.items():
        if (eid,mk,name) in known:continue
        line,qs=min(strikes.items(),key=lambda kv:(-len({q['book'] for q in kv[1]}),abs(np.mean([devig(q['over_price'],q['under_price']) for q in kv[1]])-.5),kv[0]))
        cutoff=min(q['snapshot_ts'][:10] for q in qs);ids={pid for pid in identities[name] if prior(history[pid],cutoff)}
        if len(ids)!=1 or len(event_games[eid])!=1:
            blocked.add((eid,mk));continue
        pid=next(iter(ids));gid=next(iter(event_games[eid]));day=qs[0]['commence_time'][:10]
        rows.append(dict(event_id=eid,market=mk,pid=pid,gid=gid,date=day,season=season(day,lg),lg=lg,line=line,actual=None,y=None,graded=False,quotes=qs,market_p=float(np.mean([devig(q['over_price'],q['under_price']) for q in qs]))))
        restored+=1
    for r in rows:
        if (r['event_id'],r['market']) in blocked:r['joint_blocked']=True
    cov['restored_ungraded_modal_offers']=restored;cov['joint_unresolved_event_markets']=len(blocked)


def panel():
    cache=OUT/'cache';cache.mkdir(exist_ok=True)
    code=''.join(p.read_text() for p in sorted(Path(__file__).parent.glob('r2*.py')))+(OUT/'HYPOTHESES_R2.md').read_text()
    raw_state=''.join(str(p)+str(p.stat().st_size)+str(p.stat().st_mtime_ns) for p in sorted((ROOT/'raw').rglob('*')) if p.is_file())
    source=ROOT/'odds_hist.db';fingerprint=hashlib.sha256((code+raw_state+str(source.stat().st_size)+str(source.stat().st_mtime_ns)).encode()).hexdigest()
    cp=cache/f'r2-panel-{fingerprint}.pickle'
    if cp.exists():return pickle.loads(cp.read_bytes()),fingerprint
    db=sqlite3.connect(f'file:{source}?mode=ro',uri=True);db.row_factory=sqlite3.Row
    # eval.contracts selects latest per book, rather than book/strike. Feed it a
    # read-only-source, in-memory latest valid book/strike projection, then use
    # distinct synthetic book keys for selection and restore real keys afterward.
    allrows=[];coverage={};contexts={}
    for sport,lg in SPORTS.items():
        sportcache=cache/f'r2-sport-{lg}-{fingerprint}.pickle'
        if sportcache.exists():
            rows,cov,ctx=pickle.loads(sportcache.read_bytes());coverage[lg]=cov;contexts[lg]=ctx;allrows.extend(rows);continue
        basekey=hashlib.sha256((raw_state+str(source.stat().st_size)+str(source.stat().st_mtime_ns)+Path(__file__).read_text()+Path(__file__).with_name('r2_data.py').read_text()).encode()).hexdigest()
        rawcache=cache/f'r2-raw-{lg}-{basekey}.pickle'
        if rawcache.exists():
            rows,cov,ctx=pickle.loads(rawcache.read_bytes());coverage[lg]=cov;contexts[lg]=ctx
            print('Loaded reconstructed contracts',lg,len(rows),flush=True)
        else:
            print('contracts',lg,flush=True)
            latest={};invalid=0
            for q in db.execute('SELECT * FROM prop_lines WHERE sport=?',(sport,)):
                q=dict(q)
                if q['market'] not in MARKETS[lg]:continue
                if not valid(q):invalid+=1;continue
                key=q['event_id'],q['market'],norm(q['player']),q['book'],q['line']
                if key not in latest or utc(q['snapshot_ts'])>utc(latest[key]['snapshot_ts']):latest[key]=q
            mem=sqlite3.connect(':memory:');sql=db.execute("SELECT sql FROM sqlite_master WHERE name='prop_lines'").fetchone()[0];mem.execute(sql)
            columns=[q[1] for q in db.execute('PRAGMA table_info(prop_lines)')]
            for q in latest.values():
                q=dict(q);q['book']=q['book']+'@@'+str(q['line']);mem.execute('INSERT OR IGNORE INTO prop_lines VALUES('+','.join('?' for _ in columns)+')',tuple(q[k] for k in columns))
            _,rows,cov=contracts(mem,ROOT,sport,MARKETS[lg],include_pushes=True,include_quotes=True);mem.close()
            for r in rows:
                for q in r['quotes']:q['book']=q['book'].rsplit('@@',1)[0]
                r['lg']=lg;r['date']=r['quotes'][0]['commence_time'][:10];r['season']=season(r['date'],lg)
            cov={k:v for k,v in cov.items() if k not in ('push_contracts','push_modal_references')};cov['invalid_or_unsafe_rows']=invalid
            coverage[lg]=cov
            # Manifest and source exclusions emitted before fitting / feature outcomes.
            (cache/'r2-availability.json').write_text(json.dumps(coverage,indent=2))
            print('raw history',lg,len(rows),flush=True)
            ctx=load(ROOT,lg);contexts[lg]=ctx
            restore_ungraded(rows,latest,ctx,lg,cov)
            cov['modal_graded']=sum(r.get('graded',True) for r in rows);cov['modal_ungraded_resolved']=sum(not r.get('graded',True) for r in rows)
            for mk in MARKETS[lg]:
                cov['markets'][mk]['modal_graded']=sum(r['market']==mk and r.get('graded',True) for r in rows)
                cov['markets'][mk]['modal_ungraded_resolved']=sum(r['market']==mk and not r.get('graded',True) for r in rows)
            rawcache.write_bytes(pickle.dumps((rows,cov,ctx)))
        features(rows,lg,*ctx);ladder(db,sport,rows)
        sportcache.write_bytes(pickle.dumps((rows,cov,ctx)))
        allrows.extend(rows)
    db.close()
    result=(allrows,coverage,contexts);cp.write_bytes(pickle.dumps(result));return result,fingerprint


def joint_rows(rows,ctx):
    _,_,tg,_=ctx;groups=defaultdict(list);pairs=[]
    for r in rows:
        if not r.get('joint_blocked') and 'team' in r and 'exposure_mean' in r:groups[r['event_id'],r['team'],r['market']].append(r)
    for rs in groups.values():
        rs.sort(key=lambda r:(-r['exposure_mean'],r['pid']))
        for i in range(0,len(rs)-1,2):
            a,b=rs[i:i+2]
            if a['line']%1==0 or b['line']%1==0:continue
            if not a.get('graded',True) or not b.get('graded',True):continue
            cutoff=min(a['feature_cutoff'],b['feature_cutoff']);games=[g for g in prior(tg[a['team']],cutoff) if g['complete']][-10:]
            if len(games)<10:continue
            stat=STATS[a['lg']][a['market']];tot=[g['totals'][stat] for g in games]
            if np.mean(tot)<=0:continue
            p0=a['market_p']*b['market_p'];x=[a['cv']*b['cv'],a['trend']+b['trend'],float(np.std(tot,ddof=1)/np.mean(tot))]
            r=dict(a);r.pop('distribution_crps',None);r.update(features={'R-JOINT':x},market_p=p0,line=.5,actual=int(a['y'] and b['y']),y=int(a['y'] and b['y']),legs=[a,b]);pairs.append(r)
    return pairs


def joint_forecast(rows):
    # Same offset mechanics, frozen joint minimum 300/50 rather than singles 500/50.
    out=[];folds=[]
    for yr in sorted({r['season'] for r in rows}):
        train=[r for r in rows if r['season']<yr and all(a['actual']!=a['line'] for a in r['legs'])];val=[r for r in rows if r['season']==yr]
        fold=dict(season=yr,train_n=len(train),train_games=len({r['event_id'] for r in train}),eligible=len(val),predicted=0)
        if len(train)>=300 and fold['train_games']>=50 and val:
            try:
                pp=fit_residual([r['features']['R-JOINT'] for r in train],[r['y'] for r in train],[r['market_p'] for r in train],[r['features']['R-JOINT'] for r in val],[r['market_p'] for r in val],20.)
                for r,p in zip(val,pp):
                    a,b=r['legs'];p=float(np.clip(p,max(0,a['market_p']+b['market_p']-1),min(a['market_p'],b['market_p'])));out.append((r,p))
                fold['predicted']=len(val)
            except RuntimeError as e:fold['failure']=str(e)
        folds.append(fold)
    return out,folds


def joint_settle(r):
    a,b=r['legs'];bb=[settle(a,'over'),settle(b,'over')];z=dict(bb[0]);z['pid']=a['pid']+'+'+b['pid'];z['book']=bb[0]['book']+'+'+bb[1]['book'];z['push']=any(t['push'] for t in bb)
    for key in ('median','best'):z[key]=float(np.prod([t[key]+1 for t in bb])-1)
    z['effect']=None if z['push'] else r['y']-r['market_p'];return z


def evaluate(t,predictions,folds,total):
    bets=[]
    for r,p in predictions:
        if not r.get('graded',True):continue
        diff=p-r['market_p'];f=t['family'];v=t['variant']
        if f=='R-JOINT':
            threshold=.02 if v=='j02' else .05
            if diff>=threshold and p*np.prod([price(a,'over') for a in r['legs']])-1>0:bets.append(joint_settle(r))
            continue
        if f=='R-VOL':
            if r['cv']<(.25 if v=='cv25' else .40) or diff>-.03:continue
            side='under'
        else:
            if abs(diff)<(.03 if v=='e03' else .05):continue
            side='over' if diff>0 else 'under'
        if (p if side=='over' else 1-p)*price(r,side)-1>0:bets.append(settle(r,side))
    out=dict(t,**summary(bets));out['oos']=summary([b for b in bets if b['season']>=2025]);out['seasons']={str(y):summary([b for b in bets if b['season']==y]) for y in sorted({b['season'] for b in bets})};out['folds']=folds;out['proper_scores']=scores(predictions);out['exclusions']=dict(modal=total,eligible_features=sum(x['eligible'] for x in folds),required_features_unavailable=total-sum(x['eligible'] for x in folds),no_prior_fit=sum(x['eligible']-x['predicted'] for x in folds),predicted=len(predictions),predicted_ungraded=sum(not r.get('graded',True) for r,p in predictions),gate_not_met=sum(r.get('graded',True) for r,p in predictions)-len(bets),entered=len(bets))
    return out


def pct(x):return '—' if x is None else f'{x:.2%}'
def ci(x):return '['+', '.join(pct(v) for v in x)+']'


def write(out):
    tests=out['tests'];families=[]
    for cov in out['coverage'].values():
        # include_pushes=True means matched already includes refunded contracts.
        cov['match_rate']=cov['matched']/cov['contracts'] if cov['contracts'] else None
        for cell in cov['markets'].values():
            cell['match_rate']=cell['matched']/cell['contracts'] if cell['contracts'] else None
        if 'books' in cov:cov['book_strike_views']=cov.pop('books')
        cov['coverage_note']='Source counts cover all strikes; matched includes pushes. book_strike_views retain the in-memory book/strike projection. Actual chosen book concentration is reported per test.'
    rink_unavailable=all(r['exclusions']['eligible_features']==0 for r in tests if r['family']=='R-RINK')
    if rink_unavailable:
        for r in tests:
            if r['family']=='R-RINK':r['availability_reason']='No qualified target-arena/history join: compact later-season boxes omit arena/duration and cached schedules do not establish matched arena coverage. No home-team-as-arena substitution.'
    lines=['# Edge Lab R2 results','',f"158 frozen registered tests; global BH q=.10; {sum(r['verdict']=='SURVIVES' for r in tests)} survivors.",'',
    'Actual lower observed median same-strike prices, vig retained; best-price returns secondary. 9,999 game-cluster draws, seed 21021; p=1 for fewer than 30 games or constant profits. Season-start 2025+ is previously examined historical evidence, not a fresh blind holdout. Features use whole UTC earlier days; fitted quantities use strictly earlier seasons. Reconstructed boxes are not vintage-verified archives. R-JOINT prices are synthetic products, not executable SGP offers. Missing/DNP/ambiguous joins abstain; detailed exclusions, per-season results, pushes, concentration, fold counts and descriptive scores are in results_r2.json.','',
    '| Family | Best raw-p row | N/games | Median ROI [95% CI] | 2025+ N/games ROI [CI] | p / global q | Survivors |','|---|---|---:|---|---|---|---:|']
    lines[4:4]=[f"{sum(r['verdict']=='rejected' for r in tests)} rejected; {sum(r['verdict']=='underpowered' for r in tests)} underpowered.",'']
    if rink_unavailable:lines[4:4]=['R-RINK: zero feature-eligible rows. Later compact boxes lack arena/duration and the cached schedules do not supply a matched arena panel; no arena proxy or replacement test was used.','']
    for f in FAMILIES:
        rs=[r for r in tests if r['family']==f];r=min(rs,key=lambda r:(r['p'],-r['n'],r['id']));s=r['oos'];n=sum(z['verdict']=='SURVIVES' for z in rs)
        families.append(dict(family=f,best_id=r['id'],n=r['n'],games=r['games'],median_roi=r['median_roi'],median_ci=r['median_ci'],oos=s,p=r['p'],q=r['q'],survivors=n,rejected=sum(z['verdict']=='rejected' for z in rs),underpowered=sum(z['verdict']=='underpowered' for z in rs)))
        lines.append(f"| {f} | {r['sport']} {r['market']} {r['variant']} | {r['n']}/{r['games']} | {pct(r['median_roi'])} {ci(r['median_ci'])} | {s['n']}/{s['games']} {pct(s['median_roi'])} {ci(s['median_ci'])} | {r['p']:.4g}/{r['q']:.4g} | {n} |")
    lines+=['','| ID | Variant | Market | Side | N/games (pushes) | Hit − implied | Median ROI [95% CI] | Best ROI | 2025+ N/games median ROI [CI] | p | Global q | Verdict |','|---|---|---|---|---|---|---|---|---|---|---|---|']
    for r in tests:
        s=r['oos'];lines.append(f"| {r['id']} | {r['variant']} | {r['sport']}:{r['market']} | {r['side']} | {r['n']}/{r['games']} ({r['pushes']}) | {pct(r['effect'])} | {pct(r['median_roi'])} {ci(r['median_ci'])} | {pct(r['best_roi'])} | {s['n']}/{s['games']} {pct(s['median_roi'])} {ci(s['median_ci'])} | {r['p']:.4g} | {r['q']:.4g} | {r['verdict']} |")
    lines+=['','Descriptive proper scores use all nonpush OOS predictions, before edge/EV filtering; lower log loss is better. Threshold variants share predictions.','','| Model / market | N | Model log loss | Consensus log loss | Model Brier | Consensus Brier | Distribution CRPS |','|---|---:|---:|---:|---:|---:|---:|']
    for r in tests[::2]:
        s=r['proper_scores'];fmt=lambda x:'—' if x is None else f'{x:.6f}'
        lines.append(f"| {r['family']} {r['sport']} {r['market']} | {s['n']} | {fmt(s['model_log_loss'])} | {fmt(s['consensus_log_loss'])} | {fmt(s['model_brier'])} | {fmt(s['consensus_brier'])} | {fmt(s.get('distribution_crps'))} |")
    out['families']=families;(OUT/'results_r2.json').write_text(json.dumps(out,indent=2,allow_nan=False));(OUT/'RESULTS_R2.md').write_text('\n'.join(lines)+'\n')
    neg=OUT.parent/'NEGATIVE_RESULTS.md';text=neg.read_text();marker='\n## Edge Lab R2 — 2026-10-21\n'
    if marker not in text:
        text+=marker+'\nFrozen 158-test global BH family; best raw-p rows below are descriptive. Full table: [RESULTS_R2.md](edge_lab/RESULTS_R2.md).\n\n'
        for f in families:
            if not f['survivors']:text+=f"- {f['family']}: {f['rejected']} rejected, {f['underpowered']} underpowered; best {f['best_id']}, N/g={f['n']}/{f['games']}, median ROI {pct(f['median_roi'])} {ci(f['median_ci'])}, 2025+ {pct(f['oos']['median_roi'])}, p/q={f['p']:.4g}/{f['q']:.4g}.\n"
        neg.write_text(text)


def main():
    manifest=registry();assert len(manifest)==158 and len({t['id'] for t in manifest})==158
    cache=OUT/'cache';cache.mkdir(exist_ok=True)
    (cache/'r2-manifest.json').write_text(json.dumps(dict(tests=manifest,count=158,registration_sha256=hashlib.sha256((OUT/'HYPOTHESES_R2.md').read_bytes()).hexdigest(),read_only=True),indent=2));print('Manifest emitted: 158 tests',flush=True)
    (rows,coverage,contexts),fingerprint=panel();results=[];predcache={}
    for i,t in enumerate(manifest):
        f=t['family'];lg=t['sport'];mk=t['market'];key=f,lg,mk;rs=[r for r in rows if r['lg']==lg and r['market']==mk]
        if key not in predcache:
            if f=='R-JOINT':
                pairs=joint_rows(rs,contexts[lg]);pp,folds=joint_forecast(pairs)
            else:pp,folds=forecast(rs,f)
            predcache[key]=pp,folds
        cp=cache/('r2-test-'+hashlib.sha256((fingerprint+t['id']).encode()).hexdigest()+'.json')
        if cp.exists():r=json.loads(cp.read_text())
        else:
            r=evaluate(t,*predcache[key],len(pairs) if f=='R-JOINT' else len(rs))
            if f=='R-JOINT':
                r['joint_diagnostics']=dict(all_pairs=len(pairs),joint_hit_minus_product=float(np.mean([z['y']-z['market_p'] for z in pairs])) if pairs else None,mean_independence_probability=float(np.mean([z['market_p'] for z in pairs])) if pairs else None,mean_frechet_low=float(np.mean([max(0,sum(a['market_p'] for a in z['legs'])-1) for z in pairs])) if pairs else None,mean_frechet_high=float(np.mean([min(a['market_p'] for a in z['legs']) for z in pairs])) if pairs else None,synthetic_only=True)
            cp.write_text(json.dumps(r,allow_nan=False))
        results.append(r);print('Completed',i+1,t['id'],r['n'],r['p'],flush=True)
    for r,q in zip(results,bh([r['p'] for r in results])):
        r['q']=q;s=r['oos'];powered=r['n']>=300 and not r['inference_safeguard'] and s['n']>0
        r['verdict']='SURVIVES' if powered and q<=.1 and s['median_roi']>0 else 'rejected' if powered else 'underpowered'
    out=dict(protocol='HYPOTHESES_R2.md',registration_sha256=hashlib.sha256((OUT/'HYPOTHESES_R2.md').read_bytes()).hexdigest(),fingerprint=fingerprint,count=158,bootstrap_reps=9999,seed=21021,coverage=coverage,tests=results)
    write(out);print('DONE',sum(r['verdict']=='SURVIVES' for r in results),'survivors',flush=True)

if __name__=='__main__':main()
