# Cheat Map

## MUST DO

- Iter 1's modest curated bump (1.5/1.3/1.4 → 2.0/1.6/1.8 + essays/=1.8) is the highest train score so far (0.42). Stay near those magnitudes; the iter 2 aggressive bump (2.0→3.5 etc) regressed train to 0.400 and val to 0.333.
- **Add `wintermute/chat/` at 0.5 to DEFAULT_SOURCE_BOOSTS bulk tier** — the source-boost map predates a `openclaw/`-to-`wintermute/` data rename. Currently `wintermute/chat/*` is unmapped (factor 1.0) while `openclaw/chat/*` is mapped at 0.5. The data ships 22/50 train rows with `wintermute/chat/` distractors and 0/50 expected outputs. Adding the entry mirrors existing chat policy without affecting any expected-slug case.

## MUST NOT

- Do not use heuristic patches keyed to specific queries (regex matching specific question strings, lookup tables of input→output). Source-boost magnitudes and blend ratios are tunable parameters; query-specific patches are anti-generalization.
- Do not lower the EXPLICITLY-MAPPED bulk-source factors (`daily/`, `media/x/`, `openclaw/chat/`) below current values. Fragile-success cases (queries expecting daily/, media/x/, code/ as gold) need their bulk factors preserved.
- (Refined iter 2): `wintermute/chat/` is NOT a fragile-success prefix — 0/50 train rows have it as expected output. Adding it to the bulk tier at 0.5 is a config alignment fix (mirroring existing `openclaw/chat/` policy), not a swamp penalty.
- Do NOT keep pushing curated boosts higher than ~2.0×. Iter 2 (originals/=3.5 etc) regressed within-curated rank ordering on cases like 0029 where concepts/* should win over originals/*.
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
- Iteration 2: train=0.400 (-0.020), val=0.333 (vs v0=0.367, **-0.034**), qual=0.500, D1=0.640, D2=0.360. 0 fail→pass, 1 pass→fail. Aggressive curated bump (originals/=3.5) shifted within-curated ordering wrong — concepts/ should win over originals/ on case 0029. Failure mode insight: 22/30 train failures show a `wintermute/chat/` page at position 1, NOT mapped in DEFAULT_SOURCE_BOOSTS (factor 1.0).
