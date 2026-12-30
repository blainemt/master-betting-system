from pathlib import Path
src=Path('/workspace/master-betting/research/live_snipe/dec29_pm/verify.py').read_text()
src=src.replace('dec29_pm','dec29_nbanhl').replace('D29_PM_','D29_NBANHL_')
exec(compile(src,'finalverify','exec'))

pm=set()
for f in glob.glob(ROOT+'data/real_bets/2026-12-29_D29_PM_*X.json'):
 for l in json.load(open(f))['legs']:pm.add((l['ticker'],l['side']))
for tier in [50,100,250,500,1000]:
 d=json.load(open(ROOT+f'data/real_bets/2026-12-29_D29_NBANHL_{tier}X.json'))
 ls=d['legs']
 print(tier,'sports',sorted({l['sport'] for l in ls}),
 'other sports',[l['ticker'] for l in ls if not l['ticker'].startswith(('KXNBA','KXNHL'))],
 'pm overlap',sum((l['ticker'],l['side']) in pm for l in ls),
 'tomorrow',sum('26DEC30' in l['ticker'] for l in ls))
