#!/usr/bin/env python3
"""AFL-23 cloud staging: parse new causal sources and join onto AFL-19 board/legs."""
import os, sys, json, re, tarfile, sqlite3, hashlib, unicodedata, collections, math, glob
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd

IN = Path(os.environ.get('AGENT37_INPUT_DIR', '.')); OUT = Path(os.environ.get('AGENT37_OUTPUT_DIR', '.'))
OUT.mkdir(parents=True, exist_ok=True)
PT = ZoneInfo('America/Los_Angeles')
CUT_PT = datetime(2026, 12, 27, 0, 0, tzinfo=PT).timestamp()
MAX = '2026-12-26'
AUD = collections.OrderedDict()

X = IN
print('compact inputs', sorted(p.name for p in IN.rglob('*') if p.is_file()), flush=True)

def find(n):
    h = sorted(X.rglob(n))
    if not h: raise FileNotFoundError(n)
    return h[0]

def norm(x):
    x = unicodedata.normalize('NFKD', str(x)).encode('ascii', 'ignore').decode().lower()
    x = re.sub(r'\b(jr|sr|ii|iii|iv)\b', ' ', x.replace('.', ' ').replace("'", ''))
    return re.sub(r'[^a-z]+', ' ', x).strip()

def pt_date(ts):
    return datetime.fromtimestamp(ts, PT).strftime('%Y-%m-%d')

def iso_ts(s):
    if s is None: return None
    s = str(s).strip()
    if not s: return None
    try:
        if s.endswith('Z'): s = s[:-1] + '+00:00'
        d = datetime.fromisoformat(s)
        if d.tzinfo is None: d = d.replace(tzinfo=timezone.utc)
        return d.timestamp()
    except Exception:
        return None

# ---------------- injury reports (compact, extracted locally from archive + raw sources) ----------------
REP = pd.read_parquet(find('injury_reports_compact.parquet'))
IR = pd.read_parquet(find('injury_rows_compact.parquet'))
stats = collections.Counter(parsed_reports=len(REP))
assert (REP.ts < CUT_PT).all()
assert (REP.pt_date <= MAX).all()

REP = pd.DataFrame(reports); IR = pd.DataFrame(rows)
IR = IR.merge(REP[['rid', 'ts', 'pt_date']], on='rid', how='left')
IR['nplayer'] = IR.player.map(norm)
IR['status_l'] = IR.status.astype(str).str.lower().str.strip()
AUD['injury_files'] = dict(stats)
AUD['injury_reports'] = dict(n=len(REP), by_sport=REP.sport.value_counts().to_dict(), by_src=REP.src.value_counts().to_dict(),
                             min_pt=REP.pt_date.min(), max_pt=REP.pt_date.max(), ts_src=REP.ts_src.value_counts().to_dict())
AUD['injury_rows'] = dict(n=len(IR), status=IR.groupby(['sport', 'status_l']).size().rename('n').reset_index().to_dict('records'))
AUD['injury_report_dates'] = REP.groupby(['sport', 'pt_date']).size().rename('n').reset_index().to_dict('records')
print('injuries', len(REP), len(IR), flush=True)

# ---------------- lineups.db snapshot ----------------
DFO = pd.read_parquet(find('dfo_lines_compact.parquet')); RW = pd.read_parquet(find('rw_proj_minutes_compact.parquet'))
for D, cols in [(DFO, ['captured_at', 'updatedAt']), (RW, ['captured_at'])]:
    for c in cols:
        D[c + '_ts'] = D[c].map(iso_ts)
AUD['lineups_raw'] = dict(dfo_rows=len(DFO), rw_rows=len(RW), dfo_snapshot_max=DFO.snapshot_day.max(), rw_snapshot_max=RW.snapshot_day.max())
dfo_bad = int((DFO.snapshot_day.astype(str) > MAX).sum()); rw_bad = int((RW.snapshot_day.astype(str) > MAX).sum())
DFO = DFO[DFO.snapshot_day.astype(str) <= MAX].copy(); RW = RW[RW.snapshot_day.astype(str) <= MAX].copy()
# captured_at PT date must be <= cutoff too (Dec 27 UTC captures on Dec 26 PT are allowed)
DFO['cap_pt'] = DFO.captured_at_ts.map(pt_date); RW['cap_pt'] = RW.captured_at_ts.map(pt_date)
AUD['lineups_snapshot_after_cutoff'] = dict(dfo=dfo_bad, rw=rw_bad)
AUD['lineups_capture_pt_max'] = dict(dfo=DFO.cap_pt.max(), rw=RW.cap_pt.max())
DFO['nplayer'] = DFO.name.map(norm); RW['nplayer'] = RW.name.map(norm)
print('lineups', len(DFO), len(RW), flush=True)

# ---------------- base tables ----------------
B = pd.read_parquet(find('board19.parquet')); L = pd.read_parquet(find('ticket_legs19.parquet'))
T = pd.read_parquet(find('tickets19.parquet')); W = pd.read_parquet(find('forward_tickets.parquet'))
T20 = pd.read_parquet(find('tickets20.parquet'))
NM = pd.read_parquet(find('nba_pid_names.parquet'))
for D, n in [(B, 'board'), (L, 'legs'), (T, 'tickets')]:
    for c in ['game_date', 'date_max', 'history_date']:
        if c in D:
            v = D[c].dropna().astype(str).str[:10]
            assert int((v >= '2026-12-27').sum()) == 0, (n, c)
for D in (B, L):
    D['game_date'] = D.game_date.astype(str).str[:10]
NM['date'] = NM.date.astype(str).str[:10]
NM = NM[NM.date <= MAX].copy()
NM['nplayer'] = NM.player_name.map(norm)

# decision time
placed = T.set_index('combo').placed_t.to_dict()
L['placed_t'] = L.combo.map(placed)
L['decision_t'] = np.fmin(pd.to_numeric(L.t, errors='coerce'), pd.to_numeric(L.placed_t, errors='coerce'))
L.loc[~np.isfinite(L.decision_t), 'decision_t'] = pd.to_numeric(L.t, errors='coerce')
B['decision_t'] = pd.to_numeric(B.t, errors='coerce')

# team maps
NBA_TEAMS = {'Atlanta Hawks':'ATL','Boston Celtics':'BOS','Brooklyn Nets':'BKN','Charlotte Hornets':'CHA','Chicago Bulls':'CHI','Cleveland Cavaliers':'CLE','Dallas Mavericks':'DAL','Denver Nuggets':'DEN','Detroit Pistons':'DET','Golden State Warriors':'GSW','Houston Rockets':'HOU','Indiana Pacers':'IND','LA Clippers':'LAC','Los Angeles Clippers':'LAC','Los Angeles Lakers':'LAL','Memphis Grizzlies':'MEM','Miami Heat':'MIA','Milwaukee Bucks':'MIL','Minnesota Timberwolves':'MIN','New Orleans Pelicans':'NOP','New York Knicks':'NYK','Oklahoma City Thunder':'OKC','Orlando Magic':'ORL','Philadelphia 76ers':'PHI','Phoenix Suns':'PHX','Portland Trail Blazers':'POR','Sacramento Kings':'SAC','San Antonio Spurs':'SAS','Toronto Raptors':'TOR','Utah Jazz':'UTA','Washington Wizards':'WAS'}
RW_TEAMS = {'Hawks':'ATL','Celtics':'BOS','Nets':'BKN','Hornets':'CHA','Bulls':'CHI','Cavaliers':'CLE','Mavericks':'DAL','Nuggets':'DEN','Pistons':'DET','Warriors':'GSW','Rockets':'HOU','Pacers':'IND','Clippers':'LAC','Lakers':'LAL','Memphis':'MEM','Grizzlies':'MEM','Heat':'MIA','Bucks':'MIL','Timberwolves':'MIN','Pelicans':'NOP','Knicks':'NYK','Thunder':'OKC','Magic':'ORL','76ers':'PHI','Sixers':'PHI','Suns':'PHX','Trail Blazers':'POR','Blazers':'POR','Kings':'SAC','Spurs':'SAS','Raptors':'TOR','Jazz':'UTA','Wizards':'WAS'}
IR.loc[IR.sport == 'NBA', 'team_abbr'] = IR.loc[IR.sport == 'NBA', 'team_name'].map(NBA_TEAMS)
RW['team_abbr'] = RW.team.map(RW_TEAMS)
AUD['team_unmapped'] = dict(nba_inj=int(IR[(IR.sport == 'NBA')].team_abbr.isna().sum()), rw=int(RW.team_abbr.isna().sum()),
                            rw_names=sorted(RW[RW.team_abbr.isna()].team.unique().tolist()))

# ---------------- player box history (NBA from names; others from staged? none) ----------------
# NBA team schedule and player appearances
nm = NM[['gid', 'pid', 'team', 'opp', 'date', 'starter', 'min', 'pf', 'nplayer', 'player_name']].copy()
nm['played'] = pd.to_numeric(nm['min'], errors='coerce').fillna(0) > 0
team_games = nm.groupby(['team', 'date']).gid.first().reset_index().sort_values(['team', 'date'])

# ---------------- injury feature join ----------------
QSET = {'questionable', 'game time decision', 'gtd', 'probable', 'doubtful', 'day-to-day', 'day to day', 'dtd'}
OUTSET = {'out', 'injured reserve', 'ir', 'out for season', 'suspension', 'suspended'}
rep_by_sport = {sp: g.sort_values('ts') for sp, g in REP.groupby('sport')}
ir_by_rid = {rid: g for rid, g in IR.groupby('rid')}

def latest_report(sport, dts, tip):
    g = rep_by_sport.get(sport)
    if g is None or not np.isfinite(dts): return None
    lim = dts if not np.isfinite(tip) else min(dts, tip)
    k = np.searchsorted(g.ts.to_numpy(), lim, side='left') - 1
    if k < 0: return None
    return g.iloc[k]

# star teammates: top-3 prior minutes mean over last 10 team games, computed per team/date
star_cache = {}
def stars(team, gdate):
    key = (team, gdate)
    if key in star_cache: return star_cache[key]
    tg = team_games[(team_games.team == team) & (team_games.date < gdate)].tail(10)
    if len(tg) == 0:
        star_cache[key] = set(); return set()
    sub = nm[(nm.team == team) & (nm.gid.isin(set(tg.gid)))]
    m = sub.groupby('nplayer')['min'].mean().sort_values(ascending=False)
    s = set(m.head(3).index); star_cache[key] = s; return s

def injury_feats(D):
    out = collections.defaultdict(list)
    cov = collections.Counter()
    for r in D.itertuples():
        sp = r.sport; res = dict(inj_cov=False, inj_status=None, inj_q=False, inj_out=False, inj_report_age_h=np.nan,
                                 inj_return=False, inj_team_stars_out=0, inj_team_out=0, inj_opp_stars_out=0)
        prop = r.leg_type in ('player_yes', 'player_no')
        if sp in ('NBA', 'NFL'):
            rep = latest_report(sp, r.decision_t, r.tipoff)
            if rep is not None and (r.decision_t - rep.ts) <= 4 * 86400:
                res['inj_cov'] = True
                res['inj_report_age_h'] = (r.decision_t - rep.ts) / 3600
                g = ir_by_rid.get(rep.rid)
                if prop and isinstance(r.hist_player, str) and r.hist_player:
                    pn = norm(r.hist_player)
                    m = g[g.nplayer == pn]
                    if len(m) == 0 and isinstance(r.player_team, str):
                        pass
                    if len(m):
                        st = m.status_l.iloc[0]; res['inj_status'] = st
                        res['inj_q'] = st in QSET
                        res['inj_out'] = st in OUTSET
                    # return: not listed out now, but listed out in some report within prior 21 days
                    if not res['inj_out']:
                        prior = REP[(REP.sport == sp) & (REP.ts < rep.ts) & (REP.ts >= rep.ts - 21 * 86400)]
                        was_out = False; last_out_ts = None
                        for prid in prior.rid:
                            gg = ir_by_rid.get(prid)
                            mm = gg[gg.nplayer == pn]
                            if len(mm) and mm.status_l.iloc[0] in OUTSET:
                                was_out = True; last_out_ts = prior[prior.rid == prid].ts.max()
                        if was_out:
                            gs = getattr(r, 'games_since_missed_game', np.nan)
                            res['inj_return'] = bool(pd.notna(gs) and gs in (1, 2)) or pd.isna(gs)
                if isinstance(r.player_team, str) and sp == 'NBA':
                    outs = g[g.status_l.isin(OUTSET)]
                    tm_out = set(outs[outs.team_abbr == r.player_team].nplayer)
                    res['inj_team_out'] = len(tm_out)
                    st = stars(r.player_team, r.game_date)
                    me = norm(r.hist_player) if isinstance(r.hist_player, str) else ''
                    res['inj_team_stars_out'] = len((tm_out & st) - {me})
        for k, v in res.items(): out[k].append(v)
    for k, v in out.items(): D[k] = v
    return D

B = injury_feats(B); L = injury_feats(L)
print('injury feats done', flush=True)

# ---------------- lineup features ----------------
# NHL DFO: snapshot per team = rows sharing captured_at
dfo_snaps = DFO.groupby(['teamAbbreviation', 'captured_at_ts']).size().reset_index()[['teamAbbreviation', 'captured_at_ts']].sort_values('captured_at_ts')
def dfo_team_snapshot(team, lim):
    s = dfo_snaps[(dfo_snaps.teamAbbreviation == team) & (dfo_snaps.captured_at_ts < lim)]
    if len(s) == 0: return None, None
    cur = s.captured_at_ts.iloc[-1]
    prev = s.captured_at_ts.iloc[-2] if len(s) > 1 else None
    return cur, prev
dfo_groups = {k: g for k, g in DFO.groupby(['teamAbbreviation', 'captured_at_ts'])}
LINE_RANK = {'f1': 1, 'f2': 2, 'f3': 3, 'f4': 4, 'd1': 1, 'd2': 2, 'd3': 3, 'd4': 4}

def nhl_role(g, pn):
    m = g[g.nplayer == pn]
    if len(m) == 0: return None
    ev = m[m.categoryIdentifier == 'ev']
    grp = ev.groupIdentifier.iloc[0] if len(ev) else None
    status = m.injuryStatus.dropna().astype(str).str.lower()
    st = status.iloc[0] if len(status) else None
    gtd = bool((m.gameTimeDecision == 1).any())
    pp1 = bool((m.groupIdentifier == 'pp1').any())
    return dict(grp=grp, status=st, gtd=gtd, pp1=pp1, ir=bool((m.categoryIdentifier == 'oi').any()))

rw_snaps = RW.groupby(['team_abbr', 'captured_at_ts']).size().reset_index()[['team_abbr', 'captured_at_ts']].sort_values('captured_at_ts')
rw_groups = {k: g for k, g in RW.groupby(['team_abbr', 'captured_at_ts'])}

def lineup_feats(D):
    cols = collections.defaultdict(list)
    for r in D.itertuples():
        res = dict(lu_cov=False, lu_age_h=np.nan, nhl_gtd=False, nhl_dtd=False, nhl_demoted=False, nhl_bottom_line=False,
                   nhl_pp1_lost=False, nhl_team_ir=0, nhl_star_missing=False, rw_cov=False, rw_minutes=np.nan,
                   rw_drop_vs_prev=np.nan, rw_drop_vs_mean=np.nan, rw_age_h=np.nan)
        prop = r.leg_type in ('player_yes', 'player_no')
        tip = r.tipoff; dts = r.decision_t
        lim = dts if not np.isfinite(tip) else min(dts, tip)
        pn = norm(r.hist_player) if isinstance(r.hist_player, str) else ''
        if r.sport == 'NHL' and isinstance(r.player_team, str) and np.isfinite(lim):
            cur, prev = dfo_team_snapshot(r.player_team, lim)
            if cur is not None and (lim - cur) <= 3 * 86400:
                g = dfo_groups[(r.player_team, cur)]
                res['lu_cov'] = True; res['lu_age_h'] = (lim - cur) / 3600
                res['nhl_team_ir'] = int(g[g.categoryIdentifier == 'oi'].nplayer.nunique())
                if prop and pn:
                    a = nhl_role(g, pn)
                    if a is not None:
                        res['nhl_gtd'] = a['gtd']; res['nhl_dtd'] = a['status'] == 'dtd'
                        res['nhl_bottom_line'] = a['grp'] in ('f3', 'f4', 'd3', 'd4')
                        if prev is not None:
                            b = nhl_role(dfo_groups[(r.player_team, prev)], pn)
                            if b is not None:
                                ra, rb = LINE_RANK.get(a['grp']), LINE_RANK.get(b['grp'])
                                res['nhl_demoted'] = bool(ra and rb and ra > rb)
                                res['nhl_pp1_lost'] = bool(b['pp1'] and not a['pp1'])
                    else:
                        # player absent from team lineup snapshot: scratched/IR
                        res['nhl_star_missing'] = True
        if r.sport == 'NBA' and isinstance(r.player_team, str) and np.isfinite(lim) and prop and pn:
            s = rw_snaps[(rw_snaps.team_abbr == r.player_team) & (rw_snaps.captured_at_ts < lim)]
            if len(s):
                cur = s.captured_at_ts.iloc[-1]
                if (lim - cur) <= 3 * 86400:
                    g = rw_groups[(r.player_team, cur)]
                    m = g[g.nplayer == pn]
                    if len(m):
                        res['rw_cov'] = True; res['rw_minutes'] = float(m.minutes.iloc[0]); res['rw_age_h'] = (lim - cur) / 3600
                        mm = getattr(r, 'minutes_mean_last_10', np.nan)
                        if pd.notna(mm): res['rw_drop_vs_mean'] = float(mm) - res['rw_minutes']
                        if len(s) > 1:
                            gp = rw_groups[(r.player_team, s.captured_at_ts.iloc[-2])]
                            mp = gp[gp.nplayer == pn]
                            if len(mp): res['rw_drop_vs_prev'] = float(mp.minutes.iloc[0]) - res['rw_minutes']
    return res
    return cols

def lineup_feats(D):
    recs = []
    for r in D.itertuples():
        res = dict(lu_cov=False, lu_age_h=np.nan, nhl_in_snapshot=np.nan, nhl_gtd=False, nhl_dtd=False, nhl_demoted=False, nhl_bottom_line=False,
                   nhl_pp1_lost=False, nhl_team_ir=0, rw_cov=False, rw_minutes=np.nan,
                   rw_drop_vs_prev=np.nan, rw_drop_vs_mean=np.nan, rw_age_h=np.nan)
        prop = r.leg_type in ('player_yes', 'player_no')
        tip = r.tipoff; dts = r.decision_t
        if not np.isfinite(dts):
            recs.append(res); continue
        lim = dts if not np.isfinite(tip) else min(dts, tip)
        pn = norm(r.hist_player) if isinstance(r.hist_player, str) else ''
        if r.sport == 'NHL' and isinstance(r.player_team, str):
            cur, prev = dfo_team_snapshot(r.player_team, lim)
            if cur is not None and (lim - cur) <= 3 * 86400:
                g = dfo_groups[(r.player_team, cur)]
                res['lu_cov'] = True; res['lu_age_h'] = (lim - cur) / 3600
                res['nhl_team_ir'] = int(g[g.categoryIdentifier == 'oi'].nplayer.nunique())
                if prop and pn:
                    a = nhl_role(g, pn)
                    if a is not None:
                        res['nhl_in_snapshot'] = 1.0
                        res['nhl_gtd'] = a['gtd']; res['nhl_dtd'] = a['status'] == 'dtd'
                        res['nhl_bottom_line'] = a['grp'] in ('f3', 'f4', 'd3', 'd4')
                        if prev is not None:
                            b = nhl_role(dfo_groups[(r.player_team, prev)], pn)
                            if b is not None:
                                ra, rb = LINE_RANK.get(a['grp']), LINE_RANK.get(b['grp'])
                                res['nhl_demoted'] = bool(ra and rb and ra > rb)
                                res['nhl_pp1_lost'] = bool(b['pp1'] and not a['pp1'])
                    else:
                        res['nhl_in_snapshot'] = 0.0
        if r.sport == 'NBA' and isinstance(r.player_team, str) and prop and pn:
            s = rw_snaps[(rw_snaps.team_abbr == r.player_team) & (rw_snaps.captured_at_ts < lim)]
            if len(s):
                cur = s.captured_at_ts.iloc[-1]
                if (lim - cur) <= 3 * 86400:
                    g = rw_groups[(r.player_team, cur)]
                    m = g[g.nplayer == pn]
                    if len(m) and pd.notna(m.minutes.iloc[0]):
                        res['rw_cov'] = True; res['rw_minutes'] = float(m.minutes.iloc[0]); res['rw_age_h'] = (lim - cur) / 3600
                        mm = getattr(r, 'minutes_mean_last_10', np.nan)
                        if pd.notna(mm): res['rw_drop_vs_mean'] = float(mm) - res['rw_minutes']
                        if len(s) > 1:
                            gp = rw_groups[(r.player_team, s.captured_at_ts.iloc[-2])]
                            mp = gp[gp.nplayer == pn]
                            if len(mp) and pd.notna(mp.minutes.iloc[0]): res['rw_drop_vs_prev'] = float(mp.minutes.iloc[0]) - res['rw_minutes']
        recs.append(res)
    F = pd.DataFrame(recs, index=D.index)
    for c in F: D[c] = F[c]
    return D

B = lineup_feats(B); L = lineup_feats(L)
print('lineup feats done', flush=True)

# ---------------- nba_factors: officials history, foul rates ----------------
OFF = pd.read_pickle(find('officials.pkl')); OFF['gid'] = OFF.gid.astype(str)
TG = pd.DataFrame(columns=['gid','team','date','pace','pf']); TG['gid'] = TG.gid.astype(str); TG['date'] = TG.date.astype(str).str[:10]
PBP = pd.DataFrame(columns=['gid','team'])
PF = None  # player_features.pkl dropped from bundle: schema-only, unused
AUD['nba_factors_schema'] = dict(player_features_type=type(PF).__name__,
    player_features_shape=None,
    player_features_cols=[],
    team_games_cols=[str(c) for c in TG.columns], tg_date_max=TG.date.max(),
    pbp_cols=[str(c) for c in PBP.columns])
if hasattr(PF, 'columns'):
    for c in PF.columns:
        if 'date' in str(c).lower():
            try: AUD['nba_factors_schema']['pf_' + str(c)] = [str(PF[c].min()), str(PF[c].max())]
            except Exception: pass
    pass

gdate = NM.drop_duplicates('gid').set_index('gid').date.to_dict()
OFF['date'] = OFF.gid.map(gdate)
OFFd = OFF[OFF.date.notna() & (OFF.date <= MAX)].copy()
# team fouls per game
tf = nm.groupby(['gid', 'team']).pf.sum().reset_index()
game_pf = tf.groupby('gid').pf.sum().rename('game_pf').reset_index()
OFx = OFFd.explode('officials').merge(game_pf, on='gid', how='left')
OFx = OFx[OFx.game_pf.notna()]
league_pf = float(game_pf[game_pf.gid.isin(set(OFFd.gid))].game_pf.mean())
ref_stats = OFx.groupby('officials').game_pf.agg(['mean', 'count']).reset_index()
ref_stats['shrunk'] = (ref_stats['mean'] * ref_stats['count'] + league_pf * 20) / (ref_stats['count'] + 20)
AUD['officials'] = dict(games=len(OFFd), date_max=OFFd.date.max(), league_game_pf=league_pf,
                        top_foul_refs=ref_stats.sort_values('shrunk', ascending=False).head(5).astype(str).to_dict('records'),
                        board_nba_games_with_crew=int(B[(B.sport == 'NBA')].gid.dropna().astype(str).isin(set(OFFd.gid)).sum()))
ref_stats.to_parquet(OUT / 'ref_foul_rates.parquet', index=False)

# team pace prior (strictly earlier games) from team_games for overlap; otherwise from box possessions proxy
TG2 = TG[['gid', 'team', 'date', 'pace', 'pf']].copy()
AUD['team_games_pace'] = dict(nonnull=int(TG2.pace.notna().sum()))

# player foul propensity from box history strictly before game date (NBA)
pf_hist = nm[['gid', 'team', 'date', 'nplayer', 'pf', 'min', 'played']].copy()

def foul_feats(D):
    recs = []
    grp = {k: g.sort_values('date') for k, g in pf_hist.groupby('nplayer')}
    for r in D.itertuples():
        res = dict(pf36_prior10=np.nan, pf_games_prior10=0)
        if r.sport == 'NBA' and r.leg_type in ('player_yes', 'player_no') and isinstance(r.hist_player, str):
            g = grp.get(norm(r.hist_player))
            if g is not None:
                h = g[(g.date < r.game_date) & g.played].tail(10)
                mins = float(h['min'].sum())
                if len(h) >= 3 and mins > 0:
                    res['pf36_prior10'] = 36.0 * float(h.pf.sum()) / mins; res['pf_games_prior10'] = len(h)
        recs.append(res)
    F = pd.DataFrame(recs, index=D.index)
    for c in F: D[c] = F[c]
    return D
B = foul_feats(B); L = foul_feats(L)

# ---------------- coverage audit ----------------
def cov(D, name):
    x = D[(D.ask >= 0.8) & D.pregame.fillna(False) & D.leg_type.isin(['player_yes', 'player_no'])]
    o = {}
    for sp, g in x.groupby('sport'):
        o[sp] = dict(n=len(g), inj_cov=int(g.inj_cov.sum()), inj_q=int(g.inj_q.sum()), inj_out=int(g.inj_out.sum()),
                     inj_return=int(g.inj_return.sum()), stars_out=int((g.inj_team_stars_out > 0).sum()),
                     lu_cov=int(g.lu_cov.sum()), nhl_gtd=int(g.nhl_gtd.sum()), nhl_dtd=int(g.nhl_dtd.sum()),
                     nhl_demoted=int(g.nhl_demoted.sum()), nhl_absent=int((g.nhl_in_snapshot == 0).sum()),
                     rw_cov=int(g.rw_cov.sum()), rw_drop6=int((g.rw_drop_vs_mean >= 6).sum()),
                     pf36=int(g.pf36_prior10.notna().sum()), hist_player_missing=int(g.hist_player.isna().sum()))
    AUD['coverage_' + name] = o
cov(B, 'board'); cov(L, 'legs')

keep_new = ['decision_t', 'inj_cov', 'inj_status', 'inj_q', 'inj_out', 'inj_report_age_h', 'inj_return', 'inj_team_stars_out', 'inj_team_out',
            'lu_cov', 'lu_age_h', 'nhl_in_snapshot', 'nhl_gtd', 'nhl_dtd', 'nhl_demoted', 'nhl_bottom_line', 'nhl_pp1_lost', 'nhl_team_ir',
            'rw_cov', 'rw_minutes', 'rw_drop_vs_prev', 'rw_drop_vs_mean', 'rw_age_h', 'pf36_prior10', 'pf_games_prior10']
B.to_parquet(OUT / 'board23.parquet', index=False, compression='zstd')
L.to_parquet(OUT / 'legs23.parquet', index=False, compression='zstd')
REP.to_parquet(OUT / 'injury_reports23.parquet', index=False)
IR.to_parquet(OUT / 'injury_rows23.parquet', index=False)
json.dump(AUD, open(OUT / 'stage23_audit.json', 'w'), indent=1, default=str)
for f in sorted(OUT.iterdir()): print(f.name, f.stat().st_size)
print(json.dumps(AUD['coverage_board'], default=str))
print(json.dumps(AUD['injury_reports'], default=str))
