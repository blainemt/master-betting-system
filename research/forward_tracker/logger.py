"""Forward tracker logger: append one compact JSONL row per candidate leg BEFORE tip (append-only).

Sources (reused from the repo, read-only):
  NBA/NHL player props: data/predictions/{nba,nhl}_<date>.json PMFs (same as research/live_snipe/dec02_slate/pool_src.py),
      raw p = P(stat >= k) from the PMF, passed through models/serve_cap.serve_p_or_none (mandatory serve cap),
      calibrated p = engine/alt_ladder.cal_prob (data/engine/alt_ladder_v1.json leg_prob ask-anchored blend; the builder's number).
  NCAAB ML / alt spread / alt total: research/cbb_track_2026-11-30/shadow/forecasts.jsonl (frozen cbb_track_travel_v1),
      calibrated p = research/cbb/reliability.csv observed hit rate in the model-p bucket (cohort all), as in dec02_cbb/cbbpool.py.
  Kalshi asks/bids: public GET /trade-api/v2/markets (no auth, no orders).
Both YES and NO sides are evaluated. A leg is logged when max(model_p, cal_p) >= --min-p (default 0.70) and its game has not tipped.
Dedupe: (leg, slot) where slot = logged time floored to --slot-min minutes (default 60); existing rows are never rewritten.

Usage: python3 research/forward_tracker/logger.py [--dates 2026-12-03,2026-12-04] [--out research/forward_tracker/log.jsonl]
Default dates: today and tomorrow (Pacific)."""
import argparse, collections, difflib, json, math, re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
import ft_common as C
from ft_common import ROOT, PT, f2, fee, floor_tag, norm_name

from engine.alt_ladder import cal_prob, load_params
from models.serve_cap import serve_p_or_none

PROP_SERIES = {'nba': [('KXNBAPTS', 'player_points'), ('KXNBAREB', 'player_rebounds'), ('KXNBAAST', 'player_assists'), ('KXNBA3PT', 'player_threes')],
               'nhl': [('KXNHLPTS', 'player_points'), ('KXNHLSOG', 'player_shots_on_goal'), ('KXNHLAST', 'player_assists'), ('KXNHLGOAL', 'player_goals')]}
ESPN_SPORT = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl'}
ALT = {'NY': ['NYK'], 'GS': ['GSW'], 'SA': ['SAS'], 'NO': ['NOP'], 'UTAH': ['UTA'], 'WSH': ['WAS', 'WSH'], 'SJ': ['SJS', 'SJ'], 'NJ': ['NJD', 'NJ'],
       'TB': ['TB', 'TBL'], 'LA': ['LAK', 'LA'], 'CLB': ['CBJ'], 'MON': ['MTL'], 'LV': ['VGK', 'LV'], 'PHX': ['PHX']}
SKIP_INJ = {'Out', 'Doubtful'}
ev_date = lambda et: et.split('-')[1][:7]  # e.g. 26DEC03


def dcode(d):
    return datetime.strptime(d, '%Y-%m-%d').strftime('%y%b%d').upper()


def espn_games(lg, dates, now):
    G = {}
    for d in dates:
        try: evs = C.J(f'https://site.api.espn.com/apis/site/v2/sports/{ESPN_SPORT[lg]}/scoreboard?dates={d.replace("-", "")}')['events']
        except Exception as e: print(f'[warn] ESPN {lg} {d}: {e}'); continue
        for e in evs:
            c = e['competitions'][0]; t = {x['homeAway']: x['team']['abbreviation'] for x in c['competitors']}
            tip = datetime.fromisoformat(e['date'].replace('Z', '+00:00'))
            g = dict(eid=e['id'], away=t['away'], home=t['home'], tip=tip, state=e['status']['type']['state'], date=d)
            for a in [t['away']] + ALT.get(t['away'], []):
                for h in [t['home']] + ALT.get(t['home'], []):
                    G[(dcode(d), a + h)] = g
    return G


def props(lg, dates, now, P, stats, status='open'):
    rows = []
    G = espn_games(lg, dates, now)
    preds = {}
    for d in dates:
        f = ROOT / f'data/predictions/{lg}_{d}.json'
        if f.exists():
            preds[dcode(d)] = json.loads(f.read_text())
        else: stats[f'{lg}: no predictions file {f.name}'] += 1
    if not preds: return rows
    idx = {}
    for dc, F in preds.items():
        for v in F['players'].values(): idx.setdefault((dc, norm_name(v['display'])), []).append(v)
    for ser, mk in PROP_SERIES[lg]:
        try: ms = C.kalshi_markets(series=ser, status=status)
        except Exception as e: stats[f'{ser} fetch error'] += 1; print(f'[warn] {ser}: {e}'); continue
        ms = [m for m in ms if ev_date(m['event_ticker']) in preds]
        stats[f'{ser}: open markets for dates'] = len(ms)
        for m in ms:
            dc = ev_date(m['event_ticker'])
            code = m['event_ticker'].split('-')[1][7:]; g = G.get((dc, code))
            if not g: stats[f'{lg}: game code unmatched'] += 1; continue
            if (status == 'open' and g['state'] != 'pre') or g['tip'] <= now: stats[f'{lg}: tipped'] += 1; continue
            try: k = int(str(m.get('yes_sub_title', '')).split(':')[-1].strip().rstrip('+'))
            except ValueError: stats[f'{lg}: bad threshold'] += 1; continue
            name = m['title'].split(':')[0].strip(); cands = idx.get((dc, norm_name(name)), [])
            if lg == 'nba': cands = [v for v in cands if str(v.get('event_id')) == str(g['eid'])]
            else: cands = [v for v in cands if v.get('team') in {g['away'], g['home'], *ALT.get(g['away'], []), *ALT.get(g['home'], [])}] or cands
            cands = [v for v in cands if v['markets'].get(mk, {}).get('pmf')]
            if len(cands) != 1: stats[f'{lg}: unmodeled player/market'] += 1; continue
            v = cands[0]; inj = v.get('injury_effective_status') or v.get('injury_status')
            if inj in SKIP_INJ: stats[f'{lg}: injury {inj}'] += 1; continue
            raw = min(1.0, max(0.0, sum(v['markets'][mk]['pmf'][k:])))
            sp = serve_p_or_none(raw)
            if sp is None: stats[f'{lg}: serve-cap (raw<=.05 or >=.95)'] += 1; continue
            F = preds[dc]
            base = dict(sport=lg, market=mk, threshold=k, player=name, team=v.get('team'), game_id=str(g['eid']),
                        teams=f"{g['away']}@{g['home']}", tip=g['tip'].astimezone(PT).isoformat(), event=m['event_ticker'], ticker=m['ticker'],
                        model_version=F.get('model_version'), model_generated=F.get('generated') or F.get('fetched_at'),
                        injury=inj, proj_min=v.get('projected_minutes'), cal_method='alt_ladder_v1.leg_prob')
            for side, p, ask, bid in (('yes', sp, f2(m.get('yes_ask_dollars')), f2(m.get('yes_bid_dollars'))),
                                      ('no', 1 - sp, f2(m.get('no_ask_dollars')), f2(m.get('no_bid_dollars')))):
                if not ask or not (0.0 < ask < 1.0): continue
                cp = cal_prob(p, ask, lg, 'PROP_' + mk, P)
                rows.append(dict(base, side=side, model_p=round(p, 4), cal_p=None if cp is None else round(cp, 4), ask=ask, bid=bid))
    return rows


def cbb(dates, now, stats):
    rows = []
    fpath = ROOT / 'research/cbb_track_2026-11-30/shadow/forecasts.jsonl'
    rel = collections.defaultdict(list)
    import csv
    for r in csv.DictReader(open(ROOT / 'research/cbb/reliability.csv')):
        if r['cohort'] != 'all': continue
        lo, hi = [float(x.strip('%')) / 100 for x in r['bucket'].split('-')]
        rel[r['kind']].append((lo, hi, float(r['observed']), int(r['n'])))

    def obs(kind, p):
        """Observed hit rate for a side with model prob p: bucket p if >= .5 (skips the wide 0-50% catch-all), else mirror 1-obs(1-p)."""
        q = p if p >= 0.5 else 1 - p
        for lo, hi, o, n in rel[kind]:
            if lo >= 0.5 - 1e-9 and (lo <= q < hi or (hi >= 1 and lo <= q <= 1)): return (o if p >= 0.5 else 1 - o), n
        return None, 0
    latest = {}
    bad_lines = 0
    for ln in open(fpath):
        try:
            r = json.loads(ln)
        except ValueError:
            # BUG-046: a truncated line (Dec 15 restore cut shadow/forecasts.jsonl mid-line) must not abort the whole
            # logger run, NBA/NHL rows included. Skip it and report the count.
            bad_lines += 1
            continue
        if r.get('record_type') != 'forecast' or r.get('pacific_date') not in dates or r.get('dry_run'): continue
        if datetime.fromisoformat(r['observed_at']) > now: continue
        if r['game_id'] not in latest or r['run_id'] > latest[r['game_id']]['run_id']: latest[r['game_id']] = r
    if bad_lines:
        stats['ncaab: unreadable forecast lines skipped'] = bad_lines
        print(f'logger: skipped {bad_lines} unreadable line(s) in {fpath}', file=sys.stderr)
    Fs = [r for r in latest.values() if datetime.fromisoformat(r['start_utc']) > now]
    stats['ncaab: forecast games (untipped)'] = len(Fs)
    if not Fs: return rows
    nt = lambda s: ' '.join(re.sub(r'[^a-z ]', ' ', s.lower().replace('st.', 'state').replace('(fl)', '').replace('&', ' ').replace("'", '')).split())

    def side_of(sub, g):
        a = difflib.SequenceMatcher(None, nt(sub), nt(g['away'])).ratio(); h = difflib.SequenceMatcher(None, nt(sub), nt(g['home'])).ratio()
        return ('away', a) if a > h else ('home', h)
    dcs = {dcode(d) for d in dates} | {dcode((datetime.strptime(d, '%Y-%m-%d') + timedelta(days=1)).strftime('%Y-%m-%d')) for d in dates}
    M = {}
    for ser in ('KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL'):
        try: M[ser] = [m for m in C.kalshi_markets(series=ser) if ev_date(m['event_ticker']) in dcs]
        except Exception as e: print(f'[warn] {ser}: {e}'); M[ser] = []
    ev = collections.defaultdict(list)
    for m in M['KXNCAAMBGAME']: ev[m['event_ticker'].split('-', 1)[1]].append(m)
    EG = {}
    for e, ms in ev.items():
        best = None
        for g in Fs:
            sides = [side_of(m['yes_sub_title'], g) for m in ms]; sc = sum(r for _, r in sides)
            if len(ms) == 2 and {s for s, _ in sides} == {'away', 'home'} and (best is None or sc > best[0]):
                best = (sc, g, {m['ticker']: s for m, (s, _) in zip(ms, sides)})
        if best and best[0] > 1.5: EG[e] = best
        else: stats['ncaab: kalshi event unmatched to forecast'] += 1
    from statistics import NormalDist
    N = NormalDist()

    def add(m, market, kind, p_yes, g, line, sel):
        base = dict(sport='ncaab', market=market, threshold=line, player=None, team=sel, game_id=str(g['game_id']), teams=f"{g['away']}@{g['home']}",
                    tip=datetime.fromisoformat(g['start_utc']).astimezone(PT).isoformat(), event=m['event_ticker'], ticker=m['ticker'],
                    model_version=f"{g['model_id']}@{g['frozen_model_sha256'][:8]}", model_generated=g['observed_at'],
                    cal_method=f'cbb_rel:{kind}')
        sides = [('yes', p_yes, f2(m.get('yes_ask_dollars')), f2(m.get('yes_bid_dollars')))]
        if market != 'moneyline':  # ML NO duplicates the other team's YES
            sides.append(('no', 1 - p_yes, f2(m.get('no_ask_dollars')), f2(m.get('no_bid_dollars'))))
        for side, p, ask, bid in sides:
            if not ask or not (0.0 < ask < 1.0): continue
            cp, n = obs(kind, p)
            rows.append(dict(base, side=side, model_p=round(p, 4), cal_p=None if cp is None else round(cp, 4), cal_n=n, ask=ask, bid=bid))
    for e, (sc, g, so) in EG.items():
        for m in ev[e]:
            s = so[m['ticker']]; add(m, 'moneyline', 'moneyline', g['p_home_win'] if s == 'home' else 1 - g['p_home_win'], g, None, m['yes_sub_title'])
    for m in M['KXNCAAMBSPREAD']:
        e = m['event_ticker'].split('-', 1)[1]
        if e not in EG: continue
        _, g, _ = EG[e]; nm = m['yes_sub_title'].split(' wins by')[0]; s, r = side_of(nm, g)
        x = re.search(r'over ([\d.]+)', m['yes_sub_title'])
        if r < 0.6 or not x: continue
        X = float(x.group(1)); mu = g['mean_margin'] if s == 'home' else -g['mean_margin']
        add(m, 'spread', 'synthetic_alt_spread', 1 - N.cdf((X - mu) / g['sd_margin']), g, X, nm)
    for m in M['KXNCAAMBTOTAL']:
        e = m['event_ticker'].split('-', 1)[1]
        if e not in EG: continue
        _, g, _ = EG[e]; x = re.search(r'Over ([\d.]+)', m['yes_sub_title'])
        if not x: continue
        X = float(x.group(1)); add(m, 'total', 'synthetic_alt_total', 1 - N.cdf((X - g['mean_total']) / g['sd_total']), g, X, 'over')
    return rows


def finalize(rows, now, slot_min, min_p, src):
    out = []; ts = now.astimezone(PT)
    slot = ts.replace(minute=(ts.minute // slot_min) * slot_min if slot_min < 60 else 0, second=0, microsecond=0)
    for r in rows:
        p = max(r['model_p'], r['cal_p'] or 0)
        if p < min_p: continue
        ask, bid = r['ask'], r['bid']; fe = round(fee(ask), 4)
        r.update(leg=f"{r['ticker']}:{r['side']}", logged_at=ts.isoformat(timespec='seconds'), slot=slot.isoformat(timespec='minutes'),
                 spread=None if bid is None else round(ask - bid, 4), fee=fe,
                 edge=None if r['cal_p'] is None else round(r['cal_p'] - ask - fe, 4),
                 floor=floor_tag(r['cal_p']), model_floor=floor_tag(r['model_p']), gap8=bool(r['model_p'] - ask >= 0.08), src=src, v=1)
        out.append(r)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dates'); ap.add_argument('--out', default=str(C.HERE / 'log.jsonl'))
    ap.add_argument('--min-p', type=float, default=0.70); ap.add_argument('--slot-min', type=int, default=60)
    ap.add_argument('--sports', default='nba,nhl,ncaab')
    ap.add_argument('--asof', help='TEST ONLY: pretend now=ISO time, read closed markets (prices are not pre-tip; never write to log.jsonl)')
    a = ap.parse_args()
    now = datetime.fromisoformat(a.asof) if a.asof else datetime.now(timezone.utc); today = now.astimezone(PT).date()
    dates = a.dates.split(',') if a.dates else [str(today), str(today + timedelta(days=1))]
    P = load_params(); stats = collections.Counter(); rows = []
    sports = a.sports.split(',')
    for lg in ('nba', 'nhl'):
        if lg in sports: rows += props(lg, dates, now, P, stats, status=None if a.asof else 'open')
    if 'ncaab' in sports: rows += cbb(dates, now, stats)
    if a.asof and Path(a.out).resolve() == (C.HERE / 'log.jsonl').resolve(): raise SystemExit('--asof is test-only; use --out elsewhere')
    rows = finalize(rows, now, a.slot_min, a.min_p, 'test_asof' if a.asof else 'live')
    n_new, n_dup = C.append_rows(a.out, rows)
    if not a.asof:
        # run heartbeat: proves unchanged legs were re-checked at this time (CoS-054: locked newline-safe append)
        C.append_jsonl_locked(C.HERE / 'runs.jsonl', [dict(run_at=now.astimezone(PT).isoformat(timespec='seconds'), out=Path(a.out).name, dates=dates, candidates=len(rows),
                                                          appended=n_new, unchanged_or_dup=n_dup, by_sport=dict(collections.Counter(r['sport'] for r in rows)))])
    by = collections.Counter((r['sport'], r['market'], r['side'], r['floor']) for r in rows)
    print(json.dumps(dict(logged_at=now.astimezone(PT).isoformat(timespec='seconds'), dates=dates, candidates=len(rows), appended=n_new, unchanged_or_dup_skipped=n_dup,
                          by_sport=dict(collections.Counter(r['sport'] for r in rows)), games=len({r['game_id'] for r in rows}),
                          floor80=sum(r['floor'] == '80' for r in rows), floor75=sum(r['floor'] == '75' for r in rows),
                          edge_qualified=sum(1 for r in rows if r['floor'] in ('75', '80') and (r['edge'] or -1) >= 0.01),
                          skips=dict(stats)), indent=1))
    for k, n in sorted(by.items()): print(' ', k, n)


if __name__ == '__main__':
    main()
