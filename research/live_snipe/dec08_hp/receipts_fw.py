"""copy placed_FW*.json -> data/real_bets/dec08_FWn_receipt.json and append LEDGER rows (idempotent)."""
import json,glob,os,collections
D='/workspace/master-betting/research/live_snipe/dec08_hp'; RB='/workspace/master-betting/data/real_bets'; LED='/workspace/master-betting/research/bankroll_scaling/LEDGER.md'
led=open(LED).read(); rows=[]
for f in sorted(glob.glob(D+'/placed_FW*.json')):
    p=json.load(open(f)); L=p['legs']; out=os.path.join(RB,f"dec08_{p['tag']}_6pm_wave_receipt.json")
    p['label']='forced attempt; market_fallback legs (no model p) at ask>=0.85 per Grok Bot 5:10/5:11; uncalibrated; corrected EV likely < 1'
    _n=int(p['tag'][2:])
    if _n==1: p['stale_pred_note']='Built 6:00 before the 6:01 Data Guardian stale-pred note; NBA/NHL preds were Dec 7 (stale); any NBA model-labeled leg here used a stale p_adj'
    elif _n<=3: p['stale_pred_note']='Built under 6:01 Data Guardian rule: nhl_2026-12-08.json (~28h stale, Dec 7 3:05 PM PT) and Dec 7 NBA preds treated as MISSING; NBA/NHL legs on price alone at >=0.85, market_fallback'
    else: p['stale_pred_note']='Pred source (Issues 6:07): data/predictions/nba_2026-12-08_rerun.json (gen 6:03 PM PT) and nhl_2026-12-08_rerun.json (gen 6:02 PM PT); NBA/NHL props with a rerun p go through GATE3 (src model_rerun_*); props without one stay market_fallback >=0.85'
    json.dump(p,open(out,'w'),indent=1,default=str); print(out)
    if p['order_id'] not in led:
        src=collections.Counter(l['p_source'] for l in L); g=collections.Counter(l['game'] for l in L)
        rows.append(f"- {p['tag']} {p['order_id']}: {len(L)} legs {dict(g)} src {dict(src)}, posted {p['posted_mult']}x, filled {p['filled_allin_mult']}x ({p['pct_of_posted']*100:.0f}% of posted), stake ${p['stake_allin']}, payout ${p['payout']}, cash after {p['cash_after']}; forced attempt, market_fallback")
if rows: open(LED,'a').write("\n## 2026-12-08 6 PM PT live wave (Bet Placer, dec08_hp/pp3.py; full-balance deploy per Grok Bot 5:11; 500x/1000x infeasible: max posted ~117x, makers fill ~35x)\n"+"\n".join(rows)+"\n")
