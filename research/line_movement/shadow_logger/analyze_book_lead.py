#!/usr/bin/env python3
"""Analysis stub for PREREG.md: do books lead Kalshi after releases? Read-only on shadow_quotes.db.
Usage: python3 analyze_book_lead.py [--split IS|OOS|ALL] [--out results.md]
Status: STUB. Links game moneylines only (Kalshi 'game' ticker <-> book game by team-name substring). Run after the 14 nights (works on partial data for smoke tests).
"""
import sqlite3, json, math, statistics as st, argparse, os, random, collections, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__))
IS_NIGHTS = {f'2026-12-{d:02d}' for d in range(8, 15)}; OOS_NIGHTS = {f'2026-12-{d:02d}' for d in range(15, 22)}
THR = 0.015; ENTRY_DELAY = 60; EXIT_AFTER = 900; MAX_SPREAD = 0.06

def fee(p):  # Kalshi taker fee: 0.07*P*(1-P) rounded UP to the cent, per contract
    return math.ceil(round(0.07 * p * (1 - p) * 100, 9)) / 100

def devig(h, a):
    ph = 100 / (h + 100) if h > 0 else -h / (-h + 100); pa = 100 / (a + 100) if a > 0 else -a / (-a + 100)
    return ph / (ph + pa)

def first_move(series, anchor, thr):
    """series: [(ts,val)] sorted; baseline = median of values in [anchor-900, anchor]; first ts in (anchor-900, anchor+900] with |val-base|>=thr (post-baseline)."""
    pre = [v for t, v in series if anchor - 900 <= t <= anchor]
    if len(pre) < 1: return None, None
    base = st.median(pre)
    for t, v in series:
        if anchor - 900 < t <= anchor + 900 and t >= anchor - 900 and abs(v - base) >= thr and t > anchor - 60: return t, v - base
    return None, None

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--split', default='ALL'); ap.add_argument('--out', default=os.path.join(HERE, 'book_lead_results.md')); a = ap.parse_args()
    c = sqlite3.connect(f"file:{os.path.join(HERE,'shadow_quotes.db')}?mode=ro", uri=True)
    wins = c.execute('select w.id,w.sport,w.tokens,w.anchor_ts,n.source,n.publish_quality from windows w left join news_events n on n.id=w.news_id').fetchall()
    games = c.execute("select tid,ticker,sport,tip_ts,night,title from meta_ticker where kind='game' and series like '%GAME'").fetchall()
    out = []; skipped = collections.Counter()
    for wid, sport, tokens, anchor, src, q in wins:
        night = dt.datetime.fromtimestamp(anchor, dt.timezone(dt.timedelta(hours=-8))).strftime('%Y-%m-%d')
        split = 'IS' if night in IS_NIGHTS else 'OOS' if night in OOS_NIGHTS else 'NA'
        if a.split != 'ALL' and split != a.split: continue
        toks = json.loads(tokens)
        for tid, tk, sp, tip, gn, title in games:
            if sp != sport or not (anchor - 3600 <= tip <= anchor + 6 * 3600): continue
            # Kalshi yes_sub_title after '|' is the team the contract is "YES" for; match to book home/away by substring
            team = (title.split('|')[-1] or '').strip().lower()
            if not team: continue
            bq = c.execute("select ts,book,home,away,side,price,src_age from book_quotes where sport=? and kind='game' and mkey='ml' and ts between ? and ? order by ts", (sport, anchor - 900, anchor + 900)).fetchall()
            bq = [r for r in bq if team in (r[2] + ' ' + r[3]).lower() and r[6] is not None and (r[1] != 'pinnacle' or r[6] <= 120)]
            if not bq: skipped['no_book_quotes'] += 1; continue
            if toks and not any(any(t in (r[2] + r[3]).lower() for t in toks) for r in bq): skipped['window_other_game'] += 1; continue
            kq = c.execute('select ts,yes_bid,yes_ask from kalshi_quotes where tid=? and ts between ? and ? order by ts', (tid, anchor - 900, anchor + 1800)).fetchall()
            kq = [(t, (b + a_) / 2, b, a_) for t, b, a_ in kq if b is not None and a_ is not None]
            if len(kq) < 5: skipped['sparse_kalshi'] += 1; continue
            # book prob that `team` wins, per book, by ts
            byb = collections.defaultdict(dict)
            for t, book, home, away, side, price, age in bq: byb[(book, home, away, t)][side] = price
            bseries = collections.defaultdict(list)
            for (book, home, away, t), d in sorted(byb.items(), key=lambda x: x[0][3]):
                if 'home' in d and 'away' in d:
                    ph = devig(d['home'], d['away']); bseries[book].append((t, ph if team in home.lower() else 1 - ph))
            best = None
            for book, s in bseries.items():
                tb, mb = first_move(s, anchor, THR)
                if tb: best = (tb, mb, book) if best is None or tb < best[0] else best
            tk_, mk_ = first_move([(t, m) for t, m, _, _ in kq], anchor, THR)
            if not best: skipped['book_no_move'] += 1; continue
            lag = (tk_ - best[0]) if tk_ else None
            # trade: buy in direction of book move at Book_move+delay
            te = best[0] + ENTRY_DELAY; ent = next(((t, b, a_) for t, m, b, a_ in kq if t >= te), None)
            ex = next(((t, b, a_) for t, m, b, a_ in kq if t >= anchor + EXIT_AFTER), None)
            if not ent or not ex: skipped['no_entry_exit'] += 1; continue
            if best[1] > 0: entry, exitp = ent[2], ex[1]            # buy YES at ask, sell at bid
            else: entry, exitp = 1 - ent[1], 1 - ex[2]              # buy NO at (1-yes_bid), sell NO at (1-yes_ask)
            if ent[2] - ent[1] > MAX_SPREAD: skipped['wide_spread'] += 1; continue
            net = (exitp - entry) - fee(entry) - fee(exitp)
            out.append(dict(split=split, win=wid, sport=sport, src=src, game=tk, book=best[2], lag_s=lag, net=net, night=night))
    lines = [f'# Book-lead analysis ({a.split}) generated {dt.datetime.now().isoformat(timespec="seconds")} PT', '', f'events={len(out)} skipped={dict(skipped)}', '']
    for sp in ('IS', 'OOS'):
        e = [x for x in out if x['split'] == sp]
        if not e: lines.append(f'- {sp}: no events yet'); continue
        nets = [x['net'] for x in e]; lags = [x['lag_s'] for x in e if x['lag_s'] is not None]
        games_ = collections.defaultdict(list)
        for x in e: games_[x['game']].append(x['net'])
        keys = list(games_); bs = []
        random.seed(1)
        for _ in range(2000): bs.append(st.mean([v for k in random.choices(keys, k=len(keys)) for v in games_[k]]))
        bs.sort(); lo, hi = (bs[50], bs[1949]) if len(bs) > 100 else (None, None)
        lines.append(f'- **{sp}** n={len(e)} mean net/contract after fees = {st.mean(nets):+.4f} (95% block-bootstrap CI {lo}..{hi}); median lag Kalshi-after-book = {st.median(lags) if lags else None}s (n={len(lags)})')
    open(a.out, 'w').write('\n'.join(lines) + '\n'); print('\n'.join(lines))
main()
