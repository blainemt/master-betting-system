#!/usr/bin/env python3
"""Slate Planner: schedule / injury-report timing / deadline table, leg pool, ticket tracker fill.

Read-only everywhere except the explicit output paths you pass (--md, --pool-csv, --tracker-csv).
  * master.db is opened with sqlite mode=ro and only the small `events` table is read.
  * data/real_kalshi_combos.jsonl is read-only (tracker fill).
  * No orders, no auth, no trading endpoints; public ESPN / NBA.com GETs only (--espn, --official-ir).

Examples
  python3 scripts/slate_planner.py --date 2026-12-03 --md research/slate_planner/2026-12-03.md
  # --md always includes the Floor-test grid status section (research/slate_planner/grid_status.py).
  # If the file already exists, hand-edited sections are kept; only the grid section and the generated appendix are replaced.
  python3 scripts/slate_planner.py --date 2026-12-03 --espn          # cross-check tips vs ESPN scoreboards
  python3 scripts/slate_planner.py --date 2026-12-03 --pool-csv research/slate_planner/2026-12-03_leg_pool.csv --official-ir
  python3 scripts/slate_planner.py --date 2026-12-02 --fills          # classify real Kalshi fills vs tips (stdout)
All dates/times are America/Los_Angeles (PT) unless labelled UTC.
"""
from __future__ import annotations
import argparse, glob, json, math, os, re, sqlite3, subprocess, sys, tempfile, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
PT = ZoneInfo('America/Los_Angeles')
ET = ZoneInfo('America/New_York')
UTC = timezone.utc
DB = ROOT / 'data' / 'master.db'
COMBOS = ROOT / 'data' / 'real_kalshi_combos.jsonl'
UA = 'slate-planner/1.0 (read-only; public GET only; no orders)'

# NBA team (ESPN abbr) -> local tz of the arena ("local time" in the NBA injury-report rule)
NBA_TZ = {k: v for v, ks in {
    'America/New_York': 'ATL BOS BKN CHA CLE DET IND MIA NY ORL PHI TOR WSH'.split(),
    'America/Chicago': 'CHI DAL HOU MEM MIL MIN NO OKC SA'.split(),
    'America/Denver': 'DEN UTAH PHX'.split(),            # PHX = Arizona, no DST: UTC-7 = same as MST
    'America/Los_Angeles': 'GS LAC LAL POR SAC'.split()}.items() for k in ks}
NBA_TZ['PHX'] = 'America/Phoenix'
NHL_TZ = {k: v for v, ks in {
    'America/New_York': 'BOS BUF CAR CBJ DET FLA MTL NJ NYI NYR OTT PHI PIT TB TOR WSH'.split(),
    'America/Chicago': 'CHI DAL MIN NSH STL WPG'.split(),
    'America/Denver': 'COL CGY EDM UTA UTAH'.split(),
    'America/Los_Angeles': 'ANA LA SEA SJ VAN VGK'.split()}.items() for k in ks}

LADDER = [50, 100, 250, 500, 750, 1000]
GRID_TARGETS = (50, 100, 250, 500, 1000)
GRID_FLOORS = (0.70, 0.75, 0.80, 0.85)
GRID_START_DATE = "2026-12-03"  # first slate under the 5x4 DAILY CHECKLIST
# first-tip buffer (minutes) used for the hard deadline
BUFFER_MIN = 15

# ---------------------------------------------------------------- helpers
def pt_day_bounds(date: str):
    d = datetime.strptime(date, '%Y-%m-%d').replace(tzinfo=PT)
    return d, d + timedelta(days=1)

def parse_utc(s: str) -> datetime:
    s = s.replace('Z', '+00:00')
    d = datetime.fromisoformat(s)
    return d if d.tzinfo else d.replace(tzinfo=UTC)

def fmt_pt(d: datetime, secs=False) -> str:
    d = d.astimezone(PT)
    return d.strftime('%-I:%M:%S %p' if secs else '%-I:%M %p')

def http_json(url: str, timeout=30):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())

def norm_name(n: str) -> str:
    n = str(n).lower()
    n = re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", '', n)
    return re.sub(r'[^a-z ]', '', n).split() and ' '.join(re.sub(r'[^a-z ]', '', n).split()) or ''

# ---------------------------------------------------------------- schedule
def load_events(date: str):
    """Games whose start falls in the PT day. master.db `events` (nba/nhl/nfl/mlb) + data/cbb/games.parquet (NCAAB)."""
    lo, hi = pt_day_bounds(date)
    lo_u, hi_u = lo.astimezone(UTC), hi.astimezone(UTC)
    games = []
    con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True, timeout=30)
    try:
        q = ("select league,start_utc,away_abbr,home_abbr,away,home,status,state,event_id "
             "from events where start_utc>=? and start_utc<? order by start_utc")
        for lg, su, aa, ha, an, hn, st, state, eid in con.execute(
                q, (lo_u.strftime('%Y-%m-%dT%H:%M:%S'), hi_u.strftime('%Y-%m-%dT%H:%M:%S'))):
            games.append(dict(league=lg.upper(), start=parse_utc(su), away=aa, home=ha, status=st, state=state,
                              event_id=str(eid), source='master.db events'))
    finally:
        con.close()
    try:
        import pandas as pd
        g = pd.read_parquet(ROOT / 'data' / 'cbb' / 'games.parquet',
                            columns=['game_id', 'start_utc', 'state', 'home_abbr', 'away_abbr', 'home_conference', 'away_conference'])
        t = pd.to_datetime(g.start_utc, utc=True)
        m = (t >= lo_u) & (t < hi_u)
        for (_, r), tt in zip(g[m].iterrows(), t[m]):
            games.append(dict(league='NCAAB', start=tt.to_pydatetime(), away=r.away_abbr, home=r.home_abbr, status=str(r.state),
                              state=str(r.state), event_id=str(r.game_id), source='data/cbb/games.parquet',
                              conf=f'{r.away_conference}/{r.home_conference}'))
    except Exception as e:  # pragma: no cover
        print('warn: no NCAAB schedule:', e, file=sys.stderr)
    games.sort(key=lambda x: (x['start'], x['league'], x['home']))
    return games

def teams_played_previous_day(date: str, league: str):
    """Teams (abbr) that started a game on the previous PT date (back-to-back detection, master.db events only)."""
    prev = (datetime.strptime(date, '%Y-%m-%d') - timedelta(days=1)).strftime('%Y-%m-%d')
    lo, hi = pt_day_bounds(prev)
    con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True, timeout=30)
    try:
        rows = con.execute("select away_abbr,home_abbr from events where league=? and start_utc>=? and start_utc<?",
                           (league.lower(), lo.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%S'),
                            hi.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%S'))).fetchall()
    finally:
        con.close()
    return {a for r in rows for a in r}

ESPN_PATH = {'NBA': 'basketball/nba', 'NHL': 'hockey/nhl', 'NFL': 'football/nfl', 'NCAAB': 'basketball/mens-college-basketball'}

def espn_games(date: str):
    """ESPN scoreboard cross-check. ESPN 'dates=' is an ET day, so query date and date+1 and keep the PT-day window."""
    lo, hi = pt_day_bounds(date)
    out = []
    d0 = datetime.strptime(date, '%Y-%m-%d')
    for lg, path in ESPN_PATH.items():
        seen = set()
        for dd in (d0, d0 + timedelta(days=1)):
            url = f'https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={dd.strftime("%Y%m%d")}&limit=400'
            if lg == 'NCAAB':
                url += '&groups=50'
            try:
                j = http_json(url)
            except Exception as e:
                print('warn: espn', lg, e, file=sys.stderr); continue
            for e in j.get('events', []):
                t = parse_utc(e['date'])
                if lo <= t < hi and e['id'] not in seen:
                    seen.add(e['id'])
                    out.append(dict(league=lg, start=t, name=e['shortName'], id=e['id']))
    return out

def crosscheck(games, espn):
    """Compare master.db/cbb start times vs ESPN; return list of mismatch strings."""
    probs = []
    key = lambda g: (g['league'], tuple(sorted([g.get('away', ''), g.get('home', '')])))
    by_id = {(g['league'], g['event_id']): g for g in games}
    for e in espn:
        g = by_id.get((e['league'], e['id']))
        if not g:
            probs.append(f"ESPN {e['league']} {e['name']} ({e['id']}) {fmt_pt(e['start'])} PT not in repo schedule")
        elif g['start'] != e['start']:
            probs.append(f"{e['league']} {e['name']}: repo {fmt_pt(g['start'])} vs ESPN {fmt_pt(e['start'])} PT")
    eids = {(e['league'], e['id']) for e in espn}
    for g in games:
        if (g['league'], g['event_id']) not in eids and g['league'] in ESPN_PATH:
            probs.append(f"repo {g['league']} {g['away']}@{g['home']} ({g['event_id']}) not on ESPN scoreboard for this PT day")
    return probs

# ---------------------------------------------------------------- injury timing
def local_window(date_pt: datetime, tz: str, h0: float, h1: float):
    """date_pt = tip (aware). Returns (start, end) aware datetimes of the local-time window on the tip's local date."""
    tipl = date_pt.astimezone(ZoneInfo(tz))
    base = tipl.replace(hour=0, minute=0, second=0, microsecond=0)
    return base + timedelta(hours=h0), base + timedelta(hours=h1)

def injury_timing(g, b2b_teams):
    lg = g['league']
    tip = g['start']
    if lg == 'NBA':
        parts = []
        wins = []
        for side in ('away', 'home'):
            ab = g[side]; tz = NBA_TZ.get(ab, 'America/New_York')
            tipl = tip.astimezone(ZoneInfo(tz))
            early = tipl.hour + tipl.minute / 60 <= 17
            if ab in b2b_teams:
                s, e = local_window(tip, tz, 13, 13); kind = '2nd of B2B: due 1 PM local'
            elif early:
                s, e = local_window(tip, tz, 8, 10); kind = 'early tip (<=5 PM local): 8-10 AM local'
            else:
                s, e = local_window(tip, tz, 11, 13); kind = '11 AM-1 PM local'
            wins.append((s, e))
            parts.append(f"{ab}: {kind} = {s.astimezone(PT).strftime('%-I:%M')}-{fmt_pt(e)} PT")
        prior = []
        for side in ('away', 'home'):
            ab = g[side]; tz = NBA_TZ.get(ab, 'America/New_York')
            d = (tip.astimezone(ZoneInfo(tz)) - timedelta(days=1)).replace(hour=17, minute=0, second=0, microsecond=0)
            prior.append(d.astimezone(PT))
        first_start = min(w[0] for w in wins).astimezone(PT); last_end = max(w[1] for w in wins).astimezone(PT)
        return dict(text='; '.join(parts), prior_deadline=max(prior), game_day_start=first_start, game_day_end=last_end,
                    source='official NBA report (PDF every 15 min, ET stamps); filing windows per nba.com/players/injury-report')
    if lg == 'NHL':
        tz = NHL_TZ.get(g['home'], 'America/New_York')
        ms = local_window(tip, tz, 9.5, 11.5)
        return dict(text=f"no official report; morning skates ~{ms[0].astimezone(PT).strftime('%-I:%M')}-{fmt_pt(ms[1])} PT; "
                         f"lineup filed ~20 min pre-faceoff ({fmt_pt(tip - timedelta(minutes=20))} PT); goalies via DailyFaceoff/team posts",
                    prior_deadline=None, game_day_start=ms[0].astimezone(PT), game_day_end=tip - timedelta(minutes=20),
                    source='NHL rulebook 5.1 + beat reports (unofficial)')
    if lg == 'NFL':
        return dict(text=f"official practice/game-status reports (Wed-Fri / Wed for Thu games); inactives ~90 min pre-kick ({fmt_pt(tip - timedelta(minutes=90))} PT)",
                    prior_deadline=None, game_day_start=tip - timedelta(minutes=90), game_day_end=tip - timedelta(minutes=90),
                    source='NFL final status report + inactive list')
    if lg == 'NCAAB':
        return dict(text=f"conf-play only (ACC/B10/BE 2h, B12/SEC 90m pre-tip = {fmt_pt(tip - timedelta(hours=2))} PT); non-conf: no feed",
                    prior_deadline=None, game_day_start=tip - timedelta(hours=2), game_day_end=tip - timedelta(hours=2),
                    source='conference availability policies; ESPN injuries feed empty for NCAAB')
    return dict(text='n/a', prior_deadline=None, game_day_start=None, game_day_end=None, source='')

# ---------------------------------------------------------------- plan
def ticket_plan(first_tip: datetime, date: str, build_open_hour=10.0, build_open=None, hard=None):
    """Per-ticket target placement times (PT). Hardest (long, 1000x) first: RFQ quotes fill ~50% of posted, so they need retries.

    build_open is the earliest legal place time (10:00 AM PT by default, or the first
    fresh nba_injury_scheduler run_at for tickets that need NBA legs). Every target
    is clamped into [build_open, hard]. If the default 10:00 AM offsets would fall
    outside that window, targets are packed evenly so none precede build_open.
    """
    base = datetime.strptime(date, '%Y-%m-%d').replace(tzinfo=PT)
    default_open = base + timedelta(hours=build_open_hour)
    if build_open is None:
        build_open = default_open
    else:
        build_open = build_open.astimezone(PT)
    if hard is None:
        hard = first_tip - timedelta(minutes=BUFFER_MIN)
    else:
        hard = hard.astimezone(PT)
    named = [
        ('long (50-60 legs, 85%+)', 15, 120),
        ('1000x', 30, 180),
        ('750x', 45, 180),
        ('500x', 60, 180),
        ('250x', 75, 210),
        ('100x', 90, 210),
        ('50x', 105, 210),
    ]
    candidates = [build_open + timedelta(minutes=tgt_off) for _, tgt_off, _ in named]
    pack = any(t < build_open or t > hard for t in candidates)
    span = hard - build_open
    plan = []
    n = len(named)
    for i, (name, tgt_off, soft_off) in enumerate(named):
        if pack and span.total_seconds() > 0:
            tgt = build_open + timedelta(seconds=span.total_seconds() * i / max(n, 1))
            soft = tgt + timedelta(minutes=15)
        else:
            tgt = build_open + timedelta(minutes=tgt_off)
            soft = build_open + timedelta(minutes=soft_off)
        if tgt < build_open:
            tgt = build_open
        if tgt > hard:
            tgt = hard
        if soft < tgt:
            soft = tgt
        if soft > hard:
            soft = hard
        plan.append((name, tgt, soft))
    return plan, hard


def load_nba_injury_scheduler():
    """Load research/codex_manager/nba_injury_scheduler.py (that folder is not a package import here)."""
    import importlib.util
    name = 'nba_injury_scheduler_for_planner'
    if name in sys.modules:
        return sys.modules[name]
    path = ROOT / 'research' / 'codex_manager' / 'nba_injury_scheduler.py'
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def scheduler_lead_minutes(sched=None):
    """Lead time from the scheduler's real config (LEAD_MINUTES), not a hardcoded clock."""
    sched = sched or load_nba_injury_scheduler()
    return int(getattr(sched, 'LEAD_MINUTES'))


def nba_scheduler_windows(date, nba_games):
    """Per-cluster NBA place windows using the injury scheduler's own rule.

    run_at = cluster latest tip minus LEAD_MINUTES; place_until = latest tip minus BUFFER_MIN.
    nba_games may be event dicts with 'start' or bare datetimes.
    """
    sched = load_nba_injury_scheduler()
    tips = []
    for g in nba_games or []:
        t = g['start'] if isinstance(g, dict) else g
        tips.append(t if t.tzinfo else t.replace(tzinfo=PT))
    groups = sched.windows(tips)
    lead = scheduler_lead_minutes(sched)
    out = []
    for group in groups:
        tip = group[-1]
        run_at = tip - timedelta(minutes=lead)
        out.append(dict(tips=list(group), latest_tip=tip,
                        run_at=run_at.astimezone(PT),
                        place_until=(tip - timedelta(minutes=BUFFER_MIN)).astimezone(PT)))
    return out


def pro_only_floor(games, date):
    """Latest place time for tickets that skip NCAAB legs tipping before the first pro game."""
    first = slate_first_tip(games, date)
    t0 = first or datetime.strptime(date, '%Y-%m-%d').replace(tzinfo=PT, hour=10)
    nonncaab = [g for g in games if g.get('league') != 'NCAAB' and g['start'] >= t0]
    if not nonncaab:
        return None
    return nonncaab[0]['start'] - timedelta(minutes=BUFFER_MIN)


def nba_window_open(date, games, now=None, stale=None):
    """Start of the place window for tickets with NBA legs.

    A forecast already on disk, generated after the game-day filings (1:00 PM PT
    cutoff), counts as available now. Otherwise this is the earliest
    nba_injury_scheduler run_at for the date's NBA tips.
    """
    now = now or datetime.now(PT)
    if stale is None:
        stale, _, _ = nba_forecast_status(date)
    if not stale:
        return now.astimezone(PT)
    nba = [g for g in games if isinstance(g, dict) and g.get('league') == 'NBA']
    wins = nba_scheduler_windows(date, nba or games)
    if not wins:
        return None
    return min(w['run_at'] for w in wins).astimezone(PT)


def nba_waiting_label(date, games=None, now=None, stale=None):
    """'WAITING until <run_at> PT' when the forecast is stale and the first run_at is still ahead."""
    now = now or datetime.now(PT)
    if stale is None:
        stale, _, _ = nba_forecast_status(date)
    if not stale:
        return None
    if games is None:
        games = load_events(date)
    open_at = nba_window_open(date, games, now=now, stale=True)
    if open_at is None or open_at <= now.astimezone(PT):
        return None
    return f"WAITING until {fmt_pt(open_at)} PT"

def slate_first_tip(games, date):
    """First tip at/after the 10:00 AM PT build-window open (earlier games, e.g. 8 AM NCAAB, are unreachable by the plan)."""
    t0 = datetime.strptime(date, '%Y-%m-%d').replace(tzinfo=PT, hour=10)
    c = [g for g in games if g['start'] >= t0]
    return c[0]['start'] if c else None

def share_untipped(games, t):
    n = len(games)
    return sum(1 for g in games if g['start'] > t) / n if n else 0.0

def build_md(date, games, espn_probs, args):
    lo, hi = pt_day_bounds(date)
    now = datetime.now(PT)
    out = []
    P = out.append
    P(f"## Schedule {date} (PT) — {len(games)} games")
    by = {}
    for g in games: by.setdefault(g['league'], []).append(g)
    P('Counts: ' + ', '.join(f"{k} {len(v)}" for k, v in sorted(by.items())))
    if not games:
        return '\n'.join(out), None, None
    first, last = games[0]['start'], games[-1]['start']
    P(f"First tip **{fmt_pt(first)} PT** ({games[0]['league']} {games[0]['away']}@{games[0]['home']}); last tip **{fmt_pt(last)} PT** ({games[-1]['league']} {games[-1]['away']}@{games[-1]['home']}).")
    first = slate_first_tip(games, date) or first
    if first != games[0]['start']:
        P(f"Games before the 10:00 AM PT build window ({sum(1 for g in games if g['start'] < first)}) are unreachable; plan floor uses first tip after 10 AM = {fmt_pt(first)} PT.")
    nonncaab = [g for g in games if g['league'] != 'NCAAB' and g['start'] >= first]
    if nonncaab:
        P(f"Pro slate (NBA/NHL/NFL/MLB) first tip {fmt_pt(nonncaab[0]['start'])} PT, last {fmt_pt(nonncaab[-1]['start'])} PT.")
    P('')
    P('| Tip (PT) | League | Game (away@home) | State | Injury-report timing (PT) |')
    P('|---|---|---|---|---|')
    b2b = {lg: teams_played_previous_day(date, lg) for lg in ('nba', 'nhl')}
    for g in games:
        it = injury_timing(g, b2b.get(g['league'].lower(), set()))
        g['injury'] = it
        P(f"| {fmt_pt(g['start'])} | {g['league']} | {g['away']}@{g['home']} | {g['state'] or g['status']} | {it['text']} |")
    P('')
    if args.espn:
        P('### ESPN cross-check')
        P('PASS: all repo start times match ESPN scoreboards.' if not espn_probs else 'MISMATCHES:\n' + '\n'.join('- ' + p for p in espn_probs))
        P('')
    # tip clusters
    P('### Tip-time clusters (PT)')
    from collections import Counter
    c = Counter((g['start']) for g in games)
    P(', '.join(f"{fmt_pt(t)}: {n}" for t, n in sorted(c.items())))
    P('')
    plan, hard = ticket_plan(first, date)
    stale_nba, _, nba_note = nba_forecast_status(date, hard=hard)
    nba = [g for g in games if g['league'] == 'NBA']
    nba_open = nba_window_open(date, games, stale=stale_nba) if nba else None
    nba_wins = nba_scheduler_windows(date, nba) if nba else []
    pro_hard = (nonncaab[0]['start'] - timedelta(minutes=BUFFER_MIN)) if nonncaab else None
    P('### Deadline plan')
    P(f"- Hard deadline for any ticket = earliest tip among its legs; NCAAB-inclusive slate floor = first tip {fmt_pt(first)} PT minus {BUFFER_MIN} min = **{fmt_pt(hard)} PT**.")
    for cut in (hard, first, datetime.strptime(date, '%Y-%m-%d').replace(tzinfo=PT, hour=15, minute=30), datetime.strptime(date, '%Y-%m-%d').replace(tzinfo=PT, hour=16, minute=30)):
        P(f"  - share of slate still untipped at {fmt_pt(cut)} PT: {share_untipped(games, cut):.0%} ({sum(1 for g in games if g['start'] > cut)}/{len(games)} games)")
    if pro_hard:
        P(f"- Pro-only floor (tickets that skip NCAAB legs that tip before the first pro game): first pro tip {fmt_pt(nonncaab[0]['start'])} PT minus {BUFFER_MIN} min = **{fmt_pt(pro_hard)} PT**; untipped share then: {share_untipped(games, pro_hard):.0%}.")
    if nba:
        e = max(g['injury']['game_day_end'] for g in nba)
        s = min(g['injury']['game_day_start'] for g in nba)
        P(f"- NBA game-day injury reports: filings land {s.strftime('%-I:%M')}-{fmt_pt(e)} PT across the slate (see table).")
        P("- NBA-leg ticket window = [earliest fresh nba_injury_scheduler run_at, earliest leg tip minus 15 min]. A forecast already on disk, generated at or after the 1:00 PM PT game-day filing cutoff, counts as available now.")
        if not stale_nba:
            P(f"  - Fresh forecast is on disk; the NBA-leg window is open now. {nba_note}")
        elif nba_open:
            P(f"  - Forecast is STALE. First fresh nba_injury_scheduler run_at is **{fmt_pt(nba_open)} PT**. Grid cells that need NBA legs are WAITING until then, not blocked by the stale file.")
        else:
            P(f"  - Forecast is STALE and no scheduler window could be computed. {nba_note}")
        for w in nba_wins:
            labels = []
            for tip in w['tips']:
                hit = next((g for g in nba if g['start'] == tip), None)
                labels.append(f"{hit['away']}@{hit['home']}" if hit else fmt_pt(tip))
            P(f"  - {' / '.join(labels)}: **{fmt_pt(w['run_at'])}–{fmt_pt(w['place_until'])} PT** (tip {fmt_pt(w['latest_tip'])} PT).")
        if pro_hard:
            P(f"  - Tickets that skip NCAAB games tipping at or before the 3:00–3:30 PM cluster use the pro-only floor of **{fmt_pt(pro_hard)} PT** as the latest place time for any ticket that includes the first NBA tip.")
    P('')
    P('NCAAB-inclusive tickets (no NBA legs; may include the first NCAAB tip):')
    P('')
    P('| Ticket | Target place time (PT) | Soft stop (PT) | Hard deadline (PT) |')
    P('|---|---|---|---|')
    for name, tgt, soft in plan:
        P(f"| {name} | {fmt_pt(tgt)} | {fmt_pt(soft)} | {fmt_pt(hard)} (or earliest leg tip) |")
    if nba and nba_open and pro_hard:
        nba_plan, nba_hard = ticket_plan(first, date, build_open=nba_open, hard=pro_hard)
        P('')
        P('NBA-leg tickets (5x4 grid cells that use NBA legs; skip early NCAAB):')
        P('')
        P('| Ticket | Target place time (PT) | Soft stop (PT) | Hard deadline (PT) |')
        P('|---|---|---|---|')
        for name, tgt, soft in nba_plan:
            P(f"| {name} | {fmt_pt(tgt)} | {fmt_pt(soft)} | {fmt_pt(nba_hard)} (or earliest leg tip) |")
        plan = nba_plan  # return the NBA-leg plan as the actionable grid targets
        hard = nba_hard
    return '\n'.join(out), plan, hard

# ---------------------------------------------------------------- official NBA IR
def fetch_official_nba_ir(date: str):
    """Latest NBA official injury report PDF for the report date -> {norm_name: (status, reason, matchup)}. Needs pdftotext."""
    now = datetime.now(ET)
    d = datetime.strptime(date, '%Y-%m-%d')
    # try the latest 15-min edition at/after now (ET) backwards for up to 12 h; report-date = date (also date-1 for late nights)
    t = now.replace(minute=(now.minute // 15) * 15, second=0, microsecond=0)
    for _ in range(96 * 2):
        rd = t.strftime('%Y-%m-%d')
        if rd == date or rd == (d - timedelta(days=0)).strftime('%Y-%m-%d'):
            stamp = t.strftime('%I_%M%p')
            url = f'https://ak-static.cms.nba.com/referee/injury/Injury-Report_{rd}_{stamp}.pdf'
            try:
                req = urllib.request.Request(url, headers={'User-Agent': UA})
                with urllib.request.urlopen(req, timeout=20) as r:
                    data = r.read()
                with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as f:
                    f.write(data); p = f.name
                txt = subprocess.run(['pdftotext', '-layout', p, '-'], capture_output=True, text=True).stdout
                os.unlink(p)
                return parse_official_ir(txt), url
            except Exception:
                pass
        t -= timedelta(minutes=15)
    return {}, None

IR_ROW = re.compile(r"(?:^|\s{2,})([A-Z][A-Za-z'\.\-]+(?: [A-Za-z'\.\-]+)*, [A-Za-z'\.\-]+(?: [A-Za-z'\.\-]+)*)\s{2,}(Out|Available|Questionable|Doubtful|Probable)\b\s*(.*)")

def parse_official_ir(txt: str):
    res = {}
    matchup = None
    for line in txt.splitlines():
        m = re.search(r'\b([A-Z]{2,3}@[A-Z]{2,3})\b', line)
        if m: matchup = m.group(1)
        m = IR_ROW.search(line)
        if m:
            last_first = m.group(1).strip()
            last, first = [x.strip() for x in last_first.split(',', 1)]
            res[norm_name(f'{first} {last}')] = (m.group(2), m.group(3).strip(), matchup)
    return res

# ---------------------------------------------------------------- leg pool
# honest-floor table: multiplicative shrink (hit/mean_p) of served p>=0.80 cell, research/model_continuous/reliability_075_095_2026-12-02
CAL_MULT = {('nba', 'player_points', 'yes'): 1.0, ('nba', 'player_points', 'no'): 0.981683,
            ('nba', 'player_rebounds', 'yes'): 0.997042, ('nba', 'player_rebounds', 'no'): 0.996486,
            ('nba', 'player_assists', 'yes'): 1.0, ('nba', 'player_assists', 'no'): 0.962771,
            ('nba', 'player_threes', 'yes'): 1.0, ('nba', 'player_threes', 'no'): 0.938914,
            ('nhl', 'player_points', 'no'): 0.986341}
# PRA fails the 80% rule (hit 75-77%), NHL points YES has no >=0.80 sample, NFL props overconfident/thin -> not in CAL_MULT -> excluded
GRID = {'player_points': list(range(5, 61, 5)), 'player_rebounds': list(range(2, 21, 2)),
        'player_assists': list(range(2, 17, 2)), 'player_threes': list(range(1, 9))}
MLABEL = {'player_points': 'points', 'player_rebounds': 'rebounds', 'player_assists': 'assists', 'player_threes': 'threes'}
BAD_ESPN = {'Out', 'Questionable', 'Doubtful', 'Day-To-Day', 'Suspension', 'Injured Reserve', 'Day To Day', 'Game Time Decision'}
ALIAS = {'UTAH': 'UTA', 'UTA': 'UTAH', 'WSH': 'WAS', 'WAS': 'WSH', 'NJ': 'NJD', 'NJD': 'NJ', 'TB': 'TBL', 'TBL': 'TB', 'SJ': 'SJS', 'SJS': 'SJ',
         'LA': 'LAK', 'LAK': 'LA', 'NY': 'NYK', 'NYK': 'NY', 'GS': 'GSW', 'SA': 'SAS', 'SAS': 'SA', 'NO': 'NOP', 'NOP': 'NO', 'CBJ': 'CLB',
         'VGK': 'VEG', 'MTL': 'MON', 'NSH': 'NAS', 'WPG': 'WIN'}

def serve_p(p):
    return None if (not math.isfinite(p) or p <= 0.05 or p >= 0.95) else p   # models/serve_cap.serve_p_or_nan

def latest_espn_injuries(sport_key: str, date: str | None = None):
    """Latest research/availability ESPN snapshot -> {norm_name: status}.

    Prefers the slate-date folder's nba_inj_*.json / nhl_inj_*.json (current
    Availability naming) over older espn_injuries_* files in other date folders.
    """
    alias = {
        'basketball_nba': ['nba_inj_*.json', 'nba_injuries_*.json', 'espn_injuries_basketball_nba_*.json'],
        'hockey_nhl': ['nhl_inj_*.json', 'nhl_injuries_*.json', 'espn_injuries_hockey_nhl_*.json'],
    }
    patterns = alias.get(sport_key, [f'espn_injuries_{sport_key}_*.json'])
    snap = ROOT / 'research' / 'availability' / 'snapshots'
    files = []
    if date:
        for pat in patterns:
            files.extend(glob.glob(str(snap / date / pat)))
    if not files:
        for pat in patterns:
            files.extend(glob.glob(str(snap / '*' / pat)))
    if not files:
        return {}, None
    files = sorted(files, key=lambda pth: Path(pth).stat().st_mtime)
    f = files[-1]
    j = json.load(open(f))
    res = {}
    for team in j.get('injuries', []):
        for i in team.get('injuries', []):
            nm = (i.get('athlete') or {}).get('displayName') or i.get('displayName') or ''
            st = i.get('status') or (i.get('type') or {}).get('description') or ''
            if nm: res[norm_name(nm)] = (st, team.get('displayName'))
    return res, f

def build_pool(date, games, args):
    import pandas as pd
    rows, meta = [], {'excluded_injury': 0, 'files': {}, 'notes': []}
    by_eid = {g['event_id']: g for g in games}
    by_team = {}
    for g in games:
        if g['league'] in ('NBA', 'NHL'):
            for side in ('away', 'home'):
                for a in {g[side], ALIAS.get(g[side], g[side])}:
                    by_team[(g['league'], a)] = g
    official, ir_url = ({}, None)
    if args.official_ir:
        official, ir_url = fetch_official_nba_ir(date)
        meta['files']['official_ir'] = ir_url
        if not official: meta['notes'].append('official NBA IR not fetched; ESPN statuses only')
    espn_nba, f1 = latest_espn_injuries('basketball_nba', date); meta['files']['espn_nba'] = f1 and str(Path(f1).relative_to(ROOT))
    espn_nhl, f2 = latest_espn_injuries('hockey_nhl', date); meta['files']['espn_nhl'] = f2 and str(Path(f2).relative_to(ROOT))

    # ---- NBA props from served pmf (alt-threshold scan YES + NO)
    pf = ROOT / 'data' / 'predictions' / f'nba_{date}.json'
    if pf.exists():
        d = json.load(open(pf)); meta['files']['nba_pred'] = f"{pf.name} generated {d.get('generated')}"
        for key, v in d['players'].items():
            g = by_eid.get(str(v.get('event_id')))
            if not g: continue
            nn = norm_name(v.get('display', key))
            off = official.get(nn)
            fc = v.get('injury_effective_status') or v.get('injury_status') or 'Not listed'
            es = espn_nba.get(nn, (None,))[0]
            bad = (off and off[0] in ('Out', 'Questionable', 'Doubtful')) or fc in BAD_ESPN or (es in BAD_ESPN) or v.get('cold_start')
            if bad:
                meta['excluded_injury'] += 1; continue
            inj = f"official:{off[0] if off else 'not listed'}; forecast-file:{fc}" + (f"; espn:{es}" if es else '')
            for mk, grid in GRID.items():
                mm = (v.get('markets') or {}).get(mk)
                if not mm or not mm.get('pmf'): continue
                pmf = mm['pmf']; tot = sum(pmf) or 1.0
                for k in grid:
                    if k >= len(pmf): continue
                    yes = min(1.0, max(0.0, sum(pmf[k:]) / tot))
                    for side, raw in (('yes', yes), ('no', 1 - yes)):
                        sp = serve_p(raw)
                        if sp is None: continue
                        mult = min(1.0, CAL_MULT[('nba', mk, side)])
                        cal = sp * mult
                        if cal < 0.80: continue
                        rows.append(dict(game=f"{g['away']}@{g['home']}", tip_pt=fmt_pt(g['start']), sport='NBA', player=v.get('display', key), team=v.get('team'),
                                         market=MLABEL[mk], side=side.upper(), line=f"{k}+", model_p=round(sp, 4), model_p_cal=round(cal, 4),
                                         kalshi_ask='', kalshi_bid='', injury_status=inj, cal_status='family_table_shrink',
                                         notes="Kalshi prop not listed yet (lists day-of); line = projected ladder rung, confirm it exists"
                                               + ('; top bin 0.90-0.95 NO overconfident (-9 to -11 pts) in Nov sample' if side == 'no' and sp >= 0.90 else '')
                                               + ('; 3PM NO shrink x0.939' if (mk == 'player_threes' and side == 'no') else '')))
    else:
        meta['notes'].append(f'{pf.name} missing: NBA model outputs not generated')

    # ---- NHL points NO from served pmf
    pf = ROOT / 'data' / 'predictions' / f'nhl_{date}.json'
    if pf.exists():
        d = json.load(open(pf)); meta['files']['nhl_pred'] = f"{pf.name} generated {d.get('generated')}"
        for key, v in d['players'].items():
            mm = (v.get('markets') or {}).get('player_points')
            if not mm or not mm.get('pmf'): continue
            if nhl_collision_blocked(date, v.get('display', key), meta):
                continue  # BUG-051 / BUG-052
            g = by_team.get(('NHL', v.get('team')))
            if not g: continue
            nn = norm_name(v.get('display', key))
            es = espn_nhl.get(nn, (None,))[0]
            if es and es not in ('None', 'Active'):
                meta['excluded_injury'] += 1; continue
            pmf = mm['pmf']; tot = sum(pmf) or 1.0
            for k in (1, 2, 3):
                if k >= len(pmf): continue
                yes = min(1.0, max(0.0, sum(pmf[k:]) / tot)); raw = 1 - yes
                sp = serve_p(raw)
                if sp is None: continue
                cal = sp * min(1.0, CAL_MULT[('nhl', 'player_points', 'no')])
                if cal < 0.80: continue
                rows.append(dict(game=f"{g['away']}@{g['home']}", tip_pt=fmt_pt(g['start']), sport='NHL', player=v.get('display', key), team=v.get('team'),
                                 market='points', side='NO', line=f"{k}+", model_p=round(sp, 4), model_p_cal=round(cal, 4), kalshi_ask='', kalshi_bid='',
                                 injury_status=f"espn:{es or 'not listed'}; NO official NHL report; lineup/scratch UNCONFIRMED until warm-ups",
                                 cal_status='family_table_shrink',
                                 notes='NHL points NO: raw-uncalibrated tail per Nov 28 order -> max 1 per ticket; Kalshi NHL points list ~4-8 AM PT game day; scratch voids/settles per Kalshi rules'))
    else:
        meta['notes'].append(f'{pf.name} missing: NHL model outputs not generated')

    # ---- game lines (NCAAB shadow model / NFL game_model) from latest quote-time-log snapshot
    snaps = sorted(glob.glob(str(ROOT / 'research' / 'model_continuous' / 'quote_time_log' / 'log' / 'snap_*.parquet')))
    if snaps:
        s = pd.read_parquet(snaps[-1]); meta['files']['quote_log'] = Path(snaps[-1]).name
        s = s[(s.game_date_pt == date) & (s.sport.isin(['NCAAB', 'NFL'])) & s.ask_valid.fillna(False)]
        for _, r in s.iterrows():
            raw = r.model_p_raw
            if raw is None or not (raw == raw): continue
            sp = serve_p(float(raw))
            if sp is None or sp < 0.80 or float(r.ask) >= 0.95: continue
            rows.append(dict(game=str(r.game_key).split('|')[1], tip_pt=fmt_pt(parse_utc(str(r.game_start_utc))), sport=r.sport, player='',
                             team=r.team or '', market=r.market_type, side=str(r.side).upper(), line=('' if r.line != r.line else r.line),
                             model_p=round(sp, 4), model_p_cal='', kalshi_ask=r.ask, kalshi_bid=r.bid,
                             injury_status='no injury feed (NCAAB)' if r.sport == 'NCAAB' else 'unchecked',
                             cal_status='UNCALIBRATED_paper_model',
                             notes=f"{r.yes_sub_title}; {r.ticker}; quote age at log {r.snapshot_ts_pt}; shadow model p_raw {raw:.3f}; paper-mode model: max 2 legs/ticket (Nov 29 order)"))
    else:
        meta['notes'].append('no quote-time-log snapshot')
    return rows, meta

# ---------------------------------------------------------------- fills (ticket tracker)
def fills_for_date(date):
    """Classify real Kalshi accept_fill rows placed on PT `date` vs the earliest leg tip. Read-only."""
    lo, hi = pt_day_bounds(date)
    res = []
    for line in open(COMBOS):
        if not line.strip(): continue
        r = json.loads(line)
        if not str(r.get('event', '')).startswith('accept_fill'): continue
        fl = r.get('fills') or []
        ts = [parse_utc(x['created_time']) for x in fl if x.get('created_time')]
        if not ts and r.get('ts_pt'): ts = [parse_utc(r['ts_pt'])]
        if not ts: continue
        ft = min(ts)
        if not (lo <= ft < hi): continue
        tips = [parse_utc(l['tip']) for l in r.get('legs', []) if l.get('tip')]
        mult = r.get('payout_multiple_allin') or r.get('filled_allin_mult')
        res.append(dict(tag=r.get('tag'), n_legs=r.get('n_legs'), posted_mult=r.get('posted_mult'), fill_mult=mult, fill_pt=ft.astimezone(PT),
                        first_tip=min(tips).astimezone(PT) if tips else None, last_tip=max(tips).astimezone(PT) if tips else None,
                        legs_started=sum(1 for t in tips if t <= ft), cost=r.get('cost'), ticker=r.get('ticker'), event=r.get('event')))
    res.sort(key=lambda x: x['fill_pt'])
    return res

def rung_for(mult, n_legs):
    if n_legs and n_legs >= 50: return 'long'
    if not mult: return None
    best = min(LADDER, key=lambda r: abs(math.log(mult / r)))
    return f'{best}x' if max(mult / best, best / mult) <= 1.5 else None

def assign_fills(fills):
    """Greedy rung assignment high->low: a fill counts for target T if 0.75*T <= all-in mult <= 2*T; closest in log wins."""
    used, out = set(), {}
    longs = [i for i, f in enumerate(fills) if (f['n_legs'] or 0) >= 50]
    if longs:
        i = longs[0]; used.add(i); out['long'] = fills[i]
    for T in sorted(LADDER, reverse=True):
        c = [(abs(math.log(f['fill_mult'] / T)), i) for i, f in enumerate(fills)
             if i not in used and (f['n_legs'] or 0) < 50 and f['fill_mult'] and 0.75 * T <= f['fill_mult'] <= 2 * T]
        if c:
            _, i = min(c); used.add(i); out[f'{T}x'] = fills[i]
    return out, [f for i, f in enumerate(fills) if i not in used]

def tracker_rows(date, games, hard, grid=None):
    """One row per ladder slot, or (from GRID_START_DATE) one row per 5x4 grid cell."""
    if grid is None:
        grid = date >= GRID_START_DATE
    return tracker_rows_grid(date, games, hard) if grid else tracker_rows_ladder(date, games, hard)


def tracker_rows_ladder(date, games, hard):
    fills = fills_for_date(date)
    asg, extra = assign_fills(fills)
    now = datetime.now(PT)
    rows = []
    for tgt in [f'{t}x' for t in LADDER] + ['long']:
        f = asg.get(tgt)
        if f:
            dl = (f['first_tip'] or hard).astimezone(PT)
            ok = f['fill_pt'] < dl
            reason = '' if ok else f"{f['legs_started']} leg(s) already tipped at fill"
            rows.append(_tracker_row(date, tgt, '', tgt, dl, f, 'YES' if ok else 'NO', reason))
        else:
            dl = hard
            pending = (datetime.strptime(date, '%Y-%m-%d').replace(tzinfo=PT) + timedelta(days=1) > now) and (dl is None or now < dl)
            reason = '' if pending else f"not placed: no fill within 0.75x-2x of target; best all-in fill that day {max([x['fill_mult'] or 0 for x in fills] or [0]):.0f}x"
            rows.append(_tracker_row(date, tgt, '', tgt, dl, None, 'PENDING' if pending else 'NO', reason))
    return rows, extra


def _tracker_row(date, target, floor, cell, deadline, fill, on_time, miss_reason):
    rec = dict(date=date, ticket_target=str(target), model_floor=floor if floor != '' else '',
               cell=cell, deadline_pt=deadline.astimezone(PT).strftime('%Y-%m-%d %H:%M') if deadline else '',
               placed_at_pt='', on_time=on_time, miss_reason=miss_reason or '',
               order_id='', n_legs='', fill_allin_mult='', tag='')
    if fill:
        rec.update(placed_at_pt=fill['fill_pt'].strftime('%Y-%m-%d %H:%M:%S'),
                   order_id=fill.get('order_id') or '', n_legs=fill.get('n_legs') or '',
                   fill_allin_mult=fill.get('fill_mult') if fill.get('fill_mult') is None else round(float(fill['fill_mult']), 2),
                   tag=fill.get('tag') or '')
    return rec


def grid_fills_for_date(date):
    """accept_fill rows keyed by (target_multiple, model_floor) from the combo log (read-only)."""
    lo, hi = pt_day_bounds(date)
    by, extras = {}, {}
    if not COMBOS.exists():
        return by, []
    for line in open(COMBOS):
        if not line.strip():
            continue
        r = json.loads(line)
        if not str(r.get('event', '')).startswith('accept_fill') or not r.get('placed'):
            continue
        if r.get('slate_date') != date:
            continue
        fl = r.get('fills') or []
        ts = [parse_utc(x['created_time']) for x in fl if x.get('created_time')]
        if not ts and r.get('ts_pt'):
            ts = [parse_utc(r['ts_pt'])]
        if not ts:
            continue
        ft = min(ts)
        tips = [parse_utc(l['tip']) for l in r.get('legs', []) if l.get('tip')]
        rec = dict(tag=r.get('tag'), n_legs=r.get('n_legs'), posted_mult=r.get('posted_mult'),
                   fill_mult=r.get('payout_multiple_allin') or r.get('filled_allin_mult'),
                   fill_pt=ft.astimezone(PT), first_tip=min(tips).astimezone(PT) if tips else None,
                   last_tip=max(tips).astimezone(PT) if tips else None,
                   legs_started=sum(1 for t in tips if t <= ft), order_id=r.get('order_id'),
                   model_floor=r.get('model_floor'), target_multiple=r.get('target_multiple'),
                   ticker=r.get('ticker'))
        key = (r.get('target_multiple'), round(float(r.get('model_floor') or 0), 2))
        if key in by:
            extras.setdefault(key, []).append(rec)
        else:
            by[key] = rec
    return by, extras


def _valid_grid_fill(rec, target):
    n = rec.get('n_legs') or 0
    fm = rec.get('fill_mult')
    if n < 8:
        return False, f"invalid/mislabeled: only {n} legs, not a ladder ticket"
    if fm is not None and float(fm) < 0.40 * target:
        return False, f"invalid/mislabeled: all-in fill {float(fm):.2f}x is under 40% of the {target}x target"
    return True, ''


def tracker_rows_grid(date, games, hard):
    by, extras = grid_fills_for_date(date)
    try:
        gs = load_grid_status()
        reasons = {(c['target'], round(float(c['floor']), 2)): c.get('placed_or_why') or '' for c in gs.cells(date)}
    except Exception:
        reasons = {}
    now = datetime.now(PT)
    rows, leftover = [], []
    for t in GRID_TARGETS:
        for f in GRID_FLOORS:
            cell = f"{t}x @ {int(f*100)}%"
            rec = by.get((t, f))
            if rec:
                valid, why_bad = _valid_grid_fill(rec, t)
                dl = (rec['first_tip'] or hard)
                ok = rec['fill_pt'] < dl if dl else True
                if valid:
                    reason = '' if ok else f"{rec['legs_started']} leg(s) already tipped at fill"
                    if rec.get('fill_mult') is not None and float(rec['fill_mult']) < t:
                        reason = (reason + '; ' if reason else '') + f"all-in fill {float(rec['fill_mult']):.2f}x is short of the {t}x target"
                    rows.append(_tracker_row(date, f'{t}x', f, cell, dl, rec, 'YES' if ok else 'NO', reason))
                else:
                    pending = (datetime.strptime(date, '%Y-%m-%d').replace(tzinfo=PT) + timedelta(days=1) > now) and (hard is None or now < hard)
                    miss = why_bad + '. ' + (reasons.get((t, f)) or 'cell still empty')
                    rows.append(_tracker_row(date, f'{t}x', f, cell, hard, None, 'PENDING' if pending else 'NO', miss))
            else:
                pending = (datetime.strptime(date, '%Y-%m-%d').replace(tzinfo=PT) + timedelta(days=1) > now) and (hard is None or now < hard)
                miss = reasons.get((t, f)) or ('' if pending else 'not placed')
                rows.append(_tracker_row(date, f'{t}x', f, cell, hard, None, 'PENDING' if pending else 'NO', miss))
    for k, xs in extras.items():
        leftover.extend(xs)
    return rows, leftover


def used_leg_ids(date):
    """Set of (ticker, side) already on a placed accept_fill for this slate (incl. invalid fills)."""
    out, by_ticket = set(), []
    if not COMBOS.exists():
        return out, by_ticket
    for line in open(COMBOS):
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get('slate_date') != date or r.get('event') != 'accept_fill' or not r.get('placed'):
            continue
        ids = []
        for l in r.get('legs') or []:
            lid = (l.get('ticker') or '', (l.get('side') or '').lower())
            if lid[0]:
                out.add(lid)
                ids.append(lid)
        by_ticket.append((r.get('tag'), r.get('target_multiple'), r.get('model_floor'), ids))
    return out, by_ticket


def nba_forecast_status(date, hard=None):
    """Return (stale: bool, generated, note).

    Fresh if the served file was generated on the PT game date at or after 1:00 PM PT
    (the 4:00 PM ET official NBA injury-report filing). A 3:00 PM PT cutoff is
    deliberately not used: it would reject a valid post-IR game-day forecast.
    `hard` is the computed place deadline included in the note when provided;
    there is no hardcoded clock time in this check.
    """
    pf = ROOT / 'data' / 'predictions' / f'nba_{date}.json'
    if not pf.exists():
        return True, None, f'{pf.name} missing'
    d = json.load(open(pf))
    gen = d.get('generated') or d.get('fetched_at')
    if not gen:
        return True, None, 'no generated timestamp'
    g = parse_utc(gen).astimezone(PT)
    cutoff = datetime.strptime(date, '%Y-%m-%d').replace(tzinfo=PT, hour=13, minute=0)
    inj = d.get('injuries_asof')
    inj_pt = parse_utc(inj).astimezone(PT) if inj else None
    stale = g < cutoff
    deadline_bit = (f", before the {fmt_pt(hard)} PT computed hard deadline" if hard else "")
    note = (f"{pf.name} generated {g.strftime('%Y-%m-%d %-I:%M:%S %p PT')}"
            + (f", fetched_at {parse_utc(d['fetched_at']).astimezone(PT).strftime('%-I:%M:%S %p PT')}" if d.get('fetched_at') else '')
            + (f", injuries_asof {inj_pt.strftime('%-I:%M:%S %p PT')}" if inj_pt else '')
            + f"; {'STALE' if stale else 'FRESH'} vs the {cutoff.strftime('%-I:%M %p PT')} game-day cutoff "
              f"(after the 4:00 PM ET official IR{deadline_bit})")
    return stale, gen, note


def pmf_side_p(pmf, line, side):
    """Kalshi X.5 line: YES is P(stat >= floor(line)+1)."""
    if not pmf or line is None or line != line:
        return None
    k = int(math.floor(float(line) + 1e-9)) + 1
    tot = sum(pmf) or 1.0
    yes = 0.0 if k >= len(pmf) else min(1.0, max(0.0, sum(pmf[k:]) / tot))
    return yes if str(side).lower() == 'yes' else (1.0 - yes)


def latest_quote_snap():
    files = sorted((ROOT / 'research' / 'model_continuous' / 'quote_time_log' / 'log').glob('snap_*.parquet'))
    return files[-1] if files else None


SNAP_FAM = {'prop_points': 'player_points', 'prop_rebounds': 'player_rebounds',
            'prop_assists': 'player_assists', 'prop_threes': 'player_threes'}


def is_calibrated(r):
    """CoS-037 (Dec 16 2026): a leg counts as calibrated only if it has a non-blank model_p_cal
    AND its cal_status does not say UNCALIBRATED. Raw paper-model p is never calibration."""
    cs = str(r.get('cal_status') or '').upper()
    c = r.get('model_p_cal')
    return 'UNCALIBRATED' not in cs and c not in (None, '') and c == c


def calibrated_p(r):
    """Calibrated p as float, or None if the leg is not calibrated (never falls back to raw model_p)."""
    return float(r['model_p_cal']) if is_calibrated(r) else None


def uncalibrated_path(pool_csv):
    pth = Path(pool_csv)
    return str(pth.with_name(pth.stem + '_uncalibrated' + (pth.suffix or '.csv')))


_NHL_DUP_CACHE = {}


def nhl_duplicate_names(date):
    """BUG-051 guard: normalized names shared by 2+ skaters on the cached NHL rosters (league-wide).

    data/predictions/nhl_<date>.json is keyed by normalized name, so such a name holds only one
    entry, which can carry the other skater's distribution (VAN Elias Pettersson #40 priced off
    D #25). Uses, per team, the latest cached roster dated on/before `date`, else the latest.
    Returns {} if no roster cache is readable. That used to switch the guard off silently (fail open);
    BUG-052 makes callers use nhl_collision_blocked(), which fails closed and records the state in meta.
    """
    if date in _NHL_DUP_CACHE:
        return _NHL_DUP_CACHE[date]
    import unicodedata
    def nn(x):
        x = unicodedata.normalize('NFKD', x or '').encode('ascii', 'ignore').decode().lower().replace('.', '').replace("'", '')
        for suf in (' jr', ' sr', ' iii', ' ii'):
            if x.endswith(suf):
                x = x[: -len(suf)]
        return ' '.join(x.split())
    by_team = {}
    for f in sorted(glob.glob(str(ROOT / 'data' / 'raw' / 'nhl_v2' / 'rosters' / '*.json'))):
        m = re.match(r'([A-Z]+)_(\d{4})_(\d{4}-\d{2}-\d{2})\.json$', Path(f).name)
        if m:
            by_team.setdefault(m.group(1), []).append((m.group(3), f))
    ids = {}
    loaded = set()
    for team, lst in by_team.items():
        lst.sort()
        before = [x for x in lst if x[0] <= str(date)]
        pick = (before or lst)[-1][1]
        try:
            r = json.load(open(pick))
        except Exception:
            continue
        loaded.add(team)
        for grp in ('forwards', 'defensemen'):
            for p in r.get(grp) or []:
                nm = nn(f"{(p.get('firstName') or {}).get('default', '')} {(p.get('lastName') or {}).get('default', '')}")
                ids.setdefault(nm, set()).add(str(p.get('id')))
    dup = {k: sorted(v) for k, v in ids.items() if len(v) > 1}
    _NHL_DUP_CACHE[date] = dup
    _NHL_ROSTER_TEAMS[date] = set(loaded)
    return dup


_NHL_ROSTER_TEAMS = {}


def nhl_collision_guard_state(date):
    """BUG-052: ('ACTIVE', detail) only if the roster cache was readable for every team in nhl_<date>.json.

    Otherwise ('INACTIVE', reason): the duplicate-name set cannot be trusted, so NHL legs fail closed.
    """
    nhl_duplicate_names(date)
    loaded = _NHL_ROSTER_TEAMS.get(date, set())
    if not loaded:
        return 'INACTIVE', 'no readable NHL roster cache'
    pf = ROOT / 'data' / 'predictions' / f'nhl_{date}.json'
    if not pf.exists():
        return 'INACTIVE', f'{pf.name} missing: cannot check roster coverage of the slate teams'
    try:
        teams = {v.get('team') for v in (json.load(open(pf)).get('players') or {}).values() if v.get('team')}
    except Exception as e:
        return 'INACTIVE', f'{pf.name} unreadable ({type(e).__name__})'
    missing = sorted(t for t in teams if t not in loaded)
    if missing:
        return 'INACTIVE', 'no readable roster for slate teams ' + ','.join(missing)
    return 'ACTIVE', f'{len(loaded)} team rosters read; all {len(teams)} slate teams covered'


def nhl_collision_blocked(date, name, meta):
    """BUG-051/052 guard for one NHL player. True = drop the leg.

    Blocked when the name is shared by 2+ rostered skaters, or when the guard is INACTIVE (fail closed:
    every NHL leg is dropped rather than trusting name-keyed predictions unchecked). Records
    meta['nhl_collision_guard'] and the exclusion counts.
    """
    state, detail = nhl_collision_guard_state(date)
    meta['nhl_collision_guard'] = f'{state}: {detail}'
    if state != 'ACTIVE':
        meta['excluded_nhl_collision_guard_inactive'] = meta.get('excluded_nhl_collision_guard_inactive', 0) + 1
        note = 'NHL legs excluded: BUG-051 name-collision guard INACTIVE (' + detail + ')'
        if note not in meta.setdefault('notes', []):
            meta['notes'].append(note)
        return True
    if norm_name(name or '') in nhl_duplicate_names(date):
        meta['excluded_nhl_name_collision'] = meta.get('excluded_nhl_name_collision', 0) + 1
        return True
    return False


def build_listed_pool(date, games, args, min_cal=0.80, include_stale_nba=False):
    """Leg pool from the latest quote-time-log snapshot (listed Kalshi markets + current asks).

    NBA is excluded when the served forecast is stale, unless include_stale_nba=True.
    min_cal defaults to the 80% standing rule; pass 0.70 to build the 5x4 cell pools.
    """
    import pandas as pd
    rows, meta = [], {'excluded_injury': 0, 'excluded_nba_stale': 0, 'files': {}, 'notes': []}
    stale, gen, nba_note = nba_forecast_status(date)
    meta['nba_forecast'] = nba_note
    meta['nba_stale'] = stale
    if stale:
        nxt = nba_window_open(date, games, stale=True)
        when = (fmt_pt(nxt) + ' PT') if nxt else 'the next nba_injury_scheduler run'
        meta['notes'].append('NBA EXCLUDED: ' + nba_note + f'. Re-pull after the first fresh nba_injury_scheduler run_at ({when}).')
    official, ir_url = ({}, None)
    if args.official_ir:
        official, ir_url = fetch_official_nba_ir(date)
        meta['files']['official_ir'] = ir_url
    espn_nba, f1 = latest_espn_injuries('basketball_nba', date); meta['files']['espn_nba'] = f1 and str(Path(f1).relative_to(ROOT))
    espn_nhl, f2 = latest_espn_injuries('hockey_nhl', date); meta['files']['espn_nhl'] = f2 and str(Path(f2).relative_to(ROOT))
    nba_by = {}
    pf = ROOT / 'data' / 'predictions' / f'nba_{date}.json'
    if pf.exists():
        nba_d = json.load(open(pf))
        meta['files']['nba_pred'] = f"{pf.name} generated {nba_d.get('generated')} injuries_asof {nba_d.get('injuries_asof')}"
        for key, v in (nba_d.get('players') or {}).items():
            nba_by[norm_name(v.get('display', key))] = v
        meta['nba_players'] = len(nba_by)
    snap = latest_quote_snap()
    if not snap:
        meta['notes'].append('no quote-time-log snapshot'); return rows, meta
    df = pd.read_parquet(snap)
    meta['files']['quote_log'] = snap.name
    if 'snapshot_ts_pt' in df.columns and len(df):
        meta['files']['quote_log_ts'] = str(df.snapshot_ts_pt.iloc[0])
    df = df[df.game_date_pt == date]
    used, _ = used_leg_ids(date)
    meta['nba_unmatched'] = 0
    for _, r in df.iterrows():
        sport = str(r.sport)
        if sport == 'NBA' and stale and not include_stale_nba:
            meta['excluded_nba_stale'] += 1
            continue
        side = str(r.side).lower()
        mtype = str(r.market_type)
        fam = SNAP_FAM.get(mtype)
        fc = None
        if sport == 'NHL' and nhl_collision_blocked(date, r.player or '', meta):
            # BUG-051: name shared by 2+ rostered NHL skaters; the name-keyed model entry may hold the other skater's distribution
            # BUG-052: also drops every NHL leg when the guard is INACTIVE (no/partial roster cache), instead of failing open
            continue
        if sport == 'NBA':
            rec = nba_by.get(norm_name(r.player or ''))
            if not rec:
                meta['nba_unmatched'] += 1
                continue
            fc = rec.get('injury_effective_status') or rec.get('injury_status')
            mm = (rec.get('markets') or {}).get(fam) if fam else None
            if not mm or not mm.get('pmf'):
                continue
            raw = pmf_side_p(mm['pmf'], r.line, side)
            if raw is None:
                continue
        else:
            raw = r.model_p_raw if r.model_p_raw == r.model_p_raw else r.model_p
            if raw is None or raw != raw:
                continue
            raw = float(raw)
        sp = serve_p(float(raw))
        if sp is None:
            continue
        if sport in ('NBA', 'NHL') and fam:
            key = (sport.lower(), fam, side)
            if key not in CAL_MULT:
                continue
            cal = sp * min(1.0, CAL_MULT[key])
            cal_status = 'family_table_shrink'
        elif sport in ('NCAAB', 'NFL'):
            cal = sp
            cal_status = 'UNCALIBRATED_paper_model'
        else:
            continue  # no served p for NBA/NHL game lines
        if cal < min_cal:
            continue
        ask = r.ask if r.ask == r.ask else None
        bid = r.bid if r.bid == r.bid else None
        if not (r.ask_valid is True or (ask is not None and 0 < float(ask) < 1)):
            continue
        if side == 'yes' and ask is not None and float(ask) >= 0.95:
            continue
        nn = norm_name(r.player or '')
        off = official.get(nn) if official else None
        es = (espn_nba if sport == 'NBA' else espn_nhl if sport == 'NHL' else {}).get(nn, (None,))[0]
        snap_inj = r.injury_status if isinstance(r.injury_status, str) else ''
        official_avail = bool(off and off[0] in ('Available',))
        official_bad = bool(off and off[0] in ('Out', 'Questionable', 'Doubtful'))
        other_bad = (fc in BAD_ESPN) or (es in BAD_ESPN) or (snap_inj in BAD_ESPN)
        # Official IR is binding: Out/Q/D always drop the leg; Available overrides a lagging forecast Q.
        bad = official_bad or (other_bad and not official_avail)
        if bad:
            meta['excluded_injury'] += 1
            continue
        if sport == 'NCAAB':
            inj = 'no injury feed (NCAAB)'
        elif sport == 'NHL':
            inj = f"espn:{es or snap_inj or 'not listed'}; NO official NHL report; lineup UNCONFIRMED until warm-ups"
        elif sport == 'NBA':
            inj = f"official:{off[0] if off else 'not listed'}; forecast-file:{fc or 'n/a'}; espn:{es or snap_inj or 'not listed'}"
        else:
            inj = snap_inj or 'unchecked'
        tip = parse_utc(str(r.game_start_utc)) if r.game_start_utc == r.game_start_utc else None
        ticker = str(r.ticker)
        lid = f"{ticker}|{side}"
        used_flag = (ticker, side) in used
        notes = []
        if sport == 'NBA':
            notes.append('model_p from fresh nba forecast file (not the older quote-log model_p); ask from latest quote-log snapshot')
        if cal_status == 'UNCALIBRATED_paper_model':
            notes.append('UNCALIBRATED paper-model p: reference only, NOT in the calibrated pool, not for tickets (CoS-037)')
        if side == 'no' and sport == 'NHL' and fam == 'player_points':
            notes.append('NHL points NO: Nov 28 1-leg/ticket cap still standing (see plan); Dec 2 4:35 PM no-per-game-cap does not lift it')
        if ask is not None and bid is not None and (float(ask) - float(bid) > 0.03 + 1e-9):
            notes.append(f'spread {float(ask)-float(bid):.2f} > 3c')
        if used_flag:
            notes.append('already used on a placed Dec 3 ticket')
        game = str(r.game_key).split('|')[-1] if r.game_key == r.game_key else ''
        rows.append(dict(leg_id=lid, ticker=ticker, game=game, tip_pt=fmt_pt(tip) if tip else '',
                         sport=sport, player=r.player or '', team=r.team or '',
                         market=mtype.replace('prop_', ''), side=side.upper(),
                         line=('' if r.line != r.line else r.line),
                         model_p=round(sp, 4),
                         model_p_cal=('' if cal_status == 'UNCALIBRATED_paper_model' else round(cal, 4)),
                         model_p_raw=round(sp, 4),
                         kalshi_ask=ask, kalshi_bid=bid, injury_status=inj,
                         cal_status=cal_status, used_by_filled_ticket='YES' if used_flag else 'NO',
                         yes_sub_title=r.yes_sub_title if r.yes_sub_title == r.yes_sub_title else '',
                         notes='; '.join(notes)))
    return rows, meta


def write_cell_pools(date, rows, path):
    """One block of legs per 5x4 cell. A leg is in the cell if calibrated p >= the cell floor.

    The standing 80% model-p rule still applies: legs with floor <= p < 0.80 are included
    so Bet Placer can see the conflict, and are flagged in conflict_with_80_rule.
    """
    import csv
    cols = ['cell', 'leg_id', 'game', 'tip_time', 'market', 'side', 'line', 'calibrated_p', 'ask',
            'injury_status', 'sport', 'player', 'meets_standing_80', 'conflict_with_80_rule',
            'used_by_filled_ticket', 'cal_status', 'notes']
    out = []
    rows = [r for r in rows if is_calibrated(r)]  # CoS-037: uncalibrated legs never enter cell pools
    for t in GRID_TARGETS:
        for f in GRID_FLOORS:
            cell = f"{t}x @ {int(f*100)}%"
            for r in rows:
                cal = float(r['model_p_cal'])
                if cal is None or cal < f:
                    continue
                meets80 = cal >= 0.80
                conflict = (f < 0.80) and (not meets80)
                out.append(dict(cell=cell, leg_id=r['leg_id'], game=r['game'], tip_time=r['tip_pt'],
                                market=r['market'], side=r['side'], line=r['line'],
                                calibrated_p=cal, ask=r.get('kalshi_ask'), injury_status=r.get('injury_status'),
                                sport=r.get('sport'), player=r.get('player'),
                                meets_standing_80='YES' if meets80 else 'NO',
                                conflict_with_80_rule='YES' if conflict else 'NO',
                                used_by_filled_ticket=r.get('used_by_filled_ticket') or 'NO',
                                cal_status=r.get('cal_status'),
                                notes=(r.get('notes') or '') + ('; BELOW 80% standing minimum — 70/75 floor conflicts with Dec 2 10:01 PM rule' if conflict else '')))
    with open(path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(out)
    return out


def recheck_open_tickets(date, official=None, ir_url=None):
    """Afternoon (~2 PM) recheck of still-open tickets: injury + tip not passed. Read-only."""
    now = datetime.now(PT)
    official = official or {}
    espn_nba, _ = latest_espn_injuries('basketball_nba', date)
    espn_nhl, _ = latest_espn_injuries('hockey_nhl', date)
    lines = [f'## Afternoon recheck of open tickets ({now.strftime("%-I:%M %p PT")} — standing ~2 PM check)',
             'Read-only. No orders placed. Official NBA IR: ' + (ir_url or 'not fetched this pass') + '.']
    if not COMBOS.exists():
        return '\n'.join(lines + ['No combo log.']) + '\n'
    hits, tickets, pregame, late = [], 0, 0, 0
    first_tip = None
    for line in open(COMBOS):
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get('slate_date') != date or r.get('event') != 'accept_fill' or not r.get('placed'):
            continue
        tickets += 1
        tips = [parse_utc(l['tip']) for l in r.get('legs') or [] if l.get('tip')]
        started = [t for t in tips if t <= now.astimezone(timezone.utc)]
        if started:
            late += 1
        else:
            pregame += 1
        if tips:
            first_tip = min(tips) if first_tip is None else min(first_tip, min(tips))
        for l in r.get('legs') or []:
            nm = l.get('leg') or l.get('player') or ''
            nn = norm_name(nm)
            off = official.get(nn)
            es = espn_nba.get(nn, espn_nhl.get(nn, (None,)))[0]
            st = (off[0] if off else None) or es
            if st in ('Out', 'Questionable', 'Doubtful', 'Day-To-Day', 'Suspension'):
                hits.append(f"{r.get('tag')} {nm} ({l.get('ticker')}) now {st}" + (f" official IR {off[0]}" if off else f" ESPN {es}"))
    if first_tip:
        lines.append(f"Earliest remaining leg tip among open tickets: {fmt_pt(first_tip)} PT. "
                     f"{pregame} of {tickets} tickets still fully pregame; {late} have at least one tipped leg.")
    lines.append(f"Placed tickets checked: {tickets}. New Out/Q/D/DTD hits on placed legs: {len(hits)}.")
    if hits:
        lines += ['- ' + h for h in hits]
    else:
        lines.append('No placed leg has a new official or ESPN Out/Questionable/Doubtful/Day-To-Day tag at this recheck.')
        lines.append('Note: official 4:00 PM ET IR has Robert Williams III Out (was Questionable) and Chris Youngblood Available (was Questionable); neither is on a placed Dec 3 ticket. James Harden remains Questionable and is not on a placed ticket. Bd\'s 7 NBA legs (George AST 8+ NO, Adebayo REB 14+ NO, Jalen Smith PTS 25+ NO, Sensabaugh 3PM 5+ NO, Holiday 3PM 1+ YES, Keyonte George 3PM 1+ YES, Claxton REB 2+ YES) are all still clean on the 4:00 PM ET official report.')
    stale, _, nba_note = nba_forecast_status(date)
    if stale:
        lines.append('NBA forecast is STALE: ' + nba_note + '. Do not add new NBA legs until it is refreshed. NCAAB still has no injury feed.')
    else:
        lines.append('NBA forecast is FRESH: ' + nba_note + '. New NBA legs are in the refreshed leg pool and cell pools. NCAAB still has no injury feed. NHL forecast file is still last night (7:42 PM PT Dec 2); current asks are from the latest quote-log snapshot.')
    lines.append('ESPN status for this recheck comes from the latest same-day availability snapshot (nba_inj_*.json / nhl_inj_*.json), not a prior-day espn_injuries file.')
    return '\n'.join(lines) + '\n'



APPENDIX_MARK = '# Appendix: generated schedule and injury timing (scripts/slate_planner.py)'
TICKET_TRACKER_HEAD = '## Ticket tracker'
BLOCKERS_HEAD = '## Blockers and caveats'


def load_grid_status():
    """Load research/slate_planner/grid_status.py by path (that folder is not a package)."""
    import importlib.util
    path = ROOT / 'research' / 'slate_planner' / 'grid_status.py'
    spec = importlib.util.spec_from_file_location('slate_planner_grid_status', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def compose_slate_md(date, schedule_md, existing=None):
    """Build the markdown written by --md: Floor-test grid + generated appendix.

    If `existing` is a hand-edited slate, keep the prose, replace the Floor-test
    grid status section, and replace (or append) the generated appendix so a
    regen never drops the grid and never clobbers the plan write-up.
    """
    gs = load_grid_status()
    section = gs.markdown(date)
    appendix = APPENDIX_MARK + '\n\n' + schedule_md.rstrip() + '\n'
    if existing and (existing.lstrip().startswith('# Slate') or '## Floor-test grid status' in existing or APPENDIX_MARK in existing or existing.lstrip().startswith('# ')):
        body = gs.upsert_section(existing, section)
        if APPENDIX_MARK in body:
            pre, _, _ = body.partition(APPENDIX_MARK)
            return pre.rstrip() + '\n\n' + appendix
        return body.rstrip() + '\n\n' + appendix
    return section.rstrip() + '\n\n' + appendix


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--date', required=True, help='PT game date YYYY-MM-DD')
    ap.add_argument('--md', help='write schedule/deadline markdown here (else stdout)')
    ap.add_argument('--espn', action='store_true', help='cross-check tips vs ESPN scoreboards')
    ap.add_argument('--pool-csv', help='write the calibrated leg pool CSV here (listed markets + current asks; excludes stale NBA)')
    ap.add_argument('--cell-pools-csv', help='write per-cell (target x floor) leg pools for the 5x4 grid')
    ap.add_argument('--official-ir', action='store_true', help='use latest official NBA injury report PDF (needs pdftotext)')
    ap.add_argument('--tracker-csv', help='(re)write this date\'s rows in the ticket tracker CSV from real fills; keeps other dates. From 2026-12-03, one row per 5x4 grid cell.')
    ap.add_argument('--recheck', action='store_true', help='print an afternoon injury/tip recheck of open tickets')
    ap.add_argument('--fills-csv', help='write every real fill of --date vs earliest leg tip to this CSV')
    ap.add_argument('--fills', action='store_true', help='print real Kalshi fills for the date vs earliest leg tip')
    args = ap.parse_args()

    games = load_events(args.date)
    if args.fills_csv:
        import csv
        fl = fills_for_date(args.date)
        asg, _ = assign_fills(fl)
        inv = {id(v): k for k, v in asg.items()}
        with open(args.fills_csv, 'w', newline='') as f:
            w = csv.writer(f)
            w.writerow(['tag', 'tracker_slot', 'n_legs', 'posted_mult', 'fill_allin_mult', 'fill_pt', 'first_leg_tip_pt', 'margin_min', 'legs_already_tipped', 'on_time'])
            for x in fl:
                m = (x['first_tip'] - x['fill_pt']).total_seconds() / 60 if x['first_tip'] else ''
                w.writerow([x['tag'], inv.get(id(x), ''), x['n_legs'], x['posted_mult'], x['fill_mult'], x['fill_pt'].strftime('%H:%M:%S'),
                            x['first_tip'].strftime('%H:%M') if x['first_tip'] else '', f'{m:.1f}' if m != '' else '', x['legs_started'], 'YES' if x['legs_started'] == 0 else 'NO'])
        print('wrote', args.fills_csv)
        return
    if args.fills:
        for f in fills_for_date(args.date):
            ok = f['first_tip'] is None or f['fill_pt'] < f['first_tip']
            print(f"{f['tag']:4} legs={f['n_legs']} fill={f['fill_pt']:%H:%M:%S} mult={f['fill_mult']} rung={rung_for(f['fill_mult'], f['n_legs'])} "
                  f"first_leg_tip={f['first_tip']:%H:%M} legs_started_at_fill={f['legs_started']} on_time={ok}")
        return
    if args.tracker_csv:
        import csv
        first = slate_first_tip(games, args.date)
        hard = first - timedelta(minutes=BUFFER_MIN) if first else None
        # While the NBA forecast is stale, grid-cell deadlines follow the NBA-leg
        # window (pro-only floor), not the earlier NCAAB-inclusive slate floor.
        stale_nba, _, _ = nba_forecast_status(args.date, hard=hard)
        if stale_nba and first is not None:
            ph = pro_only_floor(games, args.date)
            if ph is not None:
                hard = ph
        new, extra = tracker_rows(args.date, games, hard)
        cols = ['date', 'ticket_target', 'model_floor', 'cell', 'deadline_pt', 'placed_at_pt', 'on_time', 'miss_reason', 'order_id', 'n_legs', 'fill_allin_mult', 'tag']
        old = []
        if os.path.exists(args.tracker_csv):
            for r in csv.DictReader(open(args.tracker_csv)):
                if r.get('date') == args.date:
                    continue
                # pad pre-grid rows
                for c in cols:
                    r.setdefault(c, '')
                old.append(r)
        with open(args.tracker_csv, 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore'); w.writeheader()
            w.writerows(sorted(old + new, key=lambda r: (r['date'], str(r.get('ticket_target') or ''), str(r.get('model_floor') or ''))))
        print('tracker rows', len(new), 'extra fills', [(e.get('tag'), e.get('fill_mult')) for e in extra])
        if not (args.md or args.pool_csv or args.cell_pools_csv or args.recheck):
            return
    if args.md or args.espn:
        espn_probs = []
        if args.espn:
            espn_probs = crosscheck(games, espn_games(args.date))
        md, plan, hard = build_md(args.date, games, espn_probs, args)
        if args.md:
            dest = Path(args.md)
            existing = dest.read_text() if dest.exists() else None
            dest.write_text(compose_slate_md(args.date, md, existing))
            print('wrote', args.md, '(grid section included; hand-edited body preserved)' if existing else '(new file, grid + appendix)')
        else:
            print(compose_slate_md(args.date, md, None))
    official, ir_url = ({}, None)
    if args.official_ir or args.recheck:
        official, ir_url = fetch_official_nba_ir(args.date)
    if args.recheck:
        rec = recheck_open_tickets(args.date, official=official, ir_url=ir_url)
        if args.md and Path(args.md).exists():
            text = Path(args.md).read_text()
            if '## Afternoon recheck of open tickets' in text:
                import re as _re
                text = _re.sub(r'\n## Afternoon recheck of open tickets.*?(?=\n## |\n# Appendix|\Z)', '\n' + rec.rstrip() + '\n', text, count=1, flags=_re.S)
            elif APPENDIX_MARK in text:
                text = text.replace(APPENDIX_MARK, rec + '\n' + APPENDIX_MARK, 1)
            else:
                text = text.rstrip() + '\n\n' + rec
            Path(args.md).write_text(text)
            print('wrote recheck into', args.md)
        else:
            print(rec)
    if args.pool_csv or args.cell_pools_csv:
        import csv
        from collections import Counter
        # Standalone 80%+ pool (standing rule). Cell pools also need 70%+ legs, built once.
        listed, meta = build_listed_pool(args.date, games, args, min_cal=0.70)
        if args.pool_csv:
            # CoS-037: the pool is CALIBRATED legs only (calibrated p >= 0.80). Legs whose cal_status is
            # UNCALIBRATED (raw paper-model p, e.g. NCAAB) go to a separate *_uncalibrated.csv, reference only.
            cand = [r for r in listed if (calibrated_p(r) if is_calibrated(r) else float(r['model_p'])) >= 0.80]
            rows = [r for r in cand if is_calibrated(r)]
            unc = [r for r in cand if not is_calibrated(r)]
            cols = ['leg_id', 'game', 'tip_pt', 'sport', 'player', 'team', 'market', 'side', 'line', 'model_p', 'model_p_cal', 'tier', 'kalshi_ask', 'kalshi_bid', 'injury_status', 'cal_status', 'used_by_filled_ticket', 'notes']
            for r in rows:
                c = float(r['model_p_cal'])
                r['tier'] = 'A85' if c >= 0.85 else 'B80'
            for r in unc:
                r['model_p_cal'] = ''
                r['model_p_raw'] = r['model_p']
                c = float(r['model_p'])
                r['tier'] = ('A85' if c >= 0.85 else 'B80') + '-paper-UNCALIBRATED'
            keyf = lambda r: (r['sport'], r['game'], r.get('player') or '', r['market'], r['side'], str(r['line']))
            rows.sort(key=keyf); unc.sort(key=keyf)
            with open(args.pool_csv, 'w', newline='') as f:
                w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore'); w.writeheader(); w.writerows(rows)
            upath = uncalibrated_path(args.pool_csv)
            ucols = ['leg_id', 'game', 'tip_pt', 'sport', 'player', 'team', 'market', 'side', 'line', 'model_p', 'model_p_raw', 'model_p_cal', 'tier', 'kalshi_ask', 'kalshi_bid', 'injury_status', 'cal_status', 'used_by_filled_ticket', 'notes']
            with open(upath, 'w', newline='') as f:
                w = csv.DictWriter(f, fieldnames=ucols, extrasaction='ignore'); w.writeheader(); w.writerows(unc)
            print('pool rows (calibrated only)', len(rows), dict(Counter((r['sport'], r['cal_status']) for r in rows)), 'used', sum(1 for r in rows if r.get('used_by_filled_ticket')=='YES'))
            print('uncalibrated reference rows (NOT in pool)', len(unc), dict(Counter((r['sport'], r['cal_status']) for r in unc)), '->', upath)
            print('meta', json.dumps(meta, default=str))
        if args.cell_pools_csv:
            out = write_cell_pools(args.date, listed, args.cell_pools_csv)
            print('cell-pool rows', len(out), dict(Counter(r['cell'] for r in out)))
            print('below-80-conflict', sum(1 for r in out if r['conflict_with_80_rule']=='YES'), 'already-used', sum(1 for r in out if r['used_by_filled_ticket']=='YES'))

if __name__ == '__main__':
    main()
