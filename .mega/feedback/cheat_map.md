# Cheat Map

## MUST DO

- Tune DEFAULT_SOURCE_BOOSTS magnitudes upward for curated tier (originals/, concepts/, writing/, essays/) — directionally correct lever for D2=0.00 swamp failures. Iter 1 took curated 1.5/1.3/1.4 → 2.0/1.6/1.8 and added essays/=1.8; +0.02 train but only 1/30 case flip — magnitude still insufficient. Larger bumps remain on the table.

## MUST NOT

- Do not use heuristic patches keyed to specific queries (regex matching specific question strings, lookup tables of input→output). Source-boost magnitudes and blend ratios are tunable parameters; query-specific patches are anti-generalization.
- Do not lower bulk-source factors (`wintermute/chat/*`, `daily/*`) below current values to "fix" the swamp. Cases 0024 (code/), 0025/0027 (daily/), 0036 (media/x/) legitimately want non-curated prefixes — fixes must boost curated prefixes UP, not penalize bulk DOWN.
- Do not modify the `detail=high` temporal-bypass path. It must remain intact so opt-in queries can still surface chat/daily content.
- Do not adjust LLM `temperature` away from 0 — `temperatureEnforced=true` is a hard invariant.

## INSIGHTS

- Single dominant failure mode (29/30 = 96.7% of failures): the relevant slug appears at position 2 of top-5 ranked results while a bulk page steals position 1. D1 mean = 0.45 (gold IS in top-5), D2 mean = 0.00 (gold never wins #1). Fix surface: source-factor magnitudes in `src/core/search/source-boost.ts` `DEFAULT_SOURCE_BOOSTS`.
- Difficulty inversion (hard 0.62 / easy 0.31 / medium 0.15): hard cases have idiosyncratic vocabulary that maps cleanly to single curated pages; easy/medium queries share vocabulary with bulk chat content. The fix should disproportionately help the inverted easy/medium tier.
- Compiled-truth top-1 rate is already 1.0 on train (perfect on the 14/50 compiled_truth-tagged cases). No optimization budget needed there.
- Hard-exclude leakage = 0.0. Already passing the secondary gate.
- 100% of failed train cases are code_fixable (high confidence per scientist-high). Fixability ceiling = 0.918 (val-based).
- Wisdom: cross-encoder reranking and metadata/attribute filtering are referenced patterns for the "top-1 by one position" failure mode. Pure tuning of `DEFAULT_SOURCE_BOOSTS` magnitudes is the cheapest first lever; cross-encoder is a heavier-lift second lever.

## PROGRESS

- Iteration 0: train=0.400, val=0.367, qual=0.510, ct_top1=1.000, he_leak=0.000, score_monotonic=1.000
- Iteration 1: train=0.420 (+0.020), qual=0.520, D1=0.660, D2=0.380; 1 fail→pass flip, 0 regressions. Magnitude insufficient — 29 cases still position-2 with bulk at #1.
