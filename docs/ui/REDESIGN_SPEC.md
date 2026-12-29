# UI/UX redesign spec (presentation layer only)

Owner: UI worker. Other workers are concurrently editing research/, models/ (incl. models/projection*, models/pick_tracking.py),
outside_models/, odds_hist/, recorder/, edge_lab/, picks.py, edge_log.py, paper_leads.generate(). DO NOT edit those files'
logic. You MAY edit: app.py (only page(), view functions league_view/props_view/ledger_view/model_lab_view, routing in H.do_GET),
app_picks.py (_view layout/markup, table(), ticket() markup, lab() markup, html helpers — NOT candidates/optimize/lock/grade/enrich
calls or their arguments), picks_view.py (render_* functions and html helpers only; do not change evaluate/rankings/reasons/
changes/ticket_analysis semantics), paper_leads.render() only, cappers.view() only, static/app.css, static/app.js,
new file ui_home.py, new tests tests/test_ui_home.py. Never fabricate numbers: every number shown must come from an existing
field/DB column/JSON file; when absent show "—" or "missing". Keep every paper/unproven label.

## Hard constraints: existing tests must keep passing
Run: `python3 -m unittest discover -s tests -q` (pip blocked; stdlib only; no new deps; no CDN/web fonts; works offline).
Tests assert literal strings; keep them in the HTML: 'Most likely to hit', 'Best value at offered price',
'What changed since last update', 'Snapshots missing or empty', 'Ticket dependencies and failure scenarios', 'no alt lines
from feeds', '$5.00', 'missing', 'unsupported', 'not validated', picks_view.PAPER_STATUS, 'Evidence status unknown: no
closing-line report found', 'none recorded' and the render_changes 40-row cap, 'Model-only projections (no market line, not
playable)', 'Need lines:', 'Bovada LOCK', 'Dabble HEDGE - 3 legs', 'Recommended:', 'Log growth', '<td>16</td><td>hedge</td><td>Need lines</td>'
(comparison_table/html_table cell format must stay exactly '<td>v</td>'), 'overflow-x:auto' in comparison_table, 'P(bust)',
'play fewer legs rather than padding with ~52% legs', 'implausible — check pricing', 'color:#ff3333', 'News log — when status
changes were first seen', 'Capper tracker', 'P0 — Points Over 10.5' (leg_name format), 'Add ticket to slip' must stay absent
when no ticket. Escape all user/feed text (a test injects '<script>' as player name).

## Design system (static/app.css, rewrite)
- Dark, dense, sportsbook-analytics look (think PrizePicks/Underdog/Action Network PRO): bg #0a0d14, surface #111623, surface-2
  #171d2c, border #232b3d, text #e6eaf2, muted #8a94a8, accent #4f8cff, good #2ecc8f, bad #ff5c6c, warn #f5b942, paper/purple
  #a78bfa. System font stack, tabular-nums for all numeric cells (font-variant-numeric: tabular-nums).
- Layout: desktop ≥900px = left sidebar nav (fixed, 220px) + content max-width 1280px. Mobile = top bar (brand + page title) and
  bottom tab bar (Home, Picks, Tickets, Games, More→ sheet with Models/Lab, Cappers, Ledger, Learning). Safe-area insets.
- Components: .card, .kpi grid, .badge variants (.paper purple "PAPER", .unproven warn, .ok, .bad, .muted), .chip filter chips
  (links, .on state), compact .tbl tables (36px rows, sticky header, right-aligned numbers, zebra-free hairline rows, horizontal
  scroll wrapper on mobile with first column sticky), .drawer (right side panel 520px on desktop; bottom sheet 88vh on mobile,
  with scrim, close button, Esc closes, focus trap-lite), .sec section headers with counts, toasts restyled, <details> styled as
  collapsible panels with chevrons. Prob/EV cells colored: EV>0 good, <0 bad; prob shown with a thin inline bar.
- Keep existing bet-slip (slipFab/slip aside/settings dialog) markup ids & behavior working (app.js depends on them); restyle only.

## static/app.js additions (vanilla, keep existing slip code working)
- Sortable tables: any table.sortable — click th to sort asc/desc (numeric aware: parse leading number/percent/$, '—'/'missing'
  /'unsupported' sort last); aria-sort set.
- Client filter: inputs/selects with data-filter-for="<tableId>" data-col="<n>" or a text box data-search-for="<tableId>"
  filter rows instantly; chip groups data-chipfilter="<tableId>" data-col filter by exact value. Show "N shown" counter.
- Drawer: any element [data-drawer="<id>"] opens the hidden <template id="<id>"> (or hidden div) content in the shared drawer
  shell (#drawer). Rows of pick tables are clickable (whole row) and keyboard accessible (Enter).
- Persist last chosen filters in localStorage per page (optional, best effort).

## Navigation (page() in app.py)
Items: Home (/), Picks (/picks), Tickets (/picks?tickets=1 — keep existing query semantics), Games (/games, the old all-leagues
grid; /league/<lg> unchanged), Models (/lab), Cappers (/cappers), Ledger (/ledger). active key passed by each view. Keep the
exposure button + settings dialog + slip. Put a persistent thin "evidence strip" under the header on every page:
"PAPER · no model has beaten closing lines yet" using picks_view.closing_evidence()['banner'] (cached, cheap).

## Home dashboard (new ui_home.py, route "/"; old all-leagues games grid moves to "/games")
Must render in < 1.5 s on the real DB (data/master.db ~127k quotes, pick_log ~14k rows). NO calls to app_picks.candidates,
edge_log.enrich, optimize, league_view or anything doing per-quote work. Use only cheap SQL + JSON files; wrap in a 60 s
in-process cache keyed by (pick_log max id, news_log max id, events max updated_at, mtimes of data/iteration files).
Sections:
1. Header row: today's date (PT), "Tonight's slate": count of events today PT by league (from events table), next start time PT,
   live count; list compact table of today's games: time PT, league, matchup (away @ home), state/status, # of frozen pregame
   picks for that event (pick_log rows with ranking_source='scheduled_pregame' and start_utc>shown_at — check via SQL).
2. Top picks, two compact tables side by side (stack on mobile): "Most likely to hit" and "Best value" — from the latest
   frozen pregame pick_log rows for events today/tomorrow PT that have not started (start_utc > now) — pick_log has columns
   blended_prob, fair_prob, model_prob, rel_edge, abs_edge, venue, venue_price, line, selection, market, player, league,
   confidence, flags, ranking_source, shown_at, start_utc. De-duplicate by (event_id,player,market,selection,line) keeping the
   latest shown_at. Most likely = sort by blended_prob desc (fallback model_prob) top 8; best value = sort by rel_edge desc top 8
   (only rows with rel_edge not null). Columns: Leg (player — stat Over/Under line), Sport, Book, Prob, Market no-vig (fair_prob),
   Edge (rel_edge, labeled "unproven"), Saved (shown_at PT). Each table links "See all →" /picks. Mark overlap rows "In both".
   Label the cards PAPER. If none, empty state "No pregame picks saved yet for today — they are saved automatically at T-6h/-2h/-60m".
3. Paper angles: for each angle in paper_leads.ANGLES (+ 'news_lag' if rows exist), rows = pick_log where flags LIKE '%paper:<angle>%';
   call models.pick_tracking.paper_review(rows) (read-only import) and show: angle, entries, settled n / 200, CLV n, CLV win rate,
   CLV 95% CI, ROI 95% CI, status text, go flag → badge (GO / collecting / stop). Progress bar n/200. Also read
   docs or research/edge_lab/PREREG_LEADS.md is NOT needed. If paper_review raises, show "unavailable" for that angle.
4. Scorecard summary: from data/iteration/pick_scorecard.json 'overall' (n, settled_n, games, hit_rate, roi, roi_ci, mean_clv,
   no_close_captured, unresolved, model brier/log_loss vs blend), 'at' timestamp → PT, its 'limitations' list; plus
   data/iteration/latest.md text (learning loop status). Show settled-only caveat. Link to /lab.
5. What changed: last 24h: news_log rows (status changes; first_seen PT, league, team, player, status, detail) top 15, and line
   moves: for today's events only, SQL over quotes grouped by (event_id,book,market,player,selection) comparing the latest two
   distinct (line,price) — implement efficiently in SQL (window functions OK, sqlite ≥3.25) limited to quotes fetched in the last
   24h, show top 15 by most recent with old→new line/price and time PT. Header must contain 'What changed since last update'.
6. Quick links: Build 10/12/16-leg tickets (/picks?tickets=1&size=10 etc. — use existing params book=Dabble&mode=hedge&size=N),
   Cappers scorecard, Models.
All times displayed with " PT". Tests in tests/test_ui_home.py: renders 200 with empty temp DB (patch app.DB like
tests/test_picks_view.py does, MB_DATA_DIR temp dir, no network), renders with a few inserted pick_log/events/news rows and
shows them, escapes '<script>', and ensures the dashboard never calls app_picks.candidates (patch to raise).

## Picks page (/picks) re-layout (app_picks._view + picks_view.render_rankings)
- Replace the stack of 4 separate filter forms with ONE sticky filter bar form (GET /picks) carrying all existing params with
  same names: date (Today/Tomorrow chips), league (All/NFL/NBA/NHL chips), market (select populated from markets present in
  legs + text fallback), sort, min_edge, model_filter, include_market_only, top, book, mode, size, stake, bankroll,
  include_disagreement, view=edges toggle. Keep semantics identical. Ticket-style chips: "Singles", "Lock 2", "Core 6",
  "10-leg", "12-leg", "16-leg" linking to existing params (tickets=1&size=N&book=Dabble&mode=hedge etc.).
- Page order: evidence strip → filter bar → KPI strip (counts: candidates, playable, model-supported, unsupported, excluded) →
  two rankings as compact sortable tables (Most likely to hit | Best value at offered price) with columns: #, Leg, Sport,
  Book, Line, Price, Prob, Market, EV/$1, Conf, badges (In both / market only / PAPER). Each row opens a drawer (template)
  containing EXACTLY the information currently in render_rankings' <details> (quote time, projection, margin, price, paper EV,
  confidence, Reasons for / Reasons against / What could make it fail as bulleted lists, Alternate lines table incl. 'no alt
  lines from feeds'), plus a "Price history" block: opening → current → closing (if final) from app_picks.movement (pass the
  text through; computed in app_picks, not picks_view) when the leg has a quote id 'q'. Keep the Dabble EV note.
- "What changed since last update" restyled as compact table (same data/cap).
- Ticket section (tickets=1): each built ticket a card with header KPIs (legs, P(all) independent, paper EV, below-threshold
  count), "Shared risk" chips per dependency cluster, weakest legs list, what must happen, failure scenario callout,
  replacement table, sensitivity line, cross-ticket exposure table. Same text content as render_tickets today.
- Existing heavy secondary sections (13 vs 16 Hedge comparison, rollover, Kalshi/Bovada alternatives, Ranked picks table,
  excluded, model-only, locked tickets, frozen pick scorecard, paper leads, evidence panel) go into collapsible <details>
  panels lower on the page in this order, with clear titles; keep their content. The wide 26-column app_picks.table(): make it
  class "tbl sortable", sticky first column, hide the technical columns behind a "Show all columns" toggle (CSS class on
  wrapper; default shows #, Leg, Line, Book, Model, Market, Model edge, Final p, Paper EV, Confidence, Line movement, CLV).
- paper_leads.render(): compact table (angle tag, player, selection, line, consensus no-vig, best price (book), result) under
  a PAPER ONLY title; keep 'INFO ONLY' wording.

## Other pages
- /games: old league_view(None) content, restyled game cards (keep markup classes used by app.js: .ob data-leg, data-toggle,
  .more, data-tech). Add sport filter chips. Wrap league_view output in a 120 s cache keyed by quotes max(id) and events
  max(updated_at) (it currently takes ~37 s; cache makes repeat loads fast). Do not change what it logs.
- /cappers: restyle: scoreboard as compact card table at top (hit rate/ROI/CLV formatted as %), entry form collapsed into a
  <details> "Add picks manually", picks list as sortable table. Keep 'Capper tracker' text.
- /lab: Learning loop card first, then v2 family tables in cards, consistent badges; tables .tbl. Keep strings.
- /ledger: KPI cards and bet list restyled only.

## Done criteria
All tests pass (existing 315+ plus new). `python3 -c "import app"` works. Do not run git (sandbox blocks .git). Do not start/stop
the server. Report: files changed, summary, any string you had to keep for tests, and anything you could not do.
