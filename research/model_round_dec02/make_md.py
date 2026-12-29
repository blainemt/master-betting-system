import pandas as pd, json, numpy as np
P=pd.read_csv('legs_ranked_props.csv'); G=pd.read_csv('legs_gamelines_noedge.csv'); R=pd.read_csv('tickets_summary.csv'); meta=json.load(open('round_meta.json'))
def md(d,fmt='%.3f'):
    cols=list(d.columns); L=['| '+' | '.join(cols)+' |','|'+'---|'*len(cols)]
    for _,r in d.iterrows(): L.append('| '+' | '.join((fmt%v if isinstance(v,float) else str(v)) for v in r.values)+' |')
    return '\n'.join(L)
f=lambda d,cols: md(d[cols]) if hasattr(d,'to_markdown') else d[cols].to_string(index=False)
c=['tip_pt','mins_to_tip','player','market','side','line','ask','model_p','cal_p','p_adj','edge_cal','edge_adj','tag']
out=['# Ranked legs, tonight Dec 2 2026 (snapshot '+meta['now_pt'][11:16]+' PT; all untipped at snapshot). PAPER ONLY.\n',
'Columns: ask = live Kalshi ask for that side; model_p = served model p (saturation-guarded); cal_p = engine cal_prob (ask-anchored blend, w=0.13 NBA / 0.35 NHL); p_adj = ask + shrunk measured hit-minus-ask offset (NHL pts YES: -4.67pt); edge_* = p - ask - per-contract taker fee. **No prop leg has a positive bias-adjusted fee-adjusted edge** (see counts below).\n']
out.append(f"Counts: {len(P)} prop legs ({(P.edge_adj>0).sum()} with edge_adj>0, {(P.edge_cal>0.005).sum()} with engine edge_cal>0.5c). Game-line legs: {len(G)} (all tagged no-edge, p=ask).\n")
for nm,d in [('Top 20 YES by engine edge (model-vs-ask; NOT proven)',P[(P.side=='yes')&(P.lg=='nba')].head(20)),('Top 20 NO by engine edge',P[(P.side=='no')&(P.lg=='nba')].head(20)),('NHL points NO, top 12',P[(P.side=='no')&(P.lg=='nhl')].head(12)),
 ('NHL points YES (REPORT ONLY; cal_p overstated; p_adj = ask-4.67pt)',P[(P.side=='yes')&(P.lg=='nhl')].sort_values('p_adj',ascending=False).head(25)),
 ('Highest probability of hitting (p_adj>=.90), low payout, most "conviction" on hit odds',P[P.p_adj>=0.90].sort_values('p_adj',ascending=False).head(25))]:
    out.append('\n## '+nm+'\n'); out.append(md(d[c]))
out.append('\n## Game lines (no model beats the ask; shown for completeness; p=ask, edge=-fee)\n')
gl=G.groupby(['lg','market','side']).agg(n=('ask','size'),mean_ask=('ask','mean')).reset_index(); out.append(md(gl))
out.append('\nNBA moneylines tonight (live ask):\n'); out.append(md(G[(G.lg=='nba')&(G.market=='game_ml')][['tip_pt','mins_to_tip','team','side','ask','tag']].sort_values('ask',ascending=False).head(14)))
open('LEGS_TOP.md','w').write('\n'.join(out))
