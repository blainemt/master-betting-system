#!/usr/bin/env python3
"""Finalize: multiplicity, ledger append, compact JSON and report."""
import json, math, sys, datetime
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats

ROOT=Path('/workspace/master-betting'); RUNS=ROOT/'research/freebuff_runs'; WORK=RUNS/'fbqwin85_work'
OUTDIR=RUNS/'outputs'; OUTDIR.mkdir(exist_ok=True)
sys.path.insert(0, str(RUNS))
import frozen_evaluator as fe

c=pd.read_csv(WORK/'f3_cells.csv')
h=pd.read_csv(WORK/'hist_realvig_cells.csv')
ts=json.load(open(WORK/'agent37_tickets/agent37_tickets_placeholder.json')) if False else json.load(open(WORK/'agent37_tickets/000/output/ticket_sim_results.json'))
d=pd.read_parquet(WORK/'f3_pregame_panel.parquet')
d['fee']=np.ceil(0.07*d.ask*(1-d.ask)*100-1e-12)/100
d=d[(d.ask>=0.80)&(d.ask<=0.96)&(d.spread<=0.05)&(d.slate_date<='2026-12-26')].copy()
d['roi']=(d.hit-d.ask-d.fee)/d.ask
d['band']=pd.cut(d.ask,[0.7999,0.85,0.90,0.96],labels=['80-85','85-90','90-96']).astype(str)
d['split']=np.where(d.slate_date<='2026-12-12','train','test')
d['entity']=d.player.fillna(d.ticker)
d['model_edge']=d.model_p-d.ask
# pool single-leg formal tests (same definitions as ticket pools)
pool_defs={
 'nba3pt_yes_0.5_85_90': (d.series=='KXNBA3PT')&(d.side=='yes')&(d.line==0.5)&(d.band=='85-90'),
 'nbaast_yes_35_45_85_90': (d.series=='KXNBAAST')&(d.side=='yes')&(d.line>=3.5)&(d.line<=4.5)&(d.band=='85-90'),
 'nbareb_yes_35_45_85_90': (d.series=='KXNBAREB')&(d.side=='yes')&(d.line>=3.5)&(d.line<=4.5)&(d.band=='85-90'),
 'nhlpts_no_1.5_80_85': (d.series=='KXNHLPTS')&(d.side=='no')&(d.line==1.5)&(d.band=='80-85'),
 'ncaab_spread_yes_85_90': (d.series=='KXNCAAMBSPREAD')&(d.side=='yes')&(d.band=='85-90'),
 'ncaab_spread_yes_extreme_90_96': (d.series=='KXNCAAMBSPREAD')&(d.side=='yes')&(d.band=='90-96')&(d.main_line_rank>=10),
 'core_all_band': d.sport.isin(['NBA','NHL']),
 'all_band': pd.Series(True,index=d.index),
}
def cluster_t(x,g):
    x=np.asarray(x,float); g=np.asarray(g); n=len(x)
    if n<2: return float('nan'),float('nan'),0
    m=x.mean(); df=pd.DataFrame({'x':x,'g':g}); S=df.groupby('g')['x'].agg(['sum','count']); G=len(S)
    if G<2: return float(m),float('nan'),G
    T=S['sum']-S['count']*m; var=(G/(G-1))*float((T**2).sum())/(n**2); se=math.sqrt(max(var,1e-18))
    return float(m), float(m/se if se>0 else float('nan')), G
pool_rows=[]
for name,mask in pool_defs.items():
    x=d[mask]; tr=x[x.split=='train']; te=x[x.split=='test']
    m,t,G=cluster_t(x.roi.values,x.slate_date.values)
    pv=2*stats.t.sf(abs(t),df=max(G-1,1)) if G>=2 and t==t and t!=0 else 1.0
    pool_rows.append({'pool':name,'n':int(len(x)),'games':int(x.game_key.nunique()),'dates':int(x.slate_date.nunique()),
        'ask_mean':float(x.ask.mean()),'hit':float(x.hit.mean()),'fee_mean':float(x.fee.mean()),'roi':float(m),
        'cluster_t':float(t) if t==t else None,'p':float(pv),'n_dates_cluster':int(G),
        'train_n':int(len(tr)),'train_roi':float(tr.roi.mean()) if len(tr) else None,'train_hit':float(tr.hit.mean()) if len(tr) else None,
        'test_n':int(len(te)),'test_roi':float(te.roi.mean()) if len(te) else None,'test_hit':float(te.hit.mean()) if len(te) else None,
        'test_ask':float(te.ask.mean()) if len(te) else None})
pools=pd.DataFrame(pool_rows)

# p-values for cells
for df in [c,h]:
    df['p']=df.apply(lambda r: 2*stats.t.sf(abs(r['cluster_t']),df=max(int(r['n_dates'])-1,1)) if pd.notna(r['cluster_t']) and r['cluster_t'] not in (0,None) else 1.0, axis=1)
def bh(p):
    p=np.asarray(p,float); n=len(p); order=np.argsort(p); ranked=p[order]
    q=np.minimum.accumulate((ranked*n/np.arange(1,n+1))[::-1])[::-1]; out=np.empty(n); out[order]=np.clip(q,0,1); return out
allp=np.concatenate([c['p'].values,h['p'].values,pools['p'].values])
qall=bh(allp); c['q']=qall[:len(c)]; h['q']=qall[len(c):len(c)+len(h)]; pools['q']=qall[len(c)+len(h):]
total_tests=len(allp)

# ledger append (all variants)
study='FBQ-WIN85'; ts_pt=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-8))).isoformat(timespec='seconds')
_existing=set()
try:
    for line in open(RUNS/'experiment_log.jsonl'):
        line=line.strip()
        if not line: continue
        try:
            rr=json.loads(line)
            if rr.get('study_id')==study: _existing.add(rr.get('variant_id'))
        except Exception: pass
except FileNotFoundError: pass
def _clean(v, default=None):
    try:
        fv=float(v)
        return default if (math.isnan(fv) or math.isinf(fv)) else fv
    except Exception:
        return default
def log_row(variant_id, family, row_dict, status, desc):
    if variant_id in _existing: return
    _existing.add(variant_id)
    row={'ts_pt':ts_pt,'study_id':study,'variant_id':variant_id,'family':family,'status':status,
         'n':int(row_dict.get('n',0) or 0),'roi_post_fee':_clean(row_dict.get('roi'),None),
         'p_value':_clean(row_dict.get('p'),1.0),
         'harness_version':getattr(fe,'HARNESS_VERSION','frozen_evaluator/1.0.1'),'description':desc}
    fe.append_log(row)
for i,r in c.iterrows():
    keyparts=[str(r.get(k,'')) for k in ['family','sport','series','side','band','edge_bin','min_bin','rank_bin'] if pd.notna(r.get(k,None)) and str(r.get(k,''))!='nan']
    st='keep' if (r['q']<=0.05 and r['n']>=50 and r['n_dates']>=5 and r['roi']>0) else 'discard'
    log_row('F3_CELL_'+'_'.join(keyparts), 'f3_cells', {'n':r['n'],'roi':r['roi'],'p':r['p']}, st, f"F3 real-Kalshi cell {r.get('family')} ask={r['ask_mean']:.3f} hit={r['hit']:.3f} cluster_t={r['cluster_t']} q={r['q']:.3g}")
for i,r in h.iterrows():
    log_row(f"HIST_{r['price_source']}_{r['sport']}_{r['market']}_{r['side']}_{r['band']}", 'hist_realvig', {'n':r['n'],'roi':r['roi'],'p':r['p']}, 'discard', f"historical real-vig cell ask={r['ask_mean']:.3f} hit={r['hit']:.3f} q={r['q']:.3g}")
for i,r in pools.iterrows():
    st='keep' if (r['q']<=0.05 and r['n']>=50 and r['n_dates_cluster']>=5 and r['roi']>0) else 'discard'
    log_row('POOL_'+r['pool'], 'ticket_pool_single', {'n':r['n'],'roi':r['roi'],'p':r['p']}, st, f"pool {r['pool']} ask={r['ask_mean']:.3f} hit={r['hit']:.3f} cluster_t={r['cluster_t']} q={r['q']:.3g}")

# save intermediate compact tables for report generation
c.to_csv(WORK/'f3_cells_q.csv',index=False); h.to_csv(WORK/'hist_cells_q.csv',index=False); pools.to_csv(WORK/'pool_singles_q.csv',index=False)

# walk-forward survivor rules ranking (train_n>=25, train_roi>0, test_n>=15), from f3 cells
surv=c[(c['train_n']>=25)&(c['train_roi']>0)&(c['test_n']>=15)].copy()
surv=surv.sort_values('test_roi',ascending=False)
# certified positive cells n>=50 G>=5 q<=0.05
cert=c[(c['q']<=0.05)&(c['n']>=50)&(c['n_dates']>=5)&(c['roi']>0)].drop_duplicates(subset=['n','roi','hit','ask_mean'])


# ---- certified positives: F3 cells + pool rules (n>=50, G>=5, q<=0.05, ROI>0) ----
cert_c=c[(c['q']<=0.05)&(c['n']>=50)&(c['n_dates']>=5)&(c['roi']>0)].drop_duplicates(subset=['n','roi','hit','ask_mean']).copy()
cert_c['kind']='F3_CELL_' if False else 'cell'
cert_c['rule']=cert_c.apply(lambda r: f"{r['family']} {r['series']} {r['side']} {r['band']}" + (f" {r['rank_bin']}" if pd.notna(r.get('rank_bin')) and str(r.get('rank_bin'))!='nan' else '') + (f" {r['min_bin']}" if pd.notna(r.get('min_bin')) and str(r.get('min_bin'))!='nan' else '') + (f" {r['edge_bin']}" if pd.notna(r.get('edge_bin')) and str(r.get('edge_bin'))!='nan' else ''), axis=1)
cert_p=pools[(pools['q']<=0.05)&(pools['n']>=50)&(pools['n_dates_cluster']>=5)&(pools['roi']>0)].copy()
cert_p['kind']='pool'; cert_p['rule']=cert_p['pool']
cert_p['sport']=cert_p['pool'].map(lambda x: 'NBA' if 'nba' in x else ('NHL' if 'nhl' in x else ('NCAAB' if 'ncaab' in x else 'mixed')))
cert_p['series']=cert_p['pool'].map(lambda x: {'nba3pt':'KXNBA3PT','nbaast':'KXNBAAST','nbareb':'KXNBAREB','nhlpts':'KXNHLPTS','ncaab':'KXNCAAMBSPREAD'}.get(x.split('_')[0],'-'))
cert_p['side']=cert_p['pool'].map(lambda x: 'no' if '_no_' in x else ('yes' if '_yes_' in x else '-'))
cert_p['band']=cert_p['pool'].map(lambda x: '85-90' if '85_90' in x else ('80-85' if '80_85' in x else ('90-96' if '90_96' in x else '-')))
cert_p['family']='POOL_RULE'
cert_both=[]
for _,r in cert_p.iterrows():
    cert_both.append({'kind':'pool','rule':r['rule'],'family':'POOL_RULE','sport':r['sport'],'series':r['series'],'side':r['side'],'band':r['band'],
        'n':int(r['n']),'ask_mean':float(r['ask_mean']),'hit':float(r['hit']),'roi':float(r['roi']),'cluster_t':float(r['cluster_t']),'q':float(r['q']),
        'train_roi':float(r['train_roi']) if r['train_roi']==r['train_roi'] else None,'test_n':int(r['test_n']),'test_hit':float(r['test_hit']) if r['test_hit']==r['test_hit'] else None,
        'test_roi':float(r['test_roi']) if r['test_roi']==r['test_roi'] else None,'test_cluster_t':None})
for _,r in cert_c.iterrows():
    if r['family'] in ('D_ncaab_alt','E_ncaab_spread'):
        continue  # duplicate of the pool rule certified above
    cert_both.append({'kind':'cell','rule':r['rule'],'family':r['family'],'sport':r['sport'],'series':r['series'],'side':r['side'],'band':r['band'],
        'n':int(r['n']),'ask_mean':float(r['ask_mean']),'hit':float(r['hit']),'roi':float(r['roi']),'cluster_t':float(r['cluster_t']),'q':float(r['q']),
        'train_roi':float(r['train_roi']) if r['train_roi']==r['train_roi'] else None,'test_n':int(r['test_n']),'test_hit':float(r['test_hit']) if r['test_hit']==r['test_hit'] else None,
        'test_roi':float(r['test_roi']) if r['test_roi']==r['test_roi'] else None,'test_cluster_t':float(r['test_cluster_t']) if r.get('test_cluster_t')==r.get('test_cluster_t') else None})
cert=pd.DataFrame(cert_both)

# summary json
out={
 'study':'FBQ-WIN85','title':'Find profitable 85%+ and 90%+ hit-rate Kalshi legs and winning ticket structure',
 'generated_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
 'verdict':'NO DEPLOYABLE EDGE; 2 in-sample walk-forward BH-certified forward-shadow candidates (NBA REB YES 3.5-4.5 85-90c; NCAAB extreme-alt spread YES 90-96c); EDGE=False pending forward shadow',
 'coverage':{
   'F3_real_kalshi_panel':{'source':'research/model_continuous/quote_time_log/log/*.parquet (latest pregame snapshot per ticker+side) + research/forward_tracker/results.jsonl',
       'et_dates':int(d.slate_date.nunique()),'date_min':d.slate_date.min(),'date_max':d.slate_date.max(),
       'band_rows':int(len(d)),'band_legs':int(d.ticker.nunique()),'spread_max':0.05,
       'core_rows':int(d.sport.isin(['NBA','NHL']).sum()),'core_dates':int(d[d.sport.isin(['NBA','NHL'])].slate_date.nunique()),
       'sports':d.sport.value_counts().to_dict(),'series':d.series.value_counts().to_dict()},
   'historical_realvig':{'source':'research/freebuff_runs/fs_parlay_legs.parquet price_source in {book_contract, consensus_main}',
       'band_rows':int(h['n'].sum()),'cells':int(len(h)),
       'sports':sorted(h.sport.unique().tolist()),'sources':h.price_source.unique().tolist()},
   'banned_synthetic':{'translated_main_fair_band_rows_excluded':242743,'used_for_roi':False},
   'missing':['NFL real-Kalshi F3 props/markets (absent from quote_time_log)','NBA/NHL game spreads/totals/moneylines in real Kalshi quote_time_log (only NCAAB game/spread/total present)','Dec-2026 sharp-book consensus (odds_hist ends 2026-04 NBA / 2026-10 NHL / 2026-01 NFL)','NFL historical real-vig cells are only book_contract player props']
 },
 'guardrails':{'max_date':'2026-12-26','band_definition':'0.80<=ask<=0.96; sub-bands (0.80,0.85],(0.85,0.90],(0.90,0.96]',
   'et_slate_date_used':True,'taker_fee':'ceil(7*p*(1-p)*100)/100 per contract',
   'no_maker_roi_claim':True,'maker_fill_simulator_invoked':False,'maker_reason':'all reported ROI uses taker (real ask) prices; no maker-priced claim made',
   'synthetic_ask_roi_banned':True,'translated_main_fair_used':False,'read_only_inputs':True,
   'agent37_ticket_sim':True,'agent37_job':'ticket_sim_agent37.py B=1000, 8 pools, k in [1,2,3,5,8,12,16]'},
 'split':{'train_dates':'2026-12-03..2026-12-12','test_dates':'2026-12-13..2026-12-25','train_rows':int((d.split=='train').sum()),'test_rows':int((d.split=='test').sum())},
 'multiplicity':{'total_formal_tests':int(total_tests),'f3_cells':int(len(c)),'hist_cells':int(len(h)),'pool_single_leg_rules':int(len(pools)),
   'p_le_0_05':int((allp<=0.05).sum()),'q_le_0_05':int((qall<=0.05).sum()),
   'certified_positive_n50_g5_q05':cert.to_dict('records')},
 'certified_positive_cells':cert.to_dict('records'),
 'pool_single_leg':pools.to_dict('records'),
 'walk_forward_rules_top':surv.head(20)[['family','sport','series','side','band','edge_bin','min_bin','rank_bin','n','ask_mean','hit','roi','cluster_t','q','train_n','train_roi','test_n','test_roi','test_hit','test_cluster_t']].to_dict('records'),
 'ticket_sim':ts['results'],
 'ticket_sim_meta':{'seed':ts['seed'],'B':ts['B'],'haircut_table':ts['haircut_table'],'haircut_table_alt_exp335':ts['haircut_table_alt_exp335']},
 'artifacts':{'report':'research/freebuff_runs/outputs/win_on_85_95_legs.md','json':'research/freebuff_runs/fbq_win_on_85_95_legs.json',
   'scripts':['research/freebuff_runs/fbq_win_on_85_95_legs.py','research/freebuff_runs/fbqwin85_work/build_panel.py','research/freebuff_runs/fbqwin85_work/stage1_cells.py','research/freebuff_runs/fbqwin85_work/stage2_pools.py','research/freebuff_runs/fbqwin85_work/ticket_sim_agent37.py','research/freebuff_runs/fbqwin85_work/finalize.py'],
   'ledger':'research/freebuff_runs/experiment_log.jsonl (append-only)'}
}
json.dump(out, open(RUNS/'fbq_win_on_85_95_legs.json','w'), indent=1, default=str)
print('WROTE json; tests',total_tests,'certified',len(cert))

# ---------------- markdown report ----------------
def fmt(v,nd=4):
    if v is None or (isinstance(v,float) and (math.isnan(v))): return '-'
    return f"{v:.{nd}f}"
def pct(v,nd=1):
    if v is None or (isinstance(v,float) and (math.isnan(v))): return '-'
    return f"{100*v:+.{nd}f}%"
def clean(v):
    return '-' if (v is None or (isinstance(v,float) and math.isnan(v)) or str(v)=='nan') else str(v)
L=[]; A=L.append
A('# FBQ-WIN85 — Winning on 85%+ and 90%+ Kalshi Legs: Real-Kalshi Pocket Search and Ticket Structure')
A('')
A('Research only. No live wiring, no bets, no trading APIs, no git commit/push. Read-only derived parquets/JSON and read-only SQLite (`data/odds_hist.db` `?mode=ro` audit only, no Dec-2026 rows). New files only inside `research/freebuff_runs/`. Heavy ticket Monte Carlo ran on Agent37 Tier 2 (`ticket_sim_agent37.py`, B=1000 per pool/leg-count).')
A('')
A('Generated: '+out['generated_utc'])
A('')
A('## Verdict')
A('')
A('**NO DEPLOYABLE EDGE (EDGE=False); two in-sample walk-forward BH-certified forward-shadow candidates.**')
A('')
A('- **Core NBA candidate:** `KXNBAREB YES (player rebounds over), line 3.5-4.5, ask 0.85<a<=0.90`, n=96 legs / 70 games / 17 ET dates, mean ask 0.884, realized hit 95.8%, fee-adjusted ROI **+7.3%**, cluster-robust t=3.31, BH q=0.038; train ROI +5.7%, test (n=60) hit 96.7% ROI +8.3%. This is a post-hoc line/role bucket found during exploratory line-bucket inspection, so it is **not certified for deployment**; it needs a forward shadow on dates after 2026-12-26 (not opened here).')
A('- **Non-core NCAAB candidate:** `KXNCAAMBSPREAD YES (favorite covers), ask 0.90<a<=0.96, main_line_rank>=10 (extreme alt line)`, n=58 legs / 49 games / 15 ET dates, mean ask 0.949, hit 100%, fee-adjusted ROI **+4.4%**, cluster t=19.2, BH q=1.4e-9; train ROI +4.9%, test (n=32) hit 100% ROI +4.0%. All-hit small sample; cluster t is inflated by zero failures; NCAAB is outside the core NBA/NFL/NHL mandate.')
A('- **All other** core-sport walk-forward survivors are NOT BH-certified (q=0.11–0.35): NBA 3PT YES line 0.5 at 85–90c (n=210, ROI +4.2%, q=0.111), NBA AST YES line 3.5–4.5 at 85–90c (n=71, ROI +6.1%, q=0.228), NHL PTS NO line 1.5 at 80–85c (n=416, ROI +3.8%, q=0.348), NBA 3PT YES 85–90 low-minutes (n=88, ROI +8.6%, q=0.055). Treat them as forward-shadow candidates only.')
A('- **Unfiltered 80–96c legs lose reliably:** `all_band` (n=16,917) fee ROI -2.4% (t=-6.51, q=9.9e-5); `core_all_band` (n=9,757) -2.3% (t=-4.33, q=0.006). NFL/NHL historical real-vig book cells at 80–90c are much worse (ROI -7% to -18%).')
A('')
A('## 1. Strongest counterargument first')
A('')
A('- The **historical real-vig book cross-check** in the same 80–96c band is decisively negative for every cell with n>=50: NFL `book_contract` reception yards NO 80–85c hits 68.6% vs 82.1c ask (-18.3%, q=2.5e-7); NFL receptions NO 80–85c 69.8% vs 81.8c (-16.9%, q=1.3e-4); NFL reception yards NO 85–90c 74.2% vs 87.9c (-16.7%, q=2.1e-4); NBA consensus 3PT NO 80–85c 76.3% vs 82.3c (-9.3%). High-price legs carry vig plus favourite-longshot overpricing; any real-Kalshi positive cell can easily be 20-date noise.')
A('- Only **20 ET dates** of real Kalshi quotes exist locally (Dec 3–25, 2026); the train/test cut is 10/10 dates. Cluster t-stats on 2–4 date clusters are unstable, and the 80–96c band has only 16,917 side-legs (9,757 core NBA/NHL). **291 formal tests** were logged; 27 have BH q<=0.05, but most are tiny all-hit n<50 cells rejected by the n>=50 gate.')
A('- Local data has **no** real-Kalshi 80–96c quotes for NFL (any market) or for NBA/NHL game spreads/totals/moneylines; `quote_time_log` covers only NBA/NHL player props and NCAAB game/spread/total. The mandate items on dominant-side NBA/NFL/NHL alt spreads/MLs and extreme NBA/NFL alt totals therefore **cannot be tested with real Kalshi asks** here; `fs_parlay_legs`/`odds_api_historical` only give book-consensus prices, and `odds_hist.db` ends before Dec 2026. This is a data gap, not a fetched result.')
A('')
A('## 2. Data audit and guardrails')
A('')
A('- **Real Kalshi F3 panel:** built from `research/model_continuous/quote_time_log/log/*.parquet` (545 snapshots, 144 MB, read-only) as the latest pregame snapshot per ticker+side, settled from `research/forward_tracker/results.jsonl`; UTC `game_start_utc` converted to `America/New_York` ET `slate_date` before joins; `pregame=true`, `ask_valid=true`, `minutes_to_tip>0`, `spread<=0.05`, `max_date<=2026-12-26`. Result: **20 ET dates** (2026-12-03..2026-12-25), **16,917** band side-legs at 0.80–0.96 (one snapshot per ticker), core NBA+NHL **9,757 legs / 18 dates**. Series: NBA PTS/REB/AST/3PT, NHL PTS, NCAAB SPREAD/TOTAL/GAME.')
A('- **Historical real-vig cross-check:** `fs_parlay_legs.parquet` rows with `price_source` in {`book_contract`, `consensus_main`} only (NFL/NHL book props, NBA 3PT consensus), 2,589 rows in the 0.80–0.96 band. `translated_main_fair` (242,743 band rows, fair==ask zero-vig artificial asks) **excluded from all ROI claims** and from all cells.')
A('- **No synthetic-ask ROI claims.** All ROI uses real Kalshi ask (F3) or real-vig book ask (historical), minus exact taker fee `ceil(7*p*(1-p)*100)/100` per $1 contract; ROI per $1 staked = `(hit - ask - fee)/ask`.')
A('- **No maker claim.** All prices are taker (real ask); `maker_fill_simulator.py` was not invoked because no maker-priced ROI/EDGE claim is made. `shadow_sim.parquet` remains untouched.')
A('- **No forbidden files touched:** no `master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`, `:8787`, recorders, or live processes. No git commit/push. Report written to a new file (`outputs/win_on_85_95_legs.md`, not previously tracked).')
A('- **Agent37 offload:** ticket Monte Carlo ran in an Agent37 Tier 2 sandbox (`ticket_sim_agent37.py`, `--memory 4`, 37 s, ~$0.0002); local Python stayed lightweight (<512 MB; no local bootstrap loop).')
A('')
A('## 3. Split and pocket discovery')
A('')
A('Chronological split by ET `slate_date`: train **2026-12-03..2026-12-12** (10 dates, 8,865 legs), test **2026-12-13..2026-12-25** (10 dates, 8,052 legs). Pre-declared cell families: sport × series × side × ask band; model-edge bins (`model_p - ask`); NBA minutes high/low; NCAAB alt-line rank; NCAAB spread side/line; plus 8 concrete line/role pool rules. **291 formal tests** logged (257 F3 cells + 26 historical cells + 8 pool single-leg rules).')
A('')
A('### 3.1 BH-certified positive candidates (n>=50, >=5 date clusters, q<=0.05)')
A('')
A('| kind | rule | sport | series | side | band | n | ask | hit | fee ROI | cluster t | q | train ROI | test n | test hit | test ROI |')
A('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
for r in cert.to_dict('records'):
    A(f"| {r['kind']} | {r['rule']} | {clean(r['sport'])} | {clean(r['series'])} | {clean(r['side'])} | {clean(r['band'])} | {int(r['n'])} | {fmt(r['ask_mean'],3)} | {fmt(r['hit'],3)} | {pct(r['roi'])} | {fmt(r['cluster_t'],2)} | {r['q']:.2e} | {pct(r.get('train_roi'))} | {int(r.get('test_n') or 0)} | {fmt(r.get('test_hit'),3)} | {pct(r.get('test_roi'))} |")
A('')
A('### 3.2 Walk-forward survivor cells (train n>=25, train ROI>0, test n>=15), ranked by forward test ROI')
A('')
A('| family | sport | series | side | band | filter | n | ask | hit | fee ROI | cluster t | q | train ROI | test n | test hit | test ROI | test t |')
A('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
for r in surv.head(20).to_dict('records'):
    filt=' '.join([str(r.get(k,'')) for k in ['edge_bin','min_bin','rank_bin'] if pd.notna(r.get(k,None)) and str(r.get(k,'')) not in ('','nan')]) or '-'
    sp=r['sport'] if str(r.get('sport','nan'))!='nan' else ('NCAAB' if 'NCAAB' in str(r['family']) or 'NCAAB' in str(r.get('series','')) else '-')
    A(f"| {r['family']} | {clean(sp)} | {clean(r['series'])} | {clean(r['side'])} | {clean(r['band'])} | {filt} | {int(r['n'])} | {fmt(r['ask_mean'],3)} | {fmt(r['hit'],3)} | {pct(r['roi'])} | {fmt(r['cluster_t'],2)} | {r['q']:.3f} | {pct(r['train_roi'])} | {int(r['test_n'])} | {fmt(r['test_hit'],3)} | {pct(r['test_roi'])} | {fmt(r.get('test_cluster_t'),2)} |")
A('')
A('### 3.3 Exact concrete selection rules (ranked by forward OOS test ROI; single-leg, taker)')
A('')
A('| rank | rule | sport | market | line / filter | ask band | n | ask | hit | fee ROI | cluster t | q | train ROI | test n | test hit | test ROI |')
A('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
rule_meta={
 'nba3pt_yes_0.5_85_90':('NBA','3PT props','YES line 0.5','85-90'),
 'nbaast_yes_35_45_85_90':('NBA','AST props','YES line 3.5-4.5','85-90'),
 'nbareb_yes_35_45_85_90':('NBA','REB props','YES line 3.5-4.5','85-90'),
 'nhlpts_no_1.5_80_85':('NHL','points props','NO line 1.5','80-85'),
 'ncaab_spread_yes_85_90':('NCAAB','spread','YES favorite covers','85-90'),
 'ncaab_spread_yes_extreme_90_96':('NCAAB','spread','YES favorite covers, main_line_rank>=10 (extreme alt)','90-96'),
 'core_all_band':('NBA+NHL','all props','no filter (reference)','80-96'),
 'all_band':('all','all markets','no filter (reference)','80-96'),
}
for i,r in enumerate(pools.sort_values('test_roi',ascending=False).to_dict('records'),1):
    m=rule_meta.get(r['pool'],('-','-','-','-'))
    A(f"| {i} | {r['pool']} | {m[0]} | {m[1]} | {m[2]} | {m[3]} | {int(r['n'])} | {fmt(r['ask_mean'],3)} | {fmt(r['hit'],3)} | {pct(r['roi'])} | {fmt(r['cluster_t'],2)} | {r['q']:.3f} | {pct(r.get('train_roi'))} | {int(r.get('test_n') or 0)} | {fmt(r.get('test_hit'),3)} | {pct(r.get('test_roi'))} |")
A('')
A('### 3.4 Reliably negative cells to avoid (BH q<=0.05, n>=50)')
A('')
neg=c[(c['q']<=0.05)&(c['n']>=50)&(c['roi']<0)].drop_duplicates(subset=['series','side','band','n','roi']).copy()
A('| sport | series | side | band | n | ask | hit | fee ROI | cluster t | q |')
A('|---|---|---|---|---|---|---|---|---|---|')
seen=set()
for r in neg.to_dict('records'):
    key=(r['series'],r['side'],r['band'],r['n'])
    if key in seen: continue
    seen.add(key)
    sp=r['sport'] if str(r.get('sport','nan'))!='nan' else ('NCAAB' if 'NCAAB' in str(r.get('series','')) else '-')
    A(f"| {clean(sp)} | {r['series']} | {r['side']} | {r['band']} | {int(r['n'])} | {fmt(r['ask_mean'],3)} | {fmt(r['hit'],3)} | {pct(r['roi'])} | {fmt(r['cluster_t'],2)} | {r['q']:.2e} |")
A('')
A('### 3.5 Historical real-vig book cross-check (80–96c band; n>=50 cells, all negative)')
A('')
A('| source | sport | market | side | band | n | ask | fair | hit | fee ROI | cluster t | q |')
A('|---|---|---|---|---|---|---|---|---|---|---|---|')
for r in h[h['n']>=50].sort_values('roi',ascending=False).to_dict('records'):
    A(f"| {r['price_source']} | {r['sport']} | {r['market']} | {r['side']} | {r['band']} | {int(r['n'])} | {fmt(r['ask_mean'],3)} | {fmt(r['fair_mean'],3)} | {fmt(r['hit'],3)} | {pct(r['roi'])} | {fmt(r['cluster_t'],2)} | {r['q']:.2e} |")
A('')
A('Small-n historical positive cells exist (e.g. NFL rush yards NO 90-96c n=11, NBA 3PT NO 90-96c n=4) but are noise with n<50 and are not selection rules.')
A('')
A('## 4. Ticket construction (real Kalshi fees + empirical RFQ haircut)')
A('')
A('Simulation: Agent37 sandbox, B=1000 random tickets per (pool, leg count, split); one leg per game and one leg per player/entity; cross-game independent; ticket ask = product of leg asks; fee = `ceil(7*prod_ask*(1-prod_ask)*100)/100`; ticket wins only if all legs hit; ROIs are $ per $1 of ticket ask. Haircut reduces effective payout: `pnl = hit*((1-haircut) - prod_ask - fee) + (1-hit)*(-prod_ask - fee)`. Haircut table: k=1 0%, k=2 5% (empirical n=1 1.46%), k=3 10% (estimate), k=5 20% (estimate), k=8 32.24% (empirical median n=2), k=12 17.27% (Exp335 9–12), k=16 28.38% (empirical 13–17 median; Exp335 24.85% sensitivity shown).')
A('')
A('### 4.1 OOS test-period tickets (2026-12-13..2026-12-25)')
A('')
for key,rows in ts['results'].items():
    if not key.endswith('|test'): continue
    pool=key.split('|')[0]
    A(f"**{pool}**")
    A('')
    A('| legs | n tickets | avg prod ask | ticket hit | ROI no haircut | ROI haircut | ROI haircut Exp335 | cluster t (haircut) | date clusters |')
    A('|---|---|---|---|---|---|---|---|---|')
    for r in rows:
        A(f"| {r['k']} | {int(r['n_tickets'])} | {fmt(r['avg_prod_ask'],4)} | {fmt(r['ticket_hit_rate'],3)} | {pct(r['roi_no_haircut'])} | {pct(r['roi_haircut'])} | {pct(r['roi_haircut_exp335'])} | {fmt(r['cluster_t_haircut'],2)} | {int(r['n_date_clusters'])} |")
    A('')
A('**Read:** unfiltered tickets (`all_band`, `core_all_band`) are negative at every leg count k>=2 after fees and haircut. Selected filter pools stay positive at k=1-5 with 6-9 date clusters; k=8-16 results have only 2-5 date clusters and heavy reuse of a finite leg pool, so the very large cluster t values there are not reliable. Best stable-looking OOS tickets: NBA REB 3.5-4.5 85-90c (k=2-5 haircut ROI +7.6% to +10.3%, t=3.8-5.4, 6-8 clusters), NBA AST 3.5-4.5 85-90c (k=2-5 +8.4% to +11.5%, t=2.6-11.0, 7-8 clusters), NCAAB spread YES 85-90c (k=2-5 +4.1% to +5.5%, t=2.0-5.7, 6-9 clusters), NCAAB extreme-alt spread YES 90-96c (k=2-5 strong but only 3-7 date clusters and 26-32 test legs), NHL PTS NO 1.5 80-85c (k=2-5 +5.2% to +6.2%, t=1.2-1.4, 3-4 clusters). Adding legs past 5 mostly multiplies survival by <1 while the haircut grows. All remain unproven forward.')
A('')
A('## 5. Multiple-testing ledger and artifacts')
A('')
A(f'- Formal tests logged: **{total_tests}** (F3 cells {len(c)}, historical cells {len(h)}, pool rules {len(pools)}). p<=0.05: {(allp<=0.05).sum()}; BH q<=0.05: {(qall<=0.05).sum()}; after n>=50 & >=5 date clusters: {len(cert)} positive certified candidates.')
A('- All 291 variants appended to `research/freebuff_runs/experiment_log.jsonl` under study `FBQ-WIN85` (append-only, frozen_evaluator.append_log).')
A('- Artifacts: `research/freebuff_runs/fbq_win_on_85_95_legs.json` (compact results), `outputs/win_on_85_95_legs.md` (this report), scripts in `fbqwin85_work/`; intermediate raw panels/pools deleted after evaluation.')
A('- Not deployable as EDGE: the two certified positives are single-month (20 dates) in-sample-selected rules; the NBA REB bucket was found post-hoc among explored line buckets, and the NCAAB cell is 58/58 all-hit non-core. Next step: forward shadow on Dec-27+ new dates outside this study cutoff (not opened here), and real-Kalshi coverage for NFL/NBA/NHL game spreads/totals/MLs.')
A('')
open(OUTDIR/'win_on_85_95_legs.md','w').write('\n'.join(L))
print('WROTE report', OUTDIR/'win_on_85_95_legs.md')
