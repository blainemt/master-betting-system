# Prereg addendum — Sweep 8b: H11 prop FLB re-scored at tip − 30 min (POST-HOC addendum, dated)

**Frozen:** Wednesday, December 2, 2026, ~5:55 AM PT, after sweep 8's 11 AM ET results (16 NBA games) were seen. This is labeled post-hoc for the snapshot change only. Everything else follows `prereg_2026-12-02_sweep8_H11_prop_flb.md` unchanged: buckets, sides, fee, bootstrap, bars and scalar exclusion.

- **Tip times:** the public ESPN scoreboard API (site.api.espn.com, NBA and NHL, each date Nov 14 – Dec 2 2026), matched to the Kalshi event-ticker date and team codes. Unmatched games are dropped and counted.
- **Snapshot:** the last quote with fetched_at ≤ tip − 30 min and ≥ tip − 6 h. A market with no quote in that window is dropped.
- **Clean set (primary):** games NOT among the 16 games scored in sweep 8. The full set is also reported, labeled.
- Same confirmation bar as before. Because the cells were already seen at 11 AM, a cell passes only if it also passes on the clean set.
