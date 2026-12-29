"""Exp 217 C descriptive (not a test, written after retro): CBB totals over vs under excluding Dec 8 on LG; H20 overlap counts on TR."""
import sys, os, json; H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import exp217_lib as L, exp217_retro as R
lg = L.lg_unique(L.lg_latest()); lg = lg[lg.ask.notna() & (lg.sport == 'cbb') & (lg.fam == 'total')]
out = {}
for lab, d in (('LG_cbb_totals_exDec8', lg[lg.legdate < '2026-12-08']), ('LG_cbb_totals_Dec8', lg[lg.legdate == '2026-12-08'])):
    if len(d): out[lab] = R.contrast(d, (d.side == 'no').values, (d.side == 'yes').values, lab + ' under(NO) minus over(YES), all rungs')
tr = L.tracker('2026-12-03', '2026-12-07'); c = tr[(tr.sport == 'ncaab')]
h = c[c.ask >= 0.90]; out['TR_cbb_ask_ge_90_dec3_7'] = dict(L.idea56(h), e_pp=round(100 * float((h.y - h.ask - L.fee(h.ask)).mean()), 2), note='overlaps Market Scout H20a universe; their number is theirs')
ov = c[(c.fam == 'total') & (c.side == 'yes') & (c.ask >= 0.75)]; out['TR_cbb_overs_ask_ge_75_dec3_7'] = dict(L.idea56(ov), e_pp=round(100 * float((ov.y - ov.ask - L.fee(ov.ask)).mean()), 2), e_CI95=R.gb_mean(ov) if hasattr(R, 'gb_mean') else None)
json.dump(out, open(os.path.join(H, 'exp217_desc_overunder.json'), 'w'), indent=1, default=float); print(json.dumps(out, default=float, indent=0))
