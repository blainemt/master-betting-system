#!/usr/bin/env python3
"""Read-only ladder adapter: grade FROZEN clock_emp_v1 against in-game Kalshi SPREAD/TOTAL ladder prices
(capture/joined_ladder/).  Paper only.  Does not modify the model, training JSON or frozen rule.

Reads (all read-only): capture/YYYY-MM-DD.jsonl (game list + final rows), capture/joined_ladder/*, data/raw/nba_v2/summary
(ESPN plays + final scores), master.db (mode=ro, bounded by event_id) and snapshots.db (mode=ro, bounded by event_id+time)
for the mapping verification, forward/2026-12-09/v1_forward_rows.jsonl.gz for the combined view.
Writes only into forward/ladder_2026-12-15/.
Multi-date copy (2026-12-15): --dates d1,d2 reads capture and joined_ladder files for those PT dates; model, rule, views and metrics unchanged.

Contract mapping (verified in verify_mapping(), see mapping_verification.json):
  TOTAL  ticker ...-N   : YES = final total > floor_strike (= N-0.5)  -> master (TOTAL, over, N-0.5); NO side = under.
  SPREAD ticker ...-TEAMn: YES = TEAM wins by more than floor_strike (n-0.5) -> master (SPREAD, home|away, line=ladder 'line' = -floor_strike).
  YES ask = yes_ask ; NO ask = no_ask (checked == 1-yes_bid within a tick).  NO side of a rung maps to the master complement
  (TOTAL under L ; SPREAD opposite team at +floor_strike), NOT to the opposite team's rung.
Model state = ESPN summary plays (frozen as-of rule, same as evaluate_forward_v1.py): last play with wallclock <= time, same
reject rules as cm.nearest_play (re-implemented with bisect; self-tested equal to cm.nearest_play).
Views:
  A_batch_aligned : one row per unique ladder batch rung; state aligned at batch_ts (age 0).  Closest analogue of the 34-game test.
  B_att_le180     : one row per (snapshot, rung) attachment with quote age <= 180 s; state aligned at the snapshot time.
  B_att_all       : same, every post-start attachment (median age ~404 s) -> state newer than the price (favours the model).
Sides: S1 = YES-listed contract only; S2 = YES + NO side (mirrors master.db which stores both home/away, over/under).
"""
import sys, json, gzip, sqlite3, re, collections, random, bisect, argparse
from pathlib import Path
from datetime import datetime, timezone, timedelta
import numpy as np

ROOT = Path('/workspace/master-betting')
LG = ROOT / 'research/live_game'
sys.path.insert(0, str(LG))
import clock_model as cm

CAP = LG / 'capture'
JL = CAP / 'joined_ladder'
OUT = LG / 'forward/ladder_2026-12-15'   # multi-date extension, does not overwrite ladder_2026-12-10
TRAIN = json.loads((LG / 'results/clock_emp_v1_train.json').read_text())
CUT = cm.parse_iso('2026-12-01T05:55:00Z')
SEED = 20261210
NBOOT = 5000
ALIAS = {"NY": "NYK", "WSH": "WAS", "NO": "NOP", "GS": "GSW", "UTAH": "UTA", "SA": "SAS"}   # same as capture/join_ladder.py
EDGE = 0.03
LO_DEG, HI_DEG = 0.01, 0.99   # degenerate: ask <= .01 or >= .99 (and any ask outside (0,1]) -> separated, not in headline
BANDS = [(0.01, 0.10), (0.10, 0.25), (0.25, 0.50), (0.50, 0.75), (0.75, 0.90), (0.90, 0.99)]  # [lo,hi) on ask in (.01,.99)


def ro(p):
    c = sqlite3.connect(f'file:{p}?mode=ro', uri=True, timeout=60)
    c.execute('PRAGMA query_only=ON'); c.execute('PRAGMA busy_timeout=8000')
    return c


# ---------------------------------------------------------------- plays / state
class Game:
    def __init__(self, eid, summary):
        plays = list(cm.iter_plays(summary))
        self.scores = cm.final_scores(summary, plays)
        plays.sort(key=lambda p: cm.parse_iso(p['wallclock']))       # same stable sort as evaluate_forward_v1.py
        self.plays = plays
        self.t = [cm.parse_iso(p['wallclock']).timestamp() for p in plays]

    def state(self, iso):
        """== cm.nearest_play(self.plays, iso) (self-tested)."""
        if not self.plays: return None
        t = cm.parse_iso(iso).timestamp()
        if t > self.t[-1] and t - self.t[-1] > 180: return None
        if t < self.t[0]:
            return self.plays[0] if self.t[0] - t <= 120 else None
        i = bisect.bisect_right(self.t, t) - 1
        return self.plays[i] if i >= 0 else None


# ---------------------------------------------------------------- mapping
def parse_rung(league_series, market, ticker, home_k, away_k, rung):
    """Return dict(market, selection, line, yes_ask, no_ask, yes_bid, no_bid, key) or None; raises on inconsistent ticker."""
    suf = ticker.rsplit('-', 1)[1]
    fs = rung['floor_strike']
    if market == 'TOTAL':
        n = int(suf)
        assert abs(fs - (n - 0.5)) < 1e-9 and abs(rung['line'] - fs) < 1e-9, ('total strike', ticker, fs, rung['line'])
        sel, line = 'over', fs
    else:
        m = re.match(r'^([A-Z]+)(\d+)$', suf)
        team, n = m[1], int(m[2])
        assert abs(fs - (n - 0.5)) < 1e-9 and abs(rung['line'] + fs) < 1e-9, ('spread strike', ticker, fs, rung['line'])
        if team == home_k: sel = 'home'
        elif team == away_k: sel = 'away'
        else: raise AssertionError(('team not in game', ticker, home_k, away_k))
        line = rung['line']                       # = -floor_strike
    return dict(market=market, selection=sel, line=line, yes_ask=rung['yes_ask'], yes_bid=rung['yes_bid'],
                no_ask=rung['no_ask'], no_bid=rung['no_bid'], ticker=ticker)


def opp_contract(market, sel, line):
    if market == 'TOTAL': return 'TOTAL', 'under', line
    return 'SPREAD', ('away' if sel == 'home' else 'home'), -line


def load_games():
    cap = collections.defaultdict(list)
    for _d in DATES:
        for l in open(CAP / f'{_d}.jsonl'):
            r = json.loads(l)
            if r['league'] == 'nba': cap[r['event_id']].append(r)
    games = {}
    for eid, rs in cap.items():
        rs.sort(key=lambda r: r['fetched_at'])
        fin = [r for r in rs if r.get('is_final')]
        last = (fin or rs)[-1]
        games[eid] = dict(event_id=eid, short=last['short'], home_abbr=last['home_abbr'], away_abbr=last['away_abbr'],
                          start_utc=last['start_utc'], cap_rows=len(rs), cap_final=bool(fin),
                          cap_home=last.get('home_score'), cap_away=last.get('away_score'))
    return games


def kcode(a): return ALIAS.get(a, a)


# ---------------------------------------------------------------- verification vs master.db pre-tip rows
def verify_mapping(games, batches_by_event):
    mdb = ro(ROOT / 'data/master.db'); sdb = ro(ROOT / 'data/snapshots.db')
    rep = {'method': 'for each NBA game, pair pre-tip ladder batches (snapshots.db kalshi_ladder_snapshot, event_id=ESPN id) with '
                     'master.db pregame=1 Kalshi batches (same fetched_at group) closer than 150 s; compare mapped YES ask and NO ask '
                     'with the master.db ask of the mapped contract / its complement. Prices drift between the two fetches, so a '
                     'wrong team/sign mapping would show up as large (>0.2) mismatches, drift as small ones.', 'games': {}}
    allabs = []
    for eid, g in sorted(games.items()):
        start = cm.parse_iso(g['start_utc']); hk, ak = kcode(g['home_abbr']), kcode(g['away_abbr'])
        lo = (start - timedelta(hours=3)).strftime('%Y-%m-%dT%H:%M:%S'); hi = start.strftime('%Y-%m-%dT%H:%M:%S')
        mrows = collections.defaultdict(dict)    # fetched_at -> {(market,sel,line): ask}
        for mk, sel, line, ask, price, fa in mdb.execute(
                "select market,selection,line,ask,price,fetched_at from quotes where event_id=? and league='nba' and book='Kalshi' and pregame=1 "
                "and market in ('SPREAD','TOTAL') and fetched_at>=? and fetched_at<?", (eid, lo, hi)):
            a = cm.yes_ask(price, ask)
            if a is not None and sel in ('home', 'away', 'over', 'under'): mrows[fa][(mk, sel, round(line, 1))] = ask if ask else a
        mts = sorted(mrows)
        res = {'master_batches': len(mts), 'pairs': 0, 'compared_yes': 0, 'compared_no': 0, 'missing_in_master': 0, 'abs_diffs': [],
               'sign_flip_test_diffs': [], 'bid_consistency_max_abs': 0.0, 'by_market': {}}
        srows = collections.defaultdict(lambda: collections.defaultdict(dict))   # (series)->ts->{ticker:row}
        for series, mk in (('KXNBASPREAD', 'SPREAD'), ('KXNBATOTAL', 'TOTAL')):
            for fa, tk, ln, fs, yb, ya, nb, na in sdb.execute(
                    "select fetched_at,ticker,line,floor_strike,yes_bid,yes_ask,no_bid,no_ask from kalshi_ladder_snapshot where event_id=? and series=? "
                    "and fetched_at>=? and fetched_at<?", (eid, series, lo, hi)):
                srows[mk][fa][tk] = dict(floor_strike=fs, line=ln, yes_bid=yb, yes_ask=ya, no_bid=nb, no_ask=na)
        def near(fa):
            t = cm.parse_iso(fa).timestamp()
            best = min(mts, key=lambda x: abs(cm.parse_iso(x).timestamp() - t)) if mts else None
            return best, (abs(cm.parse_iso(best).timestamp() - t) if best else None)
        tol = 150
        if not any((near(fa)[1] is not None and near(fa)[1] <= 150) for mk in srows for fa in srows[mk]): tol = 900   # late-slate games: loosen, flagged below
        res['pairing_tolerance_s'] = tol
        for mk in ('SPREAD', 'TOTAL'):
            for fa, rung_map in srows[mk].items():
                best, dist = near(fa)
                if best is None or dist > tol: continue
                res['pairs'] += 1
                for tk, r in rung_map.items():
                    if r['yes_ask'] is None or r['no_ask'] is None: continue
                    p = parse_rung(None, mk, tk, hk, ak, r)
                    k = (mk, p['selection'], round(p['line'], 1))
                    m_yes = mrows[best].get(k)
                    kk = opp_contract(*k)
                    m_no = mrows[best].get((kk[0], kk[1], round(kk[2], 1)))
                    d = res['by_market'].setdefault(mk, {'yes': [], 'no': []})
                    if m_yes is None and m_no is None: res['missing_in_master'] += 1
                    if m_yes is not None:
                        d['yes'].append(abs(p['yes_ask'] - m_yes)); res['compared_yes'] += 1
                        # wrong-team counterfactual: flip home/away (or compare to opposite side) -> should be far worse
                        flipped = mrows[best].get((mk, {'home': 'away', 'away': 'home', 'over': 'under'}[p['selection']], round(p['line'], 1)))
                        if flipped is not None: res['sign_flip_test_diffs'].append(abs(p['yes_ask'] - flipped))
                    if m_no is not None:
                        d['no'].append(abs(p['no_ask'] - m_no)); res['compared_no'] += 1
                    res['bid_consistency_max_abs'] = max(res['bid_consistency_max_abs'], abs((1 - p['yes_bid']) - p['no_ask']), abs((1 - p['yes_ask']) - p['no_bid']))
        def stat(v):
            if not v: return None
            a = np.array(v); return {'n': len(v), 'mean_abs': float(a.mean()), 'median_abs': float(np.median(a)), 'p95_abs': float(np.percentile(a, 95)),
                                     'share_le_0.03': float((a <= 0.03).mean()), 'max_abs': float(a.max())}
        res['by_market'] = {mk: {s: stat(v) for s, v in d.items()} for mk, d in res['by_market'].items()}
        res['sign_flip_test'] = stat(res.pop('sign_flip_test_diffs'))
        rep['games'][eid] = {'short': g['short'], **res}
    # aggregate
    rep['summary'] = {'games_with_pairs': sum(1 for v in rep['games'].values() if v['pairs']),
                      'pairs': sum(v['pairs'] for v in rep['games'].values()),
                      'compared_yes': sum(v['compared_yes'] for v in rep['games'].values()),
                      'compared_no': sum(v['compared_no'] for v in rep['games'].values())}
    mdb.close(); sdb.close()
    return rep


# ---------------------------------------------------------------- scoring
def brier(p, y): return (p - y) ** 2
def ll(p, y): return cm.logloss(p, y)


def band_of(a):
    if a <= LO_DEG or a >= HI_DEG: return 'degenerate'
    for lo, hi in BANDS:
        if lo <= a < hi: return f'{lo:.2f}-{hi:.2f}'
    return 'other'


def cluster_ci(by_game, nboot=NBOOT, seed=SEED):
    """by_game: dict game -> (sum_x, n) pairs per statistic as 2D array [g, k stats], n separate. returns list of (p05,p95) for each stat"""
    games = sorted(by_game)
    S = np.array([by_game[g][0] for g in games], float)      # [G, K]
    N = np.array([by_game[g][1] for g in games], float)      # [G]
    G = len(games)
    if G < 2: return None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(nboot, G))
    num = S[idx].sum(axis=1); den = N[idx].sum(axis=1)[:, None]
    m = num / den
    return [(float(np.percentile(m[:, k], 5)), float(np.percentile(m[:, k], 95))) for k in range(S.shape[1])]


def summarize(rows):
    """rows: list of dict(event_id, model, ask, y, market). Brier/logloss model minus ask + paper rule."""
    if not rows: return {'rows': 0, 'games': 0}
    ev = np.array([r['event_id'] for r in rows]); m = np.array([r['model'] for r in rows]); a = np.array([r['ask'] for r in rows]); y = np.array([r['y'] for r in rows], float)
    mc = np.clip(m, 1e-9, 1 - 1e-9); ac = np.clip(a, 1e-9, 1 - 1e-9)
    bm = (m - y) ** 2; ba = (a - y) ** 2
    lm = -(y * np.log(mc) + (1 - y) * np.log(1 - mc)); la = -(y * np.log(ac) + (1 - y) * np.log(1 - ac))
    pick = m >= a + EDGE
    pl = np.where(pick, np.where(y == 1, 1 - a, -a), 0.0)
    X = np.stack([bm - ba, lm - la, bm, ba, lm, la, pick.astype(float), pick * y, pick * a, pl, y], axis=1)
    by = {}
    for g in np.unique(ev):
        s = ev == g; by[g] = (X[s].sum(axis=0), int(s.sum()))
    ci = cluster_ci(by)
    out = {'rows': len(rows), 'games': len(by), 'hit_rate_all': float(y.mean()), 'mean_model': float(m.mean()), 'mean_ask': float(a.mean()),
           'brier_model': float(bm.mean()), 'brier_ask': float(ba.mean()), 'logloss_model': float(lm.mean()), 'logloss_ask': float(la.mean()),
           'brier_model_minus_ask': float((bm - ba).mean()), 'logloss_model_minus_ask': float((lm - la).mean())}
    if ci: out['brier_diff_ci90'] = ci[0]; out['logloss_diff_ci90'] = ci[1]
    npick = int(pick.sum()); out['paper_rule'] = {'picks': npick, 'games': int(len({e for e in ev[pick]}))}
    if npick:
        out['paper_rule'].update({'hit_rate': float((y[pick]).mean()), 'mean_ask_of_picks': float(a[pick].mean()), 'mean_model_of_picks': float(m[pick].mean()),
                                  'pl_per_1_contract_before_fees': float(pl[pick].mean()), 'pl_total': float(pl.sum())})
        # clustered CI on mean P/L per pick and on hit-minus-ask
        Xp = np.stack([pl, pick * (y - a), pick.astype(float)], axis=1)
        byp = {}
        for g in np.unique(ev):
            s = ev == g; byp[g] = (Xp[s][:, :2].sum(axis=0), int(pick[s].sum()))
        gs = sorted(byp)
        if len(gs) >= 2:
            S = np.array([byp[g][0] for g in gs]); N = np.array([byp[g][1] for g in gs], float)
            rng = np.random.default_rng(SEED); idx = rng.integers(0, len(gs), size=(NBOOT, len(gs)))
            num = S[idx].sum(axis=1); den = N[idx].sum(axis=1); ok = den > 0
            mm = num[ok] / den[ok][:, None]
            out['paper_rule']['pl_ci90'] = [float(np.percentile(mm[:, 0], 5)), float(np.percentile(mm[:, 0], 95))]
            out['paper_rule']['hit_minus_ask_ci90'] = [float(np.percentile(mm[:, 1], 5)), float(np.percentile(mm[:, 1], 95))]
    return out


def sliceset(rows):
    """Standard slice grid. rows have market, ask, model, y, period info."""
    nd = [r for r in rows if LO_DEG < r['ask'] < HI_DEG]
    deg = [r for r in rows if not (LO_DEG < r['ask'] < HI_DEG)]
    res = {'headline_excl_degenerate': summarize(nd), 'degenerate_only': summarize(deg), 'all_incl_degenerate': summarize(rows)}
    for mk in ('SPREAD', 'TOTAL'):
        res[f'{mk}_excl_degenerate'] = summarize([r for r in nd if r['market'] == mk])
    for b in [f'{lo:.2f}-{hi:.2f}' for lo, hi in BANDS]:
        res[f'band_{b}'] = summarize([r for r in nd if band_of(r['ask']) == b])
    res['ask_ge_0.75_excl_degenerate'] = summarize([r for r in nd if r['ask'] >= 0.75])
    for tb in ('Q1', 'Q2', 'Q3', 'Q4_12_6', 'Q4_6_3', 'Q4_3_1', 'Q4_1_0', 'OT'):
        res[f'time_{tb}_excl_degenerate'] = summarize([r for r in nd if r['tbin'] == tb])
    return res


def build_rows(games, G, batches, snaps):
    """returns dict view -> list of rows (S2 rows carry side field; S1 = side=='YES')."""
    views = {'A_batch_aligned': [], 'B_att_le180': [], 'B_att_all': []}
    skips = collections.Counter()
    pcache = {}

    def emit(view, eid, g, state, p, ts, age, bid, y_final):
        hs, as_ = G[eid].scores
        key = (state['sec_rem'], state['in_ot'], state['margin'], state['total'], p['market'], p['selection'], p['line'])
        if key not in pcache:
            pcache[key] = cm.predict(TRAIN, state['sec_rem'], state['in_ot'], state['margin'], state['total'], p['market'], p['selection'], p['line'])
        mp = pcache[key]
        y = cm.grade_quote(p['selection'], p['market'], p['line'], hs, as_)
        if mp is None or y is None: skips['ungradable_or_unmodeled'] += 1; return
        base = dict(event_id=eid, market=p['market'], selection=p['selection'], line=p['line'], ticker=p['ticker'], ts=ts, age_s=age,
                    batch_id=bid, period=state['period'], sec_rem=state['sec_rem'], tbin=cm.time_bin(state['sec_rem'], state['in_ot']),
                    play_wallclock=state['wallclock'])
        ya, na = p['yes_ask'], p['no_ask']
        if ya is not None and 0 < ya <= 1:
            views[view].append(dict(base, side='YES', model=mp, ask=ya, y=y))
        else: skips['no_valid_yes_ask'] += 1
        if na is not None and 0 < na <= 1:
            views[view].append(dict(base, side='NO', model=1 - mp, ask=na, y=1 - y))
        else: skips['no_valid_no_ask'] += 1

    parsed = {}
    for bid, b in batches.items():
        g = games.get(b['event_id'])
        if not g or b['league'] != 'nba' or b['market'] not in ('SPREAD', 'TOTAL'): continue
        hk, ak = kcode(g['home_abbr']), kcode(g['away_abbr'])
        ps = []
        for r in b['rungs']:
            if r.get('yes_ask') is None or r.get('no_ask') is None: skips['rung_missing_price'] += 1; continue
            ps.append(parse_rung(None, b['market'], r['ticker'], hk, ak, r))
        parsed[bid] = ps
    # View A: unique batches, state at batch_ts, post-start only
    for bid, b in batches.items():
        if bid not in parsed: continue
        eid = b['event_id']; g = games[eid]
        if cm.parse_iso(b['batch_ts']) < cm.parse_iso(g['start_utc']): skips['batch_pre_tip'] += 1; continue
        st = G[eid].state(b['batch_ts'])
        if st is None: skips['A_no_aligned_play'] += 1; continue
        for p in parsed[bid]: emit('A_batch_aligned', eid, g, st, p, b['batch_ts'], 0.0, bid, None)
    # View B: snapshot attachments
    stcache = {}
    for s in snaps:
        eid = s['event_id']
        if eid not in games or s['league'] != 'nba' or s['join_status'] != 'ok': continue
        g = games[eid]
        if cm.parse_iso(s['fetched_at']) < cm.parse_iso(g['start_utc']): skips['B_snapshot_pre_tip'] += 1; continue
        st = G[eid].state(s['fetched_at'])
        for mk in ('SPREAD', 'TOTAL'):
            ref = s['markets'].get(mk)
            if not ref: continue
            if st is None: skips['B_no_aligned_play'] += 1; continue
            if ref['batch_id'] not in parsed: skips['B_batch_missing'] += 1; continue
            age = ref['age_s']
            for p in parsed[ref['batch_id']]:
                if age <= 180: emit('B_att_le180', eid, g, st, p, s['fetched_at'], age, ref['batch_id'], None)
                emit('B_att_all', eid, g, st, p, s['fetched_at'], age, ref['batch_id'], None)
    return views, skips


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--no-verify', action='store_true')
    ap.add_argument('--dates', default='2026-12-10'); ap.add_argument('--tag', default='')
    args = ap.parse_args()
    global OUT, DATES
    DATES = args.dates.split(',')
    if args.tag: OUT = OUT / args.tag
    OUT.mkdir(exist_ok=True)
    games = load_games()
    mdb = ro(ROOT / 'data/master.db')
    G = {}; gtab = {}
    for eid, g in sorted(games.items(), key=lambda kv: kv[1]['start_utc']):
        ev = mdb.execute('select home_abbr,away_abbr,start_utc,completed,home_score,away_score from events where event_id=?', (eid,)).fetchone()
        s = cm.load_summary(eid)
        row = dict(g, master_home=ev[0] if ev else None, master_away=ev[1] if ev else None, master_start=ev[2] if ev else None,
                   master_completed=ev[3] if ev else None, summary=bool(s))
        row['eligible_start_after_cutoff'] = cm.parse_iso(g['start_utc']) > CUT
        row['teams_match_master'] = bool(ev and ev[0] == g['home_abbr'] and ev[1] == g['away_abbr'])
        if s:
            comp = s['header']['competitions'][0]['status']['type']['completed']
            G[eid] = Game(eid, s); row['summary_final'] = bool(comp); row['plays'] = len(G[eid].plays); row['final_home_away'] = G[eid].scores
            row['final_matches_capture'] = (G[eid].scores == (g['cap_home'], g['cap_away']))
            # self-test of the bisect nearest_play re-implementation
            import random as _r
            rr = _r.Random(1); bad = 0
            for _ in range(300):
                t = datetime.fromtimestamp(G[eid].t[0] - 200 + rr.random() * (G[eid].t[-1] - G[eid].t[0] + 500), timezone.utc).isoformat()
                if (G[eid].state(t) is cm.nearest_play(G[eid].plays, t)) is False: bad += 1
            row['nearest_play_selftest_mismatches'] = bad
        gtab[eid] = row
    mdb.close()
    scorable = {e for e in G if gtab[e].get('summary_final') and gtab[e].get('final_matches_capture') and gtab[e]['eligible_start_after_cutoff']}
    games_ok = {e: games[e] for e in scorable}
    batches = {}
    for _d in DATES:
        if not (JL / f'batches_{_d}.jsonl').exists(): continue
        for l in open(JL / f'batches_{_d}.jsonl'):
            b = json.loads(l); batches[b['batch_id']] = b
    snaps = []
    for _d in DATES:
        if (JL / f'{_d}.jsonl').exists(): snaps += [json.loads(l) for l in open(JL / f'{_d}.jsonl')]
    nba_batches = {k: v for k, v in batches.items() if v['league'] == 'nba'}
    if not args.no_verify:
        ver = verify_mapping(games_ok, nba_batches)
        (OUT / 'mapping_verification.json').write_text(json.dumps(ver, indent=1, default=str))
        print('verification summary', ver['summary'])
    views, skips = build_rows(games_ok, G, nba_batches, snaps)
    # attachments coverage
    att = collections.Counter(); ages = []
    for s in snaps:
        if s['league'] == 'nba' and s['event_id'] in games_ok and s['join_status'] == 'ok':
            for mk in ('SPREAD', 'TOTAL'):
                if s['markets'].get(mk): att['attachments'] += 1; ages.append(s['markets'][mk]['age_s'])
    ages = np.array(ages)
    gtab_out = {e: {k: v for k, v in r.items()} for e, r in gtab.items()}
    # games with ladder rows
    for v, rows in views.items():
        cnt = collections.Counter(r['event_id'] for r in rows)
        for e in gtab_out: gtab_out[e][f'rows_{v}'] = cnt.get(e, 0)
    metrics = {'config': {'seed': SEED, 'bootstrap': NBOOT, 'edge': EDGE, 'degenerate': f'ask<={LO_DEG} or ask>={HI_DEG}', 'bands': BANDS},
               'games': gtab_out, 'skips': dict(skips),
               'attachments': {'n_market_attachments_scored_games': int(att['attachments']), 'age_le180': int((ages <= 180).sum()), 'median_age_s': float(np.median(ages)),
                               'p90_age_s': float(np.percentile(ages, 90))}, 'results': {}}
    for v, rows in views.items():
        for sd, sub in (('S2_both_sides', rows), ('S1_yes_only', [r for r in rows if r['side'] == 'YES'])):
            metrics['results'][f'{v}|{sd}'] = sliceset(sub)
    # combined with master.db 34-game sample
    mrows = [json.loads(l) for l in gzip.open(LG / 'forward/2026-12-09/v1_forward_rows.jsonl.gz', 'rt')]
    mev = set(r['event_id'] for r in mrows)
    mm = json.loads((LG / 'forward/2026-12-09/v1_forward_metrics.json').read_text())
    metrics['overlap'] = {'master_games': len(mev), 'ladder_games_scored': sorted({r['event_id'] for r in views['A_batch_aligned']}),
                          'overlap_event_ids': sorted(mev & set(games)), 'overlap_n': len(mev & set(games)),
                          'master_event_starts_max': max(e['start'] for e in mm['events'])}
    mconv = [dict(event_id=r['event_id'], market=r['market'], model=r['model'], ask=r['ask'], y=r['result'], tbin=cm.time_bin(r['sec_rem'], r['in_ot'])) for r in mrows]
    metrics['master34'] = {'all_as_published': summarize(mconv), 'SPREAD_TOTAL_only_all_asks': summarize([r for r in mconv if r['market'] in ('SPREAD', 'TOTAL')]),
                           'SPREAD_TOTAL_only_excl_degenerate': summarize([r for r in mconv if r['market'] in ('SPREAD', 'TOTAL') and LO_DEG < r['ask'] < HI_DEG]),
                           'all_markets_excl_degenerate': summarize([r for r in mconv if LO_DEG < r['ask'] < HI_DEG])}
    metrics['master34_SPREAD_TOTAL_slices'] = sliceset([r for r in mconv if r['market'] in ('SPREAD', 'TOTAL')])
    comb = {}
    for v in ('A_batch_aligned', 'B_att_le180'):
        a2 = [dict(r) for r in views[v]]
        comb[v] = {'S2_all_asks': summarize(mconv_st := [r for r in mconv if r['market'] in ('SPREAD', 'TOTAL')] + a2),
                   'S2_excl_degenerate': summarize([r for r in mconv_st if LO_DEG < r['ask'] < HI_DEG])}
    metrics['combined_master34_plus_ladder'] = comb
    # state-staleness: how old is the ESPN play used, relative to the quote/snapshot time; and fresh-state sensitivity
    sens = {}
    for v in ('A_batch_aligned', 'B_att_le180'):
        rs = views[v]
        pa = np.array([(cm.parse_iso(r['ts']) - cm.parse_iso(r['play_wallclock'])).total_seconds() for r in rs])
        nd = [r for r in rs if LO_DEG < r['ask'] < HI_DEG]
        pn = np.array([(cm.parse_iso(r['ts']) - cm.parse_iso(r['play_wallclock'])).total_seconds() for r in nd])
        sens[v] = {'play_age_s_quantiles_all_rows': {q: float(np.percentile(pa, q)) for q in (5, 25, 50, 75, 95)},
                   'rows_with_play_newer_than_quote_time(age<0)': int((pa < 0).sum()),
                   'headline_play_age_le_120s': summarize([r for r, a in zip(nd, pn) if 0 <= a <= 120]),
                   'headline_play_age_gt_120s': summarize([r for r, a in zip(nd, pn) if a > 120])}
    metrics['state_staleness_sensitivity'] = sens
    ab = {}
    nd_all = [r for r in views['B_att_all'] if LO_DEG < r['ask'] < HI_DEG]
    for name, lo_, hi_ in (('0-180s', 0, 180), ('180-600s', 180, 600), ('600-1800s', 600, 1800), ('>1800s', 1800, 1e9)):
        sub = [r for r in nd_all if lo_ <= r['age_s'] <= hi_ and (lo_ == 0 or r['age_s'] > lo_)]
        ab[name] = {'ALL': summarize(sub), 'SPREAD': summarize([r for r in sub if r['market'] == 'SPREAD']), 'TOTAL': summarize([r for r in sub if r['market'] == 'TOTAL'])}
    metrics['B_att_all_by_quote_age_S2_excl_degenerate'] = ab
    (OUT / 'ladder_metrics.json').write_text(json.dumps(metrics, indent=1, default=str))
    with gzip.open(OUT / 'ladder_rows_A_batch_aligned.jsonl.gz', 'wt') as f:
        for r in views['A_batch_aligned']: f.write(json.dumps(r) + '\n')
    with gzip.open(OUT / 'ladder_rows_B_att_le180.jsonl.gz', 'wt') as f:
        for r in views['B_att_le180']: f.write(json.dumps(r) + '\n')
    print(json.dumps({'skips': dict(skips), 'attachments': metrics['attachments'], 'overlap': metrics['overlap'],
                      'views': {v: len(r) for v, r in views.items()}}, indent=1, default=str))


if __name__ == '__main__':
    main()
