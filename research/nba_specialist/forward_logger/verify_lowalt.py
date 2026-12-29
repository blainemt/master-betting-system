#!/usr/bin/env python3
"""Cross-check against /workspace/lowalt_yes (read-only):
 1. hist_miss_rate / hist_n from this suite's History store vs lowalt_yes ft_feat.jsonl emp_fail / n_prior on the same legs.
 2. Replay those archived market legs (Dec 3-13, real pregame asks + cal_p, graded) through summarize.build() into
    forward_logger/replay_lowalt/ (NOT holdout; a schema/scorecard smoke test reproducing the lowalt_yes OOS numbers).
Usage: python3 verify_lowalt.py
"""
import json, collections, shutil
from pathlib import Path
import fl_common as C
import history as H
import summarize

SRC = Path('/workspace/lowalt_yes/ft_feat.jsonl')


def main():
    hist = H.History()
    rows = C.read_jsonl(SRC)
    cmp = collections.Counter(); diffs = []
    out = collections.defaultdict(list)
    for r in rows:
        hr = hist.prior(r['date'], name=r['player'], exclude_eid=r['game_id'])
        f = H.feats(hr, r['market'], r['thr'], r['side'])
        if r.get('emp_fail') is not None and f['hist_miss_rate'] is not None:
            cmp['both'] += 1
            if abs(r['emp_fail'] - f['hist_miss_rate']) < 1e-3 and r['n_prior'] == f['hist_n']: cmp['exact'] += 1
            elif abs(r['emp_fail'] - f['hist_miss_rate']) <= 0.05: cmp['within_5pts'] += 1
            else: cmp['differ'] += 1; diffs.append((r['player'], r['date'], r['n_prior'], f['hist_n'], r['emp_fail'], f['hist_miss_rate']))
        else: cmp['missing_one'] += 1
        ask, cp = r.get('ask'), r.get('cal_p')
        hm, hn = f['hist_miss_rate'], f['hist_n']; enough = hm is not None and hn >= H.MIN_N
        lay = r['side'] == 'yes' and ask is not None and ask >= 0.85
        out[r['date']].append(dict(event_id=str(r['game_id']), ticker=r['ticker'], side=r['side'], market=r['market'], threshold=r['thr'], player=r['player'],
            ask=ask, cal_p=cp, raw_model_p=r.get('model_p'), hit=r['hit'], result='hit' if r['hit'] else 'miss', **f,
            is_low_alt_yes=lay, is_lowalt_yes_thr=r['side'] == 'yes' and r['thr'] <= H.LOWALT_THR[r['market']],
            flag_drop_lowalt_yes_miss15=bool(lay and enough and hm >= 0.15),
            cal_p_blend40=None if cp is None else (round(0.6 * cp + 0.4 * (1 - hm), 4) if enough else cp), blend40_used_hist=bool(enough and cp is not None),
            model_below_ask=None if cp is None or ask is None else cp < ask, flag_trap_miss_gt15=bool(enough and hm > 0.15),
            is_mid_40_60=ask is not None and 0.40 <= ask <= 0.60, ladder_key=f"{r['player']}|{r['ticker'].split('-')[1]}|{r['market']}|{r['side']}",
            has_qdtd_teammate=False, p_mix=None))
    root = C.HERE / 'replay_lowalt'
    if root.exists(): shutil.rmtree(root)
    for d, xs in out.items():
        p = root / d; p.mkdir(parents=True, exist_ok=True)
        with open(p / 'graded_ladder.jsonl', 'w') as fh:
            for x in xs: fh.write(json.dumps(x) + '\n')
        with open(p / 'graded_games.jsonl', 'w') as fh:
            for g in sorted({x['event_id'] for x in xs}): fh.write(json.dumps(dict(event_id=g, final=True, clean_blowout_game=False, clean_qdtd_game=False, holdout_eligible=False)) + '\n')
    s = summarize.build(root, dry=True)
    print(json.dumps(dict(compare=dict(cmp), sample_diffs=diffs[:5], replay=s, audit=C.audit_summary()), default=str))


if __name__ == '__main__':
    main()
