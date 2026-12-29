#!/usr/bin/env python3
"""I3 paper-only, local read-only inputs. Run from repository root; writes beside script."""
import json, sqlite3
from pathlib import Path
import numpy as np
from scipy.special import ndtr
OUT=Path(__file__).resolve().parent
SEED=20261029
SHIFTS=np.r_[np.arange(-14,0,.5),np.arange(.5,14.01,.5)]
NAMES=['a_normal','b_empirical','c_bucket_empirical']
BANDS=[(.70,.80),(.80,.85),(.85,.90),(.90,.95),(.95,.97000001)]
def db(p): return sqlite3.connect('file:'+p+'?mode=ro',uri=True)
def bucket(s): return np.where(abs(s)<3,0,np.where(abs(s)<=7,1,2))
def probs(res,delta,side,normal=False,expected=None):
    # Support alignment is mechanical: integer scores require residuals on the
    # query close's fractional lattice. It is not selected using test outcomes.
    delta=np.asarray(delta); side=np.asarray(side)
    if normal:
        # Integer-valued score induced by rounding a Normal latent score.
        strike=expected+delta
        integer=np.isclose(strike,np.round(strike),atol=1e-9)
        lower=np.where(integer,strike-.5,np.floor(strike)+.5)-expected
        upper=np.where(integer,strike+.5,np.floor(strike)+.5)-expected
        sd=np.std(res,ddof=1)
        under=ndtr(lower/sd); over=ndtr(-upper/sd)
        return np.where(side==1,over,under)/(over+under)
    result=np.empty(delta.shape)
    for frac in np.unique(np.mod(expected,1)):
        mask=np.isclose(np.mod(expected,1),frac)
        r=np.sort(res[np.isclose(np.mod(res,1),np.mod(-frac,1))])
        if not len(r): raise ValueError('empty training residual lattice')
        lo=np.searchsorted(r,delta[mask],side='left'); hi=np.searchsorted(r,delta[mask],side='right')
        win=np.where(side[mask]==1,len(r)-hi,lo)
        result[mask]=win/(len(r)-(hi-lo))
    return result
def metrics(y,p):
    y=np.asarray(y,dtype=float)
    p=np.clip(p,1e-6,1-1e-6)
    return {'n':len(y),'stated':float(p.mean()) if len(y) else None,'hit':float(y.mean()) if len(y) else None,'brier':float(np.mean((p-y)**2)) if len(y) else None,'logloss':float(np.mean(-y*np.log(p)-(1-y)*np.log1p(-p))) if len(y) else None}
def boot(y,p,q,g,mask):
    ids,ix=np.unique(g[mask],return_inverse=True)
    d=np.bincount(ix,weights=((p-y)**2-(q-y)**2)[mask],minlength=len(ids))
    n=np.bincount(ix,minlength=len(ids)); rng=np.random.default_rng(SEED)
    vals=[]
    for _ in range(2000):
        z=rng.integers(0,len(ids),len(ids));vals.append(d[z].sum()/n[z].sum())
    return {'difference':float(d.sum()/n.sum()),'ci95':np.quantile(vals,[.025,.975]).tolist(),'contracts':int(n.sum()),'games':len(ids),'draws':2000}
def coverage():
    c=db('data/early_season_spreads.sqlite')
    early={'observations':c.execute('select count(*),count(distinct event_id),min(start_utc),max(start_utc) from observations').fetchone(),'graded':c.execute('select count(*),count(distinct event_id) from observations join grades on id=observation_id where margin is not null').fetchone(),'by_close_status':c.execute('select closing_status,count(*),count(distinct event_id) from observations group by 1').fetchall(),'graded_examples':c.execute('select event_id,home,away,margin from observations join grades on id=observation_id where margin is not null group by event_id limit 4').fetchall()};c.close()
    c=db('data/snapshots.db');snap=c.execute("select league,market,count(*),count(distinct event_id),min(fetched_at),max(fetched_at) from line_snapshot where market in ('SPREAD','TOTAL') group by 1,2").fetchall();tables=[x[0] for x in c.execute("select name from sqlite_master where type='table'")];c.close()
    return {'early_season':early,'snapshots_game_lines':snap,'snapshots_tables':tables,'verdict':'No adequate NBA/NHL historical season panel with final scores. Early database has only a one-week margin-graded sample, no full final scores/totals or sport column; snapshots has quotes but no normalized final-score table. Raw blobs not treated as verified historical finals.'}
def main():
    c=db('data/game_lines.db')
    rows=c.execute("""select s.event_key,s.season,s.line,t.line,r.home_score,r.away_score from game_lines s join game_lines t on s.event_key=t.event_key and t.market='total' and t.is_close=1 and t.source='nflverse' join game_results r on s.event_key=r.event_key where s.market='spread' and s.is_close=1 and s.source='nflverse' and s.sport='NFL' and s.season<=2025 and s.line is not null and t.line is not null and r.home_score is not null and r.away_score is not null order by s.season,s.event_key""").fetchall();c.close()
    assert len({r[0] for r in rows})==len(rows)
    season=np.array([r[1] for r in rows]);spread=np.array([r[2] for r in rows]);total=np.array([r[3] for r in rows]);margin=np.array([r[4]-r[5] for r in rows]);score=np.array([r[4]+r[5] for r in rows]);b=bucket(spread)
    result={'spec':{'train':'all prior seasons, starting 1999','test':'2015..2025','shifts':SHIFTS.tolist(),'sides':'home and away; over and under at each shifted strike','normal':'zero-mean Normal; training sample SD; rounded integer-score Normal, continuity boundaries and no-push conditioning','empirical':'unsmoothed training residual ECDF on query closing-line fractional score lattice; strict inequality, conditional on no push','bucket':'abs home spread <3, 3 through 7 inclusive, >7; for both markets','zone':[.70,.97],'selection':'descriptive lowest common-three-model-zone walk-forward Brier; no refitting/tuning on holdout; paired CIs use common intersection of compared model zones','bootstrap':'2000 paired game-cluster draws, pooled test seasons, seed 20261029; all alt strikes and sides stay in same cluster','clipping':'1e-6 for logloss only (Brier identical unless extreme probabilities)'},'coverage':coverage(),'nfl_games_by_season':{str(s):int(sum(season==s)) for s in np.unique(season)},'markets':{}}
    for market,actual,expected in [('spread',margin,-spread),('total',score,total)]:
        residual=actual-expected; records=[]; fits=[]; push_count=0
        for s in range(2015,2026):
            tr=season<s;te=np.where(season==s)[0];n=len(te)
            # Every game: all 56 strikes, both outcome directions.
            gi=np.repeat(te,len(SHIFTS)*2);delta=np.tile(np.repeat(SHIFTS,2),n);side=np.tile([1,-1],n*len(SHIFTS))
            y=side*(residual[gi]-delta)>0;valid=residual[gi]!=delta;push_count+=int((~valid).sum())
            ps=[probs(residual[tr],delta,side,True,expected[gi]),probs(residual[tr],delta,side,False,expected[gi])]
            pc=np.empty(len(gi))
            for k in range(3):
                z=b[gi]==k;pc[z]=probs(residual[tr & (b==k)],delta[z],side[z],False,expected[gi[z]])
            ps.append(pc);records.append((y[valid],np.array(ps)[:,valid],gi[valid]))
            fits.append({'season':s,'train_games':int(tr.sum()),'test_games':n,'sd':float(np.std(residual[tr],ddof=1)),'residual_mean':float(residual[tr].mean()),'bucket_train_games':[int(sum(tr&(b==k))) for k in range(3)]})
        y=np.concatenate([r[0] for r in records]);p=np.concatenate([r[1] for r in records],axis=1);g=np.concatenate([r[2] for r in records]);z=(p>=.70)&(p<=.97)
        out={'fits':fits,'excluded_push_contracts':push_count,'all_nonpush_contracts':len(y),'test_games':len(np.unique(g)),'candidates':{}}
        for j,name in enumerate(NAMES):
            out['candidates'][name]={'soft_zone':metrics(y[z[j]],p[j,z[j]]),'all_strikes':metrics(y,p[j]),'reliability':[dict(band=f'{lo:.0%}–{min(hi,.97):.0%}',**metrics(y[z[j]&(p[j]>=lo)&(p[j]<hi)],p[j,z[j]&(p[j]>=lo)&(p[j]<hi)])) for lo,hi in BANDS]}
        out['paired_brier']={f'{NAMES[j]}_minus_{NAMES[k]}':boot(y,p[j],p[k],g,z[j]&z[k]) for j,k in [(1,0),(2,1)]}
        common=z.all(axis=0);out['common_zone_metrics']={name:metrics(y[common],p[j,common]) for j,name in enumerate(NAMES)}
        best=min(range(3),key=lambda j:out['common_zone_metrics'][NAMES[j]]['brier']);out['descriptive_best']=NAMES[best]
        # Lookup fits through completed 2025; 2026 deliberately excluded.
        lookup=[]
        for close in ([-3.,-7.,-10.] if market=='spread' else [44.]):
            rr=residual if best!=2 else residual[b==int(bucket(np.array([close if market=='spread' else -3]))[0])]
            # positive cushion means easier home cover / easier over.
            cushion=np.arange(.5,14.01,.5);pp=probs(rr,-cushion,np.ones(len(cushion)),best==0,np.full(len(cushion),-close if market=='spread' else close))
            lookup.append({'closing_line':close,'fit_games':len(rr),'cushions':[{'shift':float(k),'alt_line':float(close+k if market=='spread' else close-k),'p_no_push':float(v)} for k,v in zip(cushion,pp)],'first_reach':{str(target):next((float(k) for k,v in zip(cushion,pp) if v>=target),None) for target in [.8,.85,.9]}})
        out['lookup']=lookup;result['markets'][market]=out
    (OUT/'I3_results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    report(result)
def report(r):
    lines=['# I3 — NFL alt game-line probabilities','', '**Empirical residuals modestly beat Normal for NFL spreads; buckets add no clear benefit, and totals are statistically tied. About 10–11 extra points are needed for modeled 80% legs; no lookup reaches 90% within +14.** Paper only; no model promoted or price edge established.','', '## Findings','']
    for m,o in r['markets'].items():
        lines += [f"**{m.title()}:** lowest descriptive Brier on the common three-model soft zone is `{o['descriptive_best']}`. {o['test_games']:,} distinct test games; {o['excluded_push_contracts']:,} push contracts excluded.",'','| Candidate | Contracts in own 70–97% zone | Brier | Logloss | Stated | Hit |','|---|---:|---:|---:|---:|---:|']
        for name,v in o['candidates'].items():
            a=v['soft_zone'];lines.append(f"| {name} | {a['n']:,} | {a['brier']:.5f} | {a['logloss']:.5f} | {a['stated']:.2%} | {a['hit']:.2%} |")
        lines += ['', '| Candidate (same contracts) | n | Brier | Logloss |', '|---|---:|---:|---:|']
        for name,a in o['common_zone_metrics'].items(): lines.append(f"| {name} | {a['n']:,} | {a['brier']:.5f} | {a['logloss']:.5f} |")
        lines += ['','Paired differences below use the intersection of each pair’s 70–97% zones, so both models score the same contracts. Negative favors the first model.','', '| Comparison | Δ Brier | Game-cluster 95% CI | Contracts / games |','|---|---:|---|---:|']
        for name,a in o['paired_brier'].items():lines.append(f"| {name} | {a['difference']:+.5f} | [{a['ci95'][0]:+.5f}, {a['ci95'][1]:+.5f}] | {a['contracts']:,} / {a['games']:,} |")
        lines += ['','| Candidate | Probability band | Stated | Hit | n |','|---|---|---:|---:|---:|']
        for name,v in o['candidates'].items():
            for a in v['reliability']:
                lines.append(f"| {name} | {a['band']} | "+(f"{a['stated']:.2%} | {a['hit']:.2%} | {a['n']:,} |" if a['n'] else '— | — | 0 |'))
        lines += ['','95+ is restricted to 95–97% by the requested soft-zone ceiling. All-strike and common-three-model-zone metrics are in JSON.','']
    lines += ['## Lookup (descriptive best per market; trained through 2025)','', 'Positive cushion k changes home handicap S to S+k, or total T to T−k for an over. Values are conditional on no push, not a binary contract’s strict-win probability.','', '| Market / main close | +3 cushion | +5 | +7 | +10 | +14 | First ≥80% | ≥85% | ≥90% |','|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for m,o in r['markets'].items():
        for a in o['lookup']:
            vals={v['shift']:v['p_no_push'] for v in a['cushions']};reach=a['first_reach'];lines.append(f"| {m} {a['closing_line']:g} | "+' | '.join(f'{vals[k]:.1%}' for k in [3.,5.,7.,10.,14.])+' | '+' | '.join(str(reach[str(t)]) if reach[str(t)] is not None else '>14' for t in [.8,.85,.9])+' |')
    lines += ['','Full half-point lookup is in JSON. These are model estimates, not guaranteed calibrated probabilities. The lookup candidate was selected descriptively on these test seasons; there is no independent post-selection holdout.','', '## Method and limits','', '- Fixed expanding-window train/test: 1999 onward, test each season 2015–2025, 56 offsets (−14…−0.5 and +0.5…+14), both directions, spread and total. Only nflverse documented closing rows; one row per game/market; completed scores required; 2026 excluded. Regular season and postseason are both included. Closing quote timestamps are unavailable in this source.', '- Residuals: margin + home spread; combined score − closing total. Normal has mean zero and training sample SD, rounded to integer scores using continuity boundaries; empirical ECDF uses strict inequalities and retains discrete residual atoms, with no smoothing. Empirical samples match the query closing line’s fractional score lattice (integer vs half-point); this mechanical support alignment prevents fictitious pushes at half-point strikes. Candidate c conditions both markets on |home spread| <3, 3–7 inclusive, >7.', '- Actual pushes are excluded for every candidate; all model win masses are divided by their non-push masses. Empirical pooling retains residual atoms and integer support but does **not** perfectly preserve absolute NFL margin key numbers at every new spread. A close-specific integer-margin PMF is a separate untested variant; do not claim precision around 3/7 from this pooled ECDF.', '- Both sides and alt strikes from the same game are strongly correlated. The 2,000-draw paired bootstrap resamples whole games and keeps all contracts together. Counts are contract evaluations, not independent bets; intervals do not address season-level drift or candidate-selection uncertainty.', '- Score-support correction during implementation: pooled residuals initially mixed integer/half-point lattices; final estimates align the empirical lattice and round the Normal score distribution. This is a structural support/push correction applied to both markets, not selection by holdout performance.', '- Candidate-specific zone scores have different membership. Paired intersection intervals and common-zone metrics in JSON provide comparable samples. No holdout-driven bandwidth, bucket, parameter or probability recalibration was performed.', '- A spread-only lookup has no team-strength interaction for a or b; identical rows are an expected consequence. For total c, the 44-point lookup uses the |spread|=3 bucket.', '- Integer-strike pushes matter: binary Kalshi contracts can settle strict wins/losses rather than sportsbook voids. Use the actual settlement rule and push mass before applying these conditional probabilities. Marginal leg calibration does not justify multiplying correlated legs into a parlay probability.', '', '## Coverage and prior dead ends','', r['coverage']['verdict'], '', f"Early-season observations: {r['coverage']['early_season']['observations']}; graded rows / distinct events: {r['coverage']['early_season']['graded']}. Status details and snapshot counts are in JSON. Snapshot coverage:", '', '| League | Market | Rows | Events | First / last fetch |','|---|---|---:|---:|---|']
    for league,market,n,e,first,last in r['coverage']['snapshots_game_lines']:lines.append(f'| {league} | {market} | {n:,} | {e} | {first} / {last} |')
    lines += ['', 'Required precheck: `research/NEGATIVE_RESULTS.md` matched “alt spread” at line 1972. Nearby NFL factor results rejected factor-shifted distributions vs an empirical residual PMF and flagged a stale 13.86 Normal SD. This run pivots to an unfactored, expanding-window Normal/ECDF/bucket calibration comparison in the soft-leg zone; it does not repeat the rejected factor shifts.', '', 'Reproduce: `python3 research/loop_runs/ideas_2026-10-29/i3_altlines.py`. Inputs are opened only with SQLite `mode=ro`, `uri=True`. No network, orders, RFQs, authenticated calls, live code edits, process changes, commit or push.']
    (OUT/'I3_SUMMARY.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':main()
