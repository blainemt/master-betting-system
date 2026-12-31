#!/usr/bin/env python3
"""GB200-037 E_live_state NCAAF research (read-only, research only).

Builds NCAAF live game states (score margin, period, clock/time remaining) from
data/raw/cfb/summary/*.json drives/plays (read-only), maps final winners from
data/raw/cfb/games.jsonl, scans NEW state-rule variants on discovery games
(date < 2026-12-28), freezes discovery-qualified rules, then scores the frozen
rules once on the untouched 2026-12-28/29 holdout.

No databases opened. No bets/orders. No writes outside this work dir.
"""
import json, glob, os, math, hashlib, time
from collections import defaultdict, Counter

ROOT = '/workspace/master-betting'
WORK = os.path.join(ROOT, 'research/freebuff_runs/00_FBQ-GB200-037_ncaaf_E_live_state_work')
os.makedirs(WORK, exist_ok=True)
GAMES_JSONL = os.path.join(ROOT, 'data/raw/cfb/games.jsonl')
SUMMARY_DIR = os.path.join(ROOT, 'data/raw/cfb/summary')
HOLDOUT_START = '2026-12-28'
P0 = 0.95
P97 = 0.97


def parse_clock(c):
    """Return seconds remaining in period from ESPN clock dict."""
    if not isinstance(c, dict):
        return None
    dv = c.get('displayValue')
    if isinstance(dv, str) and ':' in dv:
        try:
            m, s = dv.split(':')[:2]
            return int(m) * 60 + int(s)
        except Exception:
            pass
    v = c.get('value')
    try:
        if v is not None:
            return int(round(float(v)))
    except Exception:
        pass
    return None


def to_int(x):
    try:
        return int(float(x))
    except Exception:
        return None


def load_games():
    games = {}
    with open(GAMES_JSONL) as f:
        for line in f:
            g = json.loads(line)
            if not g.get('completed'):
                continue
            eid = str(g.get('event'))
            teams = g.get('teams') or []
            home = away = None
            for t in teams:
                if t.get('home'):
                    home = t
                else:
                    away = t
            if not home or not away:
                continue
            hs, as_ = to_int(home.get('score')), to_int(away.get('score'))
            if hs is None or as_ is None:
                continue
            if hs == as_:
                winner = None  # ties excluded (rare; CFB uses OT)
            else:
                winner = 'home' if hs > as_ else 'away'
            games[eid] = dict(event=eid, date=g.get('date'), kickoff=g.get('kickoff'),
                              home_abbr=home.get('abbr'), away_abbr=away.get('abbr'),
                              home_score=hs, away_score=as_, final_margin=abs(hs - as_),
                              winner=winner)
    return games


def build_states(games):
    """Stream each summary JSON one at a time and emit live-state rows."""
    rows = []
    game_meta = {}
    files = sorted(glob.glob(os.path.join(SUMMARY_DIR, '*.json')))
    files = [f for f in files if not f.endswith('.receipt.json')]
    seen_eids = set()
    for path in files:
        eid = os.path.basename(path)[:-5]
        if eid not in games:
            continue
        g = games[eid]
        if g['winner'] is None:
            continue
        try:
            with open(path) as fh:
                d = json.load(fh)
        except Exception:
            continue
        drives = (d.get('drives') or {}).get('previous') or []
        plays = []
        seen_play_ids = set()
        for dr in drives:
            for pl in (dr.get('plays') or []):
                pid = pl.get('id')
                if pid is not None and pid in seen_play_ids:
                    continue
                if pid is not None:
                    seen_play_ids.add(pid)
                plays.append(pl)
        if not plays:
            continue
        seen_eids.add(eid)
        # chronological guard: summary plays are normally chronological; sort by
        # period ascending then clock descending if period/clock available.
        def sort_key(pl):
            p = to_int((pl.get('period') or {}).get('number')) or 0
            c = parse_clock(pl.get('clock'))
            if c is None:
                c = 0
            return (p, -c)
        # Check whether original order is already non-decreasing by (period, -clock)
        keys = [sort_key(pl) for pl in plays]
        if keys != sorted(keys):
            order = sorted(range(len(plays)), key=lambda i: keys[i])
            plays = [plays[i] for i in order]

        leaders_seen = set()
        tie_after_lead = False
        peak_lead = {'home': 0, 'away': 0}
        prev_leader = None
        leader_since_elapsed = None
        n_states = 0
        for pl in plays:
            hs = to_int(pl.get('homeScore'))
            as_ = to_int(pl.get('awayScore'))
            pnum = to_int((pl.get('period') or {}).get('number'))
            csec = parse_clock(pl.get('clock'))
            if hs is None or as_ is None or pnum is None or csec is None:
                continue
            if pnum <= 4:
                csec = max(0, min(900, csec))
                rem_game = max(0, (4 - pnum) * 900 + csec)
                elapsed = 3600 - rem_game
                ot = 0
            else:
                rem_game = 0
                elapsed = 3600 + (pnum - 5) * 900 + (900 - max(0, min(900, csec)))
                ot = 1
            diff = hs - as_
            if diff == 0:
                if leaders_seen:
                    tie_after_lead = True
                prev_leader = None
                leader_since_elapsed = None
                continue
            leader = 'home' if diff > 0 else 'away'
            margin = abs(diff)
            leaders_seen.add(leader)
            peak_lead[leader] = max(peak_lead[leader], margin)
            if leader != prev_leader:
                leader_since_elapsed = elapsed
                prev_leader = leader
            lead_age = elapsed - (leader_since_elapsed if leader_since_elapsed is not None else elapsed)
            wire = 1 if (len(leaders_seen) == 1 and not tie_after_lead) else 0
            noshrink = 1 if margin >= peak_lead[leader] else 0
            age120 = 1 if lead_age >= 120 else 0
            age300 = 1 if lead_age >= 300 else 0
            win = 1 if leader == g['winner'] else 0
            if pnum <= 4:
                if pnum == 1:
                    pbin = 'P1'
                elif pnum == 2:
                    pbin = 'P2'
                elif pnum == 3:
                    pbin = 'P3'
                else:
                    pbin = 'P4'
            else:
                pbin = 'OT'
            rows.append(dict(
                event=eid, date=g['date'], is_holdout=1 if g['date'] >= HOLDOUT_START else 0,
                period=pnum, period_bin=pbin, ot=ot, clock_sec=csec,
                rem_game=rem_game, elapsed=elapsed, margin=margin,
                leader_home=1 if leader == 'home' else 0, leader=leader,
                home_score=hs, away_score=as_, total_score=hs + as_,
                wire=wire, noshrink=noshrink, age120=age120, age300=age300,
                win=win, final_margin=g['final_margin'], final_winner=g['winner']))
            n_states += 1
        if n_states:
            game_meta[eid] = dict(event=eid, date=g['date'], holdout=1 if g['date'] >= HOLDOUT_START else 0,
                                  home_abbr=g['home_abbr'], away_abbr=g['away_abbr'],
                                  home_score=g['home_score'], away_score=g['away_score'],
                                  winner=g['winner'], n_states=n_states)
    return rows, game_meta


MARGINS = [1, 2, 3, 4, 5, 7, 8, 10, 11, 14, 15, 17, 18, 21, 24, 28, 35]
MARGINS10 = [1, 3, 7, 10, 14, 17, 21, 24, 28, 35]
REM_CAPS = [30, 60, 120, 180, 300, 480, 600, 900]
PERIOD_BINS = ['P1', 'P2', 'P3', 'P4', 'H2', 'OT']
CLOCK_CAPS = [60, 120, 300]
TRAJS = [('wire', 'wire'), ('noshrink', 'noshrink'), ('age120', 'age120')]


def make_variants(rows):
    """Define the finite NEW variant family (no prior NCAAF live-state grid exists)."""
    variants = []

    def add(name, family, pred):
        variants.append((name, family, pred))

    # Family A: margin x game-remaining-time (any period incl. OT at rem=0)
    for M in MARGINS10:
        for T in REM_CAPS:
            add(f'rem|m>={M}|rem<={T}', 'rem', lambda r, M=M, T=T: r['margin'] >= M and r['rem_game'] <= T)
    # Family B: margin x rem x period_bin
    for M in MARGINS10:
        for T in REM_CAPS:
            for P in PERIOD_BINS:
                if P == 'H2':
                    pf = lambda r, P=P: r['period'] >= 3
                elif P == 'OT':
                    pf = lambda r, P=P: r['period'] >= 5
                else:
                    pf = lambda r, P=P: r['period_bin'] == P
                add(f'rem_period|{P}|m>={M}|rem<={T}', 'rem_period',
                    lambda r, M=M, T=T, pf=pf: pf(r) and r['margin'] >= M and r['rem_game'] <= T)
    # Family C: margin x quarter-clock x period_bin
    for M in MARGINS10:
        for C in CLOCK_CAPS:
            for P in PERIOD_BINS:
                if P == 'H2':
                    pf = lambda r, P=P: r['period'] >= 3
                elif P == 'OT':
                    pf = lambda r, P=P: r['period'] >= 5
                else:
                    pf = lambda r, P=P: r['period_bin'] == P
                add(f'clock_period|{P}|m>={M}|clock<={C}', 'clock_period',
                    lambda r, M=M, C=C, pf=pf: pf(r) and r['margin'] >= M and r['clock_sec'] <= C)
    # Family D: margin x rem x trajectory (wire / noshrink / age120)
    for tname, tkey in TRAJS:
        for M in MARGINS10:
            for T in REM_CAPS:
                add(f'rem_traj|{tname}|m>={M}|rem<={T}', 'rem_traj',
                    lambda r, M=M, T=T, tkey=tkey: r['margin'] >= M and r['rem_game'] <= T and r[tkey] == 1)
    # Family E: exact margin x short time caps (sanity/exact-margin check)
    for m in range(1, 29):
        for T in [120, 300]:
            add(f'exact_rem|m=={m}|rem<={T}', 'exact_rem',
                lambda r, m=m, T=T: r['margin'] == m and r['rem_game'] <= T)
    # Named trajectory combos (wire + noshrink late)
    for M in [3, 7, 10, 14, 17, 21]:
        for T in [120, 300, 600]:
            add(f'combo|wire+noshrink|m>={M}|rem<={T}', 'combo',
                lambda r, M=M, T=T: r['margin'] >= M and r['rem_game'] <= T and r['wire'] == 1 and r['noshrink'] == 1)
    return variants


def binom_tail(k, n, p0):
    """One-sided exact P(X >= k | n, p0)."""
    if n <= 0:
        return 1.0
    if k <= 0:
        return 1.0
    if k > n:
        return 0.0
    # use logs for numerical stability
    logp = math.log(p0) if p0 > 0 else float('-inf')
    logq = math.log(1 - p0) if p0 < 1 else float('-inf')
    terms = []
    logfact_n = math.lgamma(n + 1)
    for i in range(k, n + 1):
        logc = logfact_n - math.lgamma(i + 1) - math.lgamma(n - i + 1)
        terms.append(logc + i * logp + (n - i) * logq)
    mx = max(terms)
    return min(1.0, sum(math.exp(t - mx) for t in terms) * math.exp(mx))


def evaluate_variant(pred, rows):
    """Return state-level and game-first-entry metrics for a rule."""
    state_n = 0
    state_hits = 0
    first = {}
    for r in rows:
        if pred(r):
            state_n += 1
            state_hits += r['win']
            ev = r['event']
            if ev not in first:
                first[ev] = r['win']
    games_n = len(first)
    game_hits = sum(first.values())
    return state_n, state_hits, games_n, game_hits, first


def bh_qvalues(pvals):
    """Benjamini-Hochberg q-values for list of (index, p)."""
    items = [(i, p) for i, p in pvals if p is not None and not math.isnan(p)]
    items.sort(key=lambda x: x[1])
    m = len(items)
    q = {}
    prev = 1.0
    for rank in range(m, 0, -1):
        i, p = items[rank - 1]
        val = p * m / rank
        prev = min(prev, val)
        q[i] = min(1.0, prev)
    return q


def summarize_metrics(rows):
    """Compute discovery/holdout stats for one variant."""
    disc = [r for r in rows if r['is_holdout'] == 0]
    hold = [r for r in rows if r['is_holdout'] == 1]
    return disc, hold


def fold_stability(first_disc, game_dates, n_folds=3):
    """Split discovery games chronologically; return (folds_with_n_ge_5_hit_ge_.95, valid_folds, details)."""
    games = sorted(game_dates.keys(), key=lambda e: (game_dates[e], e))
    if not games:
        return 0, 0, []
    # equal game-count folds
    n = len(games)
    bounds = [int(round(i * n / n_folds)) for i in range(n_folds + 1)]
    details = []
    passed = 0
    valid = 0
    for fi in range(n_folds):
        subset = set(games[bounds[fi]:bounds[fi + 1]])
        gset = [e for e in first_disc if e in subset]
        if len(gset) >= 5:
            valid += 1
            hits = sum(first_disc[e] for e in gset)
            hr = hits / len(gset)
            if hr >= P0:
                passed += 1
            details.append(dict(fold=fi + 1, n_games=len(gset), hits=hits, hit=round(hr, 6)))
        else:
            details.append(dict(fold=fi + 1, n_games=len(gset), hits=sum(first_disc[e] for e in gset) if gset else 0,
                                hit=round(sum(first_disc[e] for e in gset) / len(gset), 6) if gset else None,
                                skipped='n<5'))
    return passed, valid, details


def run():
    t0 = time.time()
    games = load_games()
    rows, game_meta = build_states(games)
    disc_rows = [r for r in rows if r['is_holdout'] == 0]
    hold_rows = [r for r in rows if r['is_holdout'] == 1]
    disc_games = sorted(e for e, m in game_meta.items() if m['holdout'] == 0)
    hold_games = sorted(e for e, m in game_meta.items() if m['holdout'] == 1)
    game_dates = {e: game_meta[e]['date'] for e in disc_games}
    print(f'games_with_plays={len(game_meta)} discovery={len(disc_games)} holdout={len(hold_games)} '
          f'states={len(rows)} disc_states={len(disc_rows)} hold_states={len(hold_rows)} '
          f'disc_dates={len(set(game_dates.values()))} hold_dates={len(set(game_meta[e]["date"] for e in hold_games))}')

    variants = make_variants(rows)
    print('variants_defined=', len(variants))
    ledger = []
    for idx, (name, family, pred) in enumerate(variants):
        sn, sh, gn, gh, first = evaluate_variant(pred, disc_rows)
        # holdout evaluation is DELAYED until freeze; do not compute here
        if gn > 0:
            hit_state = sh / sn if sn else None
            hit_game = gh / gn
            p95 = binom_tail(gh, gn, P0) if gn > 0 else 1.0
            p97 = binom_tail(gh, gn, P97) if gn > 0 else 1.0
            f_pass, f_valid, f_details = fold_stability(first, game_dates)
        else:
            hit_state = None
            hit_game = None
            p95 = p97 = None
            f_pass = f_valid = 0
            f_details = []
        ledger.append(dict(idx=idx, name=name, family=family, state_n=sn, state_hits=sh,
                           state_hit=hit_state, games_n=gn, game_hits=gh, game_hit=hit_game,
                           p95=p95, p97=p97, fold_pass=f_pass, fold_valid=f_valid,
                           fold_details=f_details, first_map=first))

    # BH and Bonferroni across non-empty variants with p95
    pvals = [(i, ledger[i]['p95']) for i in range(len(ledger)) if ledger[i]['p95'] is not None]
    qmap = bh_qvalues(pvals)
    m_valid = len(pvals)
    alpha = 0.05
    for i, rec in enumerate(ledger):
        rec['q95'] = qmap.get(i)
        rec['bonf_pass'] = bool(rec['p95'] is not None and rec['p95'] <= alpha / max(1, m_valid))
        rec['bh_pass'] = bool(rec['q95'] is not None and rec['q95'] <= 0.10)
        rec['discovery_candidate'] = bool(
            rec['state_n'] >= 20 and rec['games_n'] >= 10 and rec['state_hit'] is not None
            and rec['state_hit'] >= P97 and rec['game_hit'] is not None and rec['game_hit'] >= P97
            and rec['bh_pass'] and rec['fold_valid'] >= 1 and rec['fold_pass'] == rec['fold_valid'])

    # FROZEN selection based ONLY on discovery criteria
    frozen = [rec for rec in ledger if rec['discovery_candidate']]
    frozen.sort(key=lambda r: (-r['state_hit'], -r['games_n'], -r['state_n'], r['p95']))
    # Always freeze up to 60 representative candidates + keep all in ledger.
    frozen_out = []
    for rec in frozen[:80]:
        frozen_out.append({k: v for k, v in rec.items() if k not in ('first_map', 'fold_details')})
    frozen_payload = {
        'study': 'GB200-037 E_live_state NCAAF',
        'created_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'holdout_start': HOLDOUT_START,
        'selection_uses_holdout': False,
        'criteria': {
            'state_n_min': 20, 'games_n_min': 10, 'state_hit_min': P97,
            'game_first_entry_hit_min': P97, 'bh_q_max': 0.10, 'folds_all_ge_p0': P0,
        },
        'frozen_count': len(frozen),
        'frozen_rules': frozen_out,
    }
    frozen_path = os.path.join(WORK, 'frozen_rules_037.json')
    with open(frozen_path, 'w') as f:
        json.dump(frozen_payload, f, indent=1)
    frozen_sha = hashlib.sha256(json.dumps(frozen_payload, sort_keys=True).encode()).hexdigest()
    print(f'frozen_candidates={len(frozen)} frozen_sha={frozen_sha[:16]}')

    # Score ALL frozen rules ONCE on holdout
    holdout_results = []
    # map pred by name/index
    name_to_idx = {rec['name']: rec['idx'] for rec in ledger}
    for rec in frozen:
        pred = variants[rec['idx']][2]
        sn, sh, gn, gh, first = evaluate_variant(pred, hold_rows)
        state_hit = sh / sn if sn else None
        game_hit = gh / gn if gn else None
        if gn == 0:
            verdict = 'INCONCLUSIVE'
            reason = 'no holdout states'
        elif gn < 10:
            if game_hit is not None and game_hit < 0.90:
                verdict = 'NOT CONFIRMED'
                reason = 'holdout games<10 and game-first-entry hit<90%'
            else:
                verdict = 'INCONCLUSIVE'
                reason = 'holdout games<10 (cannot confirm 97% with small n)'
        else:
            if state_hit is not None and state_hit >= P97 and game_hit is not None and game_hit >= P97:
                verdict = 'CONFIRMED'
                reason = 'holdout games>=10 and both state and game-first-entry hit>=97%'
            else:
                verdict = 'NOT CONFIRMED'
                reason = 'holdout games>=10 and hit<97%'
        holdout_results.append(dict(
            idx=rec['idx'], name=rec['name'], family=rec['family'],
            discovery_state_n=rec['state_n'], discovery_state_hit=rec['state_hit'],
            discovery_games_n=rec['games_n'], discovery_game_hit=rec['game_hit'],
            discovery_p95=rec['p95'], discovery_q95=rec['q95'],
            discovery_bonf_pass=rec['bonf_pass'],
            discovery_fold_pass=rec['fold_pass'], discovery_fold_valid=rec['fold_valid'],
            holdout_state_n=sn, holdout_state_hits=sh, holdout_state_hit=state_hit,
            holdout_games_n=gn, holdout_game_hits=gh, holdout_game_hit=game_hit,
            holdout_events=sorted(first.keys()),
            verdict=verdict, reason=reason))

    # Candidate summary table: top discovery candidates (all verified frozen) plus
    # representative high-hit cells and trajectory variants.
    # Also record best non-candidate AVOID? We focus on 97%+ target.
    ledger_csv = os.path.join(WORK, 'ledger_037_ncaaf_live_state.csv')
    with open(ledger_csv, 'w') as f:
        cols = ['idx', 'name', 'family', 'state_n', 'state_hits', 'state_hit', 'games_n', 'game_hits',
                'game_hit', 'p95', 'p97', 'q95', 'bh_pass', 'bonf_pass', 'fold_pass', 'fold_valid',
                'discovery_candidate']
        f.write(','.join(cols) + '\n')
        for rec in ledger:
            def fmt(v):
                if v is None:
                    return ''
                if isinstance(v, float):
                    return f'{v:.6g}'
                return str(v)
            f.write(','.join(fmt(rec.get(c)) for c in cols) + '\n')

    holdout_csv = os.path.join(WORK, 'holdout_results_037_ncaaf_live_state.csv')
    with open(holdout_csv, 'w') as f:
        if holdout_results:
            cols = list(holdout_results[0].keys())
            f.write(','.join(cols) + '\n')
            for r in holdout_results:
                vals = []
                for c in cols:
                    v = r.get(c)
                    if isinstance(v, list):
                        v = ';'.join(v)
                    elif isinstance(v, float):
                        v = f'{v:.6g}'
                    vals.append(str(v))
                f.write(','.join(vals) + '\n')

    # Empirical frontier table: discovery game-first-entry hit by margin x rem caps (all periods)
    frontier = []
    for M in MARGINS:
        for T in [0, 30, 60, 120, 180, 300, 480, 600, 900]:
            if T == 0:
                pred = lambda r, M=M: r['margin'] >= M and r['period'] >= 5
                label = f'm>={M}|OT'
            else:
                pred = lambda r, M=M, T=T: r['margin'] >= M and r['rem_game'] <= T
                label = f'm>={M}|rem<={T}'
            sn, sh, gn, gh, first = evaluate_variant(pred, disc_rows)
            hsn, hsh, hgn, hgh, hfirst = evaluate_variant(pred, hold_rows)
            frontier.append(dict(rule=label, margin_min=M, rem_cap=T if T else -1,
                                 disc_state_n=sn, disc_state_hit=round(sh / sn, 6) if sn else None,
                                 disc_games_n=gn, disc_game_hit=round(gh / gn, 6) if gn else None,
                                 hold_state_n=hsn, hold_state_hit=round(hsh / hsn, 6) if hsn else None,
                                 hold_games_n=hgn, hold_game_hit=round(hgh / hgn, 6) if hgn else None))
    frontier_csv = os.path.join(WORK, 'frontier_037_ncaaf_live_state.csv')
    with open(frontier_csv, 'w') as f:
        cols = list(frontier[0].keys())
        f.write(','.join(cols) + '\n')
        for r in frontier:
            f.write(','.join('' if r[c] is None else str(r[c]) for c in cols) + '\n')

    # Coverage / live price audit from derived inputs (read-only)
    audit = {}
    try:
        import pandas as pd
        kr = pd.read_csv(os.path.join(ROOT, 'research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz'))
        kcf = kr[kr['sport'].astype(str).str.upper() == 'NCAAF']
        audit['kalshi_ncaaf_legs'] = int(len(kcf))
        audit['kalshi_ncaaf_dates'] = int(kcf['date'].nunique())
        audit['kalshi_ncaaf_date_min'] = str(kcf['date'].min())
        audit['kalshi_ncaaf_date_max'] = str(kcf['date'].max())
        audit['kalshi_ncaaf_quote_min_min'] = float(kcf['quote_minutes_before_start'].min())
        audit['kalshi_ncaaf_live_field'] = 'none (pregame quote_minutes_before_start only)'
        rd = pd.read_parquet(os.path.join(ROOT, 'research/gb200_zero_miss/inputs/real_distinct_legs.parquet'))
        cfb = rd[rd['sport'].astype(str).str.lower() == 'cfb']
        audit['real_cfb_legs'] = int(len(cfb))
        audit['real_cfb_live_counts'] = {str(k): int(v) for k, v in cfb['live'].fillna('NaN').value_counts().items()}
        audit['real_cfb_holdout'] = int(cfb['is_holdout'].sum())
        audit['real_cfb_dates'] = int(cfb['placed_date'].nunique())
        # live_states extract league counts (no ncaaf)
        league_counts = Counter()
        with open(os.path.join(ROOT, 'research/gb200_zero_miss/inputs/live_states_preholdout.jsonl')) as fh:
            for line in fh:
                d = json.loads(line)
                league_counts[d.get('league')] += 1
        audit['live_states_extract_counts'] = dict(league_counts)
        audit['live_states_extract_ncaaf'] = int(league_counts.get('ncaaf', 0))
        # real_legs_preholdout cfb live counts (stream)
        rl_cfb = 0
        rl_cfb_live = 0
        with open(os.path.join(ROOT, 'research/gb200_zero_miss/inputs/real_legs_preholdout.jsonl')) as fh:
            for line in fh:
                d = json.loads(line)
                sp = str(d.get('sport') or d.get('league') or '').lower()
                if sp in ('cfb', 'ncaaf'):
                    rl_cfb += 1
                    if d.get('live') is True:
                        rl_cfb_live += 1
        audit['real_legs_cfb_rows'] = rl_cfb
        audit['real_legs_cfb_live_rows'] = rl_cfb_live
    except Exception as e:
        audit['audit_error'] = str(e)

    # Summary counts
    fam_break = Counter(rec['family'] for rec in ledger)
    n_nonempty = sum(1 for rec in ledger if rec['games_n'] > 0)
    n_bh = sum(1 for rec in ledger if rec['bh_pass'])
    n_bonf = sum(1 for rec in ledger if rec['bonf_pass'])
    n_97 = sum(1 for rec in ledger if rec['state_hit'] is not None and rec['state_hit'] >= P97)
    n_cand = len(frozen)
    verdicts = Counter(r['verdict'] for r in holdout_results)
    # top candidates by discovery (frozen order)
    top = frozen_out[:25]
    # holdout lookup
    hmap = {r['name']: r for r in holdout_results}
    summary = {
        'study': 'GB200-037 E_live_state NCAAF',
        'generated_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'runtime_sec': round(time.time() - t0, 2),
        'universe': {
            'completed_games_total': len(games),
            'games_with_pbp': len(game_meta),
            'discovery_games': len(disc_games),
            'holdout_games': len(hold_games),
            'discovery_dates': len(set(game_dates.values())),
            'holdout_dates': sorted(set(game_meta[e]['date'] for e in hold_games)),
            'discovery_date_min': min(game_dates.values()) if game_dates else None,
            'discovery_date_max': max(game_dates.values()) if game_dates else None,
            'total_states': len(rows),
            'discovery_states': len(disc_rows),
            'holdout_states': len(hold_rows),
            'holdout_events': hold_games,
            'games_per_date_discovery': dict(sorted(Counter(game_dates.values()).items())),
        },
        'audit_live_prices': audit,
        'variants': {
            'total_tested_specs': len(ledger),
            'nonempty_variants': n_nonempty,
            'families': dict(fam_break),
            'state_hit_ge_97_count': n_97,
            'bh_q10_pass': n_bh,
            'bonferroni_pass': n_bonf,
            'discovery_candidates_frozen': n_cand,
            'frozen_sha256': frozen_sha,
        },
        'holdout_verdicts': dict(verdicts),
        'top_candidates': [{k: (round(v, 6) if isinstance(v, float) else v) for k, v in rec.items()}
                           for rec in top],
        'top_candidates_holdout': [hmap.get(rec['name']) for rec in top],
        'frozen_candidates': holdout_results,
        'frontier': frontier,
        'notes': [
            'Discovery = games dated before 2026-12-28; holdout = 5 completed games on 2026-12-28..29.',
            'State-level rows are play-by-play snapshots; inference uses one row per game (first state entering rule).',
            'p95/p97 are one-sided exact binomial tests on game-first-entry hits vs 0.95/0.97.',
            'No NCAAF live price series exists in the derived inputs; live-price comparison is not possible.',
        ],
    }
    summary_path = os.path.join(WORK, 'summary_037_ncaaf_live_state.json')
    with open(summary_path, 'w') as f:
        json.dump(summary, f, indent=1)
    print('summary_written', summary_path)
    print('verdicts', dict(verdicts))
    print('top10:')
    for rec, h in zip(top[:10], summary['top_candidates_holdout'][:10]):
        print(rec['name'], 'disc', rec['state_n'], rec['games_n'], round(rec['state_hit'], 4),
              round(rec['game_hit'], 4), 'q', round(rec['q95'], 4), 'hold',
              h['holdout_state_n'], h['holdout_games_n'],
              None if h['holdout_state_hit'] is None else round(h['holdout_state_hit'], 4),
              h['verdict'])
    print('audit', json.dumps(audit)[:800])
    print('runtime_sec', summary['runtime_sec'])


if __name__ == '__main__':
    run()
