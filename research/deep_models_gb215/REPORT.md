# GB-215 deep sequence models, all sports (shadow only)

Dec 30 2026 PT. Trainer: train_seq_gru.py, run on Runpod pod tnxn88y9pb1y45 (A40 GPU) after SSH access was restored.
Strict walk-forward by season (train on earlier seasons only). All rows game_date < 2026-12-28; holdout untouched. Nothing promoted live.
Ledger: multiple_testing_ledger_gb215.jsonl (23 rows). Shadow predictions: shadow/.

Existing deep models before this run: GPU residual MLP (mlp_res) main-line models for all 6 sports (GB-209, research/main_line_75), and the NBA player-prop Batch 22 study, which included a PyTorch transformer (trans_res) that trailed xgb_res.

See gb215_deep_results.json for full tier tables.
