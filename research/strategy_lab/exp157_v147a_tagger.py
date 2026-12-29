#!/usr/bin/env python3
"""Exp 157 V-147a tagger (same script as the Exp 154 addendum, now on the v2 scorer of record) (exp151_floor_tier_score.py is imported, never edited).
PAPER / READ-ONLY. Optional public unauthenticated GETs of Kalshi hourly candlesticks (only with --fetch; cached in exp154_cache/, untracked). No RFQ, no order, no DB write.
It does two things:
 (1) ASK FIX. The frozen scorer's ask_of() returns leg['ask_at_place'] first. On the Dec 2 receipts that field holds the YES ask even on NO legs
     (e.g. NO leg ask .94 -> ask_at_place .07), so every NO leg gets the wrong ask (131 of 131 NO legs on the 18 Dec 2 tickets, mean error .628). This script monkey-patches ask_of()
     for every leg via exp157_floor_tier_score_v2.ask_of (side_ask if present; else NO: 1-bid_at_place or ask; YES: ask_at_place/live_ask/ask). Frozen Exp 151 file is not edited. Results go to exp154_exp151_addendum_results.json (the frozen JSON/summary are not touched).
 (2) V-147a RISE TAG (Exp 147 momentum, cost cut): per ticket, tag every leg with fixed ask in [.85, .99] whose ask rose >= 0.02 versus the last hourly candle that ended <= quote time - 2 h
     (candle window quote-5h .. quote-2h; YES = yes_ask close, NO = 1 - yes_bid close). Quote time = rec ts_rfq / ts_pt. This ADAPTS Exp 147 (late S-2h snapshot vs S-4h snapshot) to ticket quote times.
     Output: legs tagged, tickets with >= 1 tagged leg, tagged share, and, where per-leg y is on the receipt, tagged vs flat leg r with game-clustered CIs (e151.bootstrap_mean).
     Arithmetic only: skipping a tagged leg is worth +3.37c per $1 of leg cost (Exp 147, CI [+1.62, +5.26], halves 10 / 11 days TOO SHORT) -- it is a cost cut, not an edge.
Usage: python3 exp154_exp151_addendum.py [--start 2026-12-03] [--fetch] [--out PATH]   (--start 2026-12-02 = mechanics dry run on in-sample tickets, never a look)"""
import os, sys, json, math, time, glob, importlib.util, urllib.request, urllib.error, collections
import numpy as np
H = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('e151', os.path.join(H, 'exp151_floor_tier_score.py')); e151 = importlib.util.module_from_spec(spec); spec.loader.exec_module(e151)
spec2 = importlib.util.spec_from_file_location('e157', os.path.join(H, 'exp157_floor_tier_score_v2.py')); e157 = importlib.util.module_from_spec(spec2); spec2.loader.exec_module(e157)
args = sys.argv[1:]; START = args[args.index('--start') + 1] if '--start' in args else '2026-12-03'; FETCH = '--fetch' in args
OUTP = args[args.index('--out') + 1] if '--out' in args else os.path.join(H, 'exp157_v147a_results.json')
orig = e151.ask_of
ask_fixed = e157.ask_of  # scorer-of-record rule: side_ask, else NO 1-bid_at_place/'ask', YES ask_at_place
e151.ask_of = ask_fixed; e151.WINDOW_START = START
e157.WINDOW_START = START
CACHE = os.path.join(H, 'exp154_cache'); os.makedirs(CACHE, exist_ok=True); BASE = 'https://api.elections.kalshi.com/trade-api/v2'
def candles(tk, t0, t1):
    q = f'?start_ts={t0}&end_ts={t1}&period_interval=60'; ser = tk.split('-')[0]; fp = os.path.join(CACHE, f'{tk}_{t0}_{t1}.json')
    if os.path.exists(fp): return json.load(open(fp))
    if not FETCH: return None
    for url in (f'{BASE}/series/{ser}/markets/{tk}/candlesticks{q}', f'{BASE}/historical/markets/{tk}/candlesticks{q}'):
        for a in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'strategy-lab-readonly'}), timeout=25) as r:
                    d = json.load(r).get('candlesticks') or []; time.sleep(0.15)
                    if d: json.dump(d, open(fp, 'w')); return d
                    break
            except urllib.error.HTTPError as e:
                if e.code == 404: break
                time.sleep(2 * (a + 1))
            except Exception: time.sleep(1 + a)
    json.dump([], open(fp, 'w')); return []
def prior_ask(tk, side, tq):
    cs = candles(tk, int(tq) - 5 * 3600, int(tq) - 2 * 3600)
    if cs is None: return 'no_cache'
    for cd in reversed(cs):
        if int(cd.get('end_period_ts', 0)) > tq - 2 * 3600: continue
        ya, yb = cd.get('yes_ask') or {}, cd.get('yes_bid') or {}; v = ya if side == 'yes' else yb; v = v.get('close_dollars', v.get('close'))
        if v is None: continue
        v = float(v); v = v / 100 if v > 1 else v
        if 0 < v < 1: return v if side == 'yes' else 1 - v
    return None
# optional --receipt for a dry file
if '--receipt' in args:
    e157.EXTRA_RECEIPTS.append(args[args.index('--receipt') + 1])
out, cov, tix = e157.run()

rows = []; per_ticket = []
for t in tix:
    rec = t['rec']; tq = e151.parse_ts(rec.get('ts_rfq') or rec.get('ts_pt'))
    tqe = tq.timestamp() if tq else None; nt = 0; nch = 0
    for i, L in enumerate(t['legs']):
        a = t['asks'][i] if i < len(t['asks']) else None
        if a is None or not (0.85 <= a <= 0.99) or tqe is None: continue
        nch += 1; side = str(L.get('side') or 'yes').lower(); pa = prior_ask(L.get('ticker'), side, tqe)
        if pa in (None, 'no_cache'): rows.append(dict(ticket=rec.get('tag'), ticker=L.get('ticker'), game=e151.game_of(L), ask=a, rise=None, status=pa or 'no_prior_candle')); continue
        rise = a - pa; tag = rise >= 0.02; nt += tag
        yv = e151.leg_y(L, t); y = yv[0] if isinstance(yv, tuple) else yv
        rows.append(dict(ticket=rec.get('tag'), ticker=L.get('ticker'), game=e151.game_of(L), ask=a, prior=round(pa, 4), rise=round(rise, 4), tag=bool(tag), y=y, r=(e151.r_leg(y, a) if y is not None else None), status='ok'))
    per_ticket.append(dict(ticket=rec.get('tag'), n_legs=t['n_legs'], chalk_legs=nch, tagged=nt, slate=t['slate_date']))
ok = [r for r in rows if r['status'] == 'ok']
OUT = collections.OrderedDict(exp=157, addendum_to='exp157_floor_tier_score_v2.py (scorer of record; Exp 151 untouched)', start=START, fetch=FETCH, n_tickets=len(tix), ask_fix='e157.ask_of (side_ask, else NO: 1-bid_at_place or ask)', chalk_legs=len(rows), with_prior_candle=len(ok),
                              tagged_legs=sum(r['tag'] for r in ok), tagged_share=round(sum(r['tag'] for r in ok) / len(ok), 4) if ok else None,
                              tickets_with_tag=sum(p['tagged'] > 0 for p in per_ticket), no_prior=collections.Counter(r['status'] for r in rows if r['status'] != 'ok'), per_ticket=per_ticket,
                              dates=sorted({t['slate_date'] for t in tix}), n_days=len({t['slate_date'] for t in tix}), n_games=len({r['game'] for r in rows}))
OUT['IDEA56'] = dict(date_min=min(OUT['dates'], default=None), date_max=max(OUT['dates'], default=None), n_days=OUT['n_days'], n_games=OUT['n_games'], TOO_SHORT=OUT['n_days'] < 14)
rng = np.random.default_rng(147154)
for nm, sel in (('tagged', [r for r in ok if r['tag'] and r['r'] is not None]), ('flat', [r for r in ok if not r['tag'] and r['r'] is not None])):
    if sel:
        o, c, ng = e151.bootstrap_mean([r['r'] for r in sel], [r['game'] for r in sel], rng, B=2000); OUT['r_' + nm] = dict(n=len(sel), mean_r=round(o, 4), ci=c, games=ng)
    else: OUT['r_' + nm] = dict(n=0, note='no per-leg y on receipts yet')
OUT['ask_fix_check'] = dict(note='frozen ask_of vs fixed on NO legs of in-window tickets', no_legs=sum(1 for t in tix for L in t['legs'] if str(L.get('side')).lower() == 'no'),
                            mean_abs_frozen_minus_quote=round(float(np.mean([abs(orig(L) - L['ask']) for t in tix for L in t['legs'] if str(L.get('side')).lower() == 'no' and L.get('ask') is not None and orig(L) is not None] or [float('nan')])), 4),
                            mean_abs_fixed_minus_quote=round(float(np.mean([abs(ask_fixed(L) - L['ask']) for t in tix for L in t['legs'] if str(L.get('side')).lower() == 'no' and L.get('ask') is not None and ask_fixed(L) is not None] or [float('nan')])), 4))
json.dump(OUT, open(OUTP, 'w'), indent=1, default=str); print(json.dumps({k: v for k, v in OUT.items() if k != 'per_ticket'}, indent=1, default=str))
