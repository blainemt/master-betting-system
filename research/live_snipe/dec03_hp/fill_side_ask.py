"""Ensure every Dec 3 ladder row in real_kalshi_combos.jsonl / ticket_meta.jsonl and each data/real_bets/dec03_*_receipt.json carries row-level side_ask
(list of per-leg side_ask in leg order) plus model_floor/target_multiple/slate_date/paper. Additive only; idempotent."""
import json,glob,os
R='/workspace/master-betting'
placed={}
for f in glob.glob(R+'/research/live_snipe/dec03_hp/placed_*.json'):
    p=json.load(open(f)); placed[p['order_id']]=p
def sa(legs): return [float(l.get('side_ask') if l.get('side_ask') is not None else (l.get('ask_at_place') or l.get('ask') or 0)) for l in legs]
def fix(fn,key='legs'):
    rows=[json.loads(l) for l in open(fn) if l.strip()]; n=0
    for r in rows:
        oid=r.get('order_id'); p=placed.get(oid)
        if not p: continue
        L=r.get(key) or p['legs']
        if 'side_ask' not in r or not isinstance(r['side_ask'],list) or len(r['side_ask'])!=len(L): r['side_ask']=sa(L); n+=1
        for k in ('model_floor','target_multiple','slate_date','paper'):
            if k not in r or r[k] is None and p.get(k) is not None: r[k]=p.get(k); n+=1
        r.setdefault('slate_date','2026-12-03'); r.setdefault('paper',False)
    tmp=fn+'.tmp'; open(tmp,'w').write(''.join(json.dumps(r,default=str)+'\n' for r in rows)); os.replace(tmp,fn); return n
print('combos',fix(R+'/data/real_kalshi_combos.jsonl'),'meta',fix(R+'/research/bankroll_scaling/ticket_meta.jsonl'))
for f in glob.glob(R+'/data/real_bets/dec03_*_receipt.json'):
    p=json.load(open(f))
    if not isinstance(p.get('side_ask'),list): p['side_ask']=sa(p['legs'])
    p.setdefault('slate_date','2026-12-03'); p.setdefault('paper',False); json.dump(p,open(f,'w'),indent=1,default=str)
