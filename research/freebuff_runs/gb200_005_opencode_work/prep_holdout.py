#!/usr/bin/env python3
import collections, datetime, gzip, json
from pathlib import Path
from zoneinfo import ZoneInfo
import pandas as pd

BASE = Path('/workspace/master-betting')
WORK = BASE / 'research/freebuff_runs/gb200_005_opencode_work'
CAPTURE = [BASE / 'research/live_game/capture/2026-12-28.jsonl',
           BASE / 'research/live_game/capture/2026-12-29.jsonl']
PRICE = BASE / 'research/live_game/forward/dec28_2026-12-28/dec28_rows_ml.jsonl.gz'
ET = ZoneInfo('America/New_York')


def et_date(start_utc):
    return datetime.datetime.fromisoformat(start_utc.replace('Z', '+00:00')).astimezone(ET).date().isoformat()


def main():
    ev = collections.defaultdict(list)
    for p in CAPTURE:
        with open(p) as f:
            for line in f:
                d = json.loads(line)
                if d.get('league') == 'nba':
                    ev[d['event_id']].append(d)
    rows, skipped = [], []
    for eid, rs in ev.items():
        fin = [r for r in rs if r.get('is_final')]
        if not fin:
            skipped.append(eid)
            continue
        fm = fin[-1]['margin_home']
        slate = et_date(rs[0]['start_utc'])
        for r in rs:
            if r.get('is_final') or r.get('status') != 'in':
                continue
            m = r.get('margin_home')
            if m is None or m == 0:
                continue
            per = int(r['period'])
            sec = float(r['sec_remaining'])
            rows.append(dict(
                event_id=eid, slate_date=slate,
                fetched_at=r['fetched_at'],
                ts=pd.to_datetime(r['fetched_at'], utc=True),
                period=per, sec=sec,
                psec=sec - 720.0 * (4 - per) if per <= 4 else sec,
                sec_game=sec + 720.0 * (4 - per) if per <= 4 else -sec,
                margin=abs(float(m)), margin_home=int(m),
                leader='home' if m > 0 else 'away',
                leader_won=int((m > 0 and fm > 0) or (m < 0 and fm < 0)),
                final_margin=int(fm), home=r.get('home_abbr'),
                away=r.get('away_abbr'), start_utc=r['start_utc']))
    st = pd.DataFrame(rows).sort_values(['event_id', 'ts']).reset_index(drop=True)

    recs = []
    with gzip.open(PRICE, 'rt') as f:
        for line in f:
            d = json.loads(line)
            if d.get('market') == 'ML':
                recs.append(d)
    pr = pd.DataFrame(recs)
    pr['ts'] = pd.to_datetime(pr['ts'], utc=True)
    out = []
    for (eid, ts, sel), g in pr.groupby(['event_id', 'ts', 'selection']):
        y = g[g.side == 'YES']
        n = g[g.side == 'NO']
        if len(y) == 0 or len(n) == 0:
            continue
        yy, nn = y.iloc[0], n.iloc[0]
        out.append(dict(event_id=eid, ts=ts, selection=sel,
                        ask_yes=float(yy.ask), ask_no=float(nn.ask),
                        spread=float(yy.ask + nn.ask - 1.0),
                        y_yes=int(yy.y), model_yes=float(yy.model)))
    q = pd.DataFrame(out)
    stcols = ['event_id', 'slate_date', 'ts', 'period', 'sec', 'psec', 'sec_game',
              'margin', 'leader', 'leader_won', 'final_margin', 'home', 'away', 'start_utc']
    ss = st[stcols].rename(columns={'ts': 'state_ts'}).sort_values('state_ts')
    pieces = []
    for sel in ['home', 'away']:
        qs = q[q.selection == sel].sort_values('ts')
        m = pd.merge_asof(qs, ss, left_on='ts', right_on='state_ts', by='event_id',
                          direction='backward', tolerance=pd.Timedelta('120s'))
        m['sel_leader'] = (m['leader'] == sel)
        pieces.append(m)
    j = pd.concat(pieces, ignore_index=True)
    j = j[j['sel_leader'] & j['state_ts'].notna()].copy()
    j['age_state_s'] = (j['ts'] - j['state_ts']).dt.total_seconds()

    st.to_parquet(WORK / 'holdout_states.parquet', index=False)
    j.to_parquet(WORK / 'holdout_quotes.parquet', index=False)
    (WORK / 'holdout_meta.json').write_text(json.dumps(dict(
        n_games=len(ev) - len(skipped), skipped_no_final=skipped,
        n_states=len(st), n_dates=sorted(st.slate_date.unique().tolist()),
        n_quotes=len(j), quote_dates=sorted(j.slate_date.unique().tolist()),
        quote_games=int(j.event_id.nunique()),
        outcome_mismatch=int((j.y_yes != j.leader_won).sum()),
        raw_ml_rows=len(pr)), indent=2))
    print(json.dumps(dict(n_games=len(ev) - len(skipped), n_states=len(st),
                          n_quotes=len(j), quote_games=int(j.event_id.nunique()),
                          quote_dates=sorted(j.slate_date.unique().tolist()),
                          outcome_mismatch=int((j.y_yes != j.leader_won).sum()))))


if __name__ == '__main__':
    main()
