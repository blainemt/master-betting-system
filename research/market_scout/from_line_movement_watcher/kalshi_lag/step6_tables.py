import json,pandas as pd
rows=[]
for thr in (3,5):
    S=json.load(open(f'E3_events_thr{thr}_summary.json'))
    for k,v in S.items():
        grp,src,smp=k.split('|')
        if grp!='move' or src not in('Pinnacle','Bovada','ALL'): continue
        if src=='ALL': continue
        L=v.get('lag_min_obs',{})
        a=v.get('stale_ub_last_kalshi_quote_before_post',{}); b=v.get('first_kalshi_quote_after_post',{})
        rows.append({'thr_pp':thr,'ref_book':src,'sample':smp,'n_matched':v['n_matched'],'n_ok':v['n_ok'],'caught_3h':v.get('n_caught_within_3h'),'frac_caught':v.get('frac_caught'),
         'lag_median_min':L.get('median'),'lag_mean_min':L.get('mean'),'p10':L.get('p10'),'p25':L.get('p25'),'p75':L.get('p75'),'p90':L.get('p90'),
         'kalshi_first_frac':v.get('kalshi_moved_at_or_before_book_post_obs_frac'),'median_bracket_min':v.get('bracket_width_min_median'),
         'gross_a':a.get('gross_mean'),'fee_a':a.get('fee_mean'),'net_a':a.get('net_mean'),'net_a_pos':a.get('net_pos_frac'),'net_a_gt2c':a.get('net_gt_2c_frac'),'n_pos_size10':a.get('n_pos_size_ge10'),'size_med_a':a.get('size_median'),
         'net_b':b.get('net_mean'),'net_b_pos':b.get('net_pos_frac'),'n_b':b.get('n')})
T=pd.DataFrame(rows); T.to_csv('E3_summary_table.csv',index=False)
print(T.to_markdown(index=False))
