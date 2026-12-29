# CLA-071 — Cross-Sport Micro-Process Shadow Wiring & Forward Evaluation (Protected Floors, Vetoes, Dabble)

**Author:** Claude (Chief Quant & Pre-Live Auditor) · **Date:** Sat Dec 26 2026 (PT) · **Status:** research and spec only. No production file was edited, no database was opened, nothing was placed, committed or pushed. All code below is proposed text.

## Executive summary

1. **Ship the micro-process catalog as a logged shadow layer only. On the data available today, no tested feature improves leg accuracy.** A walk-forward test on 10,474 out-of-sample Kalshi NBA legs (12 slate dates, Dec 8–25) and 1,282 Kalshi NHL points legs (9 dates) found that none of the as-of micro-process features lowered log loss or Brier score against the recalibrated baseline with any confidence; three made it worse with intervals excluding zero (§8).
2. **The baseline is close to calibrated in the 90%+ band but sits under the ask.** 90%+ YES floors hit 92.4% (706 legs) against a mean model probability of 92.7% and a mean ask of 93.1%. 90%+ NO ceilings hit 93.5% (2,061 legs) against 93.8% and 94.2%. Upper-tail miss rate is 6.5%.
3. **One veto signal points the right way out of sample, and it is suggestive only: minutes volatility on NO ceilings.** Ceiling legs flagged by last-10 minutes SD hit 91.3% against 94.1% unflagged (−2.8pp), with the same sign in both halves of the test period and in all four markets. The bootstrap interval is −7.1 to −0.2; the more conservative jackknife interval is −6.7 to +1.2, which includes zero. The matching foul-rate and minutes flags on YES floors pointed the wrong way, so they are rejected in this form.
4. **Dabble More/Less: the sample is too small to judge any feature.** 294 out-of-sample delivered legs hit 62.9% against a model 63.6% and a Dabble no-vig 63.2%. Feature cells hold 1–34 legs.
5. **Code paths are located and the wiring is three small hooks** (§3, §6): the gate's ticket validator, the placer after Protected Picks are applied, and the Dabble optimizer's 16-leg constraint. The hooks write warnings and metrics only and cannot block.
6. **The paid feeds cannot be backtested yet.** They are one snapshot captured Dec 26 at 9:25 AM PT, so they are eligible only for games starting after that time. §4 defines daily snapshots, eligibility, freshness and fallbacks.
7. **Scraper gaps, ranked:** NHL pregame PP1 changes first (cheap, news-type signal, half of Dabble legs are NHL), then NCAAB charted transition, NFL directional throws, and NBA exact self-created share last (§9).
8. **Invariants kept throughout:** Protected Picks stay on for every Kalshi parlay, Dabble slips stay at exactly 16 legs, and a capped ceiling rung is replaced by a different player, never by a tighter rung.

Decision for the owner: approve the shadow hooks in §6 as written (no blocking mode exists in the diff). Promotion needs about 20–40 fresh NBA slate dates for ceiling flags and far longer for floors alone (§10).

---

## 1. Scope, labels and limits

Labels: **[V]** verified by reading the file in this session, **[M]** measured by the script in §8, **[H]** hypothesis or judgement, **[U]** not verified.

- This brief owns the shared delivery and evaluation layer. Sport-specific feature tests belong to CLA-066 to CLA-070. None of those five reports was on disk when this was written; only their script folders existed. I reused two of their extracts as inputs and did not re-do their analyses.
- General paid-feed fusion (crosswalk layers, shrinkage hierarchy, mean and variance channels) is in CLA-010 and is not repeated. §4 covers only the snapshot schedule, eligibility and what the shadow store needs from it.
- Line numbers refer to HEAD `39bd3991c` as read between 3:40 and 3:50 PM PT on Dec 26: `research/live_snipe/preplacement_gate.py` (3,975 lines) and `scripts/place_combo.py` (2,439 lines). `git status` showed both files unmodified at that time, and BP-87 is committed at `c1f2c529b`. Other agents edit these files during the day; re-check before applying a diff.
- Not run: NFL, NCAAB and MLB legs through the harness. `CLA-066_scripts/legs.jsonl` (NFL) holds ladder legs without a logged baseline probability, so it cannot go through the harness as it is. I found no graded NCAAB or MLB leg panel with logged pregame probabilities in this session.
- One shell command (`sort -t: -k3`) was refused by the session's permission rules; it was only a convenience listing and nothing depends on it.

---

## 2. What exists today [V]

| Item | Fact | Source |
|---|---|---|
| Catalog | 44 features: 10 in the paid feed, 30 free public, 4 scraper-only | `research/discovery/niche_micro_stats_catalog.md:11-18` |
| Paid snapshot | One capture, 2026-12-26 09:25:38 PT, 25 files, five sources, SHA-256 per file, `append_only: true` | `data/_guardian_paid_feeds/manifest_2026-12-26.json:2-5` |
| Paid layout | `data/_guardian_paid_feeds/<source>/<YYYY-MM-DD>/` with one dated folder per source | directory listing |
| Validator | Read-only checker; exit 0 valid, 1 invalid, 2 missing; sources tuple and root path | `research/matchup_features/cos100_paid_feeds/validate_paid_snapshots.py:2-4, 11-12`; `validate_partition` at `:163`, `compare_baseline` at `:326` |
| Free probes | MoneyPuck, Savant, nflverse and NBA Stats probes (not full collectors) | `research/freebuff_runs/ext007_free_sources_pipeline.py:45, 102, 145, 158` |
| Catalog rules | Pregame only, keep numerator and denominator, missing stays missing, shadow first | `niche_micro_stats_catalog.md:104-111` |

---

## 3. Code paths that score floors, apply vetoes and build Dabble slips [V]

### 3.1 Protected YES floors (90%+)

| Step | What the code does | File and line |
|---|---|---|
| Protected default | `PROTECTED_PICKS_YES_DEFAULT = True`; YES legs move to their `*PROT` market when one is supplied | `scripts/place_combo.py:1096`, `apply_protected_picks_default` at `:1137-1172` |
| Applied in the placer | Called on every ticket before validation | `scripts/place_combo.py:1669-1670` |
| Off switch | CLI flag `--no-protected-picks-default` exists | `scripts/place_combo.py:2412-2413`, `:2432` |
| Strategy default | `DEFAULT_STRATEGY_MODE = "protected_yes_star_floor"` | `preplacement_gate.py:3503` |
| Leg class | 0 = `*PROT` YES, 1 = other YES, 2 = NO | `preplacement_gate.py:3927-3935` |
| **Leg score** | Within a class, sort by `p_cal`, else `model_p` (`_bp87_leg_prob`) | `preplacement_gate.py:3920-3924`, ranking at `:3938-3963` |
| Selection | First `n_legs` of that ranking; it does not gate legs | `preplacement_gate.py:3966-3975` |
| 90% tier | A leg with side ask ≥ 0.90 must satisfy the 0.90 out-of-sample tier; with no ask, a 0.90 claim from `model_p` or `p_cal` | `preplacement_gate.py:952-979` |
| PROT detection | Series ends in `PROT`, ticker contains it, or the leg flag is set | `preplacement_gate.py:939-950` |
| Probability source | `enrich_cal_p` fills calibrated probability and marks protected legs | `scripts/place_combo.py:1221-1236` |

So "scoring a 90%+ protected floor" is, in code, the pair (`p_cal` or `model_p`, side ask ≥ 0.90) on a class-0 leg. There is no separate floor model in the gate; the probability comes from the sport engine upstream. The shadow layer therefore attaches to the leg record, not to an engine.

### 3.2 Blow-up vetoes

| Veto | File and line |
|---|---|
| Entry point `validate_pregame_ticket` | `preplacement_gate.py:2017`; called from the placer as `_ppg_pregame` at `scripts/place_combo.py:1849` (import on `:78`) |
| BP-87 stage call (extreme-tail NO, slate-wide NO reuse, cross-ticket contradiction) | `preplacement_gate.py:2355-2383` |
| Extreme-tail NBA rebounds and points NO: rung ≥ 16 or 35, ask and model ≥ 0.92 | constants `:3515-3517`, `validate_bp87_extreme_tail_no` at `:3804-3839` |
| NO leg on at most one ticket per slate | `:3505`, `validate_no_leg_slate_reuse` at `:3721` |
| Cross-ticket contradiction | `validate_cross_ticket_contradictions` at `:3871-3917` |
| BP-59 threes NO veto and MODEL_CAP fallback | `:159`, `:303`, `:367-369` |
| Unmodeled PROT YES filler refused | `is_prot_yes_filler` at `:379` |
| Late news and goalie confirmation (BP-85) | `validate_late_news_gate` at `:3370` |
| Warnings never change `allowed` | `GateResult.warn` at `:177` |

The six-flag blow-up veto proposed in CLA-053 (`research/live_snipe/blowup_veto.py`) is not in the tree; `research/live_snipe/` has no such file [V by listing].

### 3.3 Dabble 16-leg slips

There is no shared builder module. Each slate copies a folder under `research/dabble_tracking/builders/`; the newest is `2026-12-17_dabble/` [V].

| Step | File and line |
|---|---|
| Optimizer `solve(..., n=16, ...)`; leg-count constraint `add(list(range(N)),n,n)`; returns the picked legs | `research/dabble_tracking/builders/2026-12-17_dabble/opt_1217.py:12`, `:18`, `:37` |
| Weighted variant `solve_w`; **exactly-16 constraint** `add(list(range(N)),16,16)`; returns the picked legs | `opt_1217.py:50`, `:57`, `:72` |
| One leg per player, one per team and stat; leg-type cap; NBA unders at most 2 per game | `opt_1217.py:19-30`, `:58-68` |
| Side cap (at most 10 More and 10 Less) | `opt_1217.py:64` |
| Candidate score: `p_est` (log), optionally plus log multiplier; candidates come from `elig_all.json` | `opt_1217.py:8`, `:33-34`, `:70` |
| Greedy pre-selection stops at 16 | `select_new.py:131` |
| Distinct-player check (fewer than 16 players fails) | `final_1217.py:36`; `build_live_pm.py:178` |
| Live rebuild repeats the 16 constraint | `build_live_pm.py:108` |
| Slip record `size=16, mode='hedge'` and selection method text | `final_1217.py:96-101` |

I read `opt_1217.py` lines 1–80 directly. The other files in the table (`select_new.py`, `final_1217.py`, `build_live_pm.py`) were read by search only. Note that `solve` takes the leg count as a parameter while `solve_w` hard-codes 16; §6.4 pins both.

---

## 4. Shared point-in-time shadow feature store

### 4.1 Layout

```
research/micro_process/                      (new; research tree, not production)
  store/
    raw_index/<source>/<YYYY-MM-DD>.json     pointer + sha256 to the Guardian snapshot (never a copy of paid data)
    asof/<sport>/<YYYY-MM-DD>.parquet        one row per (entity_id, feature_id), built before the slate
    xwalk/player.csv, team.csv               ID crosswalk with validity dates
  shadow/<YYYY-MM-DD>.jsonl                  one row per candidate leg per decision time (§5)
  graded/<YYYY-MM-DD>.jsonl                  shadow rows with outcomes
  eval/<YYYY-MM-DD>.json                     harness output (§7)
```

The store reads Guardian snapshots in place and records path plus hash. It never writes under `data/`.

### 4.2 Daily snapshot of the five paid feeds

| Rule | Specification |
|---|---|
| Schedule | One capture per day per source, target 09:00–09:30 PT (today's capture was 09:25 PT). A second capture at 14:30 PT on days with NBA or NHL slates is optional and stored as a separate dated-and-timed manifest. |
| Storage | Unchanged Guardian layout `<source>/<YYYY-MM-DD>/`, append-only, with `manifest_<date>.json` holding `captured_at_utc`, file bytes, rows and SHA-256. |
| Validation | Run `validate_paid_snapshots.py` after each capture. Exit 1 or 2 marks the source `invalid` for that day; the store falls back per §4.4. |
| **Eligibility** | A snapshot with capture time `c` may feed a decision at time `t` only if `c ≤ t`. For backtests, it may feed only games whose scheduled start is after `c`. The Dec 26 snapshot is therefore eligible from the Dec 26 evening slate onward and for nothing earlier. |
| Filter settings | Record export settings in the manifest (the catalog notes the CTG garbage-time filter is not recorded, `niche_micro_stats_catalog.md:64`). Until recorded, label CTG fields `filter_unknown`. |
| Differencing | From the second snapshot on, per-game increments are `snapshot(d) − snapshot(d−1)` for count columns (CLA-010 §2.5 has the method). Rate columns are not differenced. |

### 4.3 Free-source priority

Per feature, the first source in this order that is eligible and fresh wins. The chosen source is written on the leg.

1. **Paid snapshot**, when the catalog labels the feature "ALREADY IN PAID FEED" and the snapshot is eligible.
2. **Free game-level data, aggregated as-of** (strictly earlier games).
3. **Paid proxy** that measures something related, flagged `proxy`.
4. **Prior** (position or league mean as of that date), flagged `prior`. The model treats this as missing.

| Sport | Free order (first is preferred) | Local state |
|---|---|---|
| NFL | nflverse play-by-play + FTN charting, then PFR advanced stats, then NGS | Pullers exist for PBP and FTN; no NGS puller (`catalog:28`) |
| NBA | Local ESPN summaries with play-by-play, then NBA Stats tracking | NBA Stats probes timed out in the catalog audit (`catalog:29`); tracking is [U] |
| NHL | NHL play-by-play and shift charts, then MoneyPuck | Pullers exist (`catalog:30`) |
| NCAAB | Local `data/cbb/` box and participation files, ESPN summaries | Exists (`catalog:31`) |
| MLB | Statcast pitch level, MLB Stats API, Open-Meteo forecast | Most season data archived (`catalog:32`) |

### 4.4 Missing-data fallbacks

| Case | Action | Field written |
|---|---|---|
| No eligible snapshot for the source today | Use the newest earlier eligible snapshot if within the age cap, else go down the priority list | `fallback="older_snapshot"` or `"free"` |
| Player has fewer than the minimum sample | Feature is missing; shrunk value is still stored for display | `fresh=true, covered=false` |
| ID not matched or matched to two players | Feature is missing; never guess | `xwalk_method="none"` or `"ambiguous"` |
| Source invalid (validator exit 1) | Treat as absent | `source_status="invalid"` |
| Missing feature at scoring time | Shadow probability equals the recalibrated baseline (no adjustment) | `adj_logit=0, covered=false` |

Missing never becomes zero. The harness reports coverage next to every accuracy number.

### 4.5 Player and team ID mapping

`xwalk/player.csv` columns: `sport, canonical_id, name_norm, espn_id, nba_stats_id, nhl_id, gsis_id, pff_id, mlbam_id, kalshi_token, dabble_name, team, valid_from, valid_to, method, confidence`.

- `name_norm`: lower case, hyphens to spaces, letters only, generational suffixes removed (the function `norm` in `CLA-071_scripts/shadow_eval.py`).
- Match order: exact provider ID, then `name_norm + team + date within validity`, then manual. A `name_norm` shared by two active players in a sport is `ambiguous` until a manual row resolves it.
- Trades: a new row with `valid_from`; season-to-date paid rows stay attached to the player, team context to the team on the game date.
- Measured: with `name_norm` alone, 99% of out-of-sample Kalshi NBA legs received foul, drive and minutes features, and 91% received three-point location features, which also need 15 or more prior attempts [M].
- `xwalk/team.csv` maps Kalshi, ESPN, NHL, KenPom and Dabble team names. KenPom team names need a manual pass [U].

### 4.6 Freshness checks

| Source type | Fresh when | Otherwise |
|---|---|---|
| Paid daily (CTG, Basketball Index, Evolving-Hockey, KenPom) | Captured within 36 hours of the decision **and** after the team's most recent completed game | `stale`; fall back |
| Paid weekly (PFF) | Captured after the team's most recent completed game | `stale_vs_last_game`; fall back to nflverse |
| Free as-of aggregates | Newest included game is the entity's most recent completed game, or at most one game behind | `lagging`; keep, flag |
| News-type inputs (PP1 lines, officials, lineups) | Timestamp before the event start and within 6 hours of it | Missing |
| Any feature | `asof_max_game_ts < decision_ts < tip_ts` | Hard failure: row dropped and counted in `leak_rejects` |

### 4.7 Provenance shown on each leg

One line per leg, built from the shadow row, shown wherever the leg is listed:

```
MP: pf36 2.7 [free espn_pbp 21g thru 12-25, 19h] · usage 27.1 [paid ctg 12-26 09:25PT] · PP1 n/a [missing: no source] · shadow p 0.921 vs base 0.927 · flags: none
```

Each bracket holds source kind, source name, sample size and age. A leg with any `stale`, `proxy` or `prior` input shows that word in the bracket.

### 4.8 Feature record and formulas

Every feature is stored as counts first:

```
value_raw    = num / den                                  (den > 0, else missing)
value_shrunk = (num + k * prior_rate) / (den + k)         prior_rate = league or position rate using games before the date
z            = clip((value - mean_train) / sd_train, -3, 3)   mean and sd from training dates only
```

Formulas used in the §8 backtest (NBA, from ESPN play-by-play box extracts; all sums over the player's games dated strictly before the leg date; minimum 5 games and 60 minutes):

| Feature | Catalog ID | Formula |
|---|---|---|
| `pf36` | NBA-09 | `36 * Σ fouls / Σ minutes` |
| `early_foul` | NBA-09 | `(Σ 1[2+ fouls in Q1 or 3+ by half] + 10 * league_rate) / (games + 10)` |
| `drv36` | NBA-06 | `36 * Σ drives / Σ minutes` |
| `rim36` | NBA-06 | `36 * Σ rim attempts / Σ minutes` |
| `uast_share` | NBA-07 fallback proxy | `(Σ unassisted makes + 20 * league_rate) / (Σ makes + 20)` |
| `c3_share` | NBA-05 player side | `Σ corner 3PA / Σ 3PA`, needs 15+ attempts |
| `pu3_share` | NBA-08 proxy | `Σ pull-up 3PA / Σ 3PA`, needs 15+ attempts |
| `oreb_share` | NBA-01/02 proxy | `Σ offensive rebounds / Σ rebounds`, needs 20+ rebounds |
| `min_sd10` | blow-up (CLA-053) | sample SD of minutes over the last 10 games |
| `att_pg` (NHL) | NHL-01 | `Σ (shots + missed + blocked) / games`, needs 8+ games |
| `sog_conv` (NHL) | NHL-01 | `Σ shots / Σ (shots + missed + blocked)`, needs 25+ attempts |
| `blk_share` (NHL) | NHL-02 player side | `Σ blocked / Σ attempts` |
| `ppp_pg` (NHL) | NHL-04 proxy | `Σ ppp / games` (the extract's power-play field, meaning inferred) |
| `pd_pg` (NHL) | NHL-06 | `Σ pd / games` (penalties drawn, meaning inferred) |

The NHL fields come from CLA-068's extract; whether its `s` field includes goals was not checked [U].

Shadow model (one per feature, fitted on earlier dates only):

```
logit(p_B1) = a + b * logit(p0)                               ridge toward a=0, b=1
logit(p_CH) = a + b * logit(p0) + c_yes * z * [YES] + c_no * z * [NO]     ridge 5 on c
```

`p0` is the production calibrated probability logged before tip. Paid-feed features use the same record and the same model once enough snapshots exist.

---

## 5. Shadow-output schema (`mp_shadow_v1`)

One JSON line per candidate leg per decision time, for taken and passed legs alike.

```json
{
  "schema": "mp_shadow_v1",
  "run_id": "2026-12-27T1405PT_kalshi",
  "decision_ts": "2026-12-27T14:05:00-08:00",
  "slate_date": "2026-12-27",
  "engine": "kalshi_prot_floor | blowup_veto | dabble16",
  "sport": "nba",
  "leg_key": "KXNBAREBPROT-...-10:yes",
  "event_id": "401910201", "tip_ts": "2026-12-27T16:00:00-08:00",
  "player": {"canonical_id": "nba:4431678", "name": "...", "team": "PHI", "opp": "DET",
             "xwalk_method": "name_team", "xwalk_confidence": 0.98},
  "market": "player_rebounds", "rung": 10, "side": "yes",
  "leg_class": "prot_yes | yes | no | more | less",
  "protected": true,
  "baseline": {"p_model": 0.931, "p_cal": 0.927, "ask": 0.93, "bid": 0.91, "quote_ts": "..."},
  "features": [
    {"id": "NBA-09.pf36", "value": 2.73, "num": 58, "den_min": 765, "n_games": 21,
     "window": "season_to_date", "source_kind": "free", "source": "espn_pbp",
     "captured_at": null, "asof_max_game_ts": "2026-12-25T22:40:00-08:00", "age_h": 19.4,
     "fresh": true, "covered": true, "shrink_k": 0, "prior": null, "z": 0.41, "fallback": null}
  ],
  "shadow": {"model_version": "mp_b1ch_v1", "fit_through": "2026-12-26",
             "p_b1": 0.925, "p_ch": {"NBA-09.pf36": 0.921}, "adj_logit": {"NBA-09.pf36": -0.05},
             "flag_floor_demote": [], "flag_veto": ["min_sd10"],
             "rank_baseline": 4, "rank_shadow": 6, "swap_candidate_for": null},
  "decision": {"taken": true, "ticket_ids": ["..."], "pass_reason": null,
               "protected_picks_default": true, "slip_size": null},
  "provenance_line": "MP: pf36 2.7 [free espn_pbp 21g thru 12-25, 19h] ...",
  "leak_rejects": 0,
  "outcome": null
}
```

After grading, `outcome` becomes `{"result": "win|loss|void", "actual": 12, "graded_ts": "...", "minutes": 34}`. For Dabble rows `decision.slip_size` must be 16; for Kalshi rows `decision.protected_picks_default` must be true. Rows violating either are written with `"invalid_config": true` and excluded from evaluation.

---

## 6. Integration diffs (text only; nothing applied)

### 6.1 New pure module `research/micro_process/shadow_stage.py`

```python
"""CLA-071 micro-process shadow stage. Pure: no network, no orders, no file writes."""
MODES = ("off", "shadow")          # there is deliberately no blocking mode

def shadow_ticket(ticket, legs, features_by_leg):
    """Return {"metrics": {...}, "warnings": [...], "rows": [...]}; never raises to the caller's flow."""
    rows, warns = [], []
    for leg in legs:
        rec = features_by_leg.get(leg_key(leg))          # built before the slate by build_asof.py
        row = make_row(leg, rec)                         # schema mp_shadow_v1
        if rec is None:
            warns.append(f"{leg_key(leg)}: no micro-process record")
        elif row["shadow"]["flag_veto"] or row["shadow"]["flag_floor_demote"]:
            warns.append(f"{leg_key(leg)}: shadow flags {row['shadow']['flag_veto'] + row['shadow']['flag_floor_demote']}")
        rows.append(row)
    metrics = {"legs": len(legs), "covered": sum(1 for r in rows if r["features"]),
               "flagged": sum(1 for r in rows if r["shadow"]["flag_veto"])}
    return {"metrics": metrics, "warnings": warns, "rows": rows}
```

### 6.2 `research/live_snipe/preplacement_gate.py`

```diff
@@ def validate_pregame_ticket(            # line 2017; keyword list ends at lines 2065-2066
     max_tickets_per_no_leg: int = 1,  # BP-87 MAX_TICKETS_PER_NO_LEG_SLATE
     enforce_bp87_slate_guards: bool = True,
+    micro_shadow_mode: str = "off",                                   # CLA-071: "off" | "shadow"
+    micro_shadow_features: Optional[Mapping[str, Any]] = None,        # CLA-071: {leg_key: record}
 ) -> GateResult:
@@ end of the BP-87 block: insert after line 2382, before the "# BP-85 (Blaine Dec 26 2026 2:04 PM PT)" comment on line 2384
             for _k, _v in _b87.metrics.items():
                 res.metrics[_k] = _v
 
+    # CLA-071: micro-process shadow stage. Warnings and metrics only; never calls res.fail.
+    if micro_shadow_mode == "shadow":
+        try:
+            from research.micro_process.shadow_stage import shadow_ticket
+            _ms = shadow_ticket(ticket, legs, micro_shadow_features or {})
+            res.metrics["micro_shadow"] = _ms["metrics"]
+            res.metrics["micro_shadow_rows"] = _ms["rows"]      # the caller writes them; the gate writes no files
+            for _w in _ms["warnings"]:
+                res.warn("micro_shadow: " + _w)
+        except Exception as _ms_exc:
+            res.metrics["micro_shadow_error"] = repr(_ms_exc)[:200]
+
```

Why it cannot block: the stage uses only `res.warn` and `res.metrics`, and `warn` never changes `allowed` (`preplacement_gate.py:177`). The import path assumes `research` resolves as a package from the gate; that was not tested [U]. If it does not, pass the function in as an argument instead.

### 6.3 `scripts/place_combo.py`

```diff
@@ def place_combo(                          # line 1533; BP-87 keywords at lines 1606-1607
     strategy_mode: str = DEFAULT_STRATEGY_MODE,
     prefer_protected_yes_star_floors: bool = PREFER_PROTECTED_YES_STAR_FLOORS,
+    micro_shadow_mode: str = "off",                       # CLA-071
+    micro_shadow_dir: Optional[str] = None,               # research/micro_process/shadow
@@ after the strategy-ranking notes (lines 1696-1707)
+    # CLA-071: shadow ranking. Logged only; the ticket's legs are not reordered or replaced.
+    _ms_features = None
+    if micro_shadow_mode == "shadow":
+        try:
+            _ms_features = load_micro_shadow_features(micro_shadow_dir, rows)   # read-only
+            result.notes.append("micro_shadow: on (log only); protected_picks_default="
+                                f"{bool(protected_picks_default)}")
+        except Exception as _ms_exc:
+            result.notes.append(f"micro_shadow load error: {_ms_exc}")
@@ the gate call, line 1849 (the gate is imported as _ppg_pregame on line 78)
         _pp = _ppg_pregame(
+            micro_shadow_mode=micro_shadow_mode,
+            micro_shadow_features=_ms_features,
@@ after that call returns
+        if micro_shadow_mode == "shadow" and micro_shadow_dir:
+            append_shadow_rows(micro_shadow_dir, _pp.metrics.pop("micro_shadow_rows", []),
+                               taken=True, protected_picks_default=bool(protected_picks_default))
```

Protected Picks: the diff does not touch `PROTECTED_PICKS_YES_DEFAULT` (`:1096`) or `apply_protected_picks_default` (`:1137`). The shadow row records `protected_picks_default`; a run with the CLI off switch (`:2412`) is logged as `invalid_config` and left out of evaluation.

Passed legs: `place_combo` sees only the legs of one ticket. Passed legs must be logged by the pool builder that calls `select_legs_for_strategy` (`place_combo.py:1114`): after selection, write a shadow row with `taken=false` for every pool leg not selected. I did not identify a single production pool builder (the `research/live_snipe/dec16_*/build.py` files are per-day copies), so this hook is specified against the function, not a caller [U].

### 6.4 Dabble optimizer (`research/dabble_tracking/builders/<date>_dabble/opt_*.py`)

```diff
--- a/research/dabble_tracking/builders/2026-12-17_dabble/opt_1217.py
+++ b/research/dabble_tracking/builders/2026-12-17_dabble/opt_1217.py
@@ line 12
 def solve(pfloor=0.55,min_est=1.0,exclude=(),allow_pts05=False,type_cap=6,n=16,obj='p'):
+    assert n == 16, "Dabble slips are exactly 16 legs (owner rule)"
     C=[x for x in E if x['p_est']>=pfloor and x['player'] not in exclude and (allow_pts05 or not x['pts05_less'])]
@@ lines 36-37
     if res.x is None: return None
-    return [C[i] for i in range(N) if res.x[i]>0.5]
+    return _mp_log(C,[C[i] for i in range(N) if res.x[i]>0.5])
@@ line 72 (solve_w; its constraint on line 57 already reads add(list(range(N)),16,16))
-    return None if res.x is None else [C[i] for i in range(N) if res.x[i]>0.5]
+    return None if res.x is None else _mp_log(C,[C[i] for i in range(N) if res.x[i]>0.5])
@@ new helper, placed above solve (after line 11)
+def _mp_log(C,L):
+    """CLA-071: log every eligible candidate (taken or passed). Never changes the slip."""
+    assert len(L)==16 and len({x['player'] for x in L})==16, "Dabble slip must be 16 distinct players"
+    try:
+        from research.micro_process.shadow_stage import dabble_rows, append_rows
+        append_rows(dabble_rows(candidates=C, picked=L, slip_size=16))
+    except Exception as e:
+        print("micro_shadow skipped:", e)
+    return L
```

`solve` is also called in a parameter sweep at lines 42–49, so `_mp_log` should write only when a module-level `MP_LOG = True` is set by the final build script; otherwise every sweep trial would be logged. Because builders are copied per date, the durable fix is to move `solve` and `solve_w` into `research/dabble_tracking/common.py` and import them; until then the hook has to be carried into each day's copy.

### 6.5 The "switch players" rule in shadow

When a NO ceiling leg is refused by the slate-wide reuse cap (`validate_no_leg_slate_reuse`, `preplacement_gate.py:3721`) or an exposure cap, the shadow stage proposes a replacement and logs it as `swap_candidate_for`:

```
candidates = pool legs with side == NO, different player, not already on a ticket this slate
keep only  rung_z(candidate) >= rung_z(capped leg)        rung_z = (rung - model mean) / model sd
choose     highest p_ch, ties by lower min_sd10
never      the same player at a lower rung, and never a rung with rung_z below the capped leg's
```

Test to add: for any capped leg, the proposed replacement has a different `canonical_id` and `rung_z` at least as large.

---

## 7. Forward shadow evaluation and two-sided counterfactual review

### 7.1 Daily cycle (all Pacific time)

| Time | Job | Output |
|---|---|---|
| 09:30 | Validate paid snapshot, update `raw_index` | source status per feed |
| 10:00 | `build_asof.py` per sport: aggregate games ended before now | `asof/<sport>/<date>.parquet` |
| Each build or placement | Shadow stage writes rows for the full candidate pool | `shadow/<date>.jsonl` |
| Next day 08:00 | `grade_shadow.py` joins results from the files the nightly grader already writes | `graded/<date>.jsonl` |
| Next day 08:15 | `shadow_eval.py` (the §8 harness) on all graded dates | `eval/<date>.json` |

The model coefficients used on date `d` are fitted on graded dates before `d` and frozen in the row (`shadow.fit_through`).

### 7.2 Two-sided review

Every graded row falls into one of four cells. Both failure cells are reviewed with the same feature columns, and so are both success cells, so that a flag is never judged on misses alone.

| | Hit / would have won | Missed / would have lost |
|---|---|---|
| **Taken** | A-hit (control) | **A-miss: missed legs we took** |
| **Passed** | **B-win: winning legs we passed** | B-loss (control) |

For each feature flag `F` and each engine:

```
lift_A(F) = P(miss | taken, F) - P(miss | taken, not F)       want > 0 for a veto flag
lift_B(F) = P(win  | passed, F) - P(win  | passed, not F)     want < 0 for the same flag
cost(F)   = share of taken hits carrying F                    legs a veto would have removed wrongly
swap(F)   = hit rate of the logged swap candidate - hit rate of the flagged leg
```

A flag earns credit only if `lift_A > 0` and `lift_B ≤ 0` with date-clustered intervals, and `swap(F) > 0`. Passed legs are restricted to those that were eligible at decision time (priced, inside caps), so the comparison is not against legs that could not have been taken. CLA-056 defines the surrounding nightly pipeline and attribution taxonomy; this brief supplies the feature columns and the four-cell table to it.

### 7.3 Metrics reported every day

Per engine and sport, for B0, B1 and each challenger: hit rate and mean probability in the 90%+ band (floors and ceilings separately), upper-tail miss rate, Dabble More and Less hit rate, Brier score, log loss, feature coverage, freshness pass rate, and date-clustered 95% intervals. Leg accuracy is the lead column; price-based columns (`hit − ask`) are secondary.

---

## 8. Offline backtest run in this session [M]

### 8.1 Data and method

- **Panel A (Kalshi NBA).** `CLA-053_scripts/nba_panel_box.jsonl`: last pre-tip row per rung leg from the forward tracker with the production calibrated probability, ask, bid and result. After the spread ≤ 0.05 filter: 12,637 legs on 17 dates (Dec 3–25).
- **Panel B (Dabble).** `CLA-055_scripts/legs_graded.jsonl`: delivered slip legs, one per unique leg: 483 legs on 18 dates (Oct 28–Dec 11): 247 NHL, 198 NBA, 38 NFL.
- **Panel C (Kalshi NHL points).** `CLA-054_scripts/ft_last_pretip.jsonl` (last pre-tip row per leg) joined to `research/forward_tracker/results.jsonl` for settled results. Of 2,461 NHL points rows, 325 had no settled result or price and 48 failed the spread filter, leaving 2,088 legs on 14 dates (Dec 3–21). Player names were matched from the ticker token (first initial plus surname); 20 legs were unmatched and carry no features. Only 28 out-of-sample legs are YES, so this panel has ceilings but no 90%+ floors.
- **Features.** As-of aggregates from `CLA-067_scripts/pg.jsonl` (344 NBA games, Oct 20–Dec 25) and `CLA-068_scripts/games.jsonl` (600 NHL games), using only games dated strictly before the leg date. Formulas in §4.8. Panel C adds `ppp_pg` (the extract's `ppp` field per game, read as power-play points) and `pd_pg` (its `pd` field per game, read as penalties drawn); both readings are inferred from the field names [U].
- **Split.** Expanding walk-forward by slate date. Panels A and C: first 5 dates are fit-only (12 and 9 test dates from Dec 8). Panel B: first 6 dates fit-only.
- **Baselines.** B0 = logged probability. B1 = B0 recalibrated on earlier dates. Each challenger adds one feature to B1.
- **Flags.** Within each band, a leg is flagged when the feature's adjustment is negative and in the lowest fifth of the training-date adjustments for that band.
- **Intervals.** 2,000 date-clustered bootstrap draws. With 9–12 clusters these intervals are too narrow, so the flag tests also carry a leave-one-date-out jackknife interval with a t critical value, which is the one to trust.
- **Paid feeds.** Not used: the only snapshot post-dates every game in both panels.

### 8.2 Baseline accuracy

| Panel / group | Legs | Dates | Hit rate [95%] | Mean model p | Mean ask or no-vig | Brier | Log loss |
|---|---:|---:|---|---:|---:|---:|---:|
| Kalshi NBA, all | 10,474 | 12 | 82.9% [81.8, 83.8] | 83.2% | 83.5% | 0.1341 | 0.4298 |
| **90%+ YES floors** | 706 | 12 | **92.4% [91.0, 93.4]** | 92.7% | 93.1% | 0.0707 | 0.2702 |
| **90%+ NO ceilings** | 2,061 | 12 | **93.5% [92.1, 95.0]** | 93.8% | 94.2% | 0.0601 | 0.2366 |
| Kalshi NHL points, all | 1,282 | 9 | 83.6% [80.4, 86.5] | 83.8% | 82.8% | 0.1295 | 0.4197 |
| **NHL points 90%+ NO ceilings** | 382 | 9 | **91.6% [89.5, 94.1]** | 92.5% | 92.2% | 0.0766 | 0.2866 |
| Dabble, all delivered | 294 | 12 | 62.9% [55.9, 68.9] | 63.6% | 63.2% | 0.2308 | 0.6540 |
| Dabble More | 99 | 10 | 61.6% [46.2, 68.9] | 59.6% | 60.1% | 0.2384 | 0.6699 |
| Dabble Less | 195 | 12 | 63.6% [53.0, 73.3] | 65.7% | 64.8% | 0.2270 | 0.6459 |

- The NBA 90%+ band is calibrated to within 0.3pp but hits 0.7pp below the ask on both sides (floors −0.7pp, interval −2.1 to +0.4; ceilings −0.7pp, −2.2 to +0.9).
- Upper-tail misses (ceiling NO legs that lost): NBA 6.5% of 2,061; NHL points 8.4% of 382, against a model 7.5%. Floor misses: NBA 7.6% of 706.
- Recalibration (B1) changed nothing measurable: Brier 0.1342 against 0.1341 on all legs.

### 8.3 Feature ablation, Kalshi NBA (change against B1; negative is better)

| Feature | Coverage | Δ log loss ×10⁴, all legs [95%] | Δ Brier ×10⁴, all legs | Δ log loss ×10⁴, floors | Δ log loss ×10⁴, ceilings |
|---|---:|---|---|---|---|
| pf36 | 99% | +2.9 [−4.2, 12.0] | +0.6 [−1.6, 3.4] | **+17.2 [5.7, 36.7]** | +2.7 [−4.9, 12.9] |
| early_foul | 99% | +0.5 [−5.1, 8.9] | 0.0 [−1.9, 2.9] | +5.9 [−12.7, 26.5] | −0.3 [−6.1, 5.5] |
| drv36 | 99% | +5.0 [−0.8, 12.0] | +1.6 [−0.4, 4.1] | +6.6 [−3.8, 23.6] | +2.1 [−0.2, 5.2] |
| rim36 | 99% | +4.2 [0.0, 10.2] | +1.4 [−0.1, 3.4] | +7.7 [−1.9, 25.7] | −1.3 [−4.9, 2.3] |
| uast_share | 99% | **+7.9 [0.2, 19.9]** | +2.6 [−0.1, 6.5] | +15.1 [−1.1, 48.1] | +1.7 [−3.0, 9.0] |
| c3_share | 91% | +1.7 [−0.7, 3.7] | +0.6 [−0.2, 1.3] | −0.8 [−10.6, 6.8] | +1.0 [−1.5, 3.1] |
| pu3_share | 91% | +6.1 [−4.3, 17.2] | +1.8 [−2.0, 5.1] | +8.6 [−3.8, 24.5] | −1.4 [−8.1, 7.8] |
| oreb_share | 98% | +0.3 [−5.0, 5.0] | +0.1 [−1.7, 1.6] | +10.0 [−3.9, 32.7] | −1.5 [−6.1, 3.4] |
| min_sd10 | 99% | +1.0 [−3.5, 6.5] | +0.8 [−0.7, 3.0] | +1.7 [−3.3, 7.2] | −3.1 [−17.0, 6.6] |

No feature improves the all-leg scores. Every all-leg point estimate is zero or worse. The baseline log loss is 0.43, so these changes are in the fourth decimal place.

### 8.4 Flag tests in the 90%+ band (hit rate, flagged against unflagged)

| Feature | Floors: flagged n | Floors: flagged / unflagged hit | Floors: difference [95%] | Ceilings: flagged n | Ceilings: flagged / unflagged hit | Ceilings: difference [95%] |
|---|---:|---|---|---:|---|---|
| pf36 | 128 | 97.7% / 91.3% | **+6.4pp [3.1, 10.0]** (wrong way) | 411 | 93.9% / 93.5% | +0.4pp [−2.3, 3.8] |
| early_foul | 136 | 94.9% / 91.8% | +3.0pp [0.4, 5.6] (wrong way) | 421 | 94.1% / 93.5% | +0.6pp [−1.7, 3.5] |
| drv36 | 153 | 92.2% / 92.5% | −0.3pp [−3.2, 3.3] | 417 | 95.0% / 93.2% | +1.7pp [−2.4, 6.1] |
| rim36 | 141 | 95.0% / 91.8% | +3.3pp [−1.8, 8.1] | 458 | 94.1% / 93.4% | +0.7pp [−2.2, 3.8] |
| uast_share | 151 | 93.4% / 92.2% | +1.2pp [−2.9, 5.7] | 405 | 94.6% / 93.3% | +1.2pp [−2.5, 4.8] |
| c3_share | 138 | 89.9% / 93.2% | −3.3pp [−10.9, 3.8] | 384 | 94.8% / 93.6% | +1.2pp [−1.3, 4.3] |
| pu3_share | 107 | 94.4% / 92.1% | +2.3pp [−2.2, 6.3] | 384 | 92.4% / 94.2% | −1.8pp [−4.8, 0.9] |
| oreb_share | 127 | 93.7% / 92.1% | +1.6pp [−2.3, 7.0] | 400 | 93.5% / 93.7% | −0.2pp [−3.7, 2.9] |
| min_sd10 | 162 | 96.3% / 91.3% | +5.0pp [2.4, 8.3] (wrong way) | 344 | **91.3% / 94.1%** | **−2.8pp [−7.1, −0.2]** |

Robustness of the four contrasts whose bootstrap interval excludes zero:

| Contrast | Difference | Jackknife-t interval | First 6 test dates | Last 6 test dates | By market (flagged hit / unflagged hit) |
|---|---:|---|---:|---:|---|
| min_sd10, ceilings | −2.8pp | [−6.7, +1.2] | −2.4pp (174 flagged) | −3.1pp (170) | assists 87.5 / 94.3; points 90.7 / 93.7; rebounds 92.8 / 94.4; threes 93.0 / 93.9 |
| pf36, floors | +6.4pp | [+2.2, +10.6] | +9.5pp (58) | +3.9pp (70) | rebounds 97.7 / 92.5 (86 of 128 flagged legs); assists 100 / 92.4; points 92.3 / 87.1 |
| min_sd10, floors | +5.0pp | [+1.6, +8.4] | +5.7pp (63) | +4.6pp (99) | rebounds 98.5 / 92.7; threes 100 / 87.8; assists 94.9 / 93.0; points 88.5 / 87.5 |
| early_foul, floors | +3.0pp | [+0.4, +5.6] | +2.2pp (67) | +3.8pp (69) | rebounds 97.2 / 93.0; points 100 / 85.6; assists 87.1 / 94.6 |

Reading:

- **Ceilings, minutes volatility.** The one flag that points in the intended direction. It has the same sign as the CLA-053 result (−3.5pp on its in-sample threshold), now with a threshold set on earlier dates only, and the sign holds in both halves and in all four markets. Under the jackknife interval it no longer excludes zero, and it did not lower ceiling log loss with confidence (−3.1, interval −17.0 to +6.6). It is a candidate veto-style flag awaiting fresh dates, not a probability adjustment.
- **Floors.** The fitted coefficients said high foul rate and volatile minutes hurt YES floors; out of sample those legs hit more often, in both halves and under the jackknife interval. The model's sign was wrong, so these floor flags are rejected as specified. The reversal itself is consistent and concentrated in rebound floors: players with high foul rates or volatile minutes had rebound floors hitting 97–98% against 92–93% for the rest. That is a hypothesis for CLA-067 to test properly (it may simply identify big men), not a result to act on [H].
- **Multiplicity.** 18 NBA contrasts were examined; four have bootstrap intervals excluding zero, three of them in the wrong direction for the fitted model. About one would be expected by chance.

### 8.5 Dabble More/Less

| League | OOS legs | Hit | Model p | Result of feature tests |
|---|---:|---:|---:|---|
| NBA | 95 (35 More, 60 Less) | 61.1% | 61.4% | Nine features; flagged cells hold 0–16 legs. Nothing can be concluded. |
| NHL | 183 (64 More, 119 Less) | 62.3% | 63.6% | `sog_conv` made log loss worse (+91 ×10⁴, interval 47 to 142); `att_pg` flagged 8 More legs that hit 37.5% against 67.9% (jackknife interval −105pp to +44pp). Cells of 8 legs are not evidence. |

### 8.6 Kalshi NHL points (Panel C)

| Feature | Coverage | Δ log loss ×10⁴, all legs [95%] | Δ log loss ×10⁴, 90%+ ceilings | Ceiling flag: flagged n, flagged / unflagged hit | Difference [jackknife-t] |
|---|---:|---|---|---|---|
| att_pg | 98% | +8.8 [−9.0, 23.4] | +7.5 [−1.3, 24.2] | 54, 92.6% / 91.3% | +1.3pp [−7.5, 10.1] |
| sog_conv | 98% | −2.7 [−10.1, 6.9] | +2.4 [−5.2, 9.2] | 61, 95.1% / 90.8% | +4.3pp [−4.3, 13.0] |
| blk_share | 98% | **+8.6 [0.4, 15.5]** | +7.4 [−4.6, 21.2] | 75, 93.3% / 91.0% | +2.3pp [−5.6, 10.2] |
| ppp_pg | 98% | +7.1 [−7.3, 22.4] | +19.7 [−1.3, 45.0] | 95, 93.7% / 90.7% | +2.9pp [−1.5, 7.4] |
| pd_pg | 98% | +0.1 [−6.6, 8.3] | +6.3 [−1.6, 15.9] | 71, 93.0% / 91.1% | +1.8pp [−4.6, 8.2] |

No NHL feature helps. Every ceiling flag picked legs that hit slightly more often than the rest, none with an interval excluding zero. The points market is a blunt target for shot-process features; shots-on-goal rungs are the natural test and the forward tracker extract holds none.

Full tables, including every interval, are in `CLA-071_scripts/results.md`.

### 8.7 What this run does and does not show

- It shows the harness runs end to end on real legs from two sports and two engines with strict as-of features, and that it rejects features (which is what a gate is for).
- It does not test tracking data (rebound chances, potential assists, wide-open threes), any paid-feed feature, NHL shots-on-goal legs, or any NFL, NCAAB or MLB leg.
- The box extract covers 344 NBA games, not every game played; as-of sums are therefore incomplete for some players. That weakens features; it does not leak.
- All features entered one at a time, linearly. Market-specific effects (a rebound feature on rebound legs only) are the companion briefs' job.

---

## 9. The four scraper-only gaps, ranked [H]

No data exists for any of these, so the ranking is judgement supported by the measurements noted.

| Rank | Gap | Expected value | Cost | Reasoning |
|---:|---|---|---|---|
| 1 | **NHL-05** pregame projected PP1 unit changes | Highest | Low: 32 team pages, 1–2 fetches per day, plain tables | It is news about tonight's opportunity, not a slow skill estimate. NHL is 247 of 483 delivered Dabble legs (51%), mostly shots, points and assists. It can only be tested forward, so every day not collected is lost. Check the site's terms first. |
| 2 | **NCAAB-06** charted transition and half-court types | Modest | Low to medium: public team pages, daily | Many games remain through March. Value is capped because KenPom tempo and free play-by-play reconstruction (NCAAB-05) cover most of it, and the catalog itself calls it optional. |
| 3 | **NFL-02** directional overthrows vs underthrows | Low this season | Medium to high: logged-in pages, per-quarterback navigation, small samples | Few NFL slates remain. Samples are thin (Richardson: 86 aimed passes). The first row of CLA-066's evaluation file shows non-directional inaccuracy changing Brier by +0.0003 (interval −0.0002 to +0.0007) on 1,135 completion-ceiling legs, so the directional split starts from no signal. Revisit before the 2027 season. |
| 4 | **NBA-08** exact self-created share | Lowest | High: charting source behind a login | Paid creation grades and the free unassisted-make proxy already exist, and that proxy made log loss worse here (+7.9 ×10⁴). Do not build. |

---

## 10. Promotion and rejection criteria (pre-registered)

**Stage 0 → 1 (shown on the leg, no effect).** Coverage ≥ 90% of candidate legs; freshness pass on ≥ 95% of slates; zero `leak_rejects` for 7 consecutive slates; crosswalk ambiguity < 1%.

**Stage 1 → 2 (may reorder or swap players within a class; never blocks).** All of:

1. At least 30 fresh slate dates and 3,000 graded 90%+ legs for the engine and sport, none used to choose the threshold.
2. Δ log loss against B1 below zero with the date-clustered 95% upper bound below zero, on all legs and on the 90%+ band.
3. For a veto flag: flagged-minus-unflagged hit rate ≤ −2pp with the interval excluding zero, and the logged swap candidates hit more often than the flagged legs.
4. 90%+ bucket calibration within ±1.5pp after the change.
5. Same sign in both halves of the period.
6. Passes a 10% false-discovery control across every feature and band tested in that period.

**Rejection.** Δ log loss lower bound above zero after 20 dates; or a sign flip between halves; or coverage under 70%. On today's run `pf36` on floors, `uast_share` (NBA) and `blk_share` (NHL points) already show a lower bound above zero, on 12 and 9 dates. That is fewer dates than the rule requires, so they are parked in their current form and not permanently retired.

**Sample sizes [M for rates, H for the design effect].** To detect a 3pp flag effect with a fifth of legs flagged, about 3,300 ceiling legs or 3,800 floor legs are needed before any clustering allowance. At the observed 172 ceiling and 59 floor legs per NBA slate date, that is about 19 dates for ceilings and 64 for floors; doubling for within-date dependence gives about 39 and 128.

**Never, at any stage.** A micro-process feature may not turn Protected Picks off, change a Dabble slip from 16 legs, or tighten a rung. Its only actions are reorder, swap player, and warn.

---

## 11. Freebuff backtest jobs

Each job is offline, reads files only, and writes under its own run folder. Shared hard limits: no database files, no network trading calls, pregame as-of features only, chronological walk-forward, date-clustered intervals, report coverage. Do not reuse the Student-t market baseline in `research/freebuff_runs/fbq*.py` without the gradient fix described in the CLA-032 report, section 2.

| Job | Objective | Data | Pass / fail gate |
|---|---|---|---|
| FB-071-01 | Port `shadow_eval.py` into `research/micro_process/` with the `mp_shadow_v1` reader; reproduce §8.2–8.4 | The three extracts named in §8.1 | Every number in `results.json` reproduced to 1e-6 with seed 71 |
| FB-071-02 | Pre-registered replication of the `min_sd10` ceiling flag on dates after Dec 25 | Forward tracker last pre-tip rows, new box scores | Pass if flagged-minus-unflagged ≤ −2pp with interval excluding zero on ≥ 20 new dates; otherwise retire |
| FB-071-03 | Run the harness on NFL legs | `CLA-066_scripts/legs.jsonl`, `pg.jsonl` | Report only; promotion needs §10 |
| FB-071-04 | Reproduce Panel C, then extend it: confirm the extract's field meanings against the NHL play-by-play, add PP1 time-on-ice share (NHL-04) from shift charts, and add shots-on-goal legs if a graded source exists | `CLA-054_scripts/ft_last_pretip.jsonl`, `research/forward_tracker/results.jsonl`, `CLA-068_scripts/games.jsonl` | Report only |
| FB-071-05 | Log both sides of every eligible Dabble candidate for 30 slates, then run the four-cell review of §7.2 | New `shadow/<date>.jsonl` rows | At least 2,000 graded candidate legs before any reading |
| FB-071-06 | Leak test: rebuild as-of features with each game's own row included and confirm the harness scores improve sharply | Same as 01 | Fail the build if the leaked variant is not clearly better (the test must be able to detect leakage) |
| FB-071-07 | Paid-feed features, first run | Paid snapshots from Dec 26 onward | Do not start before 30 daily snapshots exist |

## 12. OpenCode wiring tickets

| Ticket | Change | Files | Acceptance |
|---|---|---|---|
| OC-071-1 | Add `research/micro_process/` with `shadow_stage.py`, `build_asof.py`, `grade_shadow.py`, crosswalk files | new | Unit tests: schema validation, missing stays missing, leak reject |
| OC-071-2 | Gate hook, §6.2 | `research/live_snipe/preplacement_gate.py` | With `micro_shadow_mode="shadow"`, `allowed` and `reasons` are identical to `"off"` on the full existing test suite; an exception inside the stage leaves the result unchanged |
| OC-071-3 | Placer pass-through and row writer, §6.3 | `scripts/place_combo.py` | Default `off`; rows carry `protected_picks_default`; no change to order flow |
| OC-071-4 | Dabble candidate logging and 16-leg assertion, §6.4 | newest `research/dabble_tracking/builders/<date>_dabble/opt_*.py`, then `common.py` | Slip identical with and without logging; assertion fires on 15 or 17 |
| OC-071-5 | Swap-candidate logger, §6.5 | `shadow_stage.py` | Replacement is always a different player with `rung_z` at least as large |
| OC-071-6 | Provenance line on leg lists | report writers only | Line present for every leg, including "no record" |

---

## 13. Not verified, and risks

- The companion reports CLA-066 to CLA-070 were not on disk; their extracts were used as found. If a companion extract is later corrected, §8 must be re-run.
- `CLA-068_scripts/games.jsonl` field meanings (`s`, `m`, `b`, `ppp`, `pd`) were inferred from names.
- `opt_1217.py` was read directly (lines 1–80 of 82). The other Dabble builder files were read by search only, and the script that calls `solve` or `solve_w` for the final slip was not traced.
- Panel C matches NHL players from Kalshi ticker tokens by first initial and surname. Two players sharing both would be left unmatched, not mis-assigned; 20 legs were unmatched.
- An update to the session memory notes (that this runner permits Python) was refused by the write guard, which confines writes to the reports folder. Nothing was written outside it.
- No single production pool builder for Kalshi tickets was identified; passed-leg logging is specified against `select_legs_for_strategy`.
- NBA Stats tracking endpoints remain unconfirmed (the catalog's probes timed out), so the catalog's headline NBA features (rebound chances, potential assists, wide-open threes) have no tested collector.
- Bootstrap intervals over 12 dates are optimistic. No result here should move money or change a gate.
- The import of a `research.micro_process` module from the gate was not tested.

## Appendix A — reproduction

```
python3 research/claude_architect/reports/CLA-071_scripts/shadow_eval.py
```

Inputs (read-only): `CLA-053_scripts/nba_panel_box.jsonl`, `CLA-054_scripts/ft_last_pretip.jsonl`, `CLA-055_scripts/legs_graded.jsonl`, `CLA-067_scripts/pg.jsonl`, `CLA-068_scripts/games.jsonl` (all under `research/claude_architect/reports/`) and `research/forward_tracker/results.jsonl`. Seed 71, 2,000 bootstrap draws. Runtime under two minutes. The forward tracker file grows daily, so Panel C counts will rise on a later run; Panels A and B are fixed extracts.

## Appendix B — files written

- `research/claude_architect/reports/cla-071_cross_sport_micro_process_shadow_wiring.md` (this report)
- `research/claude_architect/reports/CLA-071_scripts/shadow_eval.py` (harness)
- `research/claude_architect/reports/CLA-071_scripts/results.json`, `results.md` and `run_stdout.txt` (full output)
