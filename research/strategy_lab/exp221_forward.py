#!/usr/bin/env python3
"""Exp 221 forward machinery (spec exp221_SPEC.md; addenda exp221_ADDENDUM_idea290_forward.md). PAPER, read-only.
Network: public unauthenticated GETs only (Kalshi markets, ESPN scoreboard). Writes only exp221_* files and research/strategy_lab/pools/.
  python3 exp221_forward.py snapshot-nba [--date YYYY-MM-DD]   NBA spread pool + ESPN book spread snapshot -> pools/nba_spread_<date>.jsonl
  python3 exp221_forward.py idea290      IDEA-290 frozen cell (f3_picked_in_game > 9.0) on the Exp 220 forward set, legdate >= 2026-12-09
  python3 exp221_forward.py idea292      IDEA-292 #225 dog-vs-fav cushion ledger, CBB + NBA arms, legdate >= 2026-12-09
  python3 exp221_forward.py check292     code-path check: reproduce Exp 218 R4b primary n (69/79) on Dec 3-7 CBB tracker rows
"""
import os, sys, re, json, glob, datetime, urllib.request, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np, pandas as pd
import exp217_lib as L, exp217_retro as R, exp218_lib as M, exp220_idea289_matched as X, exp221_lib as Z, exp221_idea290_retro as B
ROOT = L.ROOT; POOLS = os.path.join(H, 'pools'); D9 = '2026-12-09'; KALSHI = 'https://api.elections.kalshi.com/trade-api/v2'
PT = datetime.timezone(datetime.timedelta(hours=-8))
F3_CUT = 9.0   # frozen: High tercile of picked-legs-in-game, retro cut q67 = 9.0, High = value > 9.0
def J(url, tries=3):
    import time
    for i in range(tries):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'Accept': 'application/json', 'User-Agent': 'Mozilla/5.0'}), timeout=30))
        except Exception:
            if i == tries - 1: raise
            time.sleep(1.5 * (i + 1))
def now_pt(): return datetime.datetime.now(PT).isoformat(timespec='seconds')
# ---------- NBA snapshot ----------
ESPN2K = {'NY': 'NYK', 'GS': 'GSW', 'SA': 'SAS', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS'}
def snapshot_nba(date):
    sys.path.insert(0, os.path.join(ROOT, 'research', 'forward_tracker')); sys.path.insert(0, ROOT)
    import ft_common as C
    dc = datetime.date.fromisoformat(date).strftime('%y%b%d').upper()
    sb = J(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={date.replace('-', '')}")
    games = {}
    for e in sb['events']:
        c = e['competitions'][0]; od = (c.get('odds') or [None])[0]
        home = [t for t in c['competitors'] if t['homeAway'] == 'home'][0]['team']['abbreviation']; away = [t for t in c['competitors'] if t['homeAway'] == 'away'][0]['team']['abbreviation']
        home, away = ESPN2K.get(home, home), ESPN2K.get(away, away); hs = None
        if od and od.get('spread') is not None:
            hfav = (od.get('homeTeamOdds') or {}).get('favorite'); hs = -abs(float(od['spread'])) if hfav else abs(float(od['spread']))
        games[away + home] = dict(game_id=str(e['id']), tip=e['date'], home_spread=hs, home=home, away=away, provider=(od or {}).get('provider', {}).get('name'))
    ms = C.kalshi_markets(series='KXNBASPREAD', status='open'); rows = []; ts = datetime.datetime.now(PT)
    for m in ms:
        t = m['ticker']; parts = t.split('-')
        if len(parts) < 3 or parts[1][:7] != dc: continue
        g = games.get(parts[1][7:])
        if g is None: continue
        mm = re.search(r'(\d+)$', parts[-1]); thr = None
        mt = re.search(r'over ([\d.]+) points', m.get('yes_sub_title') or m.get('title') or '')
        thr = float(mt.group(1)) if mt else None
        for side in ('yes', 'no'):
            ask = C.f2(m.get(f'{side}_ask_dollars')); bid = C.f2(m.get(f'{side}_bid_dollars'))
            if ask is None: continue
            tip = datetime.datetime.fromisoformat(g['tip'].replace('Z', '+00:00'))
            if ts >= tip: continue
            rows.append(dict(ticker=t, side=side, sport='nba', market='spread', threshold=thr, ask=ask, bid=bid, spread=None if bid is None else round(ask - bid, 4), game_id=g['game_id'], tip=tip.astimezone(PT).isoformat(timespec='seconds'),
                             logged_at=ts.isoformat(timespec='seconds'), slot=ts.replace(minute=0, second=0, microsecond=0).isoformat(timespec='minutes'), home_spread=g['home_spread'], book=g['provider'], model_p=None, cal_p=None, leg=f'{t}:{side}', src='sl_nba_spread_snapshot', v=1))
    os.makedirs(POOLS, exist_ok=True); out = os.path.join(POOLS, f'nba_spread_{date}.jsonl')
    n_new, n_dup = C.append_rows(out, rows)
    print(json.dumps(dict(out=out, date=date, espn_games=len(games), games_with_book_spread=sum(1 for g in games.values() if g['home_spread'] is not None), kalshi_spread_markets_today=len(rows) // 2, appended=n_new, dup=n_dup)))
# ---------- shared forward rows ----------
def log_rows(dmin):
    """tracker log (src live) + pools/pool_*.jsonl + pools/nba_spread_*.jsonl rows with ticker date >= dmin; last pre-tip per (ticker, side)"""
    last = {}
    def take(r):
        d = L.tkdate(r['ticker'])
        if not d or d < dmin: return
        if r.get('tip') and r.get('logged_at') and r['logged_at'] >= r['tip']: return
        k = (r['ticker'], r['side'])
        if k not in last or r['logged_at'] >= last[k]['logged_at']: last[k] = r
    for l in open(os.path.join(L.FT, 'log.jsonl')):
        if f'-26DEC' not in l and '-27' not in l: continue
        r = json.loads(l)
        if r.get('src') == 'live': take(r)
    for p in sorted(glob.glob(os.path.join(POOLS, 'pool_*.jsonl')) + glob.glob(os.path.join(POOLS, 'nba_spread_*.jsonl'))):
        for l in open(p):
            if l.strip(): take(json.loads(l))
    return last
def results():
    res = {}
    for l in open(os.path.join(L.FT, 'results.jsonl')):
        try:
            t = json.loads(l)
            if t.get('status') == 'finalized' and t.get('result') in ('yes', 'no'): res[t['ticker']] = t['result']
        except Exception: pass
    cp = os.path.join(POOLS, 'results_public_cache.jsonl')
    if os.path.exists(cp):
        for l in open(cp):
            t = json.loads(l); res.setdefault(t['ticker'], t['result'])
    return res, cp
def settle_public(tickers, res, cp, max_get=400):
    """public GET /markets/{ticker}; cache finalized results. Only tickers not already known."""
    n = 0
    for tk in tickers:
        if tk in res: continue
        if n >= max_get: break
        try: m = J(f'{KALSHI}/markets/{tk}', tries=2)['market']
        except Exception: continue
        n += 1
        if m.get('status') in ('finalized', 'settled') and m.get('result') in ('yes', 'no'):
            res[tk] = m['result']; os.makedirs(POOLS, exist_ok=True); open(cp, 'a').write(json.dumps(dict(ticker=tk, result=m['result'], fetched_at=now_pt())) + '\n')
    return n
def to_df(last, res):
    rows = []
    for (tk, side), r in last.items():
        if r.get('ask') is None: continue
        cp, mp = r.get('cal_p'), r.get('model_p'); y = None if tk not in res else (1.0 if res[tk] == side else 0.0)
        rows.append(dict(ticker=tk, side=side, sport=r['sport'], fam=r['market'], line=r.get('threshold'), ask=float(r['ask']), bid=r.get('bid'), spread=r.get('spread'), cal_p=cp, model_p=mp, p=cp if cp is not None else mp, gap8=bool(r.get('gap8')),
                         legdate=L.tkdate(tk), game=str(M.gk(tk)), y=y, src=r.get('src'), tip=r.get('tip'), logged_at=r.get('logged_at'), game_id=str(r.get('game_id')), thr=r.get('threshold'), home_spread=r.get('home_spread')))
    d = pd.DataFrame(rows)
    if len(d):
        for c in ('ask', 'cal_p', 'model_p', 'p', 'line', 'spread', 'thr'): d[c] = pd.to_numeric(d[c], errors='coerce')
        d['sport'] = d.sport.map(lambda s: M.SPORT.get(s, s)); d['cat'] = [M.cat_tr(r) for r in d.itertuples()]
    return d
def settled(d):
    d = d[d.y.notna()].copy(); d['e'] = d.y - d.ask - L.fee(d.ask); d['tight'] = d.spread <= 0.03; return d
# ---------- IDEA-290 forward ----------
def idea290():
    lg = M.load_lg(); lg = lg[lg.legdate >= D9]; last = log_rows(D9); res, cp = results(); d0 = to_df(last, res)
    row = dict(ts=now_pt(), idea=290, frozen_cell='f3_picked_in_game > 9.0', n_pool_legs=int(len(d0)), n_settled_pool=int(d0.y.notna().sum()) if len(d0) else 0, n_picked_in_pool=0)
    if len(d0):
        settle_public([t for t, tp in zip(d0.ticker, d0.tip) if tp and tp < now_pt() and t not in res], res, cp); d0 = to_df(last, res)
        d = settled(d0); pbg = M.load_lg().groupby('game').size().to_dict()
        d = X.prep(lg, Z.add_features(d, pbg)) if len(d) else d
        row['n_settled_pool'] = int(len(d)); row['n_picked_in_pool'] = int(d.picked.sum()) if len(d) else 0
        if len(d) and d.picked.sum():
            x = d[d.f3_picked_in_game > F3_CUT]; cell = B.cell_lift(x, None, 'f3H'); row['cell'] = cell; row['all_lift'] = X.lift(d)
            n, nd = cell.get('n_picked_matched', 0), cell.get('dates_picked', 0)
            if n >= 300 and nd >= 10:
                lf = os.path.join(H, 'exp221_idea290_LOOK_f3H.json')
                if os.path.exists(lf): row['verdict'] = 'LOOK ALREADY TAKEN; refuse second look'
                else:
                    v = 'PASS' if cell['lift_pp'] >= 2 and cell['CI95_pp'][0] > 0 else ('KILL' if cell['CI95_pp'][1] < 0 else 'INCONCLUSIVE')
                    json.dump(dict(ts=now_pt(), verdict=v, cell=cell, idea56=L.idea56(d[d.picked])), open(lf, 'w'), indent=1); row['verdict'] = v
            else: row['verdict'] = f'NO LOOK (n {n} / dates {nd}; trigger 300 / 10)'
        else: row['verdict'] = 'NOT SCOREABLE (no settled Dec 9+ picked legs in pool)'
    else: row['verdict'] = 'NOT SCOREABLE (no Dec 9+ pool rows)'
    open(os.path.join(H, 'exp221_idea290_forward_log.jsonl'), 'a').write(json.dumps(row, default=float) + '\n'); print(json.dumps(row, default=float))
# ---------- IDEA-292 ----------
def classify(x_team, line, side):
    """x_team: book expected margin of the ticker team. returns (cls, cushion)"""
    if x_team > 0: return ('fav_cushion', x_team - line) if side == 'yes' else ('dog_cushion', line - x_team)
    if x_team < 0: return ('fav_cushion', abs(x_team) + line) if side == 'no' else (None, None)
    return None, None
def legs292(d, sp):
    """d: df with sport/fam/ticker/side/line|thr/game_id/home_spread; sp: cbb closing home_spread by game_id. returns cushion legs"""
    out = []; skip = nobook = 0
    for r in d.itertuples():
        if r.fam != 'spread': continue
        if r.sport == 'cbb': hs = sp.get(r.game_id)
        else: hs = r.home_spread if r.home_spread is not None and r.home_spread == r.home_spread else None
        if hs is None: nobook += 1; continue
        sd = Z.side_of(r.ticker)
        if sd is None: skip += 1; continue
        mh = -hs; X_ = mh if sd == 'home' else -mh; L_ = r.thr
        if L_ is None or L_ != L_: continue
        cls, cu = classify(X_, float(L_), r.side)
        if cls is None or not (8 <= cu <= 12): continue
        out.append(dict(ticker=r.ticker, side=r.side, sport=r.sport, game=r.game, legdate=r.legdate, y=r.y, ask=r.ask, e=getattr(r, 'e', np.nan), cls=cls, cushion=cu, abs_s=abs(hs)))
    return pd.DataFrame(out), dict(no_book=nobook, ambiguous_side=skip)
def arm_stats(q):
    x = q[q.abs_s < 5]; dg = x.cls.eq('dog_cushion').values; fv = x.cls.eq('fav_cushion').values
    o = dict(dog_n=int(dg.sum()), fav_n=int(fv.sum()), dates=int(x.legdate.nunique()), games=int(x.game.nunique()))
    if dg.sum() and fv.sum(): o['dog_minus_fav_e'] = M.gap(x, dg, fv, 'e'); o['dog'] = M.stat_cell(x[dg], 'e'); o['fav'] = M.stat_cell(x[fv], 'e')
    return o, x
def idea292():
    last = log_rows(D9); res, cp = results(); d0 = to_df(last, res); sp, _ = Z.book_cbb(); d0 = d0[d0.fam == 'spread'] if len(d0) else d0
    state = dict(ts=now_pt(), idea=292, n_spread_pool_legs=int(len(d0)), by_sport=d0.groupby('sport').size().to_dict() if len(d0) else {})
    if len(d0):
        pre = [t for t, tp in zip(d0.ticker, d0.tip) if tp and tp < now_pt() and t not in res]
        _, _ = legs292(d0.assign(e=np.nan), sp)  # classification coverage (pre-settlement)
        settle_public(pre, res, cp); d0 = to_df(last, res); d0 = d0[d0.fam == 'spread']
    cls_all, cov = (legs292(d0.assign(e=np.nan), sp) if len(d0) else (pd.DataFrame(), {}))
    state['classification_coverage'] = cov; state['cushion_legs_any_outcome'] = int(len(cls_all)) if len(cls_all) else 0
    if len(cls_all): state['cushion_primary_by_sport_class_unsettled'] = {f'{s}|{c}': int(n) for (s, c), n in cls_all[cls_all.abs_s < 5].groupby(['sport', 'cls']).size().items()}
    ds = settled(d0) if len(d0) else d0; res_by = {}
    if len(ds):
        q, _ = legs292(ds, sp)
        for sport in ('cbb', 'nba'):
            qs = q[q.sport == sport] if len(q) else q
            if len(qs) == 0: res_by[sport] = dict(verdict='NOT SCOREABLE (no settled cushion legs)'); continue
            o, x = arm_stats(qs); g = o.get('dog_minus_fav_e')
            if o['dog_n'] >= 100 and o['fav_n'] >= 100 and o['dates'] >= 14 and g:
                lf = os.path.join(H, f'exp221_idea292_LOOK_{sport}.json')
                if os.path.exists(lf): o['verdict'] = 'LOOK ALREADY TAKEN; refuse second look'
                else:
                    v = 'PASS' if g['gap_pp'] >= 5 and g['CI95_pp'][0] > 0 else ('KILL' if g['CI95_pp'][1] < 0 else 'INCONCLUSIVE')
                    o['verdict'] = v; json.dump(dict(ts=now_pt(), sport=sport, verdict=v, result=o, holm_note='Holm across 2 sports applied at report time using p_one_sided_gt0'), open(lf, 'w'), indent=1, default=float)
            else: o['verdict'] = f"NO LOOK (dog {o['dog_n']} / fav {o['fav_n']} / dates {o['dates']}; trigger 100 / 100 / 14)"
            res_by[sport] = o
    state['sports'] = res_by
    open(os.path.join(H, 'exp221_idea292_log.jsonl'), 'a').write(json.dumps(state, default=float) + '\n'); print(json.dumps(state, default=float, indent=1))
def check292():
    tr, v = Z.load_feat_tr('2026-12-03', '2026-12-07'); sp, _ = Z.book_cbb()
    d = tr[(tr.sport == 'cbb') & (tr.fam == 'spread')].copy(); d['home_spread'] = np.nan
    q, cov = legs292(d, sp); o, _ = arm_stats(q); print(json.dumps(dict(loader=v, coverage=cov, primary=o, expected_exp218_r4b=dict(dog=69, fav=79, gap_pp=12.27)), default=float, indent=1))
if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'snapshot-nba': snapshot_nba(sys.argv[sys.argv.index('--date') + 1] if '--date' in sys.argv else datetime.datetime.now(PT).date().isoformat())
    elif cmd == 'idea290': idea290()
    elif cmd == 'idea292': idea292()
    elif cmd == 'check292': check292()
    else: print(__doc__)
