"""Exp 106 — Scout #134: NFL post-concussion skill-position returners at baseline?

PREREGISTRATION (written Dec 1 2026 ~22:15 PT, before any outcome was computed)
-----------------------------------------------------------------------------
Hypothesis (scout-2026-12-01-134): WR/TE/RB/QB returning from a concussion perform at
their baseline; props that shade them for rust overprice the under.

Data (plain GETs, cached in exp106_cache/, not committed):
  nflverse-data releases: injuries/injuries_{2021..2026}.csv,
  stats_player/stats_player_week_{2020..2026}.csv (2020 = baseline warm-up only).
  Market: data/odds_hist.db prop_lines (opened mode=ro), NFL player_reception_yds and
  player_rush_yds, near-kickoff snapshots (~10-15 min pre-kick) = closing proxy,
  2023-09..2026-01. No passing-yards props exist, so QB market test is impossible.
  Line = median across books of the posted line per (event, player, market).

Definitions:
  Team games = (season, team, week) seen in weekly stats, REG+POST.
  Absence spell = run of >=1 consecutive team games a player (seen for that team) did
  not appear in weekly stats, followed by a return game for the same team.
  Spell label: any injury-report row for the player in a spell week whose
  report_primary_injury contains 'concuss' -> CONC; else any injury-report row with a
  non-empty primary injury in the spell weeks -> OTHER_INJ; else unlabeled (dropped).
  Spell length restricted to 1..4 team games for both CONC and OTHER_INJ (matching).
  Returner games: G1 = first game back, G2 = second game back (if consecutive).
  Healthy control: player-games not G1/G2 after any spell and not within a spell's
  return window, player not on injury report that week with status Out/Doubtful.
  Position = injury/stats position in {WR, TE, RB, QB} (stats position_group).
  Key stat: WR/TE receiving_yards; RB rushing+receiving yards; QB passing_yards.
  Also fantasy_points_ppr.
  Baseline = mean of the player's prior 8 games played (any season), need >=4.
  Residual = actual - baseline. Over = actual > baseline.

Primary contrast: mean residual of CONC returners (G1+G2 pooled) minus
  (a) OTHER_INJ returners, (b) healthy player-weeks. Key stat scaled as
  residual / player's prior-8 SD is NOT used (keep raw yards, plus PPR).
Market test: for CONC returners with a closing prop (rec yds for WR/TE, rush yds for
  RB), actual - line and over rate vs line, minus same for healthy player-games with
  props. Hypothesis predicts CONC market residual > control (over underpriced).
Split: TRAIN seasons 2021-2023, OOS 2024-2026 (to date). No fitting at all, so no
  refitting; TRAIN reported for consistency only.
Inference: player-cluster bootstrap B=2000 (resample players within each group
  independently), 95% percentile CI of difference CONC - control. Seed 106.
Kill criteria: OOS CI includes 0, or OOS CONC returner games < ~60 -> NOT CONFIRMED.
  Note: "at baseline" is itself the null; the betting claim needs the MARKET
  contrast (actual - line) for returners to be > 0 relative to controls.
"""
import os, sys, json, re, io, sqlite3, urllib.request
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
CACHE = os.path.join(HERE, 'exp106_cache')
os.makedirs(CACHE, exist_ok=True)
BASE = 'https://github.com/nflverse/nflverse-data/releases/download/'
TRAIN = {2021, 2022, 2023}
POS = {'WR', 'TE', 'RB', 'QB'}
rng = np.random.default_rng(106)
B = 2000


def get(rel):
    fn = os.path.join(CACHE, rel.replace('/', '__'))
    if not os.path.exists(fn):
        req = urllib.request.Request(BASE + rel, headers={'User-Agent': 'mlb-research'})
        with urllib.request.urlopen(req, timeout=120) as r, open(fn, 'wb') as f:
            f.write(r.read())
    return pd.read_csv(fn, low_memory=False)


SCOLS = ['player_id', 'player_display_name', 'position', 'position_group', 'season', 'week',
         'season_type', 'team', 'opponent_team', 'passing_yards', 'rushing_yards',
         'receiving_yards', 'fantasy_points_ppr']
st = pd.concat([get(f'stats_player/stats_player_week_{y}.csv') for y in range(2020, 2027)])
st = st[[c for c in SCOLS if c in st.columns]]
st = st[st.season_type.isin(['REG', 'POST'])]
inj = pd.concat([get(f'injuries/injuries_{y}.csv') for y in range(2021, 2027)])
inj = inj[['season', 'week', 'team', 'gsis_id', 'position', 'report_primary_injury',
           'report_status', 'practice_primary_injury']].copy()
inj['pi'] = inj.report_primary_injury.fillna(inj.practice_primary_injury).fillna('').astype(str)
data_note = {'stats_rows': int(len(st)), 'inj_rows': int(len(inj)),
             'stats_max': f"{int(st.season.max())} wk {int(st[st.season==st.season.max()].week.max())}",
             'inj_max': f"{int(inj.season.max())} wk {int(inj[inj.season==inj.season.max()].week.max())}"}

for c in ['passing_yards', 'rushing_yards', 'receiving_yards', 'fantasy_points_ppr']:
    st[c] = pd.to_numeric(st[c], errors='coerce').fillna(0.0)
st = st[st.position_group.isin(POS) | st.position.isin(POS)].copy()
st['pos'] = np.where(st.position.isin(POS), st.position, st.position_group)
st['key'] = np.select([st.pos.isin(['WR', 'TE']), st.pos == 'RB'],
                      [st.receiving_yards, st.rushing_yards + st.receiving_yards], st.passing_yards)
# team-game order (season, week) per team, across all positions in stats
tg = st[['season', 'week', 'team']].drop_duplicates().sort_values(['team', 'season', 'week'])
tg['tgi'] = tg.groupby('team').cumcount()
st = st.merge(tg, on=['season', 'week', 'team'])
st = st.sort_values(['player_id', 'season', 'week']).reset_index(drop=True)

injd = {}
for r in inj.itertuples():
    injd.setdefault((r.gsis_id, int(r.season), int(r.week)), []).append((r.pi.lower(), str(r.report_status)))
tg_lookup = {(r.team, r.tgi): (int(r.season), int(r.week)) for r in tg.itertuples()}

rows = []
for pid, g in st.groupby('player_id', sort=False):
    g = g.reset_index(drop=True)
    keys = g.key.values; ppr = g.fantasy_points_ppr.values
    for i in range(len(g)):
        r = g.iloc[i]
        lo = max(0, i - 8)
        if i - lo < 4:
            continue
        bk, bp = keys[lo:i].mean(), ppr[lo:i].mean()
        grp, spell_len, gb = 'HEALTHY', 0, 0
        # look back for most recent spell for same team
        # G1: previous game same team and gap>1 ; G2: previous game is G1
        for back in (1, 2):
            j = i - back
            if j < 0:
                break
            if back == 2 and not (g.team[i - 1] == g.team[i] and g.tgi[i] - g.tgi[i - 1] == 1):
                break
            cur = i - back + 1
            if g.team[j] != g.team[cur] or g.season[j] != g.season[cur]:
                break
            gap = int(g.tgi[cur] - g.tgi[j] - 1)
            if gap >= 1:
                miss = [tg_lookup[(g.team[cur], t)] for t in range(int(g.tgi[j]) + 1, int(g.tgi[cur]))]
                ents = sum((injd.get((pid, s, w), []) for s, w in miss), [])
                # injury listed the week of the return too (concussion protocol week)
                if any('concuss' in e[0] for e in ents):
                    lab = 'CONC'
                elif any(e[0] not in ('', 'nan') for e in ents):
                    lab = 'OTHER_INJ'
                else:
                    lab = 'UNLABELED'
                grp, spell_len, gb = lab, gap, back
                break
        if grp == 'HEALTHY':
            st_w = injd.get((pid, int(r.season), int(r.week)), [])
            if any(e[1] in ('Out', 'Doubtful') for e in st_w):
                continue
        rows.append(dict(player_id=pid, name=r.player_display_name, pos=r.pos, season=int(r.season),
                         week=int(r.week), team=r.team, grp=grp, spell_len=spell_len, gb=gb,
                         key=float(keys[i]), ppr=float(ppr[i]), base_key=float(bk), base_ppr=float(bp)))
df = pd.DataFrame(rows)
df = df[(df.grp == 'HEALTHY') | ((df.grp.isin(['CONC', 'OTHER_INJ'])) & df.spell_len.between(1, 4))]
df['res_key'] = df.key - df.base_key; df['res_ppr'] = df.ppr - df.base_ppr
df['over_key'] = (df.key > df.base_key).astype(float)
df['split'] = np.where(df.season.isin(TRAIN), 'TRAIN', 'OOS')

# ---- market join
def norm(s):
    s = re.sub(r"[^a-z ]", "", str(s).lower().replace('-', ' '))
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()

con = sqlite3.connect(f"file:{os.path.join(ROOT, 'data', 'odds_hist.db')}?mode=ro", uri=True)
pl = pd.read_sql("select event_id, commence_time, market, player, book, line from prop_lines "
                 "where sport='americanfootball_nfl' and market in ('player_reception_yds','player_rush_yds')", con)
con.close()
pl = pl.groupby(['event_id', 'commence_time', 'market', 'player'], as_index=False).line.median()
ct = pd.to_datetime(pl.commence_time, utc=True).dt.tz_convert('America/New_York')
pl['date'] = ct.dt.date; pl['nm'] = pl.player.map(norm)
# map stats (season, week) -> date via nflverse schedules
sch = pd.read_csv(os.path.join(CACHE, 'games.csv')) if os.path.exists(os.path.join(CACHE, 'games.csv')) else None
if sch is None:
    urllib.request.urlretrieve('https://github.com/nflverse/nfldata/raw/master/data/games.csv', os.path.join(CACHE, 'games.csv'))
    sch = pd.read_csv(os.path.join(CACHE, 'games.csv'))
sch = sch[sch.season >= 2023]
td = pd.concat([sch[['season', 'week', 'home_team', 'gameday']].rename(columns={'home_team': 'team'}),
                sch[['season', 'week', 'away_team', 'gameday']].rename(columns={'away_team': 'team'})])
td['date'] = pd.to_datetime(td.gameday).dt.date
TEAMFIX = {'LA': 'LA', 'LAR': 'LA'}
td['team'] = td.team.replace(TEAMFIX)
dm = df.copy(); dm['team'] = dm.team.replace(TEAMFIX)
dm = dm.merge(td[['season', 'week', 'team', 'date']], on=['season', 'week', 'team'], how='inner')
dm['nm'] = dm.name.map(norm)
dm['market'] = np.where(dm.pos.isin(['WR', 'TE']), 'player_reception_yds', np.where(dm.pos == 'RB', 'player_rush_yds', None))
dm = dm[dm.market.notna()]
st_rush = st.set_index(['player_id', 'season', 'week']).rushing_yards
st_rec = st.set_index(['player_id', 'season', 'week']).receiving_yards
mk = dm.merge(pl[['date', 'nm', 'market', 'line']], on=['date', 'nm', 'market'], how='inner')
idx = list(zip(mk.player_id, mk.season, mk.week))
mk['actual'] = np.where(mk.market == 'player_rush_yds', st_rush.reindex(idx).values, st_rec.reindex(idx).values)
mk['res_line'] = mk.actual - mk.line; mk['over_line'] = (mk.actual > mk.line).astype(float)


def boot(a, b, col):
    """player-cluster bootstrap of mean(a[col]) - mean(b[col])"""
    def prep(d):
        gs = d.groupby('player_id')[col].agg(['sum', 'count'])
        return gs['sum'].values, gs['count'].values
    sa, ca = prep(a); sb, cb = prep(b)
    if len(sa) < 2 or len(sb) < 2:
        return None
    ia = rng.integers(0, len(sa), (B, len(sa))); ib = rng.integers(0, len(sb), (B, len(sb)))
    da = sa[ia].sum(1) / ca[ia].sum(1); db = sb[ib].sum(1) / cb[ib].sum(1)
    d = da - db
    return dict(diff=round(float(a[col].mean() - b[col].mean()), 3),
                ci=[round(float(np.percentile(d, 2.5)), 3), round(float(np.percentile(d, 97.5)), 3)])


def summ(d):
    return dict(n=int(len(d)), players=int(d.player_id.nunique()))

out = {'exp': 106, 'hypothesis': 'scout-2026-12-01-134', 'data': data_note, 'model': {}, 'market': {}}
for sp in ['TRAIN', 'OOS']:
    s = df[df.split == sp]
    res = {}
    for lab in ['CONC', 'OTHER_INJ', 'HEALTHY']:
        d = s[s.grp == lab]
        res[lab] = dict(**summ(d), mean_res_key=round(float(d.res_key.mean()), 2),
                        mean_res_ppr=round(float(d.res_ppr.mean()), 2), over_rate=round(float(d.over_key.mean()), 3))
    res['CONC_G1'] = summ(s[(s.grp == 'CONC') & (s.gb == 1)])
    res['CONC_by_pos'] = s[s.grp == 'CONC'].groupby('pos').size().to_dict()
    c = s[s.grp == 'CONC']
    for ctl in ['OTHER_INJ', 'HEALTHY']:
        o = s[s.grp == ctl]
        res[f'CONC_minus_{ctl}'] = {k: boot(c, o, k) for k in ['res_key', 'res_ppr', 'over_key']}
    g1 = c[c.gb == 1]
    res['CONC_G1_minus_HEALTHY'] = {k: boot(g1, s[s.grp == 'HEALTHY'], k) for k in ['res_key', 'res_ppr']}
    out['model'][sp] = res
    m = mk[mk.split == sp]
    mres = {}
    for lab in ['CONC', 'OTHER_INJ', 'HEALTHY']:
        d = m[m.grp == lab]
        mres[lab] = dict(**summ(d), mean_res_line=round(float(d.res_line.mean()), 2) if len(d) else None,
                         over_rate=round(float(d.over_line.mean()), 3) if len(d) else None)
    cm = m[m.grp == 'CONC']
    for ctl in ['OTHER_INJ', 'HEALTHY']:
        mres[f'CONC_minus_{ctl}'] = {k: boot(cm, m[m.grp == ctl], k) for k in ['res_line', 'over_line']}
    out['market'][sp] = mres
out['market']['join_note'] = dict(prop_rows_median=int(len(pl)), matched_player_games=int(len(mk)),
                                  candidate_player_games=int(len(dm)))
oos_c = out['model']['OOS']['CONC']['n']
ci = out['model']['OOS']['CONC_minus_HEALTHY']['res_key']['ci']
mci = out['market']['OOS']['CONC_minus_HEALTHY']['res_line']
out['kill'] = dict(oos_conc_n=oos_c, n_ok=oos_c >= 60,
                   market_ci_excludes_0=(mci is not None and (mci['ci'][0] > 0 or mci['ci'][1] < 0)),
                   model_ci=ci, market=mci)
json.dump(out, open(os.path.join(HERE, 'exp106_scout134_results.json'), 'w'), indent=1, default=str)
print(json.dumps(out, indent=1, default=str))
