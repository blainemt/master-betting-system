"""Outcome accounting for a future authorized, preregistered NCAAB look.

Pure in-memory helper. No data access, gate, ledger registration, source
verification, quote selection, or score calculation. Call only after an
independent operator verifies all seals and gates and registers the look.
"""


def classify_selected(selected, settlements):
    """Classify previously selected contracts, never replace excluded choices.

    Each selected row needs game_id, family, ticker and side. Settlements map
    (game_id, ticker) to a record with status and evidence. Binary settlement
    requires integer yes_outcome 0 or 1; void and push do not. Missing,
    unclassified, duplicate, extra or contradictory records stop the process.
    Evidence is a nonempty source reference, not proof of its authenticity.
    """
    keys = []
    for row in selected:
        if not all(isinstance(row.get(k), str) and row[k].strip()
                   for k in ('game_id', 'family', 'ticker', 'side')):
            raise ValueError('missing selection identity')
        if row['side'] not in ('YES', 'NO'):
            raise ValueError('invalid side')
        keys.append((row['game_id'], row['ticker']))
    if len(keys) != len(set(keys)):
        raise ValueError('duplicate selection')
    if not isinstance(settlements, dict) or set(settlements) != set(keys):
        raise ValueError('missing or unexpected settlement records')
    graded, excluded = [], []
    for row, key in zip(selected, keys):
        record = settlements[key]
        if not isinstance(record, dict) or not isinstance(record.get('evidence'), str) or not record['evidence'].strip():
            raise ValueError('missing settlement evidence')
        status = record.get('status')
        value = record.get('yes_outcome')
        if status == 'binary':
            if type(value) is not int or value not in (0, 1):
                raise ValueError('binary settlement requires integer YES result')
            graded.append({**row, 'outcome': value if row['side'] == 'YES' else 1 - value,
                           'settlement_evidence': record['evidence']})
        elif status in ('void', 'push'):
            if value is not None:
                raise ValueError('nonbinary settlement has a result')
            excluded.append({'game_id': row['game_id'], 'family': row['family'],
                             'ticker': row['ticker'], 'side': row['side'],
                             'reason': status, 'evidence': record['evidence']})
        else:
            raise ValueError('settlement not terminal or not classified')
    return {'graded': graded, 'excluded': excluded,
            'counts': {'selected': len(selected), 'binary': len(graded),
                       'void': sum(x['reason'] == 'void' for x in excluded),
                       'push': sum(x['reason'] == 'push' for x in excluded)}}
