# Nov 12, 2026 post-mortem: real Kalshi tickets + Dabble 16
Snapshot: about 6:56 PM PT, Nov 12. This was a read-only review: I placed no orders, changed no receipts and restarted no services. Leg results come from Kalshi's public market endpoint (`legs_graded.json`, `collect.py`). Live and final scores come from ESPN. Analysis: `analyze.py`, `stats.py`.

## Bottom line
- **All 3 real tickets are dead.** Kalshi has already finalized all three combo markets as `result=no`. That makes the real Kalshi record 0 for 17 over Nov 10–12, about $15.70 staked.
- **The leg probabilities were not badly off on average.** Pooled over the Nov 10–12 real legs (144 unique, settled), legs hit 75.7% (±7.0). The model said 77.8% and the Kalshi ask said 76.9%, so the model is about 2 points too confident, which is inside the noise. Tonight was a bad night: on games that are already final, 12 of 20 legs hit (60%) against 70.8% claimed.
- **The main problem is how the tickets are built.** At 0.1–0.8% joint chances, losing is the expected result. Even by our own model, the 17 tickets should produce 0.35 wins in total, so **P(0 wins) = 70%**. On market prices it is 0.12 expected wins and **P(0) = 88%** (the 11 tickets with a market joint). Losing all 17 is the most likely outcome, not a surprise.
- **The tickets were -EV at the price we filled.** EV per $1 at market joint × fill multiple was T100 0.85, T250 0.81 and T500 0.61. We gave away 15–39¢ per dollar before any model error. The 500x fill came in at only 65.5% of the posted odds.

## 1. Busted legs (✗ = settled by Kalshi or already locked by the ESPN score)
Probabilities are shown as model / Kalshi ask.

**T100** (17 legs, 102.75x, model joint 0.76%, about 4.2 misses expected): **4 busted** so far. 4 legs hit, 9 pending.
- ✗ DET@WSH game Under 232.5: 264+ (double OT). 72.0% / 75%
- ✗ MIN not to win by 3+ at TOR: MIN won 5–2. 78.2% / 73%
- ✗ MTL not to win by 2+ at BOS: MTL won 5–2. 73.1% / 75%
- ✗ Cade Cunningham under 30 points: he scored 47. 72.2% / 78%
- The TOR@PHI Under 236.5 survived: the final total was 235.

**T250** (16 legs, 212x, model 0.29%, about 4.9 misses expected): **5 busted.** 5 legs hit, 6 pending.
- ✗ TOR@PHI Under 232.5: 235. 68.6% / 70%
- ✗ Washington team total Under 110.5: 132+. 68.1% / 69%
- ✗ WPG@DAL Under 7.5 goals: 8 goals after 2 periods. 75.0% / 78%
- ✗ TB not to win by 2+: TB won 3–1. 70.1% / 70%
- ✗ NJ not to win by 2+: NJ won 5–2. 65.3% / 64%

**T500** (18 legs, 467x, model 0.14%, about 5.5 misses expected): **4 busted.** 3 legs hit, 11 pending, and PHX −11.5 and WPG −1.5 were both losing at snapshot.
- ✗ TOR@PHI Under 230.5: 235. 64.6% / 66%
- ✗ Detroit team total Under 120.5: 132+. 61.7% / 67%
- ✗ NJ not to win by 3+: NJ won by 3. 76.6% / 77%
- ✗ MIN not to win by 2+: MIN won by 3. 69.0% / 61% (model 8 points over the market)

**Shared busts.** No identical leg was reused, but every ticket had a leg on all 14 games, so the three tickets were really one bet on the same 14 game scripts:
- DET@WSH (double-OT shootout) busted all 3 tickets.
- TOR@PHI 235 busted T250 and T500.
- MIN 5–2 busted T100 and T500.
- NJ 5–2 busted T250 and T500.
- These 4 games account for 11 of the 13 busts.

## 2. Dabble 16 (Blaine placed it himself): dead with 3 misses
- **Misses:** Spence Less 0.5 points (1 assist), Protas Less 0.5 points (1 assist), Forsling Less 0.5 points (1 goal).
- **Hits:** Q. Hughes More 0.5 points, Texier Less 0.5, Hedman Less 0.5, Walter Less 2.5 threes (1), Robertson More 0.5 points, Scheifele More 1.5 shots on goal (2).
- **Pending:**
  - Bedard Less 1.5: 1 point after 2 periods.
  - LaMelo Less 4.5 rebounds: 3 rebounds in the 4th quarter of a blowout.
  - Okonkwo Less 4.5 receptions: 2 in the 3rd quarter.
  - G. Allen Less 3.5 rebounds: 1.
  - McBain Less 0.5: 0.
  - Panarin and Holmstrom have not started.
- The NHL "Less 0.5 points" legs went 2 for 5 against about 68% market.
- The all-16 hit chance at market prices was 0.10%.

## 3. Root causes, ranked by evidence
1. **Structure and variance (the main cause).** With ~17-leg tickets at 70–75% per leg, the expected outcome is 4–5 misses per ticket, and that is exactly what happened (4, 5, 4). Leg count and multiple set the win rate. A 100–500x ticket wins 0.1–1% of the time no matter how good the legs are. Over 17 tickets, P(0 wins) was 70% even by our own model.
2. **Cross-ticket correlation.** Three tickets on the same 14 games give about one shot, not three. A single shootout (DET@WSH) killed every ticket. Same pattern as Nov 10, when the 3 evening tickets shared 3 busting legs.
3. **Forced low-probability legs to reach the multiple.** T250 and T500 averaged about 69.5% per leg. Pooled Nov 10–12, legs priced below 70% hit **47.6% (n=21)** against 64.7% claimed and 62.8% ask, the worst bucket. Legs at 70–80% hit 81.2% (n=69) against 75.7% claimed, which is fine.
4. **Fill haircut.** The 500x was filled at 65.5% of posted odds, the 250x at 87% and the 100x at 91%. That alone turns a fair ticket into -13% to -35% EV, and it gets worse as the multiple rises.
5. **Model overconfidence (minor overall).** The model is about 2 points over the observed hit rate pooled, 15 points over on sub-70% legs, and the known 10+ point model-over-market legs pooled hit 1 for 4. The model has never beaten the Kalshi mid out of sample on these legs (prior panels: market log-loss better every date).
6. **Late injury (LeBron Out): not a cause tonight.** His absence should have helped the PHI unders, and the game still went 235. Placing at 8:30 AM, 7.5–10.5 hours before tip, still meant no confirmed NHL goalies or late scratches. That is a hygiene risk, not tonight's killer.

## 4. Changes, ranked
1. **Stop using 100–500x for real money, or treat it as a lottery budget.** No model can make a 0.2% joint into a likely win, and at the fill prices these were -15% to -39% EV. If Blaine wants real tickets, target **3–10x with 4–8 legs** (win chance about 10–30%). Fill haircuts are much smaller there, and results show up often enough to learn from.
2. **Keep game exposure disjoint across same-night tickets.** Allow at most one leg per game across all tickets, not just per ticket. Placing fewer tickets is fine. Tonight this would have stopped one game from killing all 3.
3. **Set a leg floor of 75% for both model and market, and cap legs to fit.** If the target multiple needs legs below 70% (where we hit 48%), place the smaller multiple. This needs Blaine's OK, because his standing rule says to place the best fair fallback at the target.
4. **Formally adopt the 10+ point gap drop (pooled 1 for 4 tonight + 69% vs 84% on the frozen panels), and price every leg at the market, not the model.** The model adds no held-out information over the Kalshi mid.
5. **Place late:** after NHL morning skate and NBA injury reports (about T-90 min), with an automatic injury and lineup recheck that drops affected legs.
6. **Be honest about edge:** auto-betting stays paused, and real tickets stay entertainment-sized until a paper strategy beats the market price out of sample over a pre-registered sample (e.g. 200+ legs, CI excluding zero).
