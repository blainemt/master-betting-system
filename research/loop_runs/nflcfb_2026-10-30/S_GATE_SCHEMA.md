# Wave S gate handoff
Slate builder consumes N_GATE.json / C_GATE.json here, fail-closed if absent.
Schema: {"markets":[{"market":"player_receptions","family":"exact exported family","decision":"PROMOTED","evidence":"repo-relative existing evidence path"}]}.
Only explicit PROMOTED or go decisions match exact market/family. A gate is necessary, not sufficient: fresh exact event prediction, price, pregame and injury checks also required. Do not create a go gate without standing statistical evidence. N/C SUMMARY prose is shown as readiness, never loosely parsed for approval.

Optional exact game prediction handoff in daily prediction JSON: `game_contracts` array with event_id (ESPN), market (same as saved quote), selection, line, family, probability, features_asof (strict earlier PT day), inputs. Builder will never create a margin SD or copy implied odds into Model %. Fresh read-only saved DK game quotes can match these contracts. Unmatched ESPN/Kalshi game markets remain raw research context.
