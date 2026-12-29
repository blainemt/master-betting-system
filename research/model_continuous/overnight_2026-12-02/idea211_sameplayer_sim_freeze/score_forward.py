"""IDEA-211 forward scorer (frozen). Scores ONLY same-player NBA pairs from games on Pacific/ET dates >= 2026-12-03.
Gate: does nothing (no files written, no look logged) until 14 distinct forward nights (Dec 3 onward) have settled NBA prop markets.
Then ONE look on the first 14 forward nights. Public Kalshi GET + ESPN scoreboards only; read-only.
Pairs: NBA KXNBAPTS/3PT/REB/AST; quote = last hourly candle at/before ESPN scheduled start; NO side at 1 - yes_bid, YES at yes_ask;
PRIMARY band NO [.80,.90]; per (player, game, family, side) the one rung nearest .85; every cross-family pair of a player's selected legs.
Predictions for the joint outcome (both legs win): INDEP = a1*a2; PAIR (empirical, Exp 153 NO .80-.90 constants) = a1*a2*L_fp with
L(PTS+3PT)=1.075, L(PTS+REB)=1.023, other family pairs 1.008; SIM = a1*a2*lift_sim (frozen simulator), each clipped to [0.001, min(a1,a2)].
Pass (all required): late half (forward nights 8-14) mean log-loss gain SIM vs INDEP and SIM vs PAIR, game-clustered bootstrap 2000 draws
seed 20261203, 95% CI lower bound > 0; AND predicted PTS+3PT lift (sum a1a2*lift_sim / sum a1a2 over PTS+3PT pairs, all 14 nights) inside [1.055, 1.097].
Scalar (DNP) settlements and unmatched players are excluded and counted."""
import os, sys, json, time, glob, datetime as dt, urllib.request, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.dirname(H))
B = 'https://api.elections.kalshi.com/trade-api/v2'; SER = ['KXNBAPTS', 'KXNBA3PT', 'KXNBAREB', 'KXNBAAST']; FIRST = dt.date(2026, 12, 3); NEED = 14
MON = dict(JAN=1, FEB=2, MAR=3, APR=4, MAY=5, JUN=6, JUL=7, AUG=8, SEP=9, OCT=10, NOV=11, DEC=12)
SHORT = {'KXNBAPTS': 'PTS', 'KXNBA3PT': '3PT', 'KXNBAREB': 'REB', 'KXNBAAST': 'AST'}; LFP = {'3PT+PTS': 1.075, 'PTS+REB': 1.023}
def get(u):
    for i in range(8):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=40))
        except Exception as e: err = e; time.sleep(2 * (i + 1))
    raise err
def evdate(ev):
    p = ev.split('-')[1]; return dt.date(2000 + int(p[:2]), MON[p[2:5]], int(p[5:7]))
def markets():
    mc = int(dt.datetime(2026, 12, 3, 12, tzinfo=dt.timezone.utc).timestamp()); out = []
    for s in SER:
        cur = ''
        while True:
            d = get(f'{B}/markets?series_ticker={s}&status=settled&min_close_ts={mc}&limit=1000' + (f'&cursor={cur}' if cur else '')); out += d.get('markets', []); cur = d.get('cursor')
            if not cur or not d.get('markets'): break
            time.sleep(0.3)
    return [m for m in out if evdate(m['event_ticker']) >= FIRST]
def main():
    M = markets(); nights = sorted({evdate(m['event_ticker']) for m in M})
    if len(nights) < NEED:
        print(f'WAITING: {len(nights)}/{NEED} forward nights settled (first {FIRST}); nothing scored, nothing logged.'); return
    use = set(nights[:NEED]); late = set(nights[7:NEED]); M = [m for m in M if evdate(m['event_ticker']) in use]
    import sim
    from common import cboot, clip
    AL = {'GS': 'GSW', 'NY': 'NYK', 'SA': 'SAS', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS'}; start = {}
    for d0 in sorted(use):
        for dd in (d0, d0 + dt.timedelta(days=1)):
            j = get(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={dd:%Y%m%d}&limit=200')
            for e in j.get('events', []):
                cs = e['competitions'][0]['competitors']; t = dt.datetime.fromisoformat(e['date'].replace('Z', '+00:00'))
                h = [c['team']['abbreviation'] for c in cs if c['homeAway'] == 'home'][0]; a = [c['team']['abbreviation'] for c in cs if c['homeAway'] == 'away'][0]
                start[((t - dt.timedelta(hours=5)).date(), AL.get(a, a) + AL.get(h, h))] = int(t.timestamp())
    byev = {}
    for m in M:
        k = (evdate(m['event_ticker']), m['event_ticker'].split('-')[1][7:])
        if k in start: byev.setdefault(m['event_ticker'], []).append(m)
    rows = []; scalar = 0
    for ev, ms in byev.items():
        st = start[(evdate(ev), ev.split('-')[1][7:])]
        for i in range(0, len(ms), 100):
            ch = ms[i:i + 100]; d = get(f'{B}/markets/candlesticks?market_tickers={",".join(x["ticker"] for x in ch)}&start_ts={st - 3 * 3600}&end_ts={st}&period_interval=60'); time.sleep(0.3)
            cd = {x['market_ticker']: x.get('candlesticks', []) for x in d.get('markets', [])}
            for m in ch:
                if m.get('result') not in ('yes', 'no'): scalar += 1; continue
                cs = [c for c in cd.get(m['ticker'], []) if c['end_period_ts'] <= st]
                if not cs: continue
                c = max(cs, key=lambda c: c['end_period_ts']); bid = (c.get('yes_bid') or {}).get('close_dollars'); ask = (c.get('yes_ask') or {}).get('close_dollars')
                if bid is None or ask is None: continue
                bid, ask = float(bid), float(ask)
                if not (0 < bid <= ask < 1): continue
                y = 1 if m['result'] == 'yes' else 0; seg = m['ticker'].split('-'); ser = seg[0]
                rows.append(dict(ser=ser, pl=seg[2], thr=int(seg[3]), ev=ev, night=str(evdate(ev)), side='NO', a=1 - bid, y=1 - y))
    L = pd.DataFrame(rows); L = L[L.a.between(.80, .90)].copy(); L['dist'] = (L.a - .85).abs()
    L = L.sort_values('dist').drop_duplicates(['pl', 'ev', 'ser', 'side'])
    P = []; unmatched = 0
    for (pl, ev), q in L.groupby(['pl', 'ev']):
        rr = q.to_dict('records')
        for i in range(len(rr)):
            for j in range(i + 1, len(rr)):
                a, b = rr[i], rr[j]
                if a['ser'] == b['ser']: continue
                r = sim.pair_probs(pl, (a['ser'], a['thr'], a['side']), (b['ser'], b['thr'], b['side']))
                if r is None or not np.isfinite(r[3]): unmatched += 1; continue
                fp = '+'.join(sorted([SHORT[a['ser']], SHORT[b['ser']]])); ap = a['a'] * b['a']; cap = min(a['a'], b['a'])
                P.append(dict(ev=ev, night=a['night'], fp=fp, y=a['y'] * b['y'], ap=ap, lift_sim=r[3],
                              p_ind=np.clip(ap, .001, cap), p_pair=np.clip(ap * LFP.get(fp, 1.008), .001, cap), p_sim=np.clip(ap * r[3], .001, cap)))
    P = pd.DataFrame(P); ll = lambda p, y: -(y * np.log(clip(p)) + (1 - y) * np.log(1 - clip(p)))
    Z = P[P.night.isin({str(x) for x in late})]
    g1 = cboot(ll(Z.p_ind, Z.y) - ll(Z.p_sim, Z.y), Z.ev); g2 = cboot(ll(Z.p_pair, Z.y) - ll(Z.p_sim, Z.y), Z.ev)
    q = P[P.fp == '3PT+PTS']; lift = float((q.ap * q.lift_sim).sum() / q.ap.sum()) if len(q) else float('nan')
    ok = (g1['lo'] or -1) > 0 and (g2['lo'] or -1) > 0 and 1.055 <= lift <= 1.097
    res = dict(nights=[str(x) for x in sorted(use)], late=[str(x) for x in sorted(late)], n_pairs=len(P), n_late=len(Z), unmatched=unmatched, scalar=scalar,
               gain_vs_indep=g1, gain_vs_pair=g2, pred_pts3pt_lift=lift, realised_pts3pt_lift=float(q.y.sum() / q.ap.sum()) if len(q) else None, PASS=bool(ok))
    out = os.path.join(H, 'FORWARD_LOOK_RESULT.json')
    if os.path.exists(out): print('ONE LOOK ALREADY TAKEN; refusing to rescore.'); return
    json.dump(res, open(out, 'w'), indent=1, default=float); P.to_parquet(os.path.join(H, 'forward_pairs.parquet'))
    sys.path.insert(0, '/workspace/master-betting/research/model_continuous'); import look_ledger as LG
    for nm, g in (('gain_vs_indep', g1), ('gain_vs_pair', g2)):
        e, lo, hi = g['est'], g['lo'], g['hi']; okc = e is not None and lo < e < hi
        LG.register_look('idea211_fwd_dec03_14n', 'idea211_one_look', nm, e if okc else None, [lo, hi] if okc else None, g['n'])
    print(json.dumps(res, indent=1, default=float))
if __name__ == '__main__': main()
