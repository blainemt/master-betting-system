"""As-of (strictly earlier date) team and player situational features for nhl_situ. See research/nhl_factors/FEATURES.md."""
from collections import defaultdict, deque
import numpy as np, pandas as pd
from models.nhl_situ import geo
from models.nhl_situ.parse import CACHE


class EW:
    def __init__(self, hl): self.w = 1 - 2 ** (-1 / hl); self.v = {}
    def up(self, k, x):
        if x is None or not np.isfinite(x): return
        self.v[k] = x if k not in self.v else (1 - self.w) * self.v[k] + self.w * x
    def get(self, k, d=np.nan): return self.v.get(k, d)


def team_features(tg, pg):
    tg = tg.sort_values(['date', 'gid', 'home']).reset_index(drop=True)
    modal_venue = tg[tg.home].groupby(['season', 'team']).venue.agg(lambda s: s.mode().iloc[0]).to_dict()
    tg['neutral'] = [h and v != modal_venue.get((s, t)) for h, v, s, t in zip(tg.home, tg.venue, tg.season, tg.team)]
    # venue owner (arena team) — neutral sites have no coordinates
    arena = {}
    for gid, g in tg.groupby('gid'):
        h = g[g.home].iloc[0]; arena[gid] = None if h.neutral else h.team
    lineup = pg.groupby(['gid', 'team']).apply(lambda d: dict(zip(d.pid, zip(d.pos, d.toi))), include_groups=False).to_dict()
    hist = defaultdict(list)                       # team -> list of team-game dicts (prior)
    ew10 = defaultdict(lambda: EW(10)); ew20 = defaultdict(lambda: EW(20))
    cb = defaultdict(lambda: [0., 0.])              # EW counts trailing after 2: [n, earned]
    gstarts = defaultdict(lambda: defaultdict(int))  # (team,season) -> goalie -> starts
    gshots = defaultdict(list)                       # goalie -> [(date, sa)]
    ref = defaultdict(lambda: [0, 0.])               # ref -> [games, penalties]
    lg = defaultdict(float)                          # league running sums
    rink_tot = defaultdict(lambda: [0., 0])          # arena -> [sog both teams, games]
    team_rink = defaultdict(lambda: defaultdict(lambda: [0., 0]))  # team -> arena -> [sog_f, n]
    rink_clubs = defaultdict(lambda: defaultdict(int))
    out = []
    for date, day in tg.groupby('date', sort=True):
        D = pd.Timestamp(date)
        for r in day.itertuples():
            t = r.team; H = hist[t]; x = dict(gid=r.gid, team=t, opp=r.opp, home=r.home, date=date, season=r.season)
            last = H[-1] if H else None
            x['n_prior'] = len(H)
            x['rest'] = min(4, (D - pd.Timestamp(last['date'])).days) if last else np.nan
            x['b2b'] = float(x['rest'] == 1) if last else np.nan
            x['three_in_four'] = float(sum((D - pd.Timestamp(h['date'])).days <= 3 for h in H[-2:]) >= 2) if len(H) >= 2 else np.nan
            cur, prv = arena[r.gid], (arena[last['gid']] if last else None)
            if cur and prv:
                x['tz_shift'] = abs(geo.tz(cur) - geo.tz(prv)); x['east_shift'] = max(0, geo.tz(cur) - geo.tz(prv)); x['travel_km'] = geo.km(prv, cur)
            else:
                x['tz_shift'] = x['east_shift'] = x['travel_km'] = np.nan
            trip = 0
            for h in reversed(H):
                if h['home']: break
                trip += 1
            x['trip_idx'] = 0 if r.home else trip + 1
            x['homecoming'] = float(r.home and trip >= 4)
            # goalie (CTK identity)
            st = gstarts[(t, r.season)]; tot = sum(st.values())
            x['backup'] = float(st.get(r.goalie, 0) / tot < 0.4) if tot >= 5 else np.nan
            x['goalie_b2b'] = float(bool(last) and x['rest'] == 1 and last['goalie'] == r.goalie)
            x['g_workload'] = sum(sa for d0, sa in gshots[r.goalie] if 1 <= (D - d0).days <= 7)
            # luck / process
            L = H[-10:]
            if len(L) >= 5:
                sf, sa = sum(h['sog_f'] for h in L), sum(h['sog_a'] for h in L)
                x['pdo10'] = sum(h['gf'] for h in L) / sf + 1 - sum(h['ga'] for h in L) / sa - 1
                x['sh10'] = sum(h['gf'] for h in L) / sf - (lg['g'] / lg['s'] if lg['s'] else .1)
            else: x['pdo10'] = x['sh10'] = np.nan
            S = [h for h in H if h['season'] == r.season]
            if len(S) >= 3:
                sf = sum(h['sog_f'] for h in S); sa = sum(h['sog_a'] for h in S); gf = sum(h['gf'] for h in S); ga = sum(h['ga'] for h in S)
                x['shot_minus_goal'] = (sf + 300) / (sf + sa + 600) - (gf + 30) / (gf + ga + 60)
            else: x['shot_minus_goal'] = np.nan
            lrate = lg['cb_e'] / lg['cb_n'] if lg['cb_n'] else .3
            n, e = cb[t]; x['comeback'] = (e + 20 * lrate) / (n + 20)
            for k in ('pull_secs', 'en_gf', 'en_ga', 'ppg_for', 'ppg_against', 'pens_drawn', 'gf', 'ga'): x[k] = ew20[t].get(k)
            for k in ('block_rate', 'hits', 'fo_pct', 'gf10'): x[k] = ew10[t].get(k)
            # depth: missing regulars (CTK lineup)
            lu = lineup.get((r.gid, t), {}); app = defaultdict(list); pos = {}
            for h in [h for h in H if h['season'] == r.season][-10:]:
                for pid, (p, toi) in lineup.get((h['gid'], t), {}).items(): app[pid].append(toi); pos[pid] = p
            reg = {pid: np.mean(v) for pid, v in app.items() if len(v) >= 7}
            for P in ('F', 'D'): x['miss_toi_' + P] = sum(v for pid, v in reg.items() if pos[pid] == P and pid not in lu) / 60
            bs = []
            for h in H[-5:]:
                f = sorted([toi for p, toi in lineup.get((h['gid'], t), {}).values() if p == 'F'], reverse=True)
                if len(f) >= 12: bs.append(sum(f[9:12]) / sum(f))
            x['bottom_share'] = np.mean(bs) if bs else np.nan
            # refs (CTK assignment)
            lm = lg['pens'] / lg['games'] if lg['games'] else 7.
            rr = [(ref[n][1] + 20 * lm) / (ref[n][0] + 20) for n in (r.refs or [])]
            x['ref_rate'] = np.mean(rr) if rr else np.nan
            # rink factor for arena
            if cur:
                num, ng = rink_tot[cur]; exp = 0.
                for club, nat in rink_clubs[cur].items():
                    outside = [v for a, v in team_rink[club].items() if a != cur]; nn = sum(v[1] for v in outside)
                    exp += nat * (sum(v[0] for v in outside) / nn if nn else 30.)
                x['rink_sog'] = (num + 600) / (exp + 600) if ng else 1.
            else: x['rink_sog'] = np.nan
            x['divisional'] = float(geo.division(t) == geo.division(r.opp))
            out.append(x)
        # update after the whole day
        for r in day.itertuples():
            t = r.team; d = r._asdict(); hist[t].append(d)
            e10, e20 = ew10[t], ew20[t]
            for k in ('pull_secs', 'en_gf', 'en_ga', 'ppg_for', 'ppg_against', 'gf', 'ga'): e20.up(k, getattr(r, k))
            e20.up('pens_drawn', r.opp_pens)
            e10.up('block_rate', r.blocks_made / r.ca if r.ca else np.nan); e10.up('hits', r.hits)
            e10.up('fo_pct', r.fo_won / r.fo_total if r.fo_total else np.nan); e10.up('gf10', r.gf)
            if r.trail2:
                cb[t][0] = .98 * cb[t][0] + 1; cb[t][1] = .98 * cb[t][1] + (r.res_pts > 0)
                lg['cb_n'] += 1; lg['cb_e'] += r.res_pts > 0
            else:
                cb[t][0] *= 1; 
            if r.goalie: gstarts[(t, r.season)][r.goalie] += 1; gshots[r.goalie].append((pd.Timestamp(r.date), r.goalie_sa))
            lg['g'] += r.gf; lg['s'] += r.sog_f
            cur = arena[r.gid]
            if cur:
                team_rink[t][cur][0] += r.sog_f; team_rink[t][cur][1] += 1; rink_clubs[cur][t] += 1
                if r.home: rink_tot[cur][0] += r.sog_f + r.sog_a; rink_tot[cur][1] += 1
            if r.home:
                for n in (r.refs or []): ref[n][0] += 1; ref[n][1] += r.pens + r.opp_pens
                if r.refs: lg['pens'] += r.pens + r.opp_pens; lg['games'] += 1
    return pd.DataFrame(out)


def player_features(pg, tg):
    """oz_share (last 15 GP, shrunk k=20 to .5), pp_share5, pp_promo, prior avg TOI. Strictly earlier dates."""
    dates = tg.drop_duplicates('gid').set_index('gid').date
    pg = pg.assign(date=pg.gid.map(dates)).sort_values(['date', 'gid'])
    team_games = tg.sort_values('date').groupby('team').gid.apply(list).to_dict()
    tpp = pg.groupby(['gid', 'team']).team_pp_sec.first().to_dict()
    ppsec = {(g, p): s for g, p, s in zip(pg.gid, pg.pid, pg.pp_sec)}
    phist = defaultdict(lambda: deque(maxlen=15)); thist = defaultdict(lambda: deque(maxlen=10))
    out = []
    for date, day in pg.groupby('date', sort=True):
        for r in day.itertuples():
            H = phist[r.pid]; oz = sum(h[0] for h in H); dz = sum(h[1] for h in H)
            prior_team = [g for g in team_games[r.team] if dates[g] < date]
            def share(gs):
                num = sum((ppsec.get((g, r.pid)) or 0) for g in gs); den = sum((tpp.get((g, r.team)) or 0) for g in gs)
                return num / den if den else np.nan
            s5 = share(prior_team[-5:]); last = share(prior_team[-1:]); prev = share(prior_team[-6:-1])
            out.append(dict(gid=r.gid, pid=r.pid, oz_share=(oz + 10) / (oz + dz + 20) if H else np.nan,
                            pp_share5=s5, pp_promo=last - prev if np.isfinite(last) and np.isfinite(prev) else np.nan,
                            toi_prior=np.mean(thist[r.pid]) if thist[r.pid] else np.nan))
        for r in day.itertuples():
            phist[r.pid].append((r.oz, r.dz)); thist[r.pid].append(r.toi)
    return pd.DataFrame(out)


if __name__ == '__main__':
    tg = pd.read_pickle(f'{CACHE}/team_games.pkl'); pg = pd.read_pickle(f'{CACHE}/player_games.pkl')
    tf = team_features(tg, pg); tf.to_pickle(f'{CACHE}/team_feats.pkl')
    pf = player_features(pg, tg); pf.to_pickle(f'{CACHE}/player_feats.pkl')
    print(tf.describe().T[['count', 'mean', 'std', 'min', 'max']].to_string()); print(pf.describe().T.to_string())
