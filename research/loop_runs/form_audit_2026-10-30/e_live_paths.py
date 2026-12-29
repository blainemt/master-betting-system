"""Fixed live presentation transforms; parameters fit on strictly earlier dates."""
from e_audit import *
from engine import tail_runtime
from scripts import fit_cal_blend as fc

def main():
 all_saved=pd.read_json(OUT/'E_PREDICTIONS.json',convert_dates=False)
 x=all_saved.copy()
 x=x[abs(x.incumbent-x.replay)<=1e-6].copy()
 folds=json.load(open(OUT/'A_extensions.json'))['cal_blend_folds']
 m=json.load(open(ROOT/'data/engine/tail_calibrator.json'))
 assert all(v['fit_seasons']['B'][1] < x.date.min() for v in m['markets'].values())
 # Current live tail path; paired same market input, conditional on appearing.
 t=x.copy()
 for i,r in x.iterrows():
  nv=None if pd.isna(r.nv) else r.nv
  for src,dst in [('replay','incumbent'),('candidate','candidate')]:
   t.loc[i,dst]=tail_runtime.adjust('nhl','player_'+r.stat,r.side,r[src],nv)['prob']
 affected=t[abs(t.candidate-t.incumbent)>1e-12].copy()
 result=dict(tail_parameters=m,top_lists_affected=cohort_report(affected),top_lists_all=cohort_report(t),cal_folds=folds)
 sensitivity=all_saved.copy()
 for i,r in all_saved.iterrows():
  nv=None if pd.isna(r.nv) else r.nv
  for src,dst in [('replay','incumbent'),('candidate','candidate')]:
   sensitivity.loc[i,dst]=tail_runtime.adjust('nhl','player_'+r.stat,r.side,r[src],nv)['prob']
 result['top_lists_reconstructed_affected']=cohort_report(sensitivity[abs(sensitivity.candidate-sensitivity.incumbent)>1e-12])
 result['top_lists_reconstructed_all']=cohort_report(sensitivity)
 # Ranked Less recipe: cal_blend applies raw Model with captured side no-vig.
 u=x[x.side=='under'].copy()
 for day,a in u.groupby('date'):
  fold=next((f for f in folds if f['date']==day),None)
  # Oct20 predates any retained valid training examples; recipe fits empty set.
  par=fc.fit([]) if fold is None else fold['params']
  if fold and fold['train_max'] is not None:assert fold['train_max']<day
  for i,r in a.iterrows():
   nv=None if pd.isna(r.nv) else r.nv
   for src,dst in [('replay','incumbent'),('candidate','candidate')]:u.loc[i,dst]=fc.apply(par,dict(side='under',league='nhl',p=r[src],m=nv))
 result['ranked_less_affected']=cohort_report(u[abs(u.candidate-u.incumbent)>1e-12]);result['ranked_less_all']=cohort_report(u)
 all_less=all_saved[all_saved.side=='under'].copy()
 for day,a in all_less.groupby('date'):
  fold=next((f for f in folds if f['date']==day),None);par=fc.fit([]) if fold is None else fold['params']
  for i,r in a.iterrows():
   nv=None if pd.isna(r.nv) else r.nv
   for src,dst in [('replay','incumbent'),('candidate','candidate')]:all_less.loc[i,dst]=fc.apply(par,dict(side='under',league='nhl',p=r[src],m=nv))
 result['ranked_less_reconstructed_affected']=cohort_report(all_less[abs(all_less.candidate-all_less.incumbent)>1e-12])
 result['ranked_less_reconstructed_all']=cohort_report(all_less)
 result['points_less_half_reconstructed_ranked']=summarize(all_less[(all_less.stat=='points')&(all_less.line==.5)])
 result['points_less_half_exact_ranked']=summarize(u[(u.stat=='points')&(u.line==.5)])
 # Broad NHL Less candidate pool includes other prop families unchanged.
 resolved=json.load(open(OUT/'E_RESOLVED_SAVED.json'));b=pd.DataFrame([r for r in resolved if r['side']=='under'])
 b['gate70']=~((b.stat=='points')&(b.line==.5))|(b.incumbent>=.70)
 b['gate_form']=~((b.stat=='points')&(b.line==.5))|b.l5_hit.isna()|(b.l5_hit<3)
 result['broad_saved_nhl_less_gates_raw']=gate_report(b)
 # Archive exposed rows are zero, so source-specific archive predictions cannot change.
 result['archive_note']='0 archive contracts have a preceding missing split exposure (latest archived date 2026-10-20). No retrospective current-weight backcast.'
 primary=result['top_lists_affected']['pooled']['gain']
 result['current_live_proper_score_pass']=all(g['ci95'] and g['ci95'][0]>0 for g in primary.values())
 result['no_stat_side_significant_harm']=all(not any(g['ci95'] and g['ci95'][1]<0 for g in v['gain'].values()) for k,v in result['top_lists_affected'].items() if k.count('|')==1)
 result['promotion']=result['current_live_proper_score_pass'] and result['no_stat_side_significant_harm']
 dump('E_LIVE_PATH_RESULTS.json',result);dump('E_LIVE_PATH_PREDICTIONS.json',t.to_dict('records'));dump('E_RANKED_LESS_PREDICTIONS.json',u.to_dict('records'))
 for panel in ['top_lists_affected','ranked_less_affected']:
  for k,v in result[panel].items():
   if k=='pooled' or k.count('|')==1:print(panel,k,v['before']['n'],v['gain'],flush=True)

if __name__=='__main__':main()
