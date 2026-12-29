import json,glob,collections
R=json.load(open('leg_results.json'))
def outcome(l):
    r=R.get(l['ticker'],{}).get('result')
    if r=='scalar': return 'void'
    if r in ('yes','no'): return 'hit' if r==l['side'] else 'miss'
    return 'open'
def load():
    tickets=[];seen=set()
    for f in sorted(glob.glob('../../data/real_bets/dec0[3-8]*receipt.json')):
        d=json.load(open(f))
        if d.get('order_id') in seen: continue
        seen.add(d.get('order_id'))
        legs=[]
        for l in d.get('legs') or []:
            p=l.get('cal_use') or l.get('p') or l.get('cal_p') or l.get('model_p')
            parts=l['ticker'].split('-')
            legs.append(dict(ticker=l['ticker'],side=l['side'],ask=float(l.get('ask') or l.get('side_ask') or 0),p=float(p) if p else None,
                game=parts[1] if len(parts)>1 else l['ticker'],grp='-'.join(parts[:-1]) if len(parts)>2 else l['ticker'],model_p=l.get('model_p'),cal_p=l.get('cal_p'),team=l.get('team'),market=l.get('market') or l['ticker'].split('-')[0],
                leg=l.get('leg'),line=l.get('line'),sport=l.get('sport'),ev=l.get('ev') or '-'.join(l['ticker'].split('-')[:2]),
                live=(l.get('p_source')=='live_ingame' or str(l.get('game','')).startswith('LIVE_')),src=l.get('p_source') or l.get('model_source'),out=outcome(l)))
        stake=d.get('stake_allin') or d.get('cost') or 1
        pay=d.get('payout_if_win') or d.get('contracts')
        tickets.append(dict(day=f.split('/')[-1][:5],tag=d.get('tag'),stake=float(stake),payout=float(pay) if pay else None,
             target=d.get('target_multiple'),legs=legs,file=f.split('/')[-1]))
    return tickets
if __name__=='__main__':
    T=load()
    for t in T:
        c=collections.Counter(l['out'] for l in t['legs'])
        ap=1
        for l in t['legs']: ap*=l['ask'] or 1
        print(t['day'],t['tag'],len(t['legs']),f"{t['stake']:.2f}",t['payout'],f"askprod {1/ap:.0f}x",dict(c))
    print(json.dumps(T[0]['legs'][0]))
