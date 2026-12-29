"""V-281b: freeze gap8 flags for tickets on a slate that are NOT on that slate's frozen exp211 list (late tickets), into a SEPARATE file
exp217_V281b_<mon><dd>_late_list_<N>.json (never overwrites; N increments). PAPER, read-only on data. Ticket status: settlement/regrade/leg_grades rows +
public unauthenticated Kalshi GET /markets/<ticker> (status/result only). A ticket already settled at lock is labelled POST-SETTLEMENT (descriptive only, not a test)."""
import sys, os, json, hashlib, datetime, collections, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import exp211_freeze_gap8 as F
def kalshi(tk):
    try:
        with urllib.request.urlopen(urllib.request.Request(f'https://api.elections.kalshi.com/trade-api/v2/markets/{tk}', headers={'Accept': 'application/json'}), timeout=15) as r:
            m = json.load(r).get('market', {}); return dict(status=m.get('status'), result=m.get('result'), close_time=m.get('close_time'))
    except Exception as e: return dict(error=str(e)[:120])
def main(slate):
    base = F.list_path(slate); B = json.load(open(base)); base_tags = set(B['summary']['ticket_tags']); base_legs = {(l['ticker'], l['side']) for l in B['legs']}
    lock = F.now(); R = F.rows()
    tk = sorted([r for r in R if (r.get('event') == 'accept_fill' or (r.get('event') is None and r.get('row_type') is None and r.get('legs') and r.get('order_id'))) and r.get('slate_date') == slate and r['tag'] not in base_tags], key=lambda r: r.get('ts_pt') or '')
    if not tk: print(json.dumps(dict(slate=slate, late_tickets=0))); return
    lg = {r['ticker'] for r in R if r.get('row_type') == 'leg_grades'}
    st = F.settle_status(R, tk)
    for s in st:
        s['kalshi_public_get'] = kalshi(s['ticker']); s['leg_grades_row'] = s['ticker'] in lg
        s['label'] = 'POST-SETTLEMENT' if (s['settlement_or_close_rows'] or s['leg_grades_row'] or s['kalshi_public_get'].get('status') in ('settled', 'finalized')) else ('PRE-SETTLEMENT, legs tipped %d/%d' % (s['legs_tipped'], s['n_legs']))
    occ = collections.OrderedDict()
    for r in tk:
        for l in r['legs']: occ.setdefault((l['ticker'], str(l['side']).lower()), []).append((r.get('ts_pt') or '', r['tag'], l))
    legs = []
    for (tkr, side), v in occ.items():
        v.sort(key=lambda x: x[0]); l = v[0][2]; a = l.get('side_ask'); mp = l.get('model_p')
        gap8 = bool(mp is not None and a is not None and mp - a >= F.GAP - F.TOL)
        legs.append(dict(ticker=tkr, side=side, sport=l.get('sport'), market=l.get('market'), leg=l.get('leg'), line=l.get('line'), game=F.game_of(l), tip=l.get('tip'),
                         tickets=sorted({x[1] for x in v}), snapshot_ticket=v[0][1], model_p=mp, p_adj=l.get('p_adj'), cal_p=l.get('cal_p'), side_ask=a, fee=l.get('fee'),
                         gap_model=None if mp is None or a is None else round(mp - a, 6), gap8=gap8, R278=bool(gap8 and a < 0.80), on_base_list=(tkr, side) in base_legs))
    i = 1
    while os.path.exists(os.path.join(H, f"exp217_V281b_{F.MON[int(slate[5:7])-1]}{slate[8:10]}_late_list_{i}.json")): i += 1
    outp = os.path.join(H, f"exp217_V281b_{F.MON[int(slate[5:7])-1]}{slate[8:10]}_late_list_{i}.json")
    new = [d for d in legs if not d['on_base_list']]
    summ = dict(late_tickets=[s['tag'] for s in st], labels={s['tag']: s['label'] for s in st}, unique_legs=len(legs), new_legs_not_on_base=len(new),
                gap8_all=sum(d['gap8'] for d in legs), gap8_new=sum(d['gap8'] for d in new), R278_new=sum(d['R278'] for d in new),
                gap8_by_ticket=dict(collections.Counter(t for d in legs if d['gap8'] for t in d['tickets'])), gap8_new_by_sport=dict(collections.Counter(d['sport'] for d in new if d['gap8'])))
    out = dict(idea='IDEA-281 V-281b', slate=slate, base_list=os.path.basename(base), base_list_sha256=F.sha(base), lock_time=lock.isoformat(timespec='seconds'), lock_time_label=lock.strftime('%-I:%M:%S %p PT'),
               source_sha256=F.sha(F.COMBOS), summary=summ, ticket_status=st, legs=legs)
    json.dump(out, open(outp, 'w'), indent=1, default=str); print(json.dumps(dict(path=os.path.basename(outp), sha256=F.sha(outp), lock=out['lock_time_label'], **summ), default=str))
if __name__ == '__main__': main(sys.argv[1] if len(sys.argv) > 1 else '2026-12-08')
