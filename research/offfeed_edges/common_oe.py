"""Shared helpers for research/offfeed_edges (Nov 25 2026). Paper only. Standalone: never touches the recorder or its DBs (read-only use of data/*.db only)."""
import sqlite3, json, os, time, hashlib, datetime as dt, urllib.request, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); DB = os.path.join(HERE, 'data', 'offfeed.db')
UTC = dt.timezone.utc
def now(): return dt.datetime.now(UTC)
def iso(t=None): return (t or now()).strftime('%Y-%m-%dT%H:%M:%SZ')
def parse(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
def fee(p): return 0.07 * p * (1 - p)
def get(url, timeout=30, tries=3, headers=None):
    h = {'User-Agent': 'offfeed-research/1.0 (paper research)' if 'weather.gov' in url else 'Mozilla/5.0'}; h.update(headers or {})
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r: return json.loads(r.read())
        except Exception as e:
            err = e; time.sleep(2 * (i + 1))
    raise err
SCHEMA = """
create table if not exists games(game_id text primary key, sport text, kickoff_utc text, away text, home text, venue_id text, venue text,
  city text, state text, indoor int, neutral int, lat real, lon real, updated_utc text);
create table if not exists wind_forecast(game_id text, sport text, kickoff_utc text, captured_utc text, lead_h real, source text,
  wind_mph real, gust_mph real, wind_dir real, precip_mm real, precip_prob real, temp_f real, payload_sha text, primary key(game_id, source, captured_utc));
create table if not exists kalshi_ladder(captured_utc text, series text, event_ticker text, ticker text, sub_title text, strike real,
  yes_bid real, yes_ask real, no_bid real, no_ask real, yes_bid_size real, yes_ask_size real, last real, volume real, close_time text, status text, result text,
  primary key(ticker, captured_utc));
create table if not exists paper(id text primary key, hyp text, created_utc text, game_id text, event_ticker text, ticker text, side text, price real,
  fee real, model_p real, mid_p real, detail text, result text, pnl real, graded_utc text);
create table if not exists kalshi_events(event_ticker text primary key, series text, title text, sub_title text, seen_utc text);
create table if not exists team_names(game_id text primary key, away_names text, home_names text);
create table if not exists n1_follow(paper_id text primary key, ticker text, entry_mid real, entry_utc text, mid_30 real, mid_30_utc text, mid_last real, mid_last_utc text);
create table if not exists shadow_features(created_utc text, feature text, key text, value real, detail text, primary key(feature, key, created_utc));
"""
def db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB, timeout=60); c.executescript(SCHEMA); return c
def sha(o): return hashlib.sha256(json.dumps(o, sort_keys=True).encode()).hexdigest()
def log(name, msg):
    with open(os.path.join(HERE, 'logs', name + '.log'), 'a') as f: f.write(f'{dt.datetime.now().strftime("%F %T %Z")} {msg}\n')
