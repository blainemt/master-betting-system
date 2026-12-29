#!/usr/bin/env python3
"""Pregame snapshot logger (paper only) for one NBA slate date. Safe to run at T-90 / T-60 / T-30 / T-5 or on demand.

Each run appends (idempotently, keyed by 5-minute capture slot) to forward_logger/logs/<date>/:
  injuries.jsonl   every listed player's status per source (official NBA PDF, ESPN, RotoWire, NBA.com inactives)
  lineups.jsonl    per player-game starter flags (NBA.com daily lineups first, RotoWire fallback)
  lines.jsonl      main spread/total per game (ESPN odds if present; Kalshi spread/total ladder implied 50% line)
  ladder.jsonl     EVERY open Kalshi NBA player-prop strike, YES and NO, with raw/cal model p, bid/ask, paper flags,
                   no-lookahead hist_miss_rate and conditional "if Q/DTD teammate out" probabilities
  cond_proj.jsonl  per (Q/DTD teammate, player, market) conditional mean if the teammate sits
  ../runs.jsonl    one row per run (counts, errors, DB-guard audit)

Usage:
  python3 log_pregame.py                       # today's PT slate, untipped games only
  python3 log_pregame.py --date 2026-12-17
  python3 log_pregame.py --date 2026-12-17 --max-minutes-to-tip 100    # only games tipping within 100 min
  python3 log_pregame.py --date 2026-12-16 --dry-run --include-started  # verification against a played slate -> dryrun/
"""
import argparse, collections, itertools, json, re, sys, traceback
from datetime import timedelta
from pathlib import Path
import fl_common as C
import sources as SRC
import history as H

sys.path.insert(0, str(C.ROOT))
from engine.alt_ladder import cal_prob, load_params        # read-only: pure functions + data/engine/alt_ladder_v1.json
from models.serve_cap import serve_p_or_none               # read-only: pure function

RHO = 0.5                       # report 2026-12-16 primary setting (fixed, unfitted)
QSTAT_PRIOR = {'QUESTIONABLE': 0.50, 'DTD': 0.70, 'DOUBTFUL': 0.20, 'PROBABLE': 0.90}   # evaluate.py QSTAT (+PROBABLE prior, new)
PRIOR_N = 10.0
MATERIAL_MIN = 15.0
COND_METHOD = 'share_redistribution_rho0.5_v1(proxy: archived pregame PMF mean-scaled by 1+rho*share; NOT a model rerun)'
SRC_RANK = {'nba_official_pdf': 0, 'nba_com_inactive': 1, 'rotowire': 2, 'espn': 3}


def latest_pred(date, now):
    best = None
    for p in sorted(C.PRED_DIR.glob(f'nba_{date}*.json')):
        if 'provenance' in p.name or not re.fullmatch(rf'nba_{date}(_\d{{4}})?\.json', p.name): continue
        with open(p) as fh: head = fh.read(600)
        m = re.search(r'"generated":\s*"([^"]+)"', head)
        if not m: continue
        g = C.parse_ts(m.group(1))
        if g <= now and (best is None or g > best[0]): best = (g, p)
    if not best: return None, None, {}
    d = json.load(open(best[1]))
    return best[1].name, C.iso(best[0]), d


def find_player_code(players, event_id, who):
    """Kalshi code TEAM + first initial + surname [+pos][+jersey] (blowout_mixture/common.find_player)."""
    cands = [(k, p) for k, p in players.items() if str(p.get('event_id')) == str(event_id)]
    code = re.sub(r'\d+$', '', who).lower(); hits = []
    for k, p in cands:
        nm = (p.get('display') or k).split()
        if len(nm) < 2: continue
        key = C.norm(nm[0])[:1] + C.norm(' '.join(nm[1:]))
        for tl in (2, 3, 4):
            rest = code[tl:]
            if rest == key or (rest.startswith(key) and rest[len(key):] in ('pg', 'sg', 'sf', 'pf', 'c', 'g', 'f')):
                hits.append((k, p)); break
    return hits[0] if len(hits) == 1 else None


def price_band(a):
    if a is None or not (0 < a < 1): return 'no_quote'
    if 0.40 <= a <= 0.60: return 'mid_40_60'
    if 0.70 <= a < 0.85: return 'alt_70_85'
    if 0.85 <= a < 0.95: return 'alt_85_95'
    if a >= 0.95: return 'alt_95_plus'
    return 'other'


def load_play_rates(root, before_date):
    """Walk-forward empirical play rates by status from graded injury logs strictly before this date."""
    cnt = collections.defaultdict(lambda: [0, 0])
    for p in sorted(Path(root).glob('*/graded_injuries.jsonl')):
        if p.parent.name >= before_date or p.parent.name < C.FORWARD_START: continue
        for r in C.read_jsonl(p):
            # one row per player-game: the consensus (highest-priority source) status of the last pre-tip capture
            if not r.get('is_consensus_latest') or r.get('played') is None or r.get('status') not in QSTAT_PRIOR: continue
            cnt[r['status']][0] += int(bool(r['played'])); cnt[r['status']][1] += 1
    return {s: dict(rate=(QSTAT_PRIOR[s] * PRIOR_N + cnt[s][0]) / (PRIOR_N + cnt[s][1]), n=cnt[s][1]) for s in QSTAT_PRIOR}


def paper_flags(side, ask, cp, mp, k, mk, f):
    """Paper forward-test flags for one leg (definitions verified against /workspace/lowalt_yes; see PREREG.md).
    f = history.feats(...) computed strictly from games before the slate date."""
    quoted = ask is not None and 0 < ask < 1
    hm, hn = f['hist_miss_rate'], f['hist_n']
    enough = hm is not None and hn >= H.MIN_N
    low_alt_yes = side == 'yes' and quoted and ask >= 0.85
    return dict(
        is_lowalt_yes_thr=side == 'yes' and k <= H.LOWALT_THR[mk], is_highalt_no_thr=side == 'no' and k >= H.HIGHALT_THR[mk],
        is_low_alt_yes=low_alt_yes,
        flag_drop_lowalt_yes_miss15=bool(low_alt_yes and enough and hm >= 0.15),            # oos2/oos3 'drop emp_fail>=0.15'
        cal_p_blend40=None if cp is None else (round(0.6 * cp + 0.4 * (1 - hm), 4) if enough else round(cp, 4)),   # oos3 bl(), fit.json W=0.4
        blend40_used_hist=bool(enough and cp is not None),
        model_below_ask=None if (cp is None or not quoted) else cp < ask,                     # oos2 'drop cal_p<ask'
        raw_below_ask=None if (mp is None or not quoted) else mp < ask,                       # oos2 'drop model_p<ask' (served raw)
        flag_trap_miss_gt15=bool(enough and hm > 0.15),                                        # multi_season analyze 'prior_miss>15%'
        edge_cal=None if (cp is None or not quoted) else round(cp - ask - C.kalshi_fee(ask), 4),
        edge_raw=None if (mp is None or not quoted) else round(mp - ask, 4))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default=None); ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--include-started', action='store_true', help='also log games already tipped (rows tagged post_tip_capture; dry-run only)')
    ap.add_argument('--max-minutes-to-tip', type=float, default=None)
    ap.add_argument('--skip', default='', help='comma list of streams to skip: injuries,lineups,lines,ladder')
    a = ap.parse_args(argv)
    now = C.now_pt(); date = a.date or now.date().isoformat(); skip = set(filter(None, a.skip.split(',')))
    if a.include_started and not a.dry_run:
        ap.error('--include-started is only allowed with --dry-run (post-tip captures must never enter the forward logs)')
    root = C.out_root(a.dry_run); ddir = root / date
    slot = C.slot5(now); cap = C.iso(now)
    errors, counts = [], collections.Counter()

    games_all = SRC.games_for_date(date)
    games = {}
    for eid, g in games_all.items():
        mtt = (g['tip'] - now).total_seconds() / 60
        g['mtt'] = round(mtt, 1); g['checkpoint'] = C.checkpoint_label(mtt)
        pre = g['state'] == 'pre' and mtt > 0
        if not pre and not a.include_started: continue
        if a.max_minutes_to_tip is not None and mtt > a.max_minutes_to_tip: continue
        g['post_tip_capture'] = not pre
        games[eid] = g
    by_team = {}
    for g in games.values(): by_team[g['away']] = g; by_team[g['home']] = g
    base = lambda g: dict(date=date, event_id=g['event_id'], game=f"{g['away']}@{g['home']}", tip_pt=C.iso(g['tip']), captured_at_pt=cap,
                          minutes_to_tip=g['mtt'], checkpoint=g['checkpoint'], snap_slot=slot, post_tip_capture=g['post_tip_capture'])
    pred_file, pred_gen, PF = latest_pred(date, now)
    P = PF.get('players', {}) if PF else {}
    pidx = {}
    for k, v in P.items(): pidx[(C.canon(v.get('team')), C.norm(v.get('display') or k))] = (k, v)

    # ---------------- injuries
    status_of = {}   # (team, norm) -> (rank, status, source)
    inj_rows = []
    if 'injuries' not in skip and games:
        team_names = {}
        for g in games_all.values():
            team_names[g['away_name']] = g['away']; team_names[g['home_name']] = g['home']
        def add_inj(team, player, status, status_raw, source, extra):
            g = by_team.get(C.canon(team))
            if not g or not player or not status: return
            pr = pidx.get((g['home'] if C.canon(team) == g['home'] else g['away'], C.norm(player)))
            row = dict(base(g), team=C.canon(team), player=player, player_norm=C.norm(player), athlete_id=pr[1].get('athlete_id') if pr else None,
                       status=status, status_raw=status_raw, source=source, projected_minutes=pr[1].get('projected_minutes') if pr else None, **extra)
            inj_rows.append(row)
            k = (row['team'], row['player_norm']); r = SRC_RANK[source]
            if k not in status_of or r < status_of[k][0]: status_of[k] = (r, status, source)
        try:
            meta, rows = SRC.official_injuries(now, team_names, C.HERE / 'cache' / 'injury_pdf')
            for r in rows:
                if r['game_date'] and r['game_date'] != date: continue
                add_inj(r['team_abbr'], r['player'], r['status'], r['status_raw'], 'nba_official_pdf',
                        dict(source_stamp=meta['report_stamp_et'] if meta else None, source_url=meta['url'] if meta else None))
            counts['official_pdf_rows_all_dates'] = len(rows)
        except Exception as e: errors.append(f'official_pdf: {e!r}')
        try:
            for r in SRC.espn_injuries():
                team = r['team_abbr'] or team_names.get(r['team_name'])
                add_inj(team, r['player'], r['status'], r['status_raw'], 'espn', dict(source_stamp=r['source_updated'], detail=r['detail']))
        except Exception as e: errors.append(f'espn_injuries: {e!r}')
    # ---------------- lineups (also feeds rotowire injury tags + NBA.com inactives)
    lu_rows = []
    nba, rw = [], []
    if games and ('lineups' not in skip or 'injuries' not in skip):
        try: nba = SRC.nba_lineups(date)
        except Exception as e: errors.append(f'nba_lineups: {e!r}')
        try: rw = SRC.rotowire_lineups(date, now.date().isoformat())
        except Exception as e: errors.append(f'rotowire: {e!r}')
    if 'injuries' not in skip:
        for r in nba:
            if (r['roster_status'] or '').lower() == 'inactive':
                add_inj(r['team_abbr'], r['player'], 'OUT', 'Inactive', 'nba_com_inactive', dict(source_stamp=r['source_ts']))
        for away, home, sides in rw:
            for side, team in (('away', away), ('home', home)):
                for n, tag in (sides.get(side) or {}).get('injuries', []):
                    add_inj(team, n, SRC.norm_status(tag), tag, 'rotowire', dict(source_stamp=None))
        counts['injuries'], _ = C.append_unique(ddir / 'injuries.jsonl', inj_rows, key=lambda r: (r['source'], r['team'], r['player_norm'], r['snap_slot']))
    starter_of = {}
    if 'lineups' not in skip and games:
        nba_by = collections.defaultdict(dict)
        for r in nba: nba_by[r['team_abbr']][C.norm(r['player'])] = r
        rw_by = {}
        for away, home, sides in rw:
            for side, team in (('away', away), ('home', home)):
                s = sides.get(side)
                if s and team in by_team: rw_by[team] = dict(status=s['status'], starters={C.norm(n) for _, n in s['starters']}, names=[n for _, n in s['starters']])
        for g in games.values():
            for team in (g['away'], g['home']):
                roster = {C.norm(v.get('display') or k): v.get('display') or k for k, v in P.items() if str(v.get('event_id')) == g['event_id'] and C.canon(v.get('team')) == team}
                for n, r in nba_by.get(team, {}).items(): roster.setdefault(n, r['player'])
                for n in (rw_by.get(team) or {}).get('names', []): roster.setdefault(C.norm(n), n)
                team_nba = nba_by.get(team); team_rw = rw_by.get(team)
                for n, disp in roster.items():
                    nr = (team_nba or {}).get(n); rs = None
                    rw_st = None if not team_rw else (n in team_rw['starters'])
                    if team_nba and any(x['is_starter'] for x in team_nba.values()):
                        is_st = bool(nr and nr['is_starter']); lst = (nr or next(iter(team_nba.values())))['lineup_status']
                        src = 'nba.com_daily_lineups'
                    elif team_rw and team_rw['starters']:
                        is_st = bool(rw_st); lst = team_rw['status']; src = 'rotowire'
                    else:
                        is_st = None; lst = None; src = None
                    status = None if is_st is None else (('confirmed' if lst == 'confirmed' else 'expected') if is_st else 'bench')
                    pr = pidx.get((team, n))
                    row = dict(base(g), team=team, player=disp, player_norm=n, athlete_id=pr[1].get('athlete_id') if pr else None,
                               is_starter=is_st, starter_status=status, starter_source=src,
                               nba_is_starter=None if not team_nba else bool(nr and nr['is_starter']), nba_lineup_status=(nr or {}).get('lineup_status'),
                               nba_roster_status=(nr or {}).get('roster_status'), nba_source_ts=(nr or {}).get('source_ts'),
                               rw_is_starter=rw_st, rw_lineup_status=(team_rw or {}).get('status'),
                               projected_minutes=pr[1].get('projected_minutes') if pr else None)
                    lu_rows.append(row); starter_of[(team, n)] = (is_st, status)
        counts['lineups'], _ = C.append_unique(ddir / 'lineups.jsonl', lu_rows, key=lambda r: (r['event_id'], r['team'], r['player_norm'], r['snap_slot']))
    # ---------------- lines
    kal_line = collections.defaultdict(list)
    if 'lines' not in skip and games:
        ln_rows = []
        for ser in SRC.LINE_SERIES:
            try:
                ms = SRC.kalshi_markets(series=ser, status='open') if not a.include_started else \
                     [m for g in games.values() for m in _event_markets(ser, g)]
                gk = SRC.game_key_map(games_all)
                for m in ms:
                    parts = m['event_ticker'].split('-')
                    if len(parts) < 2: continue
                    eid = gk.get((parts[1][:7], parts[1][7:]))
                    if eid in games: kal_line[eid].append(m)
            except Exception as e: errors.append(f'{ser}: {e!r}')
        for eid, g in games.items():
            if g.get('espn_odds') and (g['espn_odds'].get('spread') is not None or g['espn_odds'].get('over_under') is not None):
                o = g['espn_odds']
                ln_rows.append(dict(base(g), source='espn_scoreboard_odds:' + str(o.get('provider')), home_spread=o.get('spread'), total=o.get('over_under'),
                                    details=o.get('details'), is_closing_t5=0 <= g['mtt'] <= 15))
            if kal_line.get(eid):
                k = SRC.kalshi_main_lines(kal_line[eid], g)
                ln_rows.append(dict(base(g), source='kalshi_ladder_implied_50pct', **k, is_closing_t5=0 <= g['mtt'] <= 15))
        counts['lines'], _ = C.append_unique(ddir / 'lines.jsonl', ln_rows, key=lambda r: (r['event_id'], r['source'], r['snap_slot']))
    # ---------------- ladder + conditional projections
    hist = H.History() if ('ladder' not in skip and games) else None
    if 'ladder' not in skip and games:
        Pcal = load_params()
        rates = load_play_rates(root if not a.dry_run else C.out_root(False), date)
        gk = SRC.game_key_map(games_all)
        mates_of = {}
        cond_rows = []
        def status_for(team, name, prow):
            s = status_of.get((team, C.norm(name)))
            if s: return s[1], s[2]
            st = (prow or {}).get('injury_status')
            return (SRC.norm_status(st) if st and st != 'Not listed' else None), 'prediction_file'
        for g in games.values():
            for team in (g['away'], g['home']):
                mates = {k: v for k, v in P.items() if str(v.get('event_id')) == g['event_id'] and C.canon(v.get('team')) == team}
                q = []
                for k, v in mates.items():
                    st, src = status_for(team, v.get('display') or k, v)
                    if st in QSTAT_PRIOR and st != 'PROBABLE' and (v.get('projected_minutes') or 0) >= MATERIAL_MIN:
                        q.append(dict(key=k, name=v.get('display') or k, athlete_id=v.get('athlete_id'), status=st, status_source=src,
                                      pmin=round(v.get('projected_minutes') or 0, 1), play_rate=round(rates[st]['rate'], 4), play_rate_n=rates[st]['n']))
                q = sorted(q, key=lambda x: -x['pmin'])
                mates_of[(g['event_id'], team)] = (mates, q)
                for mk in H.STAT:
                    mu = {k: (v['markets'].get(mk) or {}).get('mean') for k, v in mates.items()
                          if (status_for(team, v.get('display') or k, v)[0] != 'OUT') and (v.get('projected_minutes') or 0) > 0}
                    for qm in q:
                        mu_j = mu.get(qm['key']); qm.setdefault('share_source', {})[mk] = 'pred_mean'
                        if not mu_j:
                            # forecast zeroed him (it was built when he was Out); use his own pre-date season mean instead
                            hr = hist.prior(date, pid=qm['athlete_id'], name=qm['name'])
                            mu_j = (sum(x[H.STAT[mk]] for x in hr) / len(hr)) if hr else None
                            qm['share_source'][mk] = 'hist_mean_fallback' if mu_j else 'none'
                            if mu_j: mu[qm['key']] = mu_j
                        if mu_j is None: continue
                        denom = sum(x for kk, x in mu.items() if kk != qm['key'] and x)
                        qm.setdefault('share', {})[mk] = round(mu_j / denom, 4) if denom else 0.0
                        for k, x in mu.items():
                            if k == qm['key'] or x is None: continue
                            cond_rows.append(dict(base(g), team=team, absent_player=qm['name'], absent_status=qm['status'], absent_pmin=qm['pmin'],
                                                  player=P[k].get('display') or k, athlete_id=P[k].get('athlete_id'), market=mk,
                                                  mean_base=round(x, 3), scale_if_out=round(1 + RHO * qm['share'][mk], 4),
                                                  mean_if_out=round(x * (1 + RHO * qm['share'][mk]), 3), share=qm['share'][mk],
                                                  share_source=qm['share_source'][mk], cond_proj_method=COND_METHOD,
                                                  pred_file=pred_file, pred_generated=pred_gen))
        counts['cond_proj'], _ = C.append_unique(ddir / 'cond_proj.jsonl', cond_rows,
                                                 key=lambda r: (r['event_id'], r['absent_player'], r['player'], r['market'], r['snap_slot']),
                                                 ident=lambda r: (r['event_id'], r['absent_player'], r['player'], r['market']),
                                                 state=lambda r: (r['absent_status'], r['mean_base'], r['mean_if_out'], r['pred_file']))
        lad = []
        for ser, mk in SRC.PROP_SERIES.items():
            try:
                ms = SRC.kalshi_markets(series=ser, status='open') if not a.include_started else [m for g in games.values() for m in _event_markets(ser, g)]
            except Exception as e: errors.append(f'{ser}: {e!r}'); continue
            for m in ms:
                parts = m['event_ticker'].split('-')
                eid = gk.get((parts[1][:7], parts[1][7:])) if len(parts) > 1 else None
                if eid not in games: continue
                g = games[eid]
                try: k = int(str(m.get('yes_sub_title', '')).split(':')[-1].strip().rstrip('+'))
                except ValueError: counts['bad_threshold'] += 1; continue
                name = m['title'].split(':')[0].strip()
                who = m['ticker'].split('-')[2] if m['ticker'].count('-') >= 3 else ''
                team = C.canon(re.match(r'[A-Z]+', who).group(0)[:3]) if who else None
                prow = None
                for t in (g['away'], g['home']):
                    if (t, C.norm(name)) in pidx: prow = pidx[(t, C.norm(name))]; team = t; break
                if not prow:
                    fp = find_player_code(P, eid, who)
                    if fp: prow = fp; team = C.canon(fp[1].get('team'))
                if team not in (g['away'], g['home']):
                    team = g['away'] if who.startswith(g['away']) or any(who.startswith(x) for x in C.ALT.get(g['away'], [])) else g['home']
                v = prow[1] if prow else None
                pmf = ((v or {}).get('markets', {}).get(mk) or {}).get('pmf')
                why = None if pmf else ('player_unmatched' if not v else 'no_pmf_for_market')
                own_st, own_src = status_for(team, name, v)
                pred_out = str((v or {}).get('injury_status') or '').strip().lower() == 'out'
                if pmf and own_st == 'OUT': why, pmf = 'player_out', None
                elif pmf and pred_out: why, pmf = 'pred_zeroed_out_status_changed', None   # forecast zeroed him; no usable PMF
                raw_yes = min(1.0, max(0.0, sum(pmf[k:]))) if pmf else None
                served_yes = serve_p_or_none(raw_yes) if raw_yes is not None else None
                st_flag = starter_of.get((team, C.norm(name)), (None, None))
                hrows = hist.prior(date, pid=(v or {}).get('athlete_id'), name=name, exclude_eid=eid)
                mates, q = mates_of.get((eid, team), ({}, []))
                q = [x for x in q if C.norm(x['name']) != C.norm(name)][:3]
                for side in ('yes', 'no'):
                    ask = SRC.f2(m.get(f'{side}_ask_dollars')); bid = SRC.f2(m.get(f'{side}_bid_dollars'))
                    quoted = ask is not None and 0 < ask < 1
                    raw = None if raw_yes is None else (raw_yes if side == 'yes' else 1 - raw_yes)
                    mp = None if served_yes is None else (served_yes if side == 'yes' else 1 - served_yes)
                    cp = cal_prob(mp, ask, 'nba', 'PROP_' + mk, Pcal) if (mp is not None and quoted and Pcal) else None
                    f = H.feats(hrows, mk, k, side)
                    p_out, p_mix = {}, None
                    if pmf and q:
                        tot = 0.0
                        for qm in q:
                            s = 1 + RHO * qm.get('share', {}).get(mk, 0.0)
                            pn = C.p_no(pmf, k, s); p_out[qm['name']] = round(pn if side == 'no' else 1 - pn, 4)
                        for combo in itertools.product([True, False], repeat=len(q)):
                            w, s = 1.0, 1.0
                            for plays, qm in zip(combo, q):
                                r = qm['play_rate']; w *= r if plays else 1 - r
                                if not plays: s *= 1 + RHO * qm.get('share', {}).get(mk, 0.0)
                            pn = C.p_no(pmf, k, s); tot += w * (pn if side == 'no' else 1 - pn)
                        p_mix = round(tot, 4)
                    row = dict(base(g), ticker=m['ticker'], event_ticker=m['event_ticker'], series=ser, market=mk, threshold=k,
                               player=name, team=team, athlete_id=(v or {}).get('athlete_id'), side=side,
                               ask=ask, bid=bid, yes_ask=SRC.f2(m.get('yes_ask_dollars')), yes_bid=SRC.f2(m.get('yes_bid_dollars')),
                               no_ask=SRC.f2(m.get('no_ask_dollars')), no_bid=SRC.f2(m.get('no_bid_dollars')),
                               last_price=SRC.f2(m.get('last_price_dollars')), volume=m.get('volume'), open_interest=m.get('open_interest'),
                               market_status=m.get('status'), price_band=price_band(ask), is_mid_40_60=quoted and 0.40 <= ask <= 0.60,
                               is_alt_70_95=quoted and 0.70 <= ask < 0.95, ladder_key=f"{name}|{m['event_ticker'].split('-')[1]}|{mk}|{side}",
                               raw_model_p=None if raw is None else round(raw, 4), model_p=None if mp is None else round(mp, 4),
                               serve_cap_excluded=raw is not None and mp is None, cal_p=None if cp is None else round(cp, 4),
                               cal_method='alt_ladder_v1.leg_prob' if cp is not None else None,
                               model_version=(PF or {}).get('model_version'), pred_file=pred_file, pred_generated=pred_gen,
                               proj_min=(v or {}).get('projected_minutes'), pred_injury_status=(v or {}).get('injury_status'),
                               own_status=own_st, own_status_source=own_src if own_st else None,
                               is_starter=st_flag[0], starter_status=st_flag[1], unmodeled_reason=why, **f,
                               hist_min_n=H.MIN_N, **paper_flags(side, ask, cp, mp, k, mk, f),
                               qdtd_mates=[{kk: x[kk] for kk in ('name', 'status', 'status_source', 'pmin', 'play_rate', 'play_rate_n')} | {'share': x.get('share', {}).get(mk), 'share_source': x.get('share_source', {}).get(mk)} for x in q],
                               has_qdtd_teammate=bool(q), p_if_mate_out=p_out or None, p_mix=p_mix,
                               cond_proj_method=COND_METHOD if q and pmf else None)
                    lad.append(row)
        counts['ladder_candidates'] = len(lad)
        counts['ladder'], counts['ladder_unchanged_skipped'] = C.append_unique(
            ddir / 'ladder.jsonl', lad, key=lambda r: (r['ticker'], r['side'], r['snap_slot']), ident=lambda r: (r['ticker'], r['side']),
            state=lambda r: (r['ask'], r['bid'], r['raw_model_p'], r['cal_p'], r['own_status'], r['starter_status'], r['p_mix'], r['pred_file']))
        counts['ladder_mid_40_60'] = sum(1 for r in lad if r['is_mid_40_60']); counts['ladder_alt_70_95'] = sum(1 for r in lad if r['is_alt_70_95'])
        counts['ladder_modeled'] = sum(1 for r in lad if r['raw_model_p'] is not None); counts['hist_games_in_store'] = hist.n_games
    run = dict(kind='log_pregame', date=date, ran_at_pt=cap, snap_slot=slot, dry_run=a.dry_run, include_started=a.include_started,
               games_in_scope=len(games), games_on_slate=len(games_all), checkpoints={g['game']: g['checkpoint'] for g in [dict(game=f"{x['away']}@{x['home']}", checkpoint=x['checkpoint']) for x in games.values()]},
               pred_file=pred_file, pred_generated=pred_gen, counts=dict(counts), errors=errors, audit=C.audit_summary())
    C.append_unique(root / 'runs.jsonl', [run], key=lambda r: (r['kind'], r['date'], r['ran_at_pt']))
    print(json.dumps(run, default=str))
    return run


def _event_markets(series, g):
    ev = f"{series}-{C.dcode(g['date'])}"
    out = []
    for a in [g['away']] + C.ALT.get(g['away'], []):
        for h in [g['home']] + C.ALT.get(g['home'], []):
            ms = SRC.kalshi_markets(event=f'{ev}{a}{h}', status=None)
            if ms: return ms
    return out


if __name__ == '__main__':
    main()
