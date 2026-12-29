#!/usr/bin/env python3
"""Book-lead analysis v3 (Kalshi Market Scout, Dec 10 2026). PRIMARY family = v2 code unchanged (moneyline game ticker).
SECONDARY family (prereg_2026-12-10_sweep21_shadow_booklead_addendum2.md change 2) scored separately, never pooled: main Kalshi spread strike and main total strike
closest to 50c at window open (windows.start_ts), vs the matching book spread/total devigged at the SAME points; same 1.5pt threshold, entry, exit, spread and fee rules.
v2 header follows. Book-lead analysis v2 (Kalshi Market Scout, Dec 9 2026). Implements research/line_movement/shadow_logger/PREREG.md
with the linkage fixes in research/market_scout/prereg_2026-12-09_sweep21_shadow_booklead_addendum.md (written before any OOS night).
Read-only on shadow_quotes.db (mode=ro). Thresholds/trade rule unchanged from PREREG: THR 1.5pt, entry book_move+60s, exit anchor+15m, spread<=6c.
Usage: python3 analyze_book_lead_v3.py [--split IS|OOS|ALL] [--out path]
"""
import sqlite3, json, math, statistics as st, argparse, os, random, collections, datetime as dt, re
DB = '/workspace/master-betting/research/line_movement/shadow_logger/shadow_quotes.db'  # Edge Scout copy: absolute path, still opened mode=ro
IS_NIGHTS = {f'2026-12-{d:02d}' for d in range(8, 15)}; OOS_NIGHTS = {f'2026-12-{d:02d}' for d in range(15, 22)}
THR = 0.015; ENTRY_DELAY = 60; EXIT_AFTER = 900; MAX_SPREAD = 0.06
NICK = {'nba': dict(ATL='hawks', BKN='nets', BOS='celtics', CHA='hornets', CHI='bulls', CLE='cavaliers', DAL='mavericks', DEN='nuggets', DET='pistons', GSW='warriors', HOU='rockets', IND='pacers', LAC='clippers', LAL='lakers', MEM='grizzlies', MIA='heat', MIL='bucks', MIN='timberwolves', NOP='pelicans', NYK='knicks', OKC='thunder', ORL='magic', PHI='76ers', PHX='suns', POR='trail blazers', SAC='kings', SAS='spurs', TOR='raptors', UTA='jazz', WAS='wizards'),
        'nhl': dict(ANA='ducks', BOS='bruins', BUF='sabres', CAR='hurricanes', CBJ='blue jackets', CGY='flames', CHI='blackhawks', COL='avalanche', DAL='stars', DET='red wings', EDM='oilers', FLA='panthers', LA='kings', MIN='wild', MTL='canadiens', NJ='devils', NSH='predators', NYI='islanders', NYR='rangers', OTT='senators', PHI='flyers', PIT='penguins', SEA='kraken', SJ='sharks', STL='blues', TB='lightning', TOR='maple leafs', UTA='mammoth', VAN='canucks', VGK='golden knights', WPG='jets', WSH='capitals')}
def fee(p): return math.ceil(round(0.07 * p * (1 - p) * 100, 9)) / 100
def devig(h, a):
    ph = 100 / (h + 100) if h > 0 else -h / (-h + 100); pa = 100 / (a + 100) if a > 0 else -a / (-a + 100)
    return ph / (ph + pa)
def first_move(series, anchor, thr):
    pre = [v for t, v in series if anchor - 900 <= t <= anchor]
    if not pre: return None, None
    base = st.median(pre)
    for t, v in series:
        if anchor - 60 < t <= anchor + 900 and abs(v - base) >= thr: return t, v - base
    return None, None

OPEN_TOL = 300   # reference quote for "closest to 50c at window open": first Kalshi quote in [start, start+5m], else last in [start-5m, start)
def line_points(title):
    m = re.search(r'over ([0-9]+(?:\.[0-9]+)?)', title or '', re.I)
    return float(m.group(1)) if m else None
def trade(kq, best, anchor, tip):
    """Same trade rule as primary. kq rows (ts, mid, bid, ask). Returns (net, entry, exit, lag) or skip reason str."""
    tk_, mk_ = first_move([(t, m) for t, m, _, _ in kq], anchor, THR)
    lag = (tk_ - best[0]) if tk_ else None
    ent = next(((t, b, x) for t, m, b, x in kq if t >= best[0] + ENTRY_DELAY), None)
    ex = next(((t, b, x) for t, m, b, x in kq if t >= min(anchor + EXIT_AFTER, tip)), None)
    if not ent or not ex: return 'no_entry_exit'
    if ent[2] - ent[1] > MAX_SPREAD: return 'wide_spread'
    entry, exitp = (ent[2], ex[1]) if best[1] > 0 else (1 - ent[1], 1 - ex[2])
    return (exitp - entry) - fee(entry) - fee(exitp), entry, exitp, lag
def secondary(c, split_want):
    wins = c.execute('select w.id,w.sport,w.tokens,w.anchor_ts,w.start_ts,n.source from windows w left join news_events n on n.id=w.news_id order by w.id').fetchall()
    games = c.execute("select tid,ticker,event_ticker,sport,tip_ts from meta_ticker where kind='game' and series like '%GAME' and sport in ('nba','nhl')").fetchall()
    byev = collections.defaultdict(list)
    for g in games: byev[g[2]].append(g)
    lines = collections.defaultdict(list)   # (gamecode, family) -> [(tid, ticker, strike, title)]
    for tid, tk, ev, series, strike, title in c.execute("select tid,ticker,event_ticker,series,strike,title from meta_ticker where kind='line' and sport in ('nba','nhl') and (series like '%SPREAD' or (series like '%TOTAL' and series not like '%TEAMTOTAL'))"):
        lines[(ev.split('-', 1)[1], 'spread' if series.endswith('SPREAD') else 'total')].append((tid, tk, strike, title))
    out = []; skipped = collections.Counter(); seen = set()
    for wid, sport, tokens, anchor, wstart, src in wins:
        night = dt.datetime.fromtimestamp(anchor, dt.timezone(dt.timedelta(hours=-8))).strftime('%Y-%m-%d')
        split = 'IS' if night in IS_NIGHTS else 'OOS' if night in OOS_NIGHTS else 'NA'
        if split_want != 'ALL' and split != split_want: continue
        toks = [t.lower() for t in json.loads(tokens or '[]')]; linked = bool(toks)
        for ev, tl in byev.items():
            tl = sorted(tl, key=lambda g: g[1]); tid0, tk0, _, sp, tip = tl[0]
            if sp != sport or not (anchor - 3600 <= tip <= anchor + 6 * 3600): continue
            code = tk0.rsplit('-', 1)[1]; nick = NICK.get(sport, {}).get(code)
            if not nick: continue
            if linked and not any(nick in t for t in toks):
                other = [NICK[sport].get(g[1].rsplit('-', 1)[1], '') for g in tl[1:]]
                if not any(o and o in t for o in other for t in toks): continue
            gcode = ev.split('-', 1)[1]
            for fam in ('spread', 'total'):
                key = (gcode, fam, anchor)
                if key in seen: skipped[fam + ':dup_window_same_anchor'] += 1; continue
                seen.add(key)
                cands = lines.get((gcode, fam), [])
                if not cands: skipped[fam + ':no_kalshi_strikes'] += 1; continue
                ref = []
                for ltid, ltk, strike, title in cands:
                    q = c.execute('select ts,yes_bid,yes_ask from kalshi_quotes where tid=? and ts between ? and ? and yes_bid is not null and yes_ask>0 order by ts limit 1', (ltid, wstart, wstart + OPEN_TOL)).fetchone() \
                        or c.execute('select ts,yes_bid,yes_ask from kalshi_quotes where tid=? and ts between ? and ? and yes_bid is not null and yes_ask>0 order by ts desc limit 1', (ltid, wstart - OPEN_TOL, wstart - 1)).fetchone()
                    if q: ref.append((abs((q[1] + q[2]) / 2 - 0.5), ltk, ltid, strike, title))
                if not ref: skipped[fam + ':no_open_quote'] += 1; continue
                ref.sort(); _, ltk, ltid, strike, title = ref[0]
                L = line_points(title)
                if L is None: skipped[fam + ':unparsed_strike'] += 1; continue
                if fam == 'spread':
                    tcode = re.sub(r'[0-9.]+$', '', strike); tnick = NICK.get(sport, {}).get(tcode)
                    if not tnick: skipped['spread:unmapped_team'] += 1; continue
                else: tnick = nick
                bq = c.execute("select ts,book,home,away,side,points,price,src_age from book_quotes where sport=? and kind='game' and mkey=? and ts between ? and ? order by ts", (sport, fam, anchor - 900, anchor + 900)).fetchall()
                bq = [r for r in bq if '(' not in r[2] + r[3] and tnick in (r[2] + ' ' + r[3]).lower() and (r[1] in ('fanduel', 'draftkings') or (r[1] == 'pinnacle' and r[7] is not None and r[7] <= 120))]
                if not bq: skipped[fam + ':no_book_quotes'] += 1; continue
                byb = collections.defaultdict(dict)
                for t, book, home, away, side, pts, price, age in bq:
                    if pts is None: continue
                    if fam == 'total':
                        if abs(pts - L) < 1e-6 and side in ('over', 'under'): byb[(book, home, away, t)][side] = price
                    else:
                        team_home = tnick in home.lower()
                        tside = 'home' if team_home else 'away'; oside = 'away' if team_home else 'home'
                        if side == tside and abs(pts + L) < 1e-6: byb[(book, home, away, t)]['yes'] = price
                        if side == oside and abs(pts - L) < 1e-6: byb[(book, home, away, t)]['no'] = price
                bseries = collections.defaultdict(list)
                for (book, home, away, t), d in sorted(byb.items(), key=lambda x: x[0][3]):
                    y, n = (d.get('over'), d.get('under')) if fam == 'total' else (d.get('yes'), d.get('no'))
                    if y is not None and n is not None: bseries[book].append((t, devig(y, n)))
                if not bseries: skipped[fam + ':book_points_mismatch'] += 1; continue
                best = None
                for book, s in bseries.items():
                    tb, mb = first_move(s, anchor, THR)
                    if tb and (best is None or tb < best[0]): best = (tb, mb, book)
                if not best: skipped[fam + ':book_no_move'] += 1; continue
                kq = c.execute('select ts,yes_bid,yes_ask from kalshi_quotes where tid=? and ts between ? and ? order by ts', (ltid, anchor - 900, anchor + 1800)).fetchall()
                kq = [(t, (b + x) / 2, b, x) for t, b, x in kq if b is not None and x is not None and x > 0]
                if len(kq) < 5: skipped[fam + ':sparse_kalshi'] += 1; continue
                r = trade(kq, best, anchor, tip)
                if isinstance(r, str): skipped[fam + ':' + r] += 1; continue
                net, entry, exitp, lag = r
                out.append(dict(split=split, linked=linked, win=wid, sport=sport, fam=fam, game=ev, ticker=ltk, points=L, book=best[2], book_move=round(best[1], 4), lag_s=lag, entry=entry, exit=exitp, net=round(net, 4), night=night))
    return out, skipped
def summarize(e):
    g = collections.defaultdict(list)
    for x in e: g[x['game']].append(x['net'])
    keys = list(g); random.seed(1); bs = sorted(st.mean([v for k in random.choices(keys, k=len(keys)) for v in g[k]]) for _ in range(2000))
    lags = [x['lag_s'] for x in e if x['lag_s'] is not None]
    return f"n={len(e)} games={len(keys)} mean net/contract after fees {st.mean(x['net'] for x in e):+.4f} (95% game-block bootstrap {bs[50]:+.4f}..{bs[1949]:+.4f}); median lag Kalshi-after-book {st.median(lags) if lags else None}s (n={len(lags)}); share Kalshi lag>60s {sum(1 for v in lags if v>60)}/{len(lags)}"
def secondary_report(c, split_want):
    out, skipped = secondary(c, split_want)
    L = ['', '## SECONDARY family (spread + total, scored separately; never pooled with PRIMARY)', '', f'events={len(out)} skipped={dict(skipped)}', '']
    for sp in ('IS', 'OOS'):
        for lk in (True, False):
            e = [x for x in out if x['split'] == sp and x['linked'] == lk]
            tag = f"{sp} {'team-linked SECONDARY (spread+total)' if lk else 'no-team window SECONDARY (exploratory)'}"
            if not e: L.append(f'- {tag}: no events'); continue
            L.append(f'- **{tag}** {summarize(e)}')
            for fam in ('spread', 'total'):
                f = [x for x in e if x['fam'] == fam]
                if f: L.append(f'  - {fam} only (exploratory breakdown): {summarize(f)}')
    L += ['', '| split | linked | night | fam | game | ticker | points | book | book_move | lag_s | entry | exit | net |', '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    L += [f"| {x['split']} | {x['linked']} | {x['night']} | {x['fam']} | {x['game']} | {x['ticker']} | {x['points']} | {x['book']} | {x['book_move']} | {x['lag_s']} | {x['entry']:.2f} | {x['exit']:.2f} | {x['net']:+.3f} |" for x in out]
    return '\n'.join(L) + '\n'
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--split', default='ALL'); ap.add_argument('--out'); a = ap.parse_args()
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    wins = c.execute('select w.id,w.sport,w.tokens,w.anchor_ts,n.source from windows w left join news_events n on n.id=w.news_id order by w.id').fetchall()
    games = c.execute("select tid,ticker,event_ticker,sport,tip_ts from meta_ticker where kind='game' and series like '%GAME' and sport in ('nba','nhl')").fetchall()
    byev = collections.defaultdict(list)
    for g in games: byev[g[2]].append(g)
    out = []; skipped = collections.Counter(); seen = set(); unmapped = collections.Counter()
    for wid, sport, tokens, anchor, src in wins:
        night = dt.datetime.fromtimestamp(anchor, dt.timezone(dt.timedelta(hours=-8))).strftime('%Y-%m-%d')
        split = 'IS' if night in IS_NIGHTS else 'OOS' if night in OOS_NIGHTS else 'NA'
        if a.split != 'ALL' and split != a.split: continue
        toks = [t.lower() for t in json.loads(tokens or '[]')]
        linked = bool(toks)
        for ev, tl in byev.items():
            tl = sorted(tl, key=lambda g: g[1]); tid, tk, _, sp, tip = tl[0]   # one ticker per game (alphabetical)
            if sp != sport or not (anchor - 3600 <= tip <= anchor + 6 * 3600): continue
            code = tk.rsplit('-', 1)[1]; nick = NICK.get(sport, {}).get(code)
            if not nick: unmapped[(sport, code)] += 1; continue
            if linked and not any(nick in t for t in toks):
                # window is about another team: is the OTHER ticker of this game the window team?
                other = [NICK[sport].get(g[1].rsplit('-', 1)[1], '') for g in tl[1:]]
                if not any(o and o in t for o in other for t in toks): continue
            key = (ev, anchor)
            if key in seen: skipped['dup_window_same_anchor'] += 1; continue
            seen.add(key)
            bq = c.execute("select ts,book,home,away,side,price,src_age from book_quotes where sport=? and kind='game' and mkey='ml' and ts between ? and ? order by ts", (sport, anchor - 900, anchor + 900)).fetchall()
            bq = [r for r in bq if '(' not in r[2] + r[3] and nick in (r[2] + ' ' + r[3]).lower() and (r[1] in ('fanduel', 'draftkings') or (r[1] == 'pinnacle' and r[6] is not None and r[6] <= 120))]
            if not bq: skipped['no_book_quotes'] += 1; continue
            kq = c.execute('select ts,yes_bid,yes_ask from kalshi_quotes where tid=? and ts between ? and ? order by ts', (tid, anchor - 900, anchor + 1800)).fetchall()
            kq = [(t, (b + x) / 2, b, x) for t, b, x in kq if b is not None and x is not None and x > 0]
            if len(kq) < 5: skipped['sparse_kalshi'] += 1; continue
            byb = collections.defaultdict(dict)
            for t, book, home, away, side, price, age in bq: byb[(book, home, away, t)][side] = price
            bseries = collections.defaultdict(list)
            for (book, home, away, t), d in sorted(byb.items(), key=lambda x: x[0][3]):
                if 'home' in d and 'away' in d:
                    ph = devig(d['home'], d['away']); bseries[book].append((t, ph if nick in home.lower() else 1 - ph))
            best = None
            for book, s in bseries.items():
                tb, mb = first_move(s, anchor, THR)
                if tb and (best is None or tb < best[0]): best = (tb, mb, book)
            if not best: skipped['book_no_move'] += 1; continue
            tk_, mk_ = first_move([(t, m) for t, m, _, _ in kq], anchor, THR)
            lag = (tk_ - best[0]) if tk_ else None
            ent = next(((t, b, x) for t, m, b, x in kq if t >= best[0] + ENTRY_DELAY), None)
            ex = next(((t, b, x) for t, m, b, x in kq if t >= min(anchor + EXIT_AFTER, tip)), None)
            if not ent or not ex: skipped['no_entry_exit'] += 1; continue
            if ent[2] - ent[1] > MAX_SPREAD: skipped['wide_spread'] += 1; continue
            entry, exitp = (ent[2], ex[1]) if best[1] > 0 else (1 - ent[1], 1 - ex[2])
            net = (exitp - entry) - fee(entry) - fee(exitp)
            out.append(dict(split=split, linked=linked, win=wid, sport=sport, src=(src or '')[:40], game=ev, book=best[2], book_move=round(best[1], 4), lag_s=lag, entry=entry, exit=exitp, net=round(net, 4), night=night))
    L = [f'# Book-lead analysis v3 ({a.split}); PRIMARY section = v2 logic unchanged generated {dt.datetime.now().isoformat(timespec="seconds")} PT', '', f'events={len(out)} skipped={dict(skipped)} unmapped_codes={dict(unmapped)}', '']
    for sp in ('IS', 'OOS'):
        for lk in (True, False):
            e = [x for x in out if x['split'] == sp and x['linked'] == lk]
            tag = f"{sp} {'team-linked (PRIMARY)' if lk else 'no-team window (exploratory)'}"
            if not e: L.append(f'- {tag}: no events'); continue
            g = collections.defaultdict(list)
            for x in e: g[x['game']].append(x['net'])
            keys = list(g); random.seed(1); bs = sorted(st.mean([v for k in random.choices(keys, k=len(keys)) for v in g[k]]) for _ in range(2000))
            lags = [x['lag_s'] for x in e if x['lag_s'] is not None]
            L.append(f"- **{tag}** n={len(e)} games={len(keys)} mean net/contract after fees {st.mean(x['net'] for x in e):+.4f} (95% game-block bootstrap {bs[50]:+.4f}..{bs[1949]:+.4f}); median lag Kalshi-after-book {st.median(lags) if lags else None}s (n={len(lags)}); share Kalshi lag>60s {sum(1 for v in lags if v>60)}/{len(lags)}")
    L += ['', '| split | linked | night | game | book | book_move | lag_s | entry | exit | net |', '|---|---|---|---|---|---|---|---|---|---|']
    L += [f"| {x['split']} | {x['linked']} | {x['night']} | {x['game']} | {x['book']} | {x['book_move']} | {x['lag_s']} | {x['entry']:.2f} | {x['exit']:.2f} | {x['net']:+.3f} |" for x in out]
    txt = '\n'.join(L) + '\n' + secondary_report(c, a.split)
    if a.out: open(a.out, 'w').write(txt)
    print(txt)
main()
