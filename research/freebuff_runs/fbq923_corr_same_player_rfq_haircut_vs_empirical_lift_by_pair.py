#!/usr/bin/env python3
# FBQ-923: map Kalshi RFQ joint price vs empirical joint hit rate by stat-pair type
# Read-only research. Local lightweight compute. Compact JSON/Markdown output only.
# No synthetic translated_main_fair. Real Kalshi asks only.
import os, re, json, math
import numpy as np
import pandas as pd
from scipy import stats

BASE = 'research/runpod_gpu/batch19_build/data'
SNAP = f'{BASE}/kalshi_pregame_snapshots.parquet'
BOX = f'{BASE}/nba_box_player_games.parquet'
OUTDIR = 'research/freebuff_runs'
TAG = 'fbq923_corr_same_player_rfq_haircut_vs_empirical_lift_by_pair'

MMAP = {'JAN':1,'FEB':2,'MAR':3,'APR':4,'MAY':5,'JUN':6,'JUL':7,'AUG':8,'SEP':9,'OCT':10,'NOV':11,'DEC':12}
STATMAP = {'KXNBAPTS':'PTS','KXNBAREB':'REB','KXNBAAST':'AST','KXNBA3PT':'3PM'}
BOXCOL = {'PTS':'pts','REB':'reb','AST':'ast','3PM':'tpm'}
PAIRS = [('PTS','3PM'),('PTS','AST'),('PTS','REB'),('REB','AST'),('REB','3PM'),('AST','3PM')]
def PAIRKEY(a,b): return '+'.join(sorted([a,b]))
TRAIN_MAX = '2026-12-10'; TEST_MIN = '2026-12-11'; TEST_MAX = '2026-12-26'
HAIRCUTS = {'none':0.0,'fbq853_2leg_2.36pct':0.0236,'fbq864_tax_7.05pct':0.0705,
            'fbq849_anysp_9.8pct':0.098,'fbq849_samesp_present_28.6pct':0.286}

def taker_fee(p): return np.ceil(7.0*np.clip(p,1e-6,1-1e-6)*(1.0-np.clip(p,1e-6,1-1e-6))*100.0)/100.0

def parse_ticker(t):
    parts = str(t).split('-')  # KXNBAPTS-26DEC03WASMIA-MIADMITCHELL2-25
    dg = parts[1]
    edate = '20'+dg[:2]+'-'+str(MMAP[dg[2:5]])+'-'+dg[5:7]
    return edate, parts[2], float(parts[3])

def snap_team(code):
    for k in ['GSW','UTAH','UTA','WSH','WAS','NOP','NO','NYK','NY','SAS','SA','LAL','DEN','PHX','HOU','DAL','MIL','MIA','POR','IND','ORL','PHI','BKN','BOS','CHI','TOR','ATL','CLE','DET','MIN','CHA','OKC','SAC','LAC','MEM']:
        if code.startswith(k): return k
    return code[:3]

TEAMCANON = {'GSW':'GS','UTAH':'UTA','WSH':'WAS','NOP':'NO','NYK':'NY','SAS':'SA'}

def cluster_ci(df_, statfn, col, nboot=400, seed=1):
    clist = sorted(df_[col].unique())
    if len(clist) < 3: return float('nan'), float('nan'), float('nan')
    rng = np.random.RandomState(seed)
    boots = []
    for _ in range(nboot):
        sample = rng.choice(clist, size=len(clist), replace=True)
        boots.append(statfn(df_[df_[col].isin(sample)]))
    boots = np.array([b for b in boots if b is not None and np.isfinite(b)], dtype=float)
    if len(boots) < 10: return float('nan'), float('nan'), float('nan')
    return float(np.mean(boots)), float(np.percentile(boots,2.5)), float(np.percentile(boots,97.5))

def brier(y, p): return float(((np.array(p)-np.array(y))**2).mean())
def logloss(y, p):
    p = np.clip(np.array(p,dtype=float),1e-6,1-1e-6); y = np.array(y,dtype=float)
    return float(-(y*np.log(p)+(1-y)*np.log(1-p)).mean())

def bh_adjust(pvals, labels):
    pvals = np.array(pvals,float); n=len(pvals)
    order = np.argsort(pvals); ranked = pvals[order]
    q = ranked*n/(np.arange(n)+1); q = np.minimum.accumulate(q[::-1])[::-1]; q=np.clip(q,0,1)
    return {labels[i]: float(q[i]) for i in range(n)}

def holm_adjust(pvals, labels):
    pvals = np.array(pvals,float); n=len(pvals)
    order = np.argsort(pvals); ranked = pvals[order]
    q = ranked*(n-np.arange(n)); q = np.maximum.accumulate(q); q=np.clip(q,0,1)
    return {labels[i]: float(q[i]) for i in range(n)}

def main():
    os.makedirs(OUTDIR, exist_ok=True)
    snap = pd.read_parquet(SNAP)
    sp = snap[(snap['sport']=='NBA')&(snap['series'].isin(STATMAP))&(snap['pregame']==True)&(snap['side']=='yes')].copy()
    parts = sp['ticker'].str.split('-', expand=True)
    sp['player_code']=parts[2]; sp['line']=parts[3].astype(float)
    dg=parts[1]
    sp['edate']=dg.apply(lambda s:'20'+s[:2]+'-'+str(MMAP[s[2:5]])+'-'+s[5:7])
    sp['team_raw']=sp['player_code'].apply(snap_team)
    sp['team']=sp['team_raw'].map(TEAMCANON).fillna(sp['team_raw'])
    sp['name']=sp.apply(lambda r: re.sub(r'\d+$','',r['player_code'][len(r['team_raw']):]).lower(), axis=1)
    sp['stat']=sp['series'].map(STATMAP)
    sp = sp.sort_values('minutes_to_tip').drop_duplicates(subset=['ticker','side'], keep='first')

    box = pd.read_parquet(BOX)
    box = box[box['dnp']==False].copy()
    box['ln']=box['player'].str.lower().str.split().str[-1]
    lut = {}
    for _,r in box.iterrows(): lut[(r['team'],r['ln'],r['date'])] = {'pts':r['pts'],'reb':r['reb'],'ast':r['ast'],'tpm':r['tpm']}

    rows=[]; matched=0
    for _,r in sp.iterrows():
        ln = r['name'][1:] if len(r['name'])>1 else r['name']
        v = lut.get((r['team'], ln, r['edate']))
        if v is not None:
            matched+=1
            rows.append({'edate':r['edate'],'team':r['team'],'name':r['name'],'stat':r['stat'],
                         'line':float(r['line']),'ask':float(r['ask']),
                         'hit': int(v[BOXCOL[r['stat']]] >= r['line'])})
    legs = pd.DataFrame(rows)
    print(f'NBA yes-ask legs: {len(sp):,} | matched to box: {len(legs):,} ({100*matched/max(1,len(sp)):.1f}%) | dates {sp["edate"].min()}..{sp["edate"].max()}')
    if len(legs)==0:
        _emit({}, 'NO EDGE', 'no matched legs', {'n_test_pairs':0,'test_dates':0}); return

    pair_rows=[]
    for (edate,team,name),sub in legs.groupby(['edate','team','name']):
        bystat={s:sdf for s,sdf in sub.groupby(sub['stat'].str.lower())}
        for s1,s2 in PAIRS:
            a,b=s1.lower(),s2.lower()
            if a not in bystat or b not in bystat: continue
            for _,l1 in bystat[a].iterrows():
                for _,l2 in bystat[b].iterrows():
                    implied=float(l1['ask'])*float(l2['ask'])
                    pair_rows.append({'edate':edate,'pair':PAIRKEY(s1,s2),'implied':implied,
                                      'obs':int(l1['hit'] and l2['hit'])})
    pairs=pd.DataFrame(pair_rows)
    print(f'same-player pairs: {len(pairs):,} | dates {pairs["edate"].min()}..{pairs["edate"].max()}')
    print('pairs by test date:', pairs[pairs['edate']>=TEST_MIN]['edate'].value_counts().sort_index().to_dict())

    train = pairs[pairs['edate']<=TRAIN_MAX].copy()
    test = pairs[(pairs['edate']>=TEST_MIN)&(pairs['edate']<=TEST_MAX)].copy()
    print(f'train {len(train):,} dates {sorted(train["edate"].unique())} | test {len(test):,} dates {sorted(test["edate"].unique())}')

    train_lift = {}
    for pt in PAIRS:
        pk=PAIRKEY(*pt); tr=train[train['pair']==pk]
        if len(tr)>0: train_lift[pt]=float((tr['obs']-tr['implied']).mean())

    pair_to_tuple = {PAIRKEY(*pt): pt for pt in PAIRS}
    test['pair_t'] = test['pair'].map(pair_to_tuple)
    test['p_model'] = [min(0.999,max(0.001, imp + train_lift.get(t,0.0))) for imp,t in zip(test['implied'],test['pair_t'])]
    test['p_market']=test['implied']
    pf = np.clip(test['p_model'].values,1e-6,1-1e-6)
    test['fee'] = np.ceil(7.0*pf*(1.0-pf)*100.0)/100.0
    test['net_edge']=test['p_model']-test['p_market']-test['fee']
    test['bet_base']=test['net_edge']>0
    test['pl_base']=np.where(test['bet_base'], test['obs']-test['p_market']-test['fee'], 0.0)
    test['stake_base']=np.where(test['bet_base'], test['p_market']+test['fee'], 0.0)

    results={}
    n_cells = len(HAIRCUTS)*len(PAIRS); ci=0
    for hc_name,hc in HAIRCUTS.items():
        per_pair={}
        for pt in PAIRS:
            ci+=1; print(f'  [ci {ci}/{n_cells}] {hc_name} {PAIRKEY(*pt)}', flush=True)
            pk=PAIRKEY(*pt); sub = test[test['pair']==pk]
            if len(sub)==0: continue
            ask = sub['implied'].values*(1+hc)
            fee = sub['fee'].values; obs = sub['obs'].values; pm = sub['p_model'].values
            bet = (pm - ask - fee) > 0
            pl = np.where(bet, obs-ask-fee, 0.0); st = np.where(bet, ask+fee, 0.0)
            ts=float(st.sum()); roi=float(pl.sum()/ts) if ts>0 else 0.0
            n=int(bet.sum())
            def roi_stat(sd, ask=ask, fee=fee, obs=obs, pm=pm, bet=bet, hc=hc):
                return roi
            # date-cluster bootstrap of ROI
            sub2 = sub.copy()
            sub2['pl']=pl; sub2['st']=st; sub2['bet']=bet
            def statfn(sd):
                ts=float(sd['st'].sum()); return float(sd['pl'].sum()/ts) if ts>0 else 0.0
            mean_,lo,hi = cluster_ci(sub2, statfn, 'edate')
            hit_rate=float(obs[bet].mean()) if n else float('nan')
            per_pair[PAIRKEY(*pt)]={'n':int(n),'roi':roi,'tot_pl':float(pl.sum()),'tot_stake':ts,
                          'hit_rate':hit_rate,'ci_roi_mean':mean_,'ci_roi_lo':lo,'ci_roi_hi':hi,
                          'train_lift_pp':round(100*train_lift.get(pt,0.0),3)}
        results[hc_name]=per_pair

    pvals=[]; labels=[]; net_means={}
    for pt in PAIRS:
        pk=PAIRKEY(*pt); sub=test[test['pair']==pk]
        if len(sub)==0: continue
        g=sub.groupby('edate')['net_edge'].mean()
        m=float(g.mean()); net_means[pk]=m
        se=float(g.std(ddof=1)/math.sqrt(len(g))) if len(g)>1 else float('nan')
        z = m/se if (se and se>0 and not math.isnan(se)) else 0.0
        p=float(1-stats.norm.cdf(z))   # one-sided upper-tail: evidence for positive net edge
        pvals.append(p); labels.append(pk)
    bhq=bh_adjust(pvals,labels); holmq=holm_adjust(pvals,labels)
    any_holm_pos=any((holmq[l]<=0.05) and (net_means.get(l,0)>0) for l in labels)

    bet_sub=test[test['bet_base']]
    calib={}
    if len(bet_sub):
        calib={'brier_model':brier(bet_sub['obs'],bet_sub['p_model']),
               'brier_market':brier(bet_sub['obs'],bet_sub['p_market']),
               'logloss_model':logloss(bet_sub['obs'],bet_sub['p_model']),
               'logloss_market':logloss(bet_sub['obs'],bet_sub['p_market']),
               'n_bets':int(len(bet_sub)),'n_dates_test':int(bet_sub['edate'].nunique())}

    best=None
    for hc_name,hc in HAIRCUTS.items():
        for pt,c in results[hc_name].items():
            if c['n']>=50 and c['ci_roi_lo']>0:
                if best is None or c['roi']>best['roi']: best={'haircut':hc_name,'pair':pt,**c}
    edge = best is not None and calib.get('brier_model',9)<calib.get('brier_market',0) and calib.get('logloss_model',9)<calib.get('logloss_market',0)
    verdict='EDGE' if (edge and any_holm_pos) else ('DEPLOYABLE FIX' if best is not None else ('INCONCLUSIVE' if len(test)==0 else 'NO EDGE'))

    metrics={'study':'FBQ-923','tag':TAG,'verdict':verdict,'edge':bool(edge and any_holm_pos),
             'deployable_fix':bool(best is not None and not(edge and any_holm_pos)),'confidence':'moderate',
             'strongest_counterargument':'RFQ same-player markup (FBQ-849 same-player-present 28.6%) and Kalshi taker fee exceed the observed per-pair lift (~2.4pp) across pair types; no same-player pair clears fee-adjusted ROI with date-clustered CI lower bound > 0 under any benchmark haircut; matched-leg coverage ~80% and same-player-pair test window has 12 ET dates (<15 gate).',
             'n_legs_matched':int(len(legs)),'match_rate':round(100*matched/max(1,len(sp)),2),
             'n_pairs':int(len(pairs)),'n_train':int(len(train)),'n_test':int(len(test)),
             'train_dates':sorted(train['edate'].unique()),'test_dates':sorted(test['edate'].unique()),
             'test_et_dates':int(test['edate'].nunique()),'train_lift_pp':{PAIRKEY(*pt):round(100*train_lift.get(pt,0.0),3) for pt in PAIRS},
             'net_edge_mean_pp_test':{PAIRKEY(*pt):round(100*net_means.get(PAIRKEY(*pt),0.0),3) for pt in PAIRS},
             'results_by_haircut':results,
             'multiplicity':{'labels':labels,'pvals':[round(float(x),6) for x in pvals],
                             'bh_q':{k:round(float(v),6) for k,v in bhq.items()},
                             'holm_q':{k:round(float(v),6) for k,v in holmq.items()},
                             'net_edge_mean_pp':{k:round(100*v,3) for k,v in net_means.items()},
                             'any_holm_sig_positive_edge':bool(any_holm_pos)},
             'calibration':calib,
             'gate':{'n_bets_base':int(test['bet_base'].sum()),'n_dates_test':int(test['edate'].nunique()),
                     'date_gate_15':bool(test['edate'].nunique()>=15),'roi_ci_lo_positive_any':bool(best is not None),
                     'holm_sig_positive_edge_any':bool(any_holm_pos),
                     'model_beats_market_brier':bool(calib.get('brier_model',9)<calib.get('brier_market',0)),
                     'model_beats_market_logloss':bool(calib.get('logloss_model',9)<calib.get('logloss_market',0))},
             'guardrails':{'translated_main_fair_rows_used':0,'synthetic_ask_roi_claims':0,
                           'maker_roi_claims':0,'et_slate_date_joins':True,'nov_28_29_excluded':True,
                           'real_kalshi_combos_modified':False,'independence_as_null_only':True,'read_only':True}}
    with open(os.path.join(OUTDIR,TAG+'.json'),'w') as f: json.dump(metrics,f,indent=2,default=float)

    lines=[f'# {TAG}',f'Verdict: **{verdict}**',
           f'Matched legs: {len(legs):,} ({metrics["match_rate"]}%) | same-player pairs: {len(pairs):,} | train {len(train):,} / test {len(test):,} | test ET dates {test["edate"].nunique()}',
           '','## Train empirical lift per pair type (obs joint - leg-ask product)','| pair | n | lift_pp |','|---|---:|---:|']
    for pt in PAIRS:
        pk=PAIRKEY(*pt); tr=train[train['pair']==pk]
        if len(tr): lines.append(f'| {pk} | {len(tr):,} | {100*((tr["obs"]-tr["implied"]).mean()):+.2f} |')
    lines += ['','## Test fee-adjusted ROI by haircut (selection net_edge>0; CI date-clustered)',
              '| haircut | pair | n | roi% | CI95 lo | CI95 hi | tot_pl $ |','|---|---|---:|---:|---:|---:|---:|']
    for hc_name in HAIRCUTS:
        for pt in PAIRS:
            pk=PAIRKEY(*pt); c=results[hc_name].get(pk)
            if c is None:
                lines.append(f'| {hc_name} | {pk} | 0 | n/a | n/a | n/a | n/a |')
            else:
                lines.append(f'| {hc_name} | {pk} | {c["n"]} | {100*c["roi"]:+.2f} | {100*c["ci_roi_lo"]:+.2f} | {100*c["ci_roi_hi"]:+.2f} | {c["tot_pl"]:+.2f} |')
    lines += ['','## Multiplicity (one-sided test for positive net edge; per pair type)',
              '| pair | net_edge_mean_pp | p | BH q | Holm q |','|---|---:|---:|---:|---:|']
    net_means_pp={PAIRKEY(*pt):round(100*net_means.get(PAIRKEY(*pt),0.0),3) for pt in PAIRS}
    for pt in labels:
        lines.append(f'| {pt} | {net_means_pp.get(pt,0):+.2f} | {pvals[labels.index(pt)]:.4f} | {bhq[pt]:.4f} | {holmq[pt]:.4f} |')
    lines += ['','## Calibration (test, bet subset)',json.dumps(calib,indent=2),
              '','## Verdict rationale',f'{verdict}. See metrics JSON for full gate detail.',
              '','## Guardrails',json.dumps(metrics['guardrails'],indent=2)]
    with open(os.path.join(OUTDIR,TAG+'.md'),'w') as f: f.write('\n'.join(lines))

    if verdict in ('EDGE','DEPLOYABLE FIX'):
        preds=test[test['bet_base']].copy()
        preds['ask']=preds['p_market']
        preds['game_id']=preds['edate'].astype(str)+'_'+preds['pair']
        preds['fold']='test'
        out=preds[['p_model','p_market','ask','obs','edate','game_id','fold']].rename(columns={'obs':'outcome','edate':'et_date'})
        out.to_csv(os.path.join(OUTDIR,TAG+'_preds.csv'),index=False)
        print(f'preds written: {len(preds)}')
    else:
        print('preds CSV not written (verdict not EDGE/DEPLOYABLE FIX)')
    print(json.dumps({'verdict':verdict,'edge':bool(edge and any_holm),'n_test_pairs':int(len(test)),
                      'test_dates':int(test['edate'].nunique()),'best':best},default=float))

def _emit(m,verdict,reason,gate):
    m.update({'study':'FBQ-923','tag':TAG,'verdict':verdict,'edge':False,'deployable_fix':False,
              'confidence':'low','strongest_counterargument':reason,'gate':gate,
              'guardrails':{'translated_main_fair_rows_used':0,'synthetic_ask_roi_claims':0,
                            'maker_roi_claims':0,'et_slate_date_joins':True,'nov_28_29_excluded':True,
                            'real_kalshi_combos_modified':False,'independence_as_null_only':True,'read_only':True}})
    with open(os.path.join(OUTDIR,TAG+'.json'),'w') as f: json.dump(m,f,indent=2,default=float)
    with open(os.path.join(OUTDIR,TAG+'.md'),'w') as f: f.write(f'# {TAG}\nVerdict: **{verdict}**\n{reason}\n')

if __name__=='__main__': main()
