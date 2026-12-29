"""Hunt A step 2: lag / staleness / paper taker P&L on own-player Kalshi ladders around news."""
import json, statistics as st, collections, math, random, sys
from datetime import datetime
raw = json.load(open('/tmp/hunt_a_raw.json'))
settle = json.load(open('hunt_a_settlements.json')) if len(sys.argv) > 1 else {}
T = lambda s: datetime.fromisoformat(s)
def mins(a, b): return (T(a) - T(b)).total_seconds() / 60
def fee(p): return math.ceil(7 * p * (1 - p)) / 100 if p and 0 < p < 1 else 0  # Kalshi taker fee per contract, rounded up to 1c (1-lot worst case)
META = json.load(open('hunt_a_settlement_meta.json'))
DIR = {'out': -1, 'doubtful': -1, 'questionable': -1, 'scratched': -1, 'active': +1}
rows = []
for e in raw:
    if not e['own'] or e['first_seen'] >= e['start']: continue
    d = DIR.get(e['new'])
    if d is None: continue
    rec = dict(sport=e['sport'], trans=f"{e['old']}->{e['new']}", player=e['player'], event_id=e['event_id'],
               first_seen=e['first_seen'], prev_seen=e['prev_seen'], start=e['start'], source=e['source'], tickers=[])
    for t, ser in e['own'].items():
        ser = [s for s in ser if s[0] < e['start'] and s[1] is not None and s[2] is not None]
        pre = [s for s in ser if s[0] <= e['prev_seen']]
        post = [s for s in ser if s[0] >= e['first_seen']]
        if not pre: continue
        s0 = pre[-1]; mid0 = (s0[1] + s0[2]) / 2
        if not (0.03 <= mid0 <= 0.97): continue
        tk = dict(ticker=t, market=s0[5], line=s0[6], mid0=mid0, s0_at=s0[0], pulled=not post)
        mid_window = [((s[1]+s[2])/2, s[0]) for s in ser if e['prev_seen'] < s[0] < e['first_seen']]
        tk['moved_in_window'] = d * ((mid_window[-1][0] - mid0)) if mid_window else None
        if post:
            s1, sf = post[0], post[-1]
            mid1, midf = (s1[1]+s1[2])/2, (sf[1]+sf[2])/2
            tk.update(s1_at=s1[0], s1_gap_min=mins(s1[0], e['first_seen']), mid1=mid1, midf=midf,
                      move_s0_s1=d*(mid1-mid0), move_total=d*(midf-mid0))
            # first time cumulative signed move >= half of total (if total>=0.03)
            if tk['move_total'] >= 0.03:
                hit = next((s for s in ser if s[0] > s0[0] and d*((s[1]+s[2])/2 - mid0) >= 0.5*tk['move_total']), None)
                tk['half_move_at'] = hit[0]; tk['lag_half_min'] = mins(hit[0], e['first_seen'])
            # paper taker at S1: buy NO if d<0 else YES
            ask = s1[4] if d < 0 else s1[2]
            exit_bid = sf[3] if d < 0 else sf[1]
            if ask and 0 < ask < 1:
                tk['entry_ask'] = ask
                tk['pnl_exit_final'] = (exit_bid or 0) - ask - fee(ask) - fee(exit_bid)
                res = settle.get(t)
                if res in ('yes', 'no'):
                    win = (res == 'no') if d < 0 else (res == 'yes')
                    tk['pnl_settle'] = (1.0 if win else 0.0) - ask - fee(ask)
                    tk['result'] = res
                elif res == 'scalar' and META.get(t, {}).get('settlement_value') is not None:
                    yv = float(META[t]['settlement_value'])
                    tk['pnl_settle'] = ((1 - yv) if d < 0 else yv) - ask - fee(ask)
                    tk['result'] = 'scalar'
        rec['tickers'].append(tk)
    if rec['tickers']: rows.append(rec)
json.dump(rows, open('hunt_a_events.json', 'w'), indent=0)
def summ(xs): 
    xs=[x for x in xs if x is not None]
    return dict(n=len(xs), mean=round(st.mean(xs),4) if xs else None, median=round(st.median(xs),4) if xs else None)
def boot(groups, seed=14, B=4000):
    # cluster bootstrap over events: groups = list of lists of pnl
    rnd = random.Random(seed); allv=[v for g in groups for v in g]
    if not allv: return None
    m = st.mean(allv); bs=[]
    for _ in range(B):
        s=[g for g in (rnd.choice(groups) for _ in groups)]; v=[x for g in s for x in g]
        if v: bs.append(st.mean(v))
    bs.sort(); return dict(mean=round(m,4), lo=round(bs[int(.025*len(bs))],4), hi=round(bs[int(.975*len(bs))],4), n_legs=len(allv), n_events=len(groups))
rep = {}
for name, filt in [('all', lambda r: True), ('to_out', lambda r: r['trans'].endswith('->out')), ('to_active', lambda r: r['trans'].endswith('->active')),
                   ('to_q_or_d', lambda r: r['trans'].endswith(('questionable','doubtful')))]:
    R = [r for r in rows if filt(r)]
    tks = [t for r in R for t in r['tickers']]
    ev_tot = [st.mean([t['move_total'] for t in r['tickers'] if 'move_total' in t]) for r in R if any('move_total' in t for t in r['tickers'])]
    ev_s1 = [st.mean([t['move_s0_s1'] for t in r['tickers'] if 'move_s0_s1' in t]) for r in R if any('move_s0_s1' in t for t in r['tickers'])]
    informative = [r for r in R if any(t.get('move_total', 0) >= 0.05 for t in r['tickers'])]
    frac = []
    for r in informative:
        tt=[t for t in r['tickers'] if t.get('move_total',0)>=0.05]
        frac.append(st.mean([max(min(t['move_s0_s1']/t['move_total'],1.5),-0.5) for t in tt]))
    lag = [min(t['lag_half_min'] for t in r['tickers'] if 'lag_half_min' in t) for r in R if any('lag_half_min' in t for t in r['tickers'])]
    rep[name] = dict(events=len(R), tickers=len(tks), pulled_tickers=sum(t['pulled'] for t in tks),
        events_all_pulled=sum(all(t['pulled'] for t in r['tickers']) for r in R),
        detect_window_min=summ([mins(r['first_seen'], r['prev_seen']) for r in R]),
        mins_before_start=summ([mins(r['start'], r['first_seen']) for r in R]),
        s1_gap_min=summ([t.get('s1_gap_min') for t in tks]),
        event_move_total=summ(ev_tot), event_move_s0_to_s1=summ(ev_s1),
        informative_events_move_ge5c=len(informative), frac_of_move_done_at_first_post_snapshot=summ(frac),
        lag_half_move_min_vs_detection=summ(lag), lag_negative_share=round(sum(1 for x in lag if x<=0)/len(lag),3) if lag else None,
        taker_exit_final=boot([[t['pnl_exit_final'] for t in r['tickers'] if 'pnl_exit_final' in t] for r in R if any('pnl_exit_final' in t for t in r['tickers'])]),
        taker_settle=boot([[t['pnl_settle'] for t in r['tickers'] if 'pnl_settle' in t] for r in R if any('pnl_settle' in t for t in r['tickers'])]),
        taker_settle_stale_only=boot([[t['pnl_settle'] for t in r['tickers'] if 'pnl_settle' in t and abs(t['move_s0_s1'])<0.02] for r in R if any('pnl_settle' in t and abs(t['move_s0_s1'])<0.02 for t in r['tickers'])]),
    )
json.dump(rep, open('hunt_a_summary.json','w'), indent=1)
print(json.dumps(rep, indent=1))
