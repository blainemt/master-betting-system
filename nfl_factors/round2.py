"""Frozen, offline NFL player-prop Round 2; see PREREG_R2.md."""
import hashlib
import json
import pickle
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from .props import r2_rows, weekly
from .teamgames import ROOT, pbp_paths
from .engine import Offset, logit
from edge_lab.stats import bh, clustered
from edge_lab.r2 import price

OUT = ROOT / 'research/nfl_factors'
MARKETS = ('player_receptions', 'player_reception_yds', 'player_rush_yds')
FEATURES = {m: (['AIR_SHARE','ADOT','WOPR','RZ_TARGET_SHARE','ROUTE_PARTICIPATION','WOPR_SNAP'] if m != MARKETS[2] else ['RZ_CARRY_SHARE']) + ['IMPLIED_TEAM_TOTAL'] for m in MARKETS}

def registry():
    return [(m, f) for m in MARKETS for f in FEATURES[m] + ['CAL_C1','CAL_PRODUCTION']]

def score(y, p):
    y, p = np.asarray(y, float), np.clip(np.asarray(p, float), 1e-6, 1-1e-6)
    bins=[]
    for k in range(10):
        ix=(p>=k/10)&(p<(k+1)/10)
        if ix.any(): bins.append(dict(lower=k/10,n=int(ix.sum()),pred=float(p[ix].mean()),hit=float(y[ix].mean())))
    return dict(n=len(y),brier=float(np.mean((p-y)**2)),logloss=float(loss(y,p).mean()),reliability=bins,ece=float(sum(b['n']*abs(b['pred']-b['hit']) for b in bins)/len(y)))

def loss(y,p):
    p=np.clip(p,1e-6,1-1e-6)
    return -y*np.log(p)-(1-y)*np.log(1-p)

def reliable(base,new):
    a={r['lower']:r for r in base['reliability']}
    return new['ece']<=base['ece'] and all(abs(r['pred']-r['hit'])<=abs(a[r['lower']]['pred']-a[r['lower']]['hit']) for r in new['reliability'] if r['lower'] in a and min(r['n'],a[r['lower']]['n'])>=100)

def redzone():
    frames=[]
    cols=['game_id','posteam','receiver_player_id','rusher_player_id','yardline_100','pass_attempt','rush_attempt','season_type','qb_kneel']
    for year,path in pbp_paths().items():
        if not 2020<=year<=2025: continue
        p=pd.read_csv(path,usecols=cols,low_memory=False)
        p=p[(p.season_type=='REG') & (p.yardline_100<=20)]
        for kind,col,flag in [('target','receiver_player_id','pass_attempt'),('carry','rusher_player_id','rush_attempt')]:
            z=p[(p[flag]==1)&p[col].notna()&(p.qb_kneel!=1)]
            a=z.groupby(['game_id','posteam',col]).size().rename('num').reset_index().rename(columns={'posteam':'team',col:'player_id'})
            a['den']=a.groupby(['game_id','team']).num.transform('sum');a['kind']=kind;frames.append(a)
        print('redzone source',year,flush=True)
    return pd.concat(frames,ignore_index=True)

def build():
    rows,src=r2_rows()
    keys=[(r['gid'],r['pid'],r['market'],r['line']) for r in rows]
    if len(keys)!=len(set(keys)): raise ValueError('duplicate modal contracts')
    w=weekly().copy(); sched=pd.read_csv(ROOT/'data/raw/nfl_games.csv')
    days=sched.set_index('game_id').gameday.to_dict();w['day']=w.game_id.map(days)
    rz=redzone()
    for kind in ['target','carry']:
        a=rz[rz.kind==kind].set_index(['game_id','team','player_id']).num.to_dict()
        den=rz[rz.kind==kind].drop_duplicates(['game_id','team']).set_index(['game_id','team']).den.to_dict()
        w['rz_'+kind]=[a.get((g,t,p),0) for g,t,p in zip(w.game_id,w.team,w.player_id)]
        w['rz_'+kind+'_den']=[den.get((g,t),0) for g,t in zip(w.game_id,w.team)]
    byp={p:x.sort_values('day') for p,x in w.groupby('player_id')}
    snap={}
    from odds_hist.eval import norm
    for path in sorted((ROOT/'data/raw/nfl_v2').glob('snap_counts_*.csv')):
        d=pd.read_csv(path)
        for key,x in d.groupby(['game_id','team','player']):
            v=x.offense_pct.dropna().unique()
            if len(v)==1:snap[(key[0],key[1],norm(key[2]))]=float(v[0])
    g=sched.set_index('game_id');out=[]
    for r in rows:
        cut=min(q['snapshot_ts'][:10] for q in r['quotes'])
        ph=byp.get(r['pid']);h=ph[ph.day<cut].tail(5) if ph is not None else pd.DataFrame()
        f={k:np.nan for k in set(sum(FEATURES.values(),[]))}
        if len(h)>=3:
            for key,col in [('AIR_SHARE','air_yards_share'),('WOPR','wopr')]:
                if h[col].notna().all():f[key]=float(h[col].mean())
            if h.targets.sum()>0:f['ADOT']=float(h.receiving_air_yards.sum()/h.targets.sum())
            for kind,key in [('target','RZ_TARGET_SHARE'),('carry','RZ_CARRY_SHARE')]:
                den=h['rz_'+kind+'_den'].sum()
                if den>0:f[key]=float(h['rz_'+kind].sum()/den)
            ss=[snap.get((z.game_id,z.team,norm(z.player_display_name)),np.nan) for z in h.itertuples()]
            if np.isfinite(ss).all(): f['WOPR_SNAP']=f['WOPR']*float(np.mean(ss))
        if r['gid'] in g.index and r.get('team'):
            z=g.loc[r['gid']];margin=z.spread_line if z.home_team==r['team'] else -z.spread_line
            f['IMPLIED_TEAM_TOTAL']=float(z.total_line/2+margin/2)
        out.append(dict(**{k:r[k] for k in ['gid','pid','market','line','actual','season','event_id','market_p']},cutoff=cut,over=price(r,'over'),under=price(r,'under'),**f))
    d=pd.DataFrame(out);d['y']=(d.actual>d.line).astype(int)
    return d,src

def calibration_rows(d,market):
    stat={MARKETS[0]:'receptions',MARKETS[1]:'receiving_yards',MARKETS[2]:'rushing_yards'}[market]
    c=pd.read_pickle(ROOT/f'data/projection_cache/nfl_{stat}_scored.pkl')
    c=c[c.modal.astype(bool)][['gid','pid','market','line','C1','asof','team_asof']]
    keys=['gid','pid','market','line'];c=c[~c.duplicated(keys,keep=False)]
    z=d.merge(c,on=keys,validate='one_to_one')
    z=z[(z["asof"].astype(str)<z.cutoff)&(z["team_asof"].astype(str)<z.cutoff)&z.C1.between(0,1)]
    return z

def evaluate(d,feature,season):
    if feature=='CAL_C1':
        d=calibration_rows(d,d.market.iloc[0]); col='C1'
    else:col=feature
    d=d[np.isfinite(d[col]) & (d.actual!=d.line)].copy()
    tr=d[d.season<season];te=d[d.season==season]
    if len(tr)<500 or tr.gid.nunique()<30 or not len(te):
        return dict(status='insufficient',n_train=len(tr),n_test=len(te),p=1.)
    if feature=='CAL_C1':
        model=Offset(intercept=True).fit(logit(tr.C1.to_numpy())[:,None],tr.y.to_numpy(),np.full(len(tr),.5))
        p=model.predict(logit(te.C1.to_numpy())[:,None],np.full(len(te),.5));baseline=te.C1.to_numpy()
    else:
        model=Offset().fit(tr[[col]].to_numpy(),tr.y.to_numpy(),tr.market_p.to_numpy())
        p=model.predict(te[[col]].to_numpy(),te.market_p.to_numpy());baseline=te.market_p.to_numpy()
    y=te.y.to_numpy();market=te.market_p.to_numpy();a=score(y,baseline);b=score(y,p);m=score(y,market)
    side=np.where((p-market>=.03)&(p*te.over.to_numpy()>1),1,np.where((market-p>=.03)&((1-p)*te.under.to_numpy()>1),-1,0))
    ix=side!=0;ret=np.where(np.where(side==1,y==1,y==0),np.where(side==1,te.over,te.under)-1,-1)
    roi=clustered(ret[ix],te.gid.to_numpy()[ix])
    if te.loc[ix,'gid'].nunique()<30:roi['p']=1.
    gain=clustered(loss(y,baseline)-loss(y,p),te.gid.to_numpy())
    pv=gain['p'] if feature=='CAL_C1' else roi['p']
    return dict(status='evaluated',n_train=len(tr),n_test=len(te),games=int(te.gid.nunique()),baseline=a,candidate=b,market=m,p=pv,roi=roi,n_bets=int(ix.sum()),bet_games=int(te.loc[ix,'gid'].nunique()),logloss_gain= gain,reliability_ok=reliable(a,b),brier_gain=a['brier']-b['brier'],ll_gain=a['logloss']-b['logloss'])

def production_inventory():
    c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True)
    # Aggregate coverage only; no raw payloads, configuration or secrets.
    result=c.execute("SELECT substr(start_utc,1,4), count(*), sum(CASE WHEN actual IS NOT NULL THEN 1 ELSE 0 END) FROM pick_log WHERE lower(league)='nfl' AND market IN (?,?,?) AND model_prob IS NOT NULL AND shown_at<start_utc GROUP BY 1",MARKETS).fetchall()
    coverage=c.execute("SELECT count(*), sum(model_prob IS NOT NULL), sum(actual IS NOT NULL) FROM pick_log WHERE lower(league)='nfl'").fetchone()
    c.close();return dict(all_nfl_picks=coverage[0],with_model_prob=coverage[1],with_actual=coverage[2],eligible_by_year=result)

def main():
    d,src=build();results=[]
    d.to_pickle(OUT/"round2_features.pickle")
    for market,feature in registry():
        z=d[d.market==market]
        if feature=='CAL_PRODUCTION':
            rec=dict(market=market,feature=feature,selection=dict(status='no earlier-season vintage archive',p=1.),confirmation=dict(status='no earlier-season vintage archive',p=1.),deployable=False)
        else:
            rec=dict(market=market,feature=feature,selection=evaluate(z,feature,2024),confirmation=evaluate(z,feature,2025),deployable=feature not in ['CAL_C1','IMPLIED_TEAM_TOTAL'])
        results.append(rec)
    for r,q in zip(results,bh([r['confirmation']['p'] for r in results])):
        t=r['confirmation'];r['q']=q
        r['survivor']=bool(r['deployable'] and q<=.1 and t.get('n_test',0)>=300 and t.get('games',0)>=30 and t.get('brier_gain',0)>0 and t.get('ll_gain',0)>0 and t.get('reliability_ok',False) and t.get('roi',{}).get('roi',-1)>0)
    out=dict(source=src,source_sha256=hashlib.sha256(Path(src).read_bytes()).hexdigest(),prereg_sha256=hashlib.sha256((OUT/'PREREG_R2.md').read_bytes()).hexdigest(),production_archive_coverage=production_inventory(),rows=len(d),tests=len(results),survivors=sum(r['survivor'] for r in results),results=results)
    out['projection_sources_sha256']={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in (ROOT/'data/projection_cache').glob('nfl_*_scored.pkl')}
    out['feature_artifact_sha256']=hashlib.sha256((OUT/'round2_features.pickle').read_bytes()).hexdigest()
    (OUT/'results_r2.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in out.items() if k!='results'},indent=2))
    report(out)

def report(out):
    lines=['','## Round 2 (player-prop factors)','',f"Reproduce: `OPENBLAS_NUM_THREADS=1 python3 -m nfl_factors.round2`. Frozen protocol: PREREG_R2.md; sources: LITERATURE.md. Machine output: results_r2.json. Registered tests: {out['tests']}; survivors: {out['survivors']}. No production changes were wired in.",'','Confirmation is later-season historical evaluation, not a blind holdout: these seasons were examined in prior rounds. All listed tests were retained in the BH family. Probability scores exclude pushes; actual-price returns use nonpush rows (pushes have zero return and no model bet). The selected cache contains no push contracts; no refunded contract was recovered or fabricated. Weekly corrected boxes lack publication vintages. Route participation is unavailable: targeted route labels and on-field snaps are not all-player route counts. Implied team totals use final game closes and are not verified as available at the earlier prop quote. C1 is a retrospective research projection, selected on the selection season, not production Model %. No such diagnostic may ship.','',f"Production archive coverage (all NFL picks, model probability availability, actual availability, then eligible rows by start year): `{out['production_archive_coverage']}`. This archive supplies no earlier-season production calibration training panel; production calibration remains untestable. No R-DIST or market probability was substituted.",'','| Market | Test | Selection N / Brier gain / LL gain | Confirmation N | Baseline Brier / LL | Candidate Brier / LL | Reliability ECE baseline / candidate | Bets / ROI | p / BH q | Verdict |','|---|---|---|---:|---|---|---|---|---|---|']
    for r in out['results']:
        t=r['confirmation'];s=r['selection'];ident=r['market'].replace('player_','')
        if t['status']!='evaluated':lines.append(f"| {ident} | {r['feature']} | {s.get('n_test',0)} | {t.get('n_test',0)} | NA | NA | NA | NA | {t['p']:.4f} / {r['q']:.4f} | {t['status']} |");continue
        a=t['baseline'];b=t['candidate'];roi=t['roi']['roi'];rt='NA' if roi is None else f'{roi:.6f}'
        sel=(f"{s['n_test']} / {s['brier_gain']:.6f} / {s['ll_gain']:.6f}" if s['status']=='evaluated' else f"{s.get('n_test',0)} / NA / NA")
        lines.append(f"| {ident} | {r['feature']} | {sel} | {t['n_test']} | {a['brier']:.6f} / {a['logloss']:.6f} | {b['brier']:.6f} / {b['logloss']:.6f} | {a['ece']:.6f} / {b['ece']:.6f} | {t['n_bets']} / {rt} | {t['p']:.4f} / {r['q']:.4f} | {'survivor' if r['survivor'] else 'failed / diagnostic' if not r['deployable'] else 'failed'} |")
    lines+=['','Calibration interpretation: all research C1 calibrations improve their raw baseline with BH significance, but every calibrated candidate still loses to the closing market on both probability scores. The receptions and receiving-yard calibrations fail the occupied-bucket reliability guard despite improved aggregate ECE. The rushing calibration passes reliability, but fails the market benchmark and vintage/selection requirements. These are diagnostic successes at correcting a weak raw model, not production survivors. All factor-test p-values equal one: their fixed bet gates produce too few independent games for the registered inference. This is underpowered closing-edge evidence, not proof that opportunity is unrelated to production.','','| Calibration market | N | Raw Brier / LL | Calibrated Brier / LL | Closing market Brier / LL | BH q | Reliability gate |','|---|---:|---|---|---|---:|---|']
    for r in out['results']:
        t=r['confirmation']
        if r['feature']!='CAL_C1' or t['status']!='evaluated':continue
        fmt=lambda z:f"{z['brier']:.6f} / {z['logloss']:.6f}"
        lines.append(f"| {r['market']} | {t['n_test']} | {fmt(t['baseline'])} | {fmt(t['candidate'])} | {fmt(t['market'])} | {r['q']:.6f} | {t['reliability_ok']} |")
    lines+=['','Reliability tables below use fixed over-probability deciles and identical eligible contracts. N is per method/bucket; distributions across bins can change after calibration. Full selection and confirmation bins, game counts, bootstrap intervals, closing-market scores and fit counts are in JSON.','','| Market / test | Method | Bucket lower | N | Mean probability | Observed hit |','|---|---|---:|---:|---:|---:|']
    for r in out['results']:
        t=r['confirmation']
        if t['status']!='evaluated':continue
        for method in ['baseline','candidate']:
            for b in t[method]['reliability']:lines.append(f"| {r['market']} / {r['feature']} | {method} | {b['lower']:.1f} | {b['n']} | {b['pred']:.6f} | {b['hit']:.6f} |")
    path=OUT/'RESULTS.md';old=path.read_text();marker='\n## Round 2 (player-prop factors)';old=old.split(marker)[0];path.write_text(old+'\n'.join(lines)+'\n')

if __name__=='__main__':main()
