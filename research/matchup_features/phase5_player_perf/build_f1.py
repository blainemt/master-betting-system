"""Family 1: teammate-out minutes / usage / assist / rebound redistribution (strictly pre-game features).
Inputs (read-only): data/nba_factors/player_features.pkl (full box score, players who played).
Absence = a team 'regular' who does not appear in the team's box score.
  regular at team game k: played for this team in >=3 of the team's previous 10 games, mean minutes >=12 in those
  appearances, and his most recent appearance for ANY team before game k was for this team (trade guard).
Two absence flags per regular:
  ORACLE  : not in target-game box (uses the target-game box -> NOT pre-game; upper bound only).
  PRE     : did not play in the team's previous game (known before tip, no target-game info).
  (PRE is a prediction that he stays out; PRE & played-target cases are 'returns' and are scored as PRE anyway.)
Vacated mass per team-game = sum of absent regulars' prior per-game averages (min, usage=FGA+.44FTA+TOV, pts, ast, reb, oreb, dreb, tpm, tpa)
over their last 10 appearances. Player-level features use the DELTA vs the player's own recent context
(mean ORACLE vacated mass over the player's previous 10 team games he played, which is all past information),
times the player's share of that stat among regulars expected to be present.
Output: cache/f1_player_game.parquet keyed by (gid, pid).
"""
import pandas as pd, numpy as np, os
H = os.path.dirname(os.path.abspath(__file__))
X = ['min','usg','pts','ast','reb','oreb','dreb','tpm','tpa','fga']
def main():
    pf = pd.read_pickle('/workspace/master-betting/data/nba_factors/player_features.pkl')
    pf = pf[pf.season.isin([2023,2024,2025])].copy()
    pf['gid'] = pf.gid.astype(str); pf['pid'] = pf.pid.astype(str)
    pf['usg'] = pf.fga + 0.44*pf.fta + pf.tov
    pf['pg'] = pf.pos.map(lambda p: 'C' if p in ('C',) else ('G' if p in ('G','PG','SG') else 'F'))
    pos = pf.groupby('pid').pg.agg(lambda s: s.mode().iloc[0])
    # team schedule
    tgames = pf[['gid','team','date','season']].drop_duplicates(['gid','team']).sort_values(['team','date','gid'])
    tgames['k'] = tgames.groupby('team').cumcount()
    app = pf.set_index(['gid','pid'])
    # last appearance team per player by date (any team)
    pfs = pf.sort_values(['date','gid'])
    rows = []; teamvac = {}
    for team, tgm in tgames.groupby('team'):
        tgm = tgm.reset_index(drop=True)
        P = pf[pf.team == team]
        played = {g: set(d.pid) for g, d in P.groupby('gid')}
        stats = {g: d.set_index('pid')[X] for g, d in P.groupby('gid')}
        for k in range(len(tgm)):
            g, date, season = tgm.gid[k], tgm.date[k], tgm.season[k]
            prev = tgm.iloc[max(0, k-10):k]; prev = prev[prev.season == season]
            if len(prev) < 3: 
                teamvac[(g, team)] = None; continue
            cnt = {}
            for pg in prev.gid: 
                for p in played.get(pg, ()): cnt[p] = cnt.get(p, 0) + 1
            cand = [p for p, c in cnt.items() if c >= 3]
            regs = {}
            for p in cand:
                hist = pd.concat([stats[pg].loc[[p]] for pg in prev.gid if p in played.get(pg, ())])
                if hist['min'].mean() < 12: continue
                regs[p] = hist.mean()
            # trade guard: last appearance before date (any team) must be this team
            if regs:
                last = pfs[(pfs.pid.isin(list(regs))) & (pfs.date < date)].groupby('pid').team.last()
                regs = {p: v for p, v in regs.items() if last.get(p) == team}
            # trade guard (oracle): plays for another team on the target date
            other = set(pf[(pf.date == date) & (pf.team != team) & pf.pid.isin(list(regs))].pid)
            last_g = prev.gid.iloc[-1] if len(prev) else None
            tgt = played.get(g, set())
            out = {}
            for p, v in regs.items():
                if p in other: continue
                o_or = p not in tgt
                o_pre = (last_g is not None) and (p not in played.get(last_g, set()))
                out[p] = (o_or, o_pre, v)
            teamvac[(g, team)] = out
    # per team-game vacated totals
    tv = []
    for (g, team), out in teamvac.items():
        if out is None: continue
        r = dict(gid=g, team=team, n_reg=len(out))
        for flag, idx in (('or', 0), ('pre', 1)):
            sel = [v[2] for v in out.values() if v[idx]]
            for x in X: r[f'vac_{x}_{flag}'] = float(sum(s[x] for s in sel)) if sel else 0.0
            r[f'n_out_{flag}'] = len(sel)
            for pgp in ('G','F','C'):
                r[f'vac_min_{flag}_{pgp}'] = float(sum(v[2]['min'] for p, v in out.items() if v[idx] and pos.get(p) == pgp))
        tv.append(r)
    TV = pd.DataFrame(tv)
    # per player-game: player prior share among expected-present regulars, delta vs own recent context
    regstat = {}
    for (g, team), out in teamvac.items():
        if out is None: continue
        for flag, idx in (('or', 0), ('pre', 1)):
            pres = {p: v[2] for p, v in out.items() if not v[idx]}
            tot = {x: sum(s[x] for s in pres.values()) for x in X}
            for p, s in pres.items():
                regstat[(g, p, flag)] = {x: (s[x] / tot[x] if tot[x] > 0 else np.nan) for x in X}
    pg = pf[['gid','pid','team','date','season']].merge(TV, on=['gid','team'], how='left').sort_values(['pid','date'])
    # own recent context: mean ORACLE vacated mass over the player's previous 10 games (past games, legit)
    for x in ['min','usg','pts','ast','reb','oreb','dreb','tpm']:
        pg[f'ctx_{x}'] = pg.groupby('pid')[f'vac_{x}_or'].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    pg['ctx_n_out'] = pg.groupby('pid')['n_out_or'].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    for flag in ('or', 'pre'):
        sh = pd.DataFrame([dict(gid=g, pid=p, **{f'sh_{x}_{flag}': v[x] for x in X}) for (g, p, f), v in regstat.items() if f == flag])
        pg = pg.merge(sh, on=['gid','pid'], how='left')
        for x in ['min','usg','pts','ast','reb','oreb','dreb','tpm']:
            pg[f'd_vac_{x}_{flag}'] = pg[f'vac_{x}_{flag}'] - pg[f'ctx_{x}']
            pg[f'boost_{x}_{flag}'] = pg[f'd_vac_{x}_{flag}'] * pg[f'sh_{x}_{flag}']
        pg[f'd_nout_{flag}'] = pg[f'n_out_{flag}'] - pg['ctx_n_out']
    pg['pos3'] = pg.pid.map(pos)
    for flag in ('or','pre'):
        pg[f'vac_min_samepos_{flag}'] = np.select([pg.pos3 == 'G', pg.pos3 == 'F', pg.pos3 == 'C'],
            [pg[f'vac_min_{flag}_G'], pg[f'vac_min_{flag}_F'], pg[f'vac_min_{flag}_C']], np.nan)
    pg.to_parquet(os.path.join(H, 'cache', 'f1_player_game.parquet'))
    TV.to_parquet(os.path.join(H, 'cache', 'f1_team_game.parquet'))
    print(pg.shape, TV.shape); print(TV[['n_out_or','n_out_pre','vac_min_or','vac_min_pre']].describe().T)
    print('oracle/pre agreement', pd.crosstab(TV.n_out_or > 0, TV.n_out_pre > 0))
if __name__ == '__main__': main()
