#!/usr/bin/env python3
"""Post-slate grader (paper only). Run after a slate's games go final (e.g. ~1-2 AM PT or next morning).

  python3 grade_slate.py --date 2026-12-17            # grade logs/2026-12-17, refresh summary.md / summary.json
  python3 grade_slate.py --date 2026-12-16 --dry-run  # grade dryrun/2026-12-16 (never counted in the forward holdout)

Reads the append-only pregame logs and writes DERIVED files (rewritten on every run, so reruns are idempotent):
  logs/<date>/graded_injuries.jsonl   every pre-tip injury snapshot row + played (minutes > 0) + consensus flags
  logs/<date>/graded_lineups.jsonl    latest pre-tip starter flag per player vs actual box-score starter
  logs/<date>/graded_ladder.jsonl     last pre-tip snapshot per (ticker, side) graded hit / miss / DNP (box score) + Kalshi result
  logs/<date>/graded_games.jsonl      final score, T-5 closing spread/total, clean-game flags for the 100-game holdout gate
Box scores: public ESPN summary endpoint (same pattern as blowout_mixture/fetch_summaries.py), compact copy cached in
data/box/<eid>.json and appended to data/hist_box.jsonl (feeds future no-lookahead hist_miss_rate).
"""
import argparse, collections, json, sys, time
from pathlib import Path
import fl_common as C
import sources as SRC
import history as H

SRC_RANK = {'nba_official_pdf': 0, 'nba_com_inactive': 1, 'rotowire': 2, 'espn': 3}
STATK = H.STAT


def load_box(eid, refresh=False):
    p = C.HERE / 'data' / 'box' / f'{eid}.json'
    if p.exists() and not refresh:
        d = json.load(open(p))
        if d.get('status') == 'STATUS_FINAL': return d
    s = SRC.espn_summary(eid)
    st, box = SRC.box_from_summary(s)
    tip = s.get('header', {}).get('competitions', [{}])[0].get('date')
    comp = s.get('header', {}).get('competitions', [{}])[0]
    score = {C.canon(c['team']['abbreviation']): int(c.get('score') or 0) for c in comp.get('competitors', []) if c.get('score') not in (None, '')}
    home = next((C.canon(c['team']['abbreviation']) for c in comp.get('competitors', []) if c.get('homeAway') == 'home'), None)
    d = dict(eid=str(eid), status=st, tip=tip, score=score, home=home, box=box)
    C.write_json(p, d)
    if st == 'STATUS_FINAL':
        H.add_summary(eid, s, H.stored_ids())
    return d


def pretip(rows, dry):
    """Forward logs: only captures strictly before tip. Dry-run verification may grade post-tip captures (never holdout)."""
    if dry: return rows
    return [r for r in rows if (r.get('minutes_to_tip') or 0) > 0 and not r.get('post_tip_capture')]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', required=True); ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--no-summary', action='store_true'); ap.add_argument('--no-kalshi', action='store_true')
    a = ap.parse_args(argv)
    root = C.out_root(a.dry_run); ddir = root / a.date; dry = a.dry_run
    now = C.now_pt(); errors = []; counts = collections.Counter()
    games = SRC.games_for_date(a.date)
    boxes = {}
    for eid, g in games.items():
        if g['status_name'] != 'STATUS_FINAL': counts['games_not_final'] += 1; continue
        try: boxes[eid] = load_box(eid)
        except Exception as e: errors.append(f'box {eid}: {e!r}')
        time.sleep(0.2)
    counts['games_final'] = len(boxes)
    name_idx = {eid: {(r['team'], C.norm(r['name'])): r for r in b['box'].values()} for eid, b in boxes.items()}

    def box_row(eid, team, name, pid):
        b = boxes.get(eid)
        if not b: return None, False
        if pid and str(pid) in b['box']: return b['box'][str(pid)], True
        r = name_idx[eid].get((team, C.norm(name)))
        if r: return r, True
        for (t, n), r in name_idx[eid].items():          # team code mismatch fallback (name unique in game)
            if n == C.norm(name): return r, True
        return None, True

    # ---------------- injuries
    inj = pretip(C.read_jsonl(ddir / 'injuries.jsonl'), dry)
    latest_src = {}; latest_any = {}
    for r in inj:
        k = (r['event_id'], r['team'], r['player_norm'])
        ks = k + (r['source'],)
        if ks not in latest_src or r['captured_at_pt'] > latest_src[ks]['captured_at_pt']: latest_src[ks] = r
    for ks, r in latest_src.items():
        k = ks[:3]; cur = latest_any.get(k)
        if cur is None or (r['snap_slot'], -SRC_RANK[r['source']]) > (cur['snap_slot'], -SRC_RANK[cur['source']]): latest_any[k] = r
    out = []
    for r in inj:
        k = (r['event_id'], r['team'], r['player_norm'])
        b, final = box_row(r['event_id'], r['team'], r['player'], r.get('athlete_id'))
        played = None if not final else bool(b and not b['dnp'] and b['min'] > 0)
        out.append(dict(r, played=played, box_min=None if not b else b['min'], in_box=bool(b),
                        is_latest_pretip=latest_src[k + (r['source'],)] is r, is_consensus_latest=latest_any.get(k) is r))
    _write_jsonl(ddir / 'graded_injuries.jsonl', out); counts['graded_injury_rows'] = len(out)
    counts['injury_players'] = len(latest_any)

    # ---------------- lineups
    lu = pretip(C.read_jsonl(ddir / 'lineups.jsonl'), dry)
    last = {}
    for r in lu:
        k = (r['event_id'], r['team'], r['player_norm'])
        if k not in last or r['captured_at_pt'] > last[k]['captured_at_pt']: last[k] = r
    glu = []
    for k, r in last.items():
        b, final = box_row(r['event_id'], r['team'], r['player'], r.get('athlete_id'))
        glu.append(dict(r, actual_starter=None if not final else bool(b and b['starter']), played=None if not final else bool(b and b['min'] > 0),
                        box_min=None if not b else b['min']))
    _write_jsonl(ddir / 'graded_lineups.jsonl', glu); counts['graded_lineups'] = len(glu)

    # ---------------- ladder
    lad = pretip(C.read_jsonl(ddir / 'ladder.jsonl'), dry)
    pick, nsnap = {}, collections.Counter()
    for r in lad:
        k = (r['ticker'], r['side']); nsnap[k] += 1
        if k not in pick or r['captured_at_pt'] > pick[k]['captured_at_pt']: pick[k] = r
    kres = {}
    if not a.no_kalshi:
        for ev in sorted({r['event_ticker'] for r in pick.values()}):
            try:
                for m in SRC.kalshi_markets(event=ev, status=None): kres[m['ticker']] = (m.get('result') or None, m.get('status'))
            except Exception as e: errors.append(f'kalshi {ev}: {e!r}')
    gl = []
    for k, r in pick.items():
        b, final = box_row(r['event_id'], r['team'], r['player'], r.get('athlete_id'))
        if not final: res, actual, mins = None, None, None
        elif not b or b['dnp'] or b['min'] <= 0: res, actual, mins = 'DNP', None, (b or {}).get('min')
        else:
            actual = b[STATK[r['market']]]; mins = b['min']
            yes_hit = actual >= r['threshold']
            res = 'hit' if (yes_hit if r['side'] == 'yes' else not yes_hit) else 'miss'
        kr, kst = kres.get(r['ticker'], (None, None))
        khit = None if kr not in ('yes', 'no') else int(kr == r['side'])
        gl.append(dict(r, n_snapshots=nsnap[k], result=res, hit=None if res not in ('hit', 'miss') else int(res == 'hit'), actual=actual, actual_min=mins,
                       kalshi_result=kr, kalshi_status=kst, kalshi_hit=khit,
                       grade_mismatch=None if (khit is None or res not in ('hit', 'miss')) else (khit != int(res == 'hit'))))
    _write_jsonl(ddir / 'graded_ladder.jsonl', gl)
    counts['graded_ladder_legs'] = len(gl); counts['ladder_hit_miss'] = sum(1 for x in gl if x['hit'] is not None)
    counts['ladder_dnp'] = sum(1 for x in gl if x['result'] == 'DNP'); counts['kalshi_box_mismatch'] = sum(1 for x in gl if x['grade_mismatch'])

    # ---------------- games / clean-game flags
    lines = pretip(C.read_jsonl(ddir / 'lines.jsonl'), dry)
    gg = []
    for eid, g in games.items():
        b = boxes.get(eid)
        lr = [r for r in lines if r['event_id'] == eid]
        close = {}
        for r in lr:
            if 0 < r['minutes_to_tip'] <= 15 and (r['source'] not in close or r['captured_at_pt'] > close[r['source']]['captured_at_pt']): close[r['source']] = r
        best = close.get(next((s for s in close if s.startswith('espn')), None)) or close.get('kalshi_ladder_implied_50pct')
        lus = [r for r in last.values() if r['event_id'] == eid]
        conf = {t: any(r['starter_status'] == 'confirmed' and r['team'] == t for r in lus) for t in (g['away'], g['home'])}
        ninj = [r for r in inj if r['event_id'] == eid]
        has_t30 = any(0 < r['minutes_to_tip'] <= 40 for r in ninj) or any(0 < r['minutes_to_tip'] <= 40 for r in lus)
        has_t5 = any(0 < r['minutes_to_tip'] <= 15 for r in ninj) or any(0 < r['minutes_to_tip'] <= 15 for r in lus)
        nlegs = sum(1 for x in gl if x['event_id'] == eid and x['hit'] is not None)
        final = bool(b and b['status'] == 'STATUS_FINAL')
        margin = None
        if final and b.get('home') and len(b['score']) == 2:
            away = next(t for t in b['score'] if t != b['home']); margin = b['score'][b['home']] - b['score'][away]
        clean_blow = final and best is not None and best.get('home_spread') is not None and all(conf.values())
        clean_q = final and has_t30 and has_t5 and nlegs > 0
        gg.append(dict(date=a.date, event_id=eid, game=f"{g['away']}@{g['home']}", tip_pt=C.iso(g['tip']), final=final, score=(b or {}).get('score'),
                       home_margin=margin, final_total=None if not final else sum(b['score'].values()),
                       close_source=None if not best else best['source'], close_home_spread=None if not best else best.get('home_spread'),
                       close_total=None if not best else best.get('total'), close_minutes_to_tip=None if not best else best['minutes_to_tip'],
                       starters_confirmed=conf, has_injury_t30=has_t30, has_injury_t5=has_t5, graded_ladder_legs=nlegs,
                       clean_blowout_game=clean_blow, clean_qdtd_game=clean_q, dry_run=dry,
                       holdout_eligible=(not dry) and a.date >= C.FORWARD_START))
    _write_jsonl(ddir / 'graded_games.jsonl', gg)
    counts['clean_blowout_games'] = sum(g['clean_blowout_game'] for g in gg); counts['clean_qdtd_games'] = sum(g['clean_qdtd_game'] for g in gg)
    run = dict(kind='grade_slate', date=a.date, ran_at_pt=C.iso(now), dry_run=dry, counts=dict(counts), errors=errors)
    if not a.no_summary:
        import summarize
        run['summary'] = summarize.build(root, dry)
    run['audit'] = C.audit_summary()
    C.append_unique(root / 'runs.jsonl', [run], key=lambda r: (r['kind'], r['date'], r['ran_at_pt']))
    print(json.dumps(run, default=str))
    return run


def _write_jsonl(path, rows):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.jsonl.tmp')
    with open(tmp, 'w') as fh:
        for r in rows: fh.write(json.dumps(r, separators=(',', ':'), default=str) + '\n')
    import os; os.replace(tmp, path)


if __name__ == '__main__':
    main()
