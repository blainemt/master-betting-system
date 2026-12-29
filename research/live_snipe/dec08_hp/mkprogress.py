import json,glob,collections,sys
sys.path.insert(0,'/workspace/master-betting')
from datetime import datetime; from zoneinfo import ZoneInfo
T=[json.load(open(f)) for f in sorted(glob.glob('placed_*.json'),key=lambda f:json.load(open(f))['ts_pt'])]
C=collections.Counter()
for p in T: C.update({l['ticker'] for l in p['legs']})
out=[f"# Dec 8 progress (Bet Placer, dec08_hp) - updated {datetime.now(ZoneInfo('America/Los_Angeles')).strftime('%I:%M %p')} PT\n",
"40%-of-posted accept rule KEPT (no Dec 4 words from Blaine waiving it; Grok Bot relay not treated as his words). All-in >=70% of target -> cell credit. TC ~ $1.03-1.06. Leg-share cap MAXSHARE=4 (of 9 planned). NBA excluded (Dec 3 7:17 PM forecast stale).\n",
"| Ticket | Cell | Order id | Legs | Posted | All-in mult | pct_of_posted (all-in/posted) | quote/posted | Stake | Pays | Credit | eff_n_bets | max_overlap_filled | cash after |","|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for p in T:
    tm=p['target_multiple']; cr=p['filled_allin_mult']>=0.7*tm
    out.append(f"| {p['tag']} | {tm}x@{int(round(p['model_floor']*100))}% | {p['order_id']} | {p['n_legs']} {dict(collections.Counter(l['sport'] for l in p['legs']))} | {p['posted_mult']}x | {p['filled_allin_mult']}x | {p['pct_of_posted']} | {p['filled_pct_of_posted']} | ${p['stake_allin']} | ${p['contracts']} | {'yes' if cr else 'under_target'} | {p['effective_n_bets']} | {p['max_overlap_filled']} | {p['cash_after']} |")
out.append(f"\nMax leg share: {max(C.values())} of {len(T)} placed tickets (cap 4 of 9 planned); legs at cap: {sum(1 for v in C.values() if v>=4)}.\n")
for p in T:
    out.append(f"\n## {p['tag']} legs ({p['order_id']})")
    for l in p['legs']:
        src='NCAAB uncalibrated paper model, cal_use=min(ask,p_cal_regular)'+(' -0.02' if l['market'] in('KXNCAAMBSPREAD','KXNCAAMBTOTAL') else '') if l['sport']=='cbb' else 'NHL forecast p_adj (family shrink); policy ask-0.015'
        out.append(f"- {l['sport']} {l['ticker']} {l['side']} | ask {l['ask']} | model_p {round(l['model_p'],3)} | cal_p {round(l['cal_p'],3)} | cal_use {round(l['cal_use'],3)} | {src}")
open('progress.md','w').write('\n'.join(out)+'\n'); print('\n'.join(out[:12]))
