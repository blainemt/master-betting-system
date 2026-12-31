#!/usr/bin/env python3
"""FBQ-1001: combine all tested cells and apply BH/Holm multiplicity."""
import json, numpy as np
from pathlib import Path
W=Path("/workspace/master-betting/research/freebuff_runs/fbq1001_work")
pe=json.load(open(W/"panel_eval.json"))
fdp=json.load(open(W/"feature_discovery_panel.json"))
fdm=json.load(open(W/"feature_discovery_multiseason.json"))
h3=json.load(open(W/"h3_nfl_receiving.json"))

def bh_holm(pvals):
    p=np.asarray([1.0 if x is None else max(0.0,min(1.0,float(x))) for x in pvals],float)
    m=len(p)
    if m==0: return p,p
    order=np.argsort(p); ranked=p[order]
    q_sorted=np.minimum.accumulate((ranked*m/(np.arange(m)+1.0))[::-1])[::-1]
    q_sorted=np.clip(q_sorted,0,1)
    h_sorted=np.clip(np.maximum.accumulate((m-np.arange(m))*ranked),0,1)
    q=np.empty(m); h=np.empty(m); q[order]=q_sorted; h[order]=h_sorted
    return q,h

ledger=[]
# panel cells
for c in pe["cells"]:
    if c.get("kind")=="calibration": continue
    kind=c.get("kind","roi")
    p=None
    if kind=="contrast":
        ps=[c.get(k) for k in ["roi_diff_date_p","roi_diff_game_p"]]
        # movement diff p is inside list if present
        for mk in ["move_diff_date","move_diff_game"]:
            if c.get(mk): ps.append(c[mk][3] if len(c[mk])>3 else None)
        ps=[x for x in ps if x is not None]
        p=max(ps) if ps else None
    elif kind=="movement":
        p=c.get("move_p_used")
    else:
        p=c.get("p_used")
    ledger.append(dict(cell_id=c["cell_id"],family=c.get("family"),kind=kind,
                       n=c.get("n"),n_dates=c.get("n_dates"),n_games=c.get("n_games"),
                       p_used=p, metric=(c.get("roi_post") if kind=="roi" else (c.get("move_mean") if kind=="movement" else c.get("roi_diff_p_used")))))
# calibration cells
for cid,c in pe["calibration"].items():
    ledger.append(dict(cell_id=cid,family="calibration",kind="calibration",n=c.get("n"),
                       n_dates=c.get("n_dates"),p_used=c.get("p_used"),metric=c.get("mean_delta")))
# placebo
for pl in pe.get("placebo",[]):
    ledger.append(dict(cell_id="PLACEBO_"+pl["cell_id"],family="placebo",kind="placebo",
                       n=pe["panel_summary"].get("n_sync_divpos" if "SYNC" in pl["cell_id"] else "n_stale_divpos"),
                       p_used=pl.get("p_perm"),metric=pl.get("real_roi_post")))
# feature discovery panel
for l in fdp["ledger"]:
    if l.get("p_used") is not None:
        ledger.append(dict(cell_id=l["cell_id"],family="feature_discovery_panel",kind="feature",
                           n=l.get("n"),n_dates=l.get("n_dates"),p_used=l.get("p_used"),metric=l.get("delta_brier")))
    else:
        ledger.append(dict(cell_id=l["cell_id"],family="feature_discovery_panel",kind="feature",
                           n=l.get("n"),n_dates=l.get("n_dates"),p_used=None,metric=None,note=l.get("note")))
# feature discovery multiseason
for l in fdm["ledger"]:
    ledger.append(dict(cell_id=l["cell_id"],family="feature_discovery_multiseason",kind="feature",
                       n=l.get("n"),n_dates=l.get("n_dates"),p_used=l.get("p_used"),
                       metric=l.get("delta_brier"),note=l.get("note")))
# H3 inconclusive cell
ledger.append(dict(cell_id="H3_NFL_RECV_SIGNAL_INCONCLUSIVE",family="H3",kind="inconclusive",
                   n=(h3.get("descriptive") or {}).get("n_signal_sequences"),
                   p_used=None,note=h3.get("verdict_note")))
# multiplicity across every tested p (non-null)
tested=[x for x in ledger if x.get("p_used") is not None]
qs,hs=bh_holm([x["p_used"] for x in tested])
for x,q,h in zip(tested,qs,hs):
    x["q_bh"]=float(q); x["p_holm"]=float(h); x["sig_bh_holm"]=bool(q<=0.05 and h<=0.05)
out=dict(n_cells_total=len(ledger),n_cells_tested=len(tested),ledger=ledger)
json.dump(out,open(W/"combined_ledger.json","w"),indent=2,default=str)
print("total cells",len(ledger),"tested",len(tested),"sig BH+Holm",sum(x["sig_bh_holm"] for x in tested))
# smallest q
for x in sorted(tested,key=lambda z:z["q_bh"])[:15]:
    print(x["cell_id"],"family",x.get("family"),"n",x.get("n"),"p",round(x["p_used"],5),"q",round(x["q_bh"],4),"holm",round(x["p_holm"],4))
print("\nPRIMARY CELLS with q/holm:")
for x in tested:
    if x["cell_id"] in ["P1_SYNC_DIVPOS","P2_STALE_DIVPOS","P1_MINUS_P2_DIFF","MOVE_SYNC_DIVPOS","MOVE_STALE_DIVPOS","CAL_TEST_brier_model_vs_B1_market_close","CAL_TEST_brier_model_vs_Kalshi_mid","CAL_TEST_logloss_model_vs_B1_market_close","CAL_TEST_logloss_model_vs_Kalshi_mid"]:
        print(x["cell_id"],"n",x.get("n"),"metric",round(x["metric"],5) if x["metric"] is not None else None,
              "p",round(x["p_used"],5),"q",round(x["q_bh"],5),"holm",round(x["p_holm"],5))
