#!/usr/bin/env python3
"""Outcome-blind, aggregate-only check of two pregame CBB selection files."""
import csv, datetime as dt, hashlib, json, subprocess
from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
F = ROOT / 'research/model_continuous/freeze_2026-12-01'
C = ROOT / 'research/codex_buckwild_2026-11-17/round_223'
OUT = Path(__file__).with_name('overlap.json')
PT, ET = ZoneInfo('America/Los_Angeles'), ZoneInfo('America/New_York')
sha = lambda data: hashlib.sha256(data).hexdigest()
def timestamp(s):
    x = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
    if x.tzinfo is None: raise ValueError('naive timestamp')
    return x

def main():
    seal_bytes = (F/'FREEZE.sha256').read_bytes()
    committed = subprocess.check_output(['git','show','669514fd086de6d44d9272661e976e8da73f172b:research/model_continuous/freeze_2026-12-01/FREEZE.sha256'], cwd=ROOT)
    if seal_bytes != committed: raise ValueError('freeze seal differs from committed bytes')
    entries = dict(line.split('  ',1)[::-1] for line in seal_bytes.decode().splitlines())
    for name in ('freeze.csv','FREEZE.md'):
        p = F/name
        if sha(p.read_bytes()) != entries[str(p.relative_to(ROOT))]: raise ValueError('freeze SHA mismatch: '+name)
    rows = list(csv.DictReader((F/'freeze.csv').open(newline='', encoding='utf-8')))
    rows = [r for r in rows if r['status']=='INCLUDED' and r['sport']=='NCAAB']
    fm = {}
    for r in rows:
        gid = r['game_id']
        if not gid.isdigit() or gid in fm: raise ValueError('invalid/duplicate freeze identity')
        fm[gid] = timestamp(r['tip_pt'])
    target = dt.date(2026,12,1)
    cpath = C/'2026-12-01.cohort.json'
    raw = cpath.read_bytes(); cohort=json.loads(raw)
    if cohort['target_date']!=str(target) or cohort['pilot'] is not False or cohort['errors'] or cohort['verdict']!='NEEDS_FORWARD_DATA': raise ValueError('cohort incomplete')
    receipt=(C/'2026-12-01.receipt.json.gz').read_bytes()
    if sha(receipt)!=cohort['receipt_sha256']: raise ValueError('receipt binding mismatch')
    cm={}
    for r in cohort['selected']:
        gid=r['schedule_id']
        if not isinstance(gid,str) or not gid.isdigit() or gid in cm: raise ValueError('invalid/duplicate capture identity')
        start=timestamp(r['scheduled_start'])
        if start.astimezone(ET).date()!=target: raise ValueError('capture date mismatch')
        cm[gid]=start
    if cohort['counts']['selected_pairs']!=len(cm): raise ValueError('selection count mismatch')
    common=set(fm)&set(cm)
    discrepant=sum(fm[g] != cm[g] for g in common)
    dates=Counter(str(t.astimezone(ET).date()) for t in fm.values())
    # On Dec 2 the selector only captures a game at least 95 min after the
    # final response, itself no earlier than 05:30 PT. Before 07:05 is excluded.
    target2=dt.date(2026,12,2)
    cutoff=dt.datetime(2026,12,2,7,5,tzinfo=PT)
    future_possible=sum(t.astimezone(ET).date()==target2 and t>=cutoff for t in fm.values())
    unexpected=sum(t.astimezone(ET).date() not in (target,target2) for t in fm.values())
    verdict='COLLISION' if common else ('UNKNOWN' if future_possible or unexpected or discrepant else 'NO_ID_COLLISION_IN_SCOPED_CAPTURE')
    result={'scope':'INCLUDED NCAAB frozen game IDs vs R223 Dec 1 selected schedule IDs; pregame fields only',
        'frozen_cbb_games':len(fm),'r223_selected_games':len(cm),'shared_ids':len(common),
        'matched_start_discrepancies':discrepant,'freeze_start_et_date_counts':dict(sorted(dates.items())),
        'dec2_et_games_not_time_excluded_from_future_r223_capture':future_possible,
        'other_et_date_games':unexpected,'scope_result':verdict,
        'freeze_csv_sha256':sha((F/'freeze.csv').read_bytes()),'freeze_seal_sha256':sha(seal_bytes),
        'r223_cohort_sha256':sha(raw),'r223_compressed_receipt_sha256':sha(receipt),
        'limitations':['No outcomes or scored-row memberships read','matching IDs do not show that a selected outcome was disclosed','no independent clock, team identity, altered schedule, or pregame cohort custody audit','other ET dates and wider studies need their own checks']}
    OUT.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2,sort_keys=True))
if __name__=='__main__': main()
