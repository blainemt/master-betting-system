from pathlib import Path
J=Path('/workspace/master-betting/research/agent37_fleet/jobs')
s=(J/'afl17_stage_sports.py').read_text().splitlines(True)
def part(a,b):return ''.join(s[a-1:b])
# Reuse exact AFL-17 functions. Only the input loader is replaced.
head=part(1,24)
body=part(25,80)+part(144,180)+part(208,229)+part(452,457)+part(579,592)
body+="K3=['sport','gid','market']\n"
body+=part(689,900)
# Add exploratory independent selections for each soft book without changing primary selections.
old="   if not selected:continue\n   P=pd.concat(selected,ignore_index=True)"
assert old in body
new="""   for book_one in SOFT_EXT:
    bm=(Z.book==book_one).to_numpy(bool)
    if book_one=='caesars':bm|=(Z.book=='williamhill_us').to_numpy(bool)
    if book_one=='williamhill_us':bm|=(Z.book=='caesars').to_numpy(bool)
    select(Z[bm&(Z.edge.to_numpy()>=.03-1e-12)&(Z.line_lag.to_numpy()>=1-1e-8)&~Z.anomaly.to_numpy(bool)],f'all_pregame|book_{book_one}|clean')
   if not selected:continue
   P=pd.concat(selected,ignore_index=True)"""
body=body.replace(old,new)
# AFL-17 may receive empty peer pivots; preserve original otherwise.
(J/'afl18_frozen.py').write_text(head+body)
print('written',len((head+body).splitlines()))
