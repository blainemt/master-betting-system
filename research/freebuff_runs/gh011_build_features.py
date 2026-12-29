#!/usr/bin/env python3
"""Build player-game and team-game injury-report hazard features from the parsed
official NBA injury-report snapshot table (gh011_work/gh011_injury_snapshots.parquet).

Timeline uses only report editions published at or before tip (no post-tip leak).
Freeze = tip - 60 minutes. Status "at freeze" is the last edition strictly before freeze.
Late changes are editions from freeze through tip (inclusive).
Outputs:
  gh011_work/gh011_player_hazard.parquet
  gh011_work/gh011_team_load.parquet
"""
import os
import sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, 'gh011_work')
sys.path.insert(0, HERE)
from gh011_common import norm_name  # noqa: E402

AVAIL = {'Available', 'Probable'}


def classify(prev, new):
    if new == 'Out':
        if prev == 'Not Listed':
            return 'newly_listed_out'
        if prev == 'Questionable':
            return 'q_to_out'
        if prev == 'Doubtful':
            return 'd_to_out'
        if prev in AVAIL:
            return 'avail_to_out'
        return 'other_to_out'
    if new in ('Questionable', 'Doubtful'):
        if prev == 'Not Listed':
            return 'newly_listed_qd'
        if prev in AVAIL:
            return 'avail_to_qd'
        return 'downgrade_to_qd'
    if new in AVAIL:
        if prev in ('Out', 'Doubtful', 'Questionable'):
            return 'upgrade_to_available'
        if prev == 'Not Listed':
            return 'newly_listed_available'
        return 'other_to_available'
    return 'other'


def main():
    s = pd.read_parquet(os.path.join(WORK, 'gh011_injury_snapshots.parquet'))
    s['report_dt'] = pd.to_datetime(s.report_utc, utc=True)
    s['tip_dt'] = pd.to_datetime(s.tip_utc, utc=True)
    s['player_norm'] = s.player.map(norm_name)
    # Keep only pre-tip editions for timeline; use all snapshots for game/tip metadata
    s = s.sort_values(['game_date', 'report_dt'])

    player_rows = []
    team_rows = []
    for gd, grp in s.groupby('game_date', sort=True):
        ts = sorted(grp.report_dt.unique())
        ts_arr = np.array(ts, dtype='datetime64[ns]')
        # last row per player-snapshot
        g = grp.drop_duplicates(['player_norm', 'report_dt'], keep='last')
        piv = g.pivot_table(index='player_norm', columns='report_dt', values='status', aggfunc='last')
        piv = piv.reindex(columns=ts).fillna('Not Listed')
        team_by_player = (g.dropna(subset=['team']).groupby('player_norm')['team']
                          .agg(lambda x: x.mode().iloc[0] if len(x.mode()) else '').to_dict())
        tip_by_player = g.groupby('player_norm')['tip_dt'].first().to_dict()
        # Also game-level tip per team full name
        tip_by_team = {}
        for (tm, tip), sub in g.groupby(['team', 'tip_dt']):
            if tm:
                tip_by_team.setdefault(tm, tip)
        # team load from all listed players at freeze: need per-player freeze status/tip; compute status matrix first
        # We'll collect per-player records, then aggregate team loads after.
        game_players = {}
        for p in piv.index:
            tip = tip_by_player.get(p)
            if tip is None:
                # derive from team's game tip
                tm = team_by_player.get(p)
                tip = tip_by_team.get(tm)
            if tip is None or pd.isna(tip):
                continue
            freeze = tip - pd.Timedelta(minutes=60)
            st = piv.loc[p]
            arr = st.values
            # last edition strictly before freeze
            idx_f = np.where(ts_arr < np.datetime64(freeze))[0]
            if len(idx_f):
                i_f = idx_f[-1]
            else:
                i_f = 0
            status_f = arr[i_f]
            # last edition <= tip
            idx_p = np.where(ts_arr <= np.datetime64(tip))[0]
            i_p = idx_p[-1] if len(idx_p) else i_f
            status_p = arr[i_p]
            # changes through pre-tip window
            changes = []
            for i in range(1, len(arr)):
                if arr[i] != arr[i - 1]:
                    changes.append((ts[i], arr[i - 1], arr[i]))
            # last change before freeze
            ch_before = [c for c in changes if c[0] < freeze]
            if ch_before:
                t_last, prev_last, new_last = ch_before[-1]
                hrs = (freeze - t_last).total_seconds() / 3600.0
                no_change = 0
            else:
                t_last, prev_last, new_last = None, 'Not Listed', status_f
                hrs = (freeze - ts[0]).total_seconds() / 3600.0
                no_change = 1
            hrs = float(np.clip(hrs, 0, 72))
            ch_after = [c for c in changes if c[0] >= freeze and c[0] <= tip]
            late_out = [c for c in ch_after if c[2] == 'Out']
            late_up = [c for c in ch_after if c[2] in AVAIL]
            late_qd = [c for c in ch_after if c[2] in ('Questionable', 'Doubtful')]
            late_out_final = int(status_f != 'Out' and status_p == 'Out')
            first_out_min = ((tip - late_out[0][0]).total_seconds() / 60.0) if late_out else np.nan
            rec = dict(
                game_date=gd, player_norm=p, team_name=team_by_player.get(p, ''),
                tip_utc=tip.isoformat(),
                status_at_freeze=status_f, status_pre_tip=status_p,
                status_freeze_eq_pretip=int(status_f == status_p),
                any_change_after_freeze=int(status_f != status_p),
                n_changes_after_freeze=len(ch_after),
                late_out_after_freeze=int(len(late_out) > 0),
                late_to_out_final=late_out_final,
                late_out_from_q=int(any(c[1] == 'Questionable' for c in late_out)),
                late_out_from_d=int(any(c[1] == 'Doubtful' for c in late_out)),
                late_out_new=int(any(c[1] == 'Not Listed' for c in late_out)),
                late_out_from_avail=int(any(c[1] in AVAIL for c in late_out)),
                late_upgrade_after_freeze=int(len(late_up) > 0),
                late_qd_after_freeze=int(len(late_qd) > 0),
                first_out_min_before_tip=first_out_min,
                hours_since_last_change_at_freeze=hrs,
                no_change_before_freeze=no_change,
                last_change_type_before_freeze=classify(prev_last, new_last),
                last_change_before_freeze_min=(freeze - t_last).total_seconds() / 60.0 if t_last is not None else np.nan,
            )
            game_players[p] = rec
            player_rows.append(rec)

        # Team load from all report players with a valid tip for this game date
        dfp = pd.DataFrame(list(game_players.values()))
        if len(dfp):
            dfp['team_name'] = dfp['team_name'].fillna('')
            # map missing team to '' group; only aggregate non-empty
            dp = dfp[dfp.team_name != '']
            agg = dp.groupby('team_name').agg(
                team_n_players=('player_norm', 'size'),
                team_n_out_freeze=('status_at_freeze', lambda x: int((x == 'Out').sum())),
                team_n_q_freeze=('status_at_freeze', lambda x: int((x == 'Questionable').sum())),
                team_n_d_freeze=('status_at_freeze', lambda x: int((x == 'Doubtful').sum())),
                team_n_p_freeze=('status_at_freeze', lambda x: int((x == 'Probable').sum())),
                team_n_a_freeze=('status_at_freeze', lambda x: int((x == 'Available').sum())),
                team_n_listed_freeze=('status_at_freeze', lambda x: int((x != 'Not Listed').sum())),
                team_n_late_out=('late_to_out_final', 'sum'),
                team_n_late_out_q=('late_out_from_q', 'sum'),
                team_n_late_upgrade=('late_upgrade_after_freeze', 'sum'),
                team_n_any_change=('any_change_after_freeze', 'sum'),
            ).reset_index()
            agg['game_date'] = gd
            team_rows.append(agg)

    ph = pd.DataFrame(player_rows)
    ph['team_load_key'] = ph.get('team_name', '')
    tl = pd.concat(team_rows, ignore_index=True) if team_rows else pd.DataFrame()
    ph.to_parquet(os.path.join(WORK, 'gh011_player_hazard.parquet'), index=False)
    tl.to_parquet(os.path.join(WORK, 'gh011_team_load.parquet'), index=False)
    print('player hazard rows', len(ph), 'game dates', ph.game_date.nunique())
    print('team load rows', len(tl))
    print('status_at_freeze', ph.status_at_freeze.value_counts().to_dict())
    print('late_to_out_final', ph.late_to_out_final.sum(),
          'q->out', ph.late_out_from_q.sum(), 'd->out', ph.late_out_from_d.sum(),
          'new->out', ph.late_out_new.sum(), 'upgrade after freeze', ph.late_upgrade_after_freeze.sum())
    print(ph[(ph.game_date >= '2026-12-01') & (ph.game_date <= '2026-12-16')].late_to_out_final.sum(),
          'late to out in Dec 2026')


if __name__ == '__main__':
    main()
