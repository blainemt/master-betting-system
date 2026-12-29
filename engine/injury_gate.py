"""Read-only latest injury evidence for displayed picks and soft/combo admission.

Statuses persist until an explicit later status; omission from a feed never clears OUT.
Identity ignores accents/suffixes and team (players can be traded).
"""
import json
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from models.harness import norm_name

ROOT = Path(__file__).resolve().parents[1]
MAX_AGE_HOURS = 6
PT = ZoneInfo('America/Los_Angeles')


def timestamp(value):
    try:
        t = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return t.astimezone(timezone.utc) if t.tzinfo else None
    except (ValueError, TypeError):
        return None


def player_key(name):
    return norm_name(str(name or '').replace('-', ' ').replace(',', ''))


def blocked(status):
    s = re.sub(r'[^a-z0-9]+', ' ', str(status or '').lower()).strip()
    return (bool(set(s.split()) & {'ir', 'il', 'pup', 'nfi'}) or s in ('injured', 'out', 'doubtful', 'inactive', 'suspended', 'ir', 'il', 'pup', 'nfi', 'd', 'o')
            or any(w in s for w in ('injured reserve', 'injured list', 'injury reserve', 'reserve injured', 'suspension', 'physically unable', 'non football injury'))
            or s.startswith(('out ', 'doubtful ', 'inactive ', 'suspended ', 'ir ', 'il ')))


def tagged(status):
    return bool(status) and str(status).strip().lower() not in ('available', 'active', 'probable', 'healthy', 'not designated')


class Evidence:
    def __init__(self, rows=(), now=None):
        self.now = now or datetime.now(timezone.utc)
        self.revision = 0
        self.players = {}
        self.fetched = {}
        for original in rows:
            r = dict(original)
            at = timestamp(r.get('fetched_at'))
            if not at or at > self.now:
                continue
            self.revision = max(self.revision, r.get('id') or 0)
            lg = str(r.get('league', '')).lower()
            self.fetched[lg] = max(at, self.fetched.get(lg, at))
            key = (lg, player_key(r.get('player')))
            # Ordered by observation timestamp, then id; retain the latest explicit status.
            order = (at, r.get('id') or 0)
            if r.get('status') and (key not in self.players or order >= self.players[key][0]):
                self.players[key] = (order, r)

    def cache_key(self):
        return (self.revision, tuple(sorted((lg, at.isoformat(),
                (self.now-at).total_seconds() <= MAX_AGE_HOURS*3600)
                for lg, at in self.fetched.items())))

    def fields(self, row):
        if not row.get('player'):
            return {}
        lg = str(row.get('league', '')).lower()
        entry = self.players.get((lg, player_key(row['player'])))
        status = entry[1]['status'] if entry else row.get('injury_status')
        at = self.fetched.get(lg)
        start = timestamp(row.get('start_utc'))
        fresh = bool(at and 0 <= (self.now-at).total_seconds() <= MAX_AGE_HOURS*3600
                     and (not start or at.astimezone(PT).date() == start.astimezone(PT).date()))
        flags = []
        if tagged(status): flags.append(f'injury: {status}')
        if not fresh: flags.append('injury feed stale/missing for slate; status unknown')
        return dict(injury_status=status, injury_blocked=blocked(status), injury_feed_fresh=fresh,
                    injury_fetched_at=at.isoformat() if at else None, injury_flags=flags,
                    injury_soft_ok=fresh and not tagged(status) and not blocked(status))

    def annotate(self, row):
        r = dict(row)
        r.update(self.fields(r))
        flags = r.get('flags') or []
        if isinstance(flags, str):
            try: flags = json.loads(flags)
            except ValueError: flags = [flags]
        r['flags'] = list(dict.fromkeys(list(flags) + r.get('injury_flags', [])))
        warning = '; '.join(r.get('injury_flags', []))
        if warning:
            if warning not in str(r.get('reason', '')):
                r['reason'] = '; '.join(v for v in (r.get('reason'), warning) if v)
            if 'styles' in r:
                r['styles'] = list(dict.fromkeys(r['styles'] + r.get('injury_flags', [])))
        if r.get('injury_soft_ok') is False:
            r['combo_eligible'] = False
            r['combo_rejection_reasons'] = list(r.get('combo_rejection_reasons') or []) + r.get('injury_flags', [])
        return r

    def filter(self, rows, soft=False):
        out = []
        for row in rows:
            r = self.annotate(row)
            if r.get('injury_blocked') or (soft and r.get('player') and not r.get('injury_soft_ok')):
                continue
            out.append(r)
        return out


def load(now=None, path=None):
    try:
        p = path or os.environ.get('MB_SNAPSHOT_DB') or ROOT / 'data/snapshots.db'
        c = sqlite3.connect(f'file:{p}?mode=ro', uri=True)
        try:
            c.row_factory = sqlite3.Row
            rows = c.execute('SELECT id,league,player,status,fetched_at FROM injury_snapshot').fetchall()
            evidence = Evidence(rows, now)
            if c.execute("SELECT 1 FROM sqlite_master WHERE name='snapshot_run'").fetchone():
                # Only a successful whole-league sweep establishes feed coverage.
                # A single player's update or a partial PDF cannot certify the slate.
                evidence.fetched = {}
                for run in c.execute("SELECT league,finished_at FROM snapshot_run WHERE status='ok' AND ifnull(event_id,'')='' AND source IN ('injury sweep','ESPN injuries')"):
                    at = timestamp(run['finished_at'])
                    if at and at <= evidence.now:
                        lg = str(run['league']).lower()
                        evidence.fetched[lg] = max(at, evidence.fetched.get(lg, at))
            return evidence
        finally:
            c.close()
    except (sqlite3.Error, OSError):
        return Evidence(now=now)
