"""One-off: import real pre-tip candidate pools already saved by Bet Placer into the tracker schema (append-only seed file).
Only legs whose tip is after the pool build time are kept. Pools are FILTERED (YES side only; NBA/NHL ask 0.50-0.96 + injury filter),
so treat seed results as a biased early read, not the tracker sample. Usage: python3 research/forward_tracker/import_seed.py"""
import json, os
from datetime import datetime, timezone
import ft_common as C
from ft_common import ROOT, PT, fee, floor_tag

OUT = C.HERE / 'seed_2026-12-02.jsonl'


def row(base, built, src):
    ask = base['ask']; fe = round(fee(ask), 4); ts = built.astimezone(PT)
    base.update(leg=f"{base['ticker']}:{base['side']}", logged_at=ts.isoformat(timespec='seconds'), slot=ts.replace(minute=0, second=0).isoformat(timespec='minutes'),
                spread=None if base['bid'] is None else round(ask - base['bid'], 4), fee=fe,
                edge=None if base['cal_p'] is None else round(base['cal_p'] - ask - fe, 4), floor=floor_tag(base['cal_p']),
                model_floor=floor_tag(base['model_p']), gap8=bool(base['model_p'] - ask >= 0.08), src=src, v=1)
    return base


def main():
    rows = []
    p = ROOT / 'research/live_snipe/dec02_slate/pool.json'; d = json.loads(p.read_text()); built = datetime.fromisoformat(d['built_pt'])
    for l in d['legs']:
        tip = datetime.fromisoformat(l['tip'])
        if tip <= built: continue
        a, h = (l['game'][:3], l['game'][3:])
        rows.append(row(dict(sport=l['lg'], market=l['mk'], threshold=l['k'], player=l['player'], team=l['team'], game_id=f"{l['lg']}:{l['game']}:20261202",
                             teams=f'{a}@{h}', tip=tip.astimezone(PT).isoformat(), event=l['ev'], ticker=l['t'], model_version=f"{l['lg']}-p0-cv-selected",
                             model_generated=d.get('fc_fetched_at'), injury=l.get('fc_status'), cal_method='alt_ladder_v1.leg_prob', side='yes',
                             model_p=round(l['model_p'], 4), cal_p=round(l['cal_p'], 4), ask=l['ask'], bid=l['bid']), built, 'import:' + str(p.relative_to(ROOT))))
    p = ROOT / 'research/live_snipe/dec02_cbb/cbbpool.json'; built = datetime.fromtimestamp(os.path.getmtime(p), timezone.utc)
    MK = {'ML': 'moneyline', 'SPREAD': 'spread', 'TOTAL': 'total'}
    for l in json.loads(p.read_text()):
        tip = datetime.fromisoformat(l['tip'])
        if tip <= built: continue
        rows.append(row(dict(sport='ncaab', market=MK[l['mkt']], threshold=l.get('X'), player=None, team=l['title'], game_id=l['game'], teams=l['teams'],
                             tip=tip.astimezone(PT).isoformat(), event=l['ev'], ticker=l['t'], model_version='cbb_track_travel_v1_2026-11-30',
                             model_generated=None, cal_method=f"cbb_reliability_bucket:{l['kind']}", cal_n=l.get('n_bucket'), side='yes',
                             model_p=round(l['model_p'], 4), cal_p=round(l['p_cal'], 4), ask=l['ask'], bid=l['bid']), built, 'import:' + str(p.relative_to(ROOT))))
    rows = [r for r in rows if max(r['model_p'], r['cal_p'] or 0) >= 0.70]
    n, dup = C.append_rows(OUT, rows)
    print(f'seed rows considered {len(rows)}, appended {n}, dup skipped {dup} -> {OUT}')


if __name__ == '__main__':
    main()
