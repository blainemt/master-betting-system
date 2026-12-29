"""Settle the Dec 8+ props the production grader left ungraded, in the sidecar only (never master.db).

Decision (Grok Bot, Dec 9 2026):
  1. Name mismatches: apply research/issues_bot/pick_log_backfill/name_aliases.json in memory and regrade with the
     production grader (models.iterate.grade_pick_rows), writes intercepted as in backfill_pick_log_sidecar.py.
  2. Players who did not play (not in the ESPN final box score after aliasing): sidecar result="void" with
     void_reason injured | scratch | dnp, exclude_from_hit_rate=true.

Usage: python3 research/issues_bot/pick_log_backfill/settle_ungraded_sidecar.py
Rewrites data/pick_log_results_backfill_20261208plus.jsonl (existing graded rows kept byte-for-byte, new rows appended)
and research/issues_bot/pick_log_backfill/audit_ungraded.jsonl (rows still open).
"""
import json, sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import backfill_pick_log_sidecar as bf  # noqa: E402
from models.harness import norm_name  # noqa: E402

ALIASES = HERE / 'name_aliases.json'
SIDECAR = bf.SIDECAR
AUDIT = bf.AUDIT
NICK = {'zachary': 'zack', 'zach': 'zack', 'nicholas': 'nick', 'alexander': 'alex', 'mitchell': 'mitch'}


def load_jsonl(p):
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []


def box_athletes(box):
    out = []
    for t in box.get('boxscore', {}).get('players', []):
        for s in t.get('statistics', []):
            for a in s.get('athletes', []):
                out.append(dict(team=t['team'].get('displayName'), name=a.get('athlete', {}).get('displayName', ''),
                                id=str(a.get('athlete', {}).get('id')), dnp=a.get('didNotPlay') is True,
                                reason=a.get('reason')))
    return out


def injury_entries(box):
    out = []
    for t in box.get('injuries', []) or []:
        for i in t.get('injuries', []) or []:
            ath = i.get('athlete', {})
            out.append(dict(team=t.get('team', {}).get('displayName'), name=ath.get('displayName', ''),
                            full=ath.get('fullName', ''), status=i.get('status'), date=i.get('date')))
    return out


def name_variants(name):
    n = norm_name(name)
    parts = n.split()
    v = {n}
    if parts and parts[0] in NICK:
        v.add(' '.join([NICK[parts[0]]] + parts[1:]))
    return v


def last_name_candidates(name, entries):
    toks = [x for x in norm_name(name).replace('.', ' ').split() if x]
    last = toks[-1] if toks else ''
    return [e for e in entries if last and last in norm_name(e['name']).replace('.', ' ').split()]


def main():
    aliases = json.loads(ALIASES.read_text())['aliases']
    sidecar_lines = SIDECAR.read_text().splitlines()
    sidecar = [json.loads(l) for l in sidecar_lines if l.strip()]
    have = {r['pick_log_id'] for r in sidecar}
    open_rows = [r for r in load_jsonl(AUDIT) if r['pick_log_id'] not in have]
    ids = [r['pick_log_id'] for r in open_rows]
    c = bf.ro()
    rows = []
    for i in range(0, len(ids), 500):
        ch = ids[i:i + 500]
        rows += [dict(r) for r in c.execute(f"""SELECT p.*, e.start_utc AS ev_start_utc, e.completed AS ev_completed, e.status AS ev_status,
                   e.home AS ev_home, e.away AS ev_away, e.home_score AS ev_home_score, e.away_score AS ev_away_score,
                   e.updated_at AS ev_updated_at, e.event_id AS ev_id
            FROM pick_log p LEFT JOIN events e ON e.event_id = p.event_id
            WHERE p.id IN ({','.join('?' * len(ch))})""", ch)]
    c.close()
    rows = [r for r in rows if r['result'] is None]  # only picks still ungraded in master.db

    import models.grade_evidence as ge
    alias_by_key = {}
    for a in aliases:
        key = (a['league'], norm_name(a['pick_name']))
        alias_by_key[key] = a
        ge.ALIASES[key] = str(a['espn_athlete_id'])

    app, got, real_ids = bf.run_grader(rows)
    now = datetime.now(timezone.utc).isoformat()
    boxes = {}

    def box_of(lg, eid):
        if (lg, eid) not in boxes:
            p = bf.CACHE / f'espn_{lg}_{eid}.json'
            boxes[(lg, eid)] = json.loads(p.read_text()) if p.exists() else {}
        return boxes[(lg, eid)]

    new_rows, still_open = [], []
    for r in rows:
        src = bf.espn_source(r['league'], r['event_id'], app)
        common = dict(pick_log_id=r['id'], league=r['league'], game_date_pt=bf.pt_day(r), event_id=r['event_id'],
                      home=r['ev_home'], away=r['ev_away'], venue=r['venue'], market=r['market'], player=r['player'],
                      selection=r['selection'], line=r['line'])
        box = box_of(r['league'], r['event_id'])
        g = got.get(r['id'])
        alias = alias_by_key.get((r['league'], norm_name(r['player'] or '')))
        base = dict(common, home_score=r['ev_home_score'], away_score=r['ev_away_score'],
                    box_source=src.get('box_source'), box_sha256=src.get('box_sha256'), box_url=src.get('box_url'),
                    real_entry=r['id'] in real_ids)
        if g and g['result'] is not None:
            new_rows.append(dict(base, result=g['result'], actual=g['actual'], graded_at=g['graded_at'],
                                 score_source='master.db events (read-only) + ESPN final box',
                                 grader='models.iterate.grade_pick_rows (production, out-of-process, writes intercepted)',
                                 settlement='alias_regrade',
                                 alias=dict(pick_name=alias['pick_name'], box_name=alias['box_name'],
                                            espn_athlete_id=alias['espn_athlete_id']) if alias else None,
                                 exclude_from_hit_rate=False))
            continue
        # Not graded: decide void vs still open.
        if alias:
            still_open.append(dict(common, reason='alias_present_but_grader_returned_none'))
            continue
        if not r['ev_completed'] or not box:
            still_open.append(dict(common, reason='game_not_final_or_missing_box'))
            continue
        athletes = box_athletes(box)
        in_box = last_name_candidates(r['player'], athletes)
        exact = [a for a in athletes if norm_name(a['name']) in name_variants(r['player'])]
        if exact and not all(a['dnp'] for a in exact):
            still_open.append(dict(common, reason='player_in_box_but_ungraded'))
            continue
        if exact and all(a['dnp'] for a in exact):
            reason, ev = 'dnp', f"ESPN box lists {exact[0]['name']} didNotPlay" + (f" ({exact[0]['reason']})" if exact[0]['reason'] else '')
        else:
            inj = [e for e in injury_entries(box)
                   if norm_name(e['name']) in name_variants(r['player']) or norm_name(e['full']) in name_variants(r['player'])]
            if inj:
                reason = 'injured'
                ev = f"not in ESPN final box; ESPN injury list: {inj[0]['name']} {inj[0]['status']} ({inj[0]['team']}, {inj[0]['date']})"
            elif in_box:
                still_open.append(dict(common, reason='possible_name_variant_unresolved:' + ','.join(a['name'] for a in in_box)))
                continue
            else:
                reason, ev = 'scratch', 'not in ESPN final box score and not on ESPN injury list (healthy scratch / not dressed)'
        new_rows.append(dict(base, result='void', actual=None, graded_at=now,
                             score_source='master.db events (read-only) + ESPN final box',
                             grader='Issues Bot sidecar void (Grok Bot decision Dec 9 2026: players who did not play)',
                             settlement='void_did_not_play', void_reason=reason, void_evidence=ev,
                             exclude_from_hit_rate=True))

    tmp = SIDECAR.with_suffix('.tmp')
    with tmp.open('w') as f:
        for l in sidecar_lines:
            if l.strip():
                f.write(l + '\n')
        for x in new_rows:
            f.write(json.dumps(x, default=str) + '\n')
    tmp.replace(SIDECAR)
    with AUDIT.open('w') as f:
        for x in still_open:
            f.write(json.dumps(x, default=str) + '\n')
    alias_rows = [x for x in new_rows if x['settlement'] == 'alias_regrade']
    void_rows = [x for x in new_rows if x['settlement'] == 'void_did_not_play']
    print(json.dumps(dict(open_input=len(open_rows), still_pending_in_master=len(rows),
                          alias_regraded=len(alias_rows),
                          alias_results=dict(Counter(x['result'] for x in alias_rows)),
                          alias_by_player={f"{k[0]} -> {k[1]}": v for k, v in Counter((x['alias']['pick_name'], x['alias']['box_name']) for x in alias_rows if x['alias']).items()},
                          alias_by_player_result={f"{a}|{b}|{res}": v for (a, b, res), v in Counter((x['alias']['pick_name'], x['alias']['box_name'], x['result']) for x in alias_rows if x['alias']).items()},
                          voided=len(void_rows), void_by_reason=dict(Counter(x['void_reason'] for x in void_rows)),
                          void_by_league_reason={f'{k[0]}|{k[1]}': v for k, v in Counter((x['league'], x['void_reason']) for x in void_rows).items()},
                          still_open=len(still_open), still_open_reasons=dict(Counter(x['reason'] for x in still_open)),
                          sidecar_total=len(sidecar) + len(new_rows)), indent=1))


if __name__ == '__main__':
    main()
