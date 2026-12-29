#!/usr/bin/env python3
"""Independent checks against raw captures and local commit timestamps."""
from datetime import timedelta
import json
import subprocess

import bridge as b
from analyze import dump


def body(rec):
    if not rec['body_path']:
        return None
    return json.loads((b.HERE/rec['body_path']).read_text())


def main():
    b.verify()
    cohort=b.load('cohort.json')
    entries=b.load('entry.json')
    follows={r['slot_id']:r for r in b.load('follow.json')}
    targets=[]
    book_checks=0
    prior_checks=0
    late_responses=0
    no_book_responses=0
    issuer=b.make_forecaster()
    for row in entries:
        if not row['ticker']:
            continue
        assert row['book']==b.parse_book(body(row['book_receipt']))
        assert row['reasons']==b.complete_reasons(row)
        book_checks+=1
        other=issuer(row['fixture'],row['semantics'])
        if other:
            assert abs(other['yes_p']-row['forecast']['yes_p'])<1e-12
            prior_checks+=1
        target=b.stamp(row['book_receipt']['received_at'])+timedelta(seconds=300)
        assert target==b.stamp(row['follow_target'])
        targets.append(target)
        follow=follows[row['slot_id']]
        if follow.get('book_receipt'):
            assert follow['book']==b.parse_book(body(follow['book_receipt']))
            assert b.stamp(follow['book_receipt']['request_start'])>=target
            late_responses+=b.stamp(follow['book_receipt']['received_at'])>target+timedelta(seconds=120)
            no_book_responses+=follow['book_receipt']['body_path'] is None
    entry_commit=subprocess.check_output(['git','log','-1','--format=%H','--',str(b.HERE/'entry_lock.json')],text=True).strip()
    register_commit=subprocess.check_output(['git','log','-1','--format=%H','--',str(b.HERE/'PROMPT.md')],text=True).strip()
    def at(commit):
        return b.stamp(subprocess.check_output(['git','show','-s','--format=%cI',commit],text=True).strip())
    first_request=min(b.stamp(r['request_start']) for r in cohort['receipts'].values())
    assert at(register_commit)<=first_request
    assert at(entry_commit)<min(targets)
    receipt_clocks=[]
    for rec in (b.HERE/'raw').rglob('*.receipt.json'):
        r=json.loads(rec.read_text())
        assert r['method']=='GET'
        assert b.stamp(r['received_at'])>=b.stamp(r['request_start'])
        offset=r.get('server_clock_minus_receipt_seconds')
        if offset is not None:
            receipt_clocks.append(offset)
    result=dict(registration_commit=register_commit,registration_committed_at=at(register_commit).isoformat(),
        entry_commit=entry_commit,entry_committed_at=at(entry_commit).isoformat(),
        first_schedule_request=first_request.isoformat(),earliest_future_target=min(targets).isoformat(),
        raw_entry_books_reconstructed=book_checks,prior_only_forecasts_reproduced=prior_checks,
        max_absolute_server_clock_offset_seconds=max(map(abs,receipt_clocks),default=None),
        original_locks_unchanged=True,request_methods_only_GET=True,
        late_follow_book_responses=late_responses,missing_follow_book_responses=no_book_responses,
        claim='Prospective five-minute acquisition readout; no financial settlement test was performed.')
    dump('verification.json',result)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
