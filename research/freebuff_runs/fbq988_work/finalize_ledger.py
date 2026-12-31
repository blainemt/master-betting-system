import json, numpy as np, pandas as pd, math, glob, duckdb
W='research/freebuff_runs/fbq988_work/'
def bh_holm(pvals):
    p=np.asarray(pvals,float); m=len(p)
    if m==0: return p,p
    order=np.argsort(p); ranked=p[order]
    q_sorted=np.minimum.accumulate((ranked*m/(np.arange(m)+1.0))[::-1])[::-1]; q_sorted=np.clip(q_sorted,0,1)
    h_sorted=np.clip(np.maximum.accumulate((m-np.arange(m))*ranked),0,1)
    q=np.empty(m); h=np.empty(m); q[order]=q_sorted; h[order]=h_sorted
    return q,h

pe=json.load(open(W+'primary_eval.json'))
fd=json.load(open(W+'feature_discovery.json'))
ledger=[]; uncomputable=[]
for c in pe['cells']:
    if c.get('p_used_roi') is not None:
        ledger.append({'cell_id':c['cell_id']+'_roi','family':'roi','kind':'roi','metric':'roi_post_fee','p':float(c['p_used_roi']),
                       'n':c['n'],'n_dates':c['n_dates'],'n_games':c['n_games'],'estimate':c['roi_post'],
                       'ci_game':c['roi_ci_game'],'ci_date':c['roi_ci_date'],'detail':c})
    else:
        uncomputable.append({'cell_id':c['cell_id']+'_roi','family':'roi','reason':'insufficient_clusters_for_bootstrap','n':c['n'],'n_dates':c['n_dates'],'n_games':c['n_games']})
for k,v in pe['calibration'].items():
    if v.get('p_used') is not None:
        ledger.append({'cell_id':'CAL_'+k,'family':'calibration','kind':'calibration','metric':v['kind']+'_delta_loss_'+v['comparison'],
                       'p':float(v['p_used']),'n':v['n'],'estimate':v['mean_delta'],'ci_game':v['ci_game'],'ci_date':v['ci_date'],'detail':v})
for r in fd['results']:
    if r.get('p_used') is not None:
        metric='brier_delta_loss' if 'brier_mean_delta' in r else 'logloss_delta_loss'
        ledger.append({'cell_id':r['cell_id'],'family':'feature','kind':'wf_feature','metric':metric,'p':float(r['p_used']),
                       'n':r['n'],'n_dates':r['n_dates'],'n_games':r['n_games'],'estimate':r.get('brier_mean_delta',r.get('logloss_mean_delta')),
                       'ci_game':r.get('brier_ci_game',r.get('logloss_ci_game')),'ci_date':r.get('brier_ci_date',r.get('logloss_ci_date')),'detail':r})
pvals=[x['p'] for x in ledger]
q,h=bh_holm(pvals)
for x,qq,hh in zip(ledger,q,h):
    x['q_bh']=float(qq); x['p_holm']=float(hh); x['sig_bh_holm']=bool(x['p']<=0.05 and qq<=0.05 and hh<=0.05)
lmap={x['cell_id']:x for x in ledger}
# annotate primary eval cells
for c in pe['cells']:
    mm=lmap.get(c['cell_id']+'_roi')
    if mm: c.update(q_bh=mm['q_bh'],p_holm=mm['p_holm'],sig_bh_holm=mm['sig_bh_holm'])
    else: c.update(q_bh=None,p_holm=None,sig_bh_holm=False)

# Design B fold diagnostics on primary sample
base=pd.read_parquet(W+'primary_with_b1_close.parquet')
base['et_date']=base.et_date.astype(str)
folds={'fold1':('2026-12-07','2026-12-13'),'fold2':('2026-12-14','2026-12-19'),'fold3':('2026-12-21','2026-12-27')}
fold_res={}
for fn,(a,b) in folds.items():
    d=base[(base.et_date>=a)&(base.et_date<=b)]
    for label,dd in [('all',d),('div_gt_0',d[d['div']>0])]:
        fold_res[f'{fn}_{label}']={'n':int(len(dd)),'n_dates':int(dd.et_date.nunique()),'hit':float(dd.hit.mean()) if len(dd) else None,
            'avg_ask':float(dd.real_ask.mean()) if len(dd) else None,'div_mean':float(dd['div'].mean()) if len(dd) else None,
            'roi_pre':float((dd.hit-dd.real_ask).sum()/dd.real_ask.sum()) if len(dd) and dd.real_ask.sum()>0 else None,
            'roi_post':float(dd.profit.sum()/dd.real_ask.sum()) if len(dd) and dd.real_ask.sum()>0 else None}
# F3 quote_time_log + results coverage audit
qfiles=sorted(glob.glob('research/model_continuous/quote_time_log/log/*.parquet'))
res={}
with open('research/forward_tracker/results.jsonl') as f:
    for line in f:
        try: x=json.loads(line)
        except Exception: continue
        if x.get('result') in ('yes','no') and x.get('status')=='finalized': res[str(x.get('ticker'))]=x.get('result')
print('results finalized yes/no tickers',len(res),'qfiles',len(qfiles))
rdf=pd.DataFrame({'ticker':list(res.keys())})
con=duckdb.connect(); con.execute("SET threads=1"); con.execute("SET memory_limit='1200MB'"); con.execute("SET temp_directory='/tmp/opencode/duck_temp'")
con.register('res_tk',rdf)
qglob='research/model_continuous/quote_time_log/log/*.parquet'
f3all=con.execute("SELECT count(*) pregame_rows, count(DISTINCT ticker) pregame_tickers, count(DISTINCT game_date_pt) et_dates, count(DISTINCT game_id) games FROM read_parquet(?) WHERE pregame=TRUE",[qglob]).fetchdf().iloc[0].to_dict()
f3ov=con.execute("SELECT count(DISTINCT q.ticker) tickers, count(DISTINCT q.game_date_pt) et_dates FROM read_parquet(?) q WHERE q.pregame=TRUE AND q.ticker IN (SELECT ticker FROM res_tk)",[qglob]).fetchdf().iloc[0].to_dict()
F3={'quote_time_log_files':len(qfiles),'results_finalized_tickers':len(res),'all_pregame':{k:int(v) for k,v in f3all.items()},'settled_overlap':{k:int(v) for k,v in f3ov.items()},'coverage_gate_pass_15plus_dates_23k_tickers':bool(f3ov['et_dates']>=15 and f3all['pregame_tickers']>=23000)}
print('F3',F3)

out={'ledger':ledger,'uncomputable_roi_cells':uncomputable,'primary_cells':pe['cells'],'primary_placebo':pe['placebo'],
     'primary_calibration':pe['calibration'],'primary_sample':pe['sample'],'date_table':pe['date_table'],
     'features':fd['results'],'design_b_folds':fold_res,'F3_quote_time_log_results_audit':F3,
     'multiplicity':{'total_ledger_cells':len(ledger),'roi_cells':sum(1 for x in ledger if x['family']=='roi'),
                     'calibration_cells':sum(1 for x in ledger if x['family']=='calibration'),
                     'feature_cells':sum(1 for x in ledger if x['family']=='feature'),
                     'bh_holm_significant':sum(1 for x in ledger if x['sig_bh_holm']),
                     'sig_cells':[x['cell_id'] for x in ledger if x['sig_bh_holm']]}}
json.dump(out,open(W+'final_eval.json','w'),indent=2,default=str)
print('multiplicity',out['multiplicity'])
print('design B folds:')
for k,v in fold_res.items(): print(k,v)
print('primary cell final multiplicity:')
for c in pe['cells']:
    if c['cell_id'] in ('ALL','DIV_GT_0_PRIMARY','DIV_LE_0','POS_SPORT_nfl'):
        print(c['cell_id'],'p',c.get('p_used_roi'),'q',c.get('q_bh'),'holm',c.get('p_holm'),'sig',c.get('sig_bh_holm'))
