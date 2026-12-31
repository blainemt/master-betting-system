# Pass 187 repro: calibrated_p vs 35-book no-vig (leg.sharp_p) in prebet audit receipts, by sport and day.
# Read-only. Usage: python3 research/blindspots/2026-12-30_p187_ncaab_cal_vs_sharp.py
import json,glob,statistics as st
base='research/preflight/receipts/'
for day in sorted(glob.glob(base+'2026-12-*')):
  seen={}; raweq=0; n=0
  for f in sorted(glob.glob(day+'/*.json')):
    d=json.load(open(f))
    for L in d['pillars'].get('probability_sharp',{}).get('legs',[]):
      n+=1; raweq+= L.get('raw_model_p') is not None and L.get('raw_model_p')==L.get('calibrated_p')
      if L.get('cal_minus_sharp') is not None:
        seen[L['ticker']]=(L['cal_minus_sharp'],L['calibrated_p'],L['sharp']['sharp_no_vig_p'])
  print(day[-10:],'leg slots',n,'calibrated==raw',raweq)
  for sp in ['NCAAMB','NBA','NHL','NFL','NCAAF']:
    v=[x for t,x in seen.items() if sp in t.split('-')[0]]
    if not v: continue
    dd=[x[0] for x in v]; gm=1
    for x in v: gm*=x[1]/x[2]
    gm**=1/len(v)
    print('  %-6s n=%d med %+.4f pos %d >3pp %d >7pp %d geo-mean cal/sharp %.4f'%(sp,len(v),st.median(dd),sum(x>0 for x in dd),sum(x>0.03 for x in dd),sum(x>0.07 for x in dd),gm))
