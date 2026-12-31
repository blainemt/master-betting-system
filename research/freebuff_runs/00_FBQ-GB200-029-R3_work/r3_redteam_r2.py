#!/usr/bin/env python3
"""GB200-029 R3 - red-team of R2's 25 CONFIRMED band80 rules + causal audit + price coverage.

Read-only inputs; writes only inside this work dir.
"""
import json, math, os, random, sqlite3, collections
import numpy as np
import pandas as pd
from scipy.stats import binom, beta

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = '/workspace/master-betting'
OUT = os.path.join(HERE, 'results')
R2 = f'{ROOT}/research/freebuff_runs/00_FBQ-GB200-029-R2_work'
PBP = f'{ROOT}/research/feature_mart/pbp/nfl_plays.parquet'


def scope_mask(df, scope):
    q = df['qtr'] if 'qtr' in df.columns else df['period']
    if scope == 'ALL':
        return np.ones(len(df), bool)
    if scope == 'H1':
        return (q <= 2).to_numpy()
    if scope == 'H2':
        return (q >= 3).to_numpy()
    if scope == 'Q4_OT':
        return (q >= 4).to_numpy()
    return (q == int(scope[1])).to_numpy()


def parse_r2_rule(rule):
    parts = rule.split('|')
    scope = parts[0]
    conds = []
    for p in parts[1:]:
        if p.startswith('margin>='):
            conds.append(('margin>=', int(p.split('>=')[1])))
        elif p.startswith('lead_age>='):
            conds.append(('lead_age>=', int(p.split('>=')[1])))
        elif p.startswith('since_opp>='):
            conds.append(('since_opp>=', int(p.split('>=')[1])))
        elif p.startswith('tie_age>='):
            conds.append(('tie_age>=', int(p.split('>=')[1])))
        elif p.startswith('lead_changes<='):
            conds.append(('lead_changes<=', int(p.split('<=')[1])))
        elif p.startswith('pclock<='):
            conds.append(('pclock<=', int(p.split('<=')[1])))
        elif p.startswith('poss120>='):
            conds.append(('poss>=', 120, int(p.split('>=')[1])))
        elif p.startswith('poss150>='):
            conds.append(('poss>=', 150, int(p.split('>=')[1])))
        elif p == 'leader_ball':
            conds.append(('leader_ball',))
        elif p == 'never_trained':
            conds.append(('never_trained',))
        else:
            raise ValueError(f'unknown token {p} in {rule}')
    return dict(scope=scope, conds=tuple(conds))


def apply_r2(spec, df):
    m = scope_mask(df, spec['scope']).astype(bool)
    for c in spec['conds']:
        k = c[0]
        if k == 'margin>=':
            m &= (df['margin'] >= c[1]).to_numpy()
        elif k == 'lead_age>=':
            m &= (df['lead_age'] >= c[1]).to_numpy()
        elif k == 'since_opp>=':
            m &= (df['since_opp'] >= c[1]).to_numpy()
        elif k == 'tie_age>=':
            m &= (df['secs_since_tie'] >= c[1]).to_numpy()
        elif k == 'lead_changes<=':
            m &= (df['lead_changes'] <= c[1]).to_numpy()
        elif k == 'pclock<=':
            m &= (df['period_clock'] <= c[1]).to_numpy()
        elif k == 'poss>=':
            m &= (df[f'poss_rem{c[1]}'] >= c[2]).to_numpy()
        elif k == 'leader_ball':
            m &= df['leader_has_ball'].fillna(False).astype(bool).to_numpy()
        elif k == 'never_trained':
            m &= df['never_trained'].astype(bool).to_numpy()
        else:
            raise ValueError(k)
    return m


def eval_rule(spec, df):
    m = apply_r2(spec, df)
    idx = np.flatnonzero(m)
    n = len(idx)
    if n == 0:
        return dict(n=0, hits=0, hit=None, games=0, game_hits=0, game_hit=None,
                    dates=0)
    y = df['y'].to_numpy()[idx]
    hits = int(y.sum())
    gids = df['game_id'].to_numpy()[idx]
    first = {}
    for pos, g in enumerate(gids):
        if g not in first:
            first[g] = pos
    fpos = np.array(sorted(first.values()))
    gi = idx[fpos]
    gy = y[fpos]
    dates = len(np.unique(df['et_date'].to_numpy()[gi]))
    return dict(n=n, hits=hits, hit=round(hits / n, 6), games=len(fpos),
                game_hits=int(gy.sum()), game_hit=round(float(gy.mean()), 6),
                dates=dates)


def per_game(spec, df):
    m = apply_r2(spec, df)
    idx = np.flatnonzero(m)
    if len(idx) == 0:
        return {}
    y = df['y'].to_numpy()[idx]
    gids = df['game_id'].to_numpy()[idx]
    weeks = df['week'].to_numpy()[idx]
    dates = df['et_date'].to_numpy()[idx]
    first_pos = {}
    for pos, g in enumerate(gids):
        if g not in first_pos:
            first_pos[g] = pos
    out = {}
    for g, pos in first_pos.items():
        sel = gids == g
        out[g] = dict(n=int(sel.sum()), hits=int(y[sel].sum()),
                      game_hit=int(y[pos]), week=int(weeks[pos]), date=str(dates[pos]))
    return out


def leave_out_min(pg):
    if not pg:
        return {}
    games = list(pg.keys())
    N = sum(v['n'] for v in pg.values())
    H = sum(v['hits'] for v in pg.values())
    G = len(games)
    GH = sum(v['game_hit'] for v in pg.values())
    # leave one game out
    loo_state, loo_game = [], []
    for g, v in pg.items():
        if N - v['n'] > 0:
            loo_state.append((H - v['hits']) / (N - v['n']))
        if G - 1 > 0:
            loo_game.append((GH - v['game_hit']) / (G - 1))
    # leave one week out
    bykey = lambda key: collections.defaultdict(lambda: [0, 0, 0, 0])
    agg = bykey('week')
    for g, v in pg.items():
        a = agg[v['week']]
        a[0] += v['n']; a[1] += v['hits']; a[2] += 1; a[3] += v['game_hit']
    lowo_state, lowo_game = [], []
    for k, a in agg.items():
        if N - a[0] > 0:
            lowo_state.append((H - a[1]) / (N - a[0]))
        if G - a[2] > 0:
            lowo_game.append((GH - a[3]) / (G - a[2]))
    agg2 = bykey('date')
    for g, v in pg.items():
        a = agg2[v['date']]
        a[0] += v['n']; a[1] += v['hits']; a[2] += 1; a[3] += v['game_hit']
    lod_state, lod_game = [], []
    for k, a in agg2.items():
        if N - a[0] > 0:
            lod_state.append((H - a[1]) / (N - a[0]))
        if G - a[2] > 0:
            lod_game.append((GH - a[3]) / (G - a[2]))
    return dict(loo_state_min=round(min(loo_state), 4) if loo_state else None,
                loo_game_min=round(min(loo_game), 4) if loo_game else None,
                lowo_state_min=round(min(lowo_state), 4) if lowo_state else None,
                lowo_game_min=round(min(lowo_game), 4) if lowo_game else None,
                lod_state_min=round(min(lod_state), 4) if lod_state else None,
                lod_game_min=round(min(lod_game), 4) if lod_game else None)


def causal_audit(panel, raw, n_games=10, per_game_n=20, seed=20261230):
    """Truncate raw PBP at sampled play_id and recompute R2 panel features; compare."""
    rng = random.Random(seed)
    games = sorted(panel['game_id'].astype(str).unique())
    sample_games = rng.sample(games, min(n_games, len(games)))
    audit_rows = []
    mismatches = []
    for gid in sample_games:
        pg = panel[panel['game_id'].astype(str) == gid]
        play_ids = pg['play_id'].to_numpy()
        sample_idx = rng.sample(list(range(len(pg))), min(per_game_n, len(pg)))
        raw_g = raw[raw['game_id'].astype(str) == gid].sort_values('play_id').reset_index(drop=True)
        parts = gid.split('_')
        away, home = parts[2], parts[3]
        for si in sample_idx:
            row = pg.iloc[si]
            target_pid = row['play_id']
            trunc = raw_g[raw_g['play_id'] <= target_pid].copy()
            feat = compute_r2_core(trunc, home, away)
            match = feat[feat['play_id'] == target_pid]
            if len(match) == 0:
                mismatches.append(dict(game_id=gid, play_id=float(target_pid),
                                       issue='no matching row in truncated recompute'))
                continue
            mr = match.iloc[0]
            cols = ['margin', 'leader_is_home', 'never_trained', 'lead_fallen', 'lead_changes',
                    'secs_since_tie', 'since_opp', 'run600', 'opp_int180', 'opp_int300',
                    'lead_age', 'recent_delta_180', 'recent_delta_300', 'total',
                    'leader_has_ball', 'leader_wp']
            bad = []
            for c in cols:
                a = row[c]
                b = mr[c]
                if pd.isna(a) and pd.isna(b):
                    continue
                if isinstance(a, (bool, np.bool_)) or isinstance(b, (bool, np.bool_)):
                    if bool(a) != bool(b):
                        bad.append((c, a, b))
                elif isinstance(a, str) or isinstance(b, str):
                    if str(a) != str(b):
                        bad.append((c, a, b))
                elif abs(float(a) - float(b)) > 1e-6:
                    bad.append((c, float(a), float(b)))
            audit_rows.append(dict(game_id=gid, play_id=float(target_pid),
                                   n_bad=len(bad)))
            if bad:
                mismatches.append(dict(game_id=gid, play_id=float(target_pid), bad=bad[:5]))
    return dict(n_checked=len(audit_rows), n_mismatch_rows=len(mismatches),
                mismatches=mismatches[:10],
                passed=(len(mismatches) == 0))


def compute_r2_core(pb, home, away):
    """Replicates R2 build_pbp feature computation on a (possibly truncated) game frame."""
    pb = pb[pb['score_differential'].notna() & pb['posteam'].notna() & pb['qtr'].notna()].copy()
    pb = pb.sort_values(['play_id'], kind='mergesort')
    pb['sd'] = pb['score_differential'].astype(float)
    pb['sec'] = pb['game_seconds_remaining'].astype(float)
    pb['home_margin'] = np.where(pb['posteam'] == home, pb['sd'], -pb['sd'])
    pb = pb.drop_duplicates(['qtr', 'sec', 'home_margin'], keep='first').reset_index(drop=True)
    n = len(pb)
    if n == 0:
        return pd.DataFrame(columns=['play_id', 'margin'])
    hm = pb['home_margin'].to_numpy(float)
    sec = pb['sec'].to_numpy(float)
    sd = pb['sd'].to_numpy(float)
    posteam = pb['posteam'].to_numpy()
    defteam = pb['defteam'].to_numpy()
    qtr = pb['qtr'].to_numpy(float)
    leader = np.where(sd > 0, posteam, np.where(sd < 0, defteam, ''))
    margin = np.abs(sd)
    abs_margin = np.abs(hm)
    cummin_home = np.minimum.accumulate(hm)
    cummin_away = np.minimum.accumulate(-hm)
    never_trained = np.where(hm >= 0, cummin_home >= 0, cummin_away >= 0)
    abs_peak = np.maximum.accumulate(abs_margin)
    lead_fallen = abs_peak - abs_margin
    s = np.sign(hm)
    ff = s.copy()
    cur = 0.0
    for i in range(n):
        if ff[i] != 0:
            cur = ff[i]
        else:
            ff[i] = cur
    flips = np.zeros(n, dtype=int)
    c = 0
    for i in range(1, n):
        if ff[i] != 0 and ff[i - 1] != 0 and ff[i] != ff[i - 1]:
            c += 1
        flips[i] = c
    tie_idx = np.where(hm == 0)[0]
    secs_since_tie = np.full(n, 9999.0)
    if len(tie_idx):
        last = -1
        for i in range(n):
            if hm[i] == 0:
                last = i
            if last >= 0:
                secs_since_tie[i] = sec[last] - sec[i]
    ev_team, ev_sec, ev_pts, ev_int = [], [], [], []
    interception = pb['interception'].fillna(False).to_numpy(bool)
    for i in range(1, n):
        d = hm[i] - hm[i - 1]
        if d > 0.5:
            ev_team.append(home); ev_pts.append(d); ev_sec.append(sec[i])
        elif d < -0.5:
            ev_team.append(away); ev_pts.append(-d); ev_sec.append(sec[i])
        if interception[i]:
            ev_int.append((posteam[i], sec[i]))
    ev_team = np.array(ev_team, dtype=object)
    ev_sec = np.array(ev_sec, dtype=float) if ev_sec else np.array([], float)
    ev_pts = np.array(ev_pts, dtype=float) if ev_pts else np.array([], float)
    since_opp = np.full(n, 9999.0)
    run600 = np.zeros(n)
    opp_int180 = np.zeros(n, dtype=int)
    opp_int300 = np.zeros(n, dtype=int)
    last_diff = np.zeros(n, dtype=int)
    cd = 0
    for i in range(n):
        if i > 0 and s[i] != s[i - 1]:
            cd = i - 1
        last_diff[i] = cd
    lead_age = sec[last_diff] - sec

    def recent_delta(horizon):
        out = np.full(n, np.nan)
        for i in range(n):
            ref = None
            for j in range(i - 1, -1, -1):
                if sec[j] >= sec[i] + horizon:
                    ref = hm[j]
                    break
            if ref is None:
                ref = hm[0]
            sgn = 1.0 if hm[i] > 0 else (-1.0 if hm[i] < 0 else 0.0)
            if sgn != 0:
                out[i] = sgn * (hm[i] - ref)
        return out

    recent180 = recent_delta(180)
    recent300 = recent_delta(300)
    for i in range(n):
        L = leader[i]
        if L:
            best = 9999.0
            for k in range(len(ev_team)):
                if ev_sec[k] >= sec[i] and ev_team[k] != L:
                    best = min(best, ev_sec[k] - sec[i])
            since_opp[i] = best
            run = 0.0
            for k in range(len(ev_team)):
                if sec[i] <= ev_sec[k] <= sec[i] + 600:
                    run += ev_pts[k] if ev_team[k] == L else -ev_pts[k]
            run600[i] = run
            for (t, s_) in ev_int:
                if s_ >= sec[i] and t != L:
                    if s_ - sec[i] <= 180:
                        opp_int180[i] = 1
                    if s_ - sec[i] <= 300:
                        opp_int300[i] = 1
    wp = pb['wp'].to_numpy(float)
    leader_wp = np.where(posteam == leader, wp, 1.0 - wp)
    leader_wp = np.where(np.isfinite(wp), leader_wp, np.nan)
    y = (leader == (home if hm[-1] > 0 else away)).astype(int) if hm[-1] != 0 else np.zeros(n)
    pts = np.abs(np.diff(hm, prepend=hm[:1]))
    total = np.cumsum(pts)
    return pd.DataFrame(dict(
        play_id=pb['play_id'].to_numpy(), margin=margin, leader_is_home=(hm > 0),
        never_trained=never_trained, lead_fallen=lead_fallen, lead_changes=flips,
        secs_since_tie=secs_since_tie, since_opp=since_opp, run600=run600,
        opp_int180=opp_int180, opp_int300=opp_int300, lead_age=lead_age,
        recent_delta_180=recent180, recent_delta_300=recent300, total=total,
        leader_has_ball=(posteam == leader),
        leader_wp=leader_wp, y=y,
    ))


def price_coverage():
    con = sqlite3.connect(f'file:{ROOT}/data/snapshots.db?mode=ro', uri=True)
    cur = con.cursor()
    out = {}
    rows = cur.execute(
        "select substr(ticker,1,instr(ticker,'-')-1) s, count(*) from kalshi_ladder_snapshot "
        "where ticker like 'KXNFL%' group by s").fetchall()
    out['kx_nfl_series'] = {r[0]: r[1] for r in rows}
    out['kx_nflgame_rows'] = cur.execute(
        "select count(*) from kalshi_ladder_snapshot where ticker like 'KXNFLGAME%'").fetchone()[0]
    series_nfl = {r[0]: r[1] for r in cur.execute(
        "select series, count(*) from kalshi_ladder_snapshot where league='nfl' group by series"
    ).fetchall()}
    out['kx_nfl_ladder_series'] = series_nfl
    out['kx_nfl_moneyline_like_rows'] = int(sum(v for k, v in series_nfl.items()
                                               if any(tok in str(k).upper() for tok in
                                                      ('GAME', 'MONEY', '_ML'))))
    out['kx_nfl_spread_total_rows'] = cur.execute(
        "select count(*) from kalshi_ladder_snapshot where ticker like 'KXNFLSPREAD%' or "
        "ticker like 'KXNFLTOTAL%'").fetchone()[0]
    out['kx_nflgame_offer_capture_rows'] = cur.execute(
        "select count(*) from kalshi_offer_capture where league='nfl' and "
        "series like 'KXNFLGAME%'").fetchone()[0]
    out['kx_nfl_offer_capture_series'] = {
        r[0]: r[1] for r in cur.execute(
            "select series, count(*) from kalshi_offer_capture where league='nfl' group by series"
        ).fetchall()}
    # post-start Kalshi ladder rows: compare datetime columns in SQL (no string slicing)
    rows_post = cur.execute(
        "select event_id, series, count(*), min(fetched_at), max(fetched_at) "
        "from kalshi_ladder_snapshot where league='nfl' and "
        "julianday(fetched_at) > julianday(start_utc) group by event_id, series").fetchall()
    out['kalshi_ladder_poststart_by_event_series'] = [
        dict(event_id=r[0], series=r[1], rows=r[2], min_fetched=r[3], max_fetched=r[4])
        for r in rows_post]
    out['kalshi_ladder_poststart_rows'] = int(sum(r[2] for r in rows_post))
    # post-start ESPN-book ML rows using start_utc proper datetimes (no string slicing)
    es = cur.execute("select event_id, start_utc, home_abbr, away_abbr from event_snapshot "
                     "where lower(league)='nfl'").fetchall()
    starts = {r[0]: r for r in es}
    cols = [d[0] for d in cur.execute(
        "select * from line_snapshot where lower(league)='nfl' and market='ML' limit 1").description]
    from datetime import datetime
    post = []
    for r in cur.execute("select * from line_snapshot where lower(league)='nfl' and market='ML'"):
        d = dict(zip(cols, r))
        st = starts.get(d.get('event_id'))
        if not st or not d.get('fetched_at'):
            continue
        a = datetime.fromisoformat(str(d['fetched_at']).replace('Z', '+00:00'))
        b = datetime.fromisoformat(str(st[1]).replace('Z', '+00:00'))
        if a > b:
            post.append(dict(source=d.get('source'), event_id=d.get('event_id'),
                             selection=d.get('selection'), price=d.get('price'),
                             fetched_at=d.get('fetched_at'), start_utc=st[1],
                             home=st[2], away=st[3],
                             minutes_post=round((a - b).total_seconds() / 60.0, 2)))
    out['espn_book_nfl_ml_poststart_rows'] = len(post)
    out['espn_book_nfl_ml_poststart_detail'] = post
    con.close()
    return out


def main():
    panel = pd.read_parquet(f'{HERE}/panel_pbp_r3.parquet')
    panel['game_id'] = panel['game_id'].astype(str)
    ed = pd.read_parquet(f'{HERE}/panel_espn_disc_r3.parquet')
    eh = pd.read_parquet(f'{HERE}/panel_espn_holdout_r3.parquet')
    ed['game_id'] = ed['game_id'].astype(str)
    eh['game_id'] = eh['game_id'].astype(str)
    disc = panel[panel['fold'].isin([1, 2])].reset_index(drop=True)
    conf = panel[panel['fold'] == 3].reset_index(drop=True)
    full = panel.reset_index(drop=True)
    r2f = json.load(open(f'{R2}/results/r2_frozen_rules.json'))

    rt = {}
    # 1. replicate R2's 25 rules on our panel & panels
    rep = []
    for item in r2f:
        rule = item['rule']
        spec = parse_r2_rule(rule)
        d = eval_rule(spec, disc)
        c = eval_rule(spec, conf)
        cs = eval_rule(spec, ed)
        ho = eval_rule(spec, eh)
        diffs = {
            'disc_n': d['n'] - item['discovery']['n'],
            'disc_hit': round(d['hit'] - item['discovery']['hit'], 6),
            'disc_games': d['games'] - item['discovery']['games'],
            'conf_n': c['n'] - item['confirmation'].get('n', 0),
            'conf_hit': (round(c['hit'] - item['confirmation']['hit'], 6)
                         if item['confirmation'].get('hit') is not None else None),
            'cross_n': (cs['n'] - item['cross_source'].get('n', 0)
                        if item.get('cross_source', {}).get('n') is not None else None),
            'cross_hit': (round(cs['hit'] - item['cross_source']['hit'], 6)
                          if item.get('cross_source', {}).get('hit') is not None else None),
        }
        rep.append(dict(rule=rule, family=item['family'], diffs=diffs,
                        discovery=d, confirmation=c, cross_source=cs, holdout=ho,
                        r2_verdict=item['verdict']))
    rt['r2_replication'] = dict(
        n_rules=len(rep),
        max_abs_disc_hit_diff=max(abs(x['diffs']['disc_hit']) for x in rep),
        max_abs_disc_n_diff=max(abs(x['diffs']['disc_n']) for x in rep),
        max_abs_conf_hit_diff=max(abs(x['diffs']['conf_hit'] or 0) for x in rep),
        all_exact=all(x['diffs']['disc_n'] == 0 and abs(x['diffs']['disc_hit']) < 1e-9
                      and x['diffs']['conf_n'] == 0
                      and abs((x['diffs']['conf_hit'] or 0)) < 1e-9 for x in rep),
        rows=rep,
    )

    # 2. causal prefix audit
    raw = pd.read_parquet(PBP)
    raw['game_id'] = raw['game_id'].astype(str)
    rt['causal_audit'] = causal_audit(panel, raw)

    # 2b. same-second lookahead quantification (R2 panel columns vs strict play-order columns)
    panel_cmp = panel
    same_sec = dict(
        since_opp_diff_rows=int((panel_cmp['since_opp'] != panel_cmp['since_opp_strict']).sum()),
        since_opp_max_abs_diff=float((panel_cmp['since_opp'] - panel_cmp['since_opp_strict']).abs().max()),
        run600_diff_rows=int((panel_cmp['run600'] != panel_cmp['run600_strict']).sum()),
        run600_max_abs_diff=float((panel_cmp['run600'] - panel_cmp['run600_strict']).abs().max()),
        opp_int180_r2_1_strict_0=int(((panel_cmp['opp_int180'] == 1) &
                                      (panel_cmp['opp_int180_strict'] == 0)).sum()),
        opp_int300_r2_1_strict_0=int(((panel_cmp['opp_int300'] == 1) &
                                      (panel_cmp['opp_int300_strict'] == 0)).sum()),
        note=('R2 features matched past events by clock (sec >= sec[i]) and used interception[i] '
              'at row i; strict versions match by play order (event index <= i; interception k < i).'),
    )
    rt['same_sec_lookahead'] = same_sec

    # 2c. re-evaluate R2 25 rules with strictly causal since_opp
    def eval_rule_strict_so(spec, df):
        m = scope_mask(df, spec['scope']).astype(bool)
        for c in spec['conds']:
            if c[0] == 'since_opp>=':
                m &= (df['since_opp_strict'] >= c[1]).to_numpy()
            else:
                sub = dict(scope=spec['scope'], conds=(c,))
                m &= apply_r2(sub, df)
        idx = np.flatnonzero(m)
        n = len(idx)
        if n == 0:
            return dict(n=0, hit=None, games=0, game_hit=None)
        y = df['y'].to_numpy()[idx]
        gids = df['game_id'].to_numpy()[idx]
        first = {}
        for pos, g in enumerate(gids):
            if g not in first:
                first[g] = pos
        fpos = np.array(sorted(first.values()))
        gy = y[fpos]
        return dict(n=n, hits=int(y.sum()), hit=round(float(y.mean()), 6),
                    games=len(fpos), game_hit=round(float(gy.mean()), 6))
    strict_rows = []
    for item in r2f:
        spec = parse_r2_rule(item['rule'])
        uses_so = any(c[0] == 'since_opp>=' for c in spec['conds'])
        d = eval_rule_strict_so(spec, disc)
        c = eval_rule_strict_so(spec, conf)
        strict_rows.append(dict(rule=item['rule'], uses_since_opp=uses_so,
                                disc_n=d['n'], disc_hit=d['hit'], conf_n=c['n'],
                                conf_hit=c['hit'], conf_game_hit=c['game_hit'],
                                delta_disc_n=d['n'] - item['discovery']['n'],
                                delta_disc_hit=round((d['hit'] or 0) - item['discovery']['hit'], 6),
                                delta_conf_n=c['n'] - item['confirmation'].get('n', 0),
                                delta_conf_hit=round((c['hit'] or 0) - item['confirmation']['hit'], 6)))
    rt['strict_causal_r2_reeval'] = dict(
        n_rules=len(strict_rows),
        rules_using_since_opp=sum(x['uses_since_opp'] for x in strict_rows),
        max_abs_delta_disc_hit=max(abs(x['delta_disc_hit']) for x in strict_rows),
        max_abs_delta_conf_hit=max(abs(x['delta_conf_hit']) for x in strict_rows),
        max_abs_delta_disc_n=max(abs(x['delta_disc_n']) for x in strict_rows),
        all_conf_above_bar=all((x['conf_hit'] is None) or x['conf_hit'] >= 0.80 for x in strict_rows),
        summary=dict(rules_using_since_opp=sum(x['uses_since_opp'] for x in strict_rows),
                     max_abs_delta_disc_hit=max(abs(x['delta_disc_hit']) for x in strict_rows),
                     max_abs_delta_conf_hit=max(abs(x['delta_conf_hit']) for x in strict_rows)),
        rows=strict_rows,
    )

    # 3. wp orientation
    q = raw[raw['wp'].notna() & raw['score_differential'].notna() & raw['posteam'].notna()].copy()
    parts = q['game_id'].str.split('_')
    q['home'] = parts.str[3]
    late = q[q['game_seconds_remaining'] <= 120]
    posteam_won = (late['score_differential'] > 0).astype(float)
    rt['wp_orientation'] = dict(
        late_rows=int(len(late)),
        corr_wp_posteam_won=round(float(np.corrcoef(late['wp'], posteam_won)[0, 1]), 4),
        mean_wp_posteam_won=round(float(late.loc[posteam_won == 1, 'wp'].mean()), 4),
        mean_wp_posteam_lost=round(float(late.loc[posteam_won == 0, 'wp'].mean()), 4),
        note='nflfastR wp is posteam-perspective; R2 leader_wp = wp if posteam==leader else 1-wp is correct',
    )

    # 4. equivalence masks among 25 rules on discovery
    masks = []
    for item in r2f:
        spec = parse_r2_rule(item['rule'])
        m = apply_r2(spec, disc)
        masks.append((item['rule'], m))
    groups = collections.defaultdict(list)
    for rule, m in masks:
        groups[m.tobytes()].append(rule)
    eq_groups = [v for v in groups.values() if len(v) > 1]
    # pairwise jaccard max
    max_jac = 0.0
    for i in range(len(masks)):
        for j in range(i + 1, len(masks)):
            a, b = masks[i][1], masks[j][1]
            inter = int((a & b).sum())
            union = int((a | b).sum())
            if union:
                max_jac = max(max_jac, inter / union)
    rt['equivalence'] = dict(
        n_rules=len(masks), n_distinct_masks=len(groups),
        n_duplicate_groups=len(eq_groups),
        duplicate_groups=eq_groups,
        max_pairwise_jaccard=round(max_jac, 4),
    )

    # 5. LOO / LOWO / LOD on weeks 1-16 (230 games)
    stab = []
    for item in r2f:
        spec = parse_r2_rule(item['rule'])
        pg = per_game(spec, full)
        lo = leave_out_min(pg)
        lo['rule'] = item['rule']
        stab.append(lo)
    rt['stability_full_weeks1_16'] = stab

    # 6. confirmation-fold multiplicity
    conf_tests = []
    for item in r2f:
        spec = parse_r2_rule(item['rule'])
        c = eval_rule(spec, conf)
        p_state080 = float(binom.sf(c['hits'] - 1, c['n'], 0.80)) if c['n'] else 1.0
        p_game080 = float(binom.sf(c['game_hits'] - 1, c['games'], 0.80)) if c['games'] else 1.0
        p_state090 = float(binom.sf(c['hits'] - 1, c['n'], 0.90)) if c['n'] else 1.0
        p_game090 = float(binom.sf(c['game_hits'] - 1, c['games'], 0.90)) if c['games'] else 1.0
        conf_tests.append(dict(rule=item['rule'], n=c['n'], hits=c['hits'], hit=c['hit'],
                               games=c['games'], game_hits=c['game_hits'],
                               game_hit=c['game_hit'],
                               p_state080=p_state080, p_game080=p_game080,
                               p080_primary=max(p_state080, p_game080),
                               p_state090=p_state090, p_game090=p_game090,
                               p090_primary=max(p_state090, p_game090)))
    m_test = 998
    rt['confirmation_multiplicity'] = dict(
        n_rules=len(conf_tests),
        bonferroni_threshold=0.10 / m_test,
        n_pass_bonf_h080_state=sum(x['p_state080'] <= 0.10 / m_test for x in conf_tests),
        n_pass_bonf_h080_primary=sum(x['p080_primary'] <= 0.10 / m_test for x in conf_tests),
        n_pass_bonf_h090_state=sum(x['p_state090'] <= 0.10 / m_test for x in conf_tests),
        n_pass_bonf_h090_primary=sum(x['p090_primary'] <= 0.10 / m_test for x in conf_tests),
        min_p080_primary=min(x['p080_primary'] for x in conf_tests),
        min_p090_primary=min(x['p090_primary'] for x in conf_tests),
        rows=conf_tests,
    )

    # 7. power math
    p0 = 0.97
    rt['power'] = dict(
        games_needed_zero_losses_p_lt_0_1_over_998=int(math.ceil(math.log(0.10 / 998) / math.log(p0))),
        games_needed_zero_losses_cp95_lb97=int(math.ceil(math.log(0.05) / math.log(p0))),
        p097_at_179_games=round(p0 ** 179, 5),
        p097_at_230_games=round(p0 ** 230, 5),
        p097_at_51_games=round(p0 ** 51, 5),
        cp95_lb_at_179_allwin=round(float(beta.ppf(0.05, 179, 1)), 4),
        cp95_lb_at_230_allwin=round(float(beta.ppf(0.05, 230, 1)), 4),
        note='BH/Bonferroni on H0 hit<=0.97 requires ~303 consecutive game wins; max pre-holdout games here = 230',
    )

    # 8. price coverage
    rt['price_coverage'] = price_coverage()
    with open(f'{OUT}/r3_redteam.json', 'w') as f:
        json.dump(rt, f, indent=1, default=str)

    print('R2 replication all_exact:', rt['r2_replication']['all_exact'],
          'max disc hit diff', rt['r2_replication']['max_abs_disc_hit_diff'])
    print('causal audit:', rt['causal_audit']['n_checked'],
          'mismatch rows', rt['causal_audit']['n_mismatch_rows'],
          'passed', rt['causal_audit']['passed'])
    print('wp orientation:', rt['wp_orientation'])
    print('equivalence: rules', rt['equivalence']['n_rules'],
          'distinct masks', rt['equivalence']['n_distinct_masks'],
          'duplicate groups', rt['equivalence']['n_duplicate_groups'],
          'max jaccard', rt['equivalence']['max_pairwise_jaccard'])
    print('stability min LOO state/game:', min(x['loo_state_min'] for x in stab),
          min(x['loo_game_min'] for x in stab),
          'min LOWO state/game:', min(x['lowo_state_min'] for x in stab),
          min(x['lowo_game_min'] for x in stab))
    print('strict-causal rewrite of R2 25 rules:', rt.get('strict_causal_r2_reeval', {}).get('summary'))
    print('same-sec lookahead counts:', rt.get('same_sec_lookahead'))
    print('confirmation multiplicity:', {k: v for k, v in rt['confirmation_multiplicity'].items()
                                         if k != 'rows'})
    print('power:', rt['power'])
    print('price:', {k: v for k, v in rt['price_coverage'].items()
                     if k not in ('espn_book_nfl_ml_poststart_detail',)})


if __name__ == '__main__':
    main()
