# Meta-Learning Report — mega-1777951878515

## Summary

- **Iterations**: 8 (of 10 budgeted)
- **Train accuracy**: 0.400 → 0.940 (Δ +0.540, +135%)
- **Val accuracy**: 0.367 → 0.967 (Δ +0.600, +163%)
- **Target**: 0.918 (val-anchored, auto-calibrated) — **MET** on both train and val
- **All deterministic gates pass**: `compiled_truth_top1=1.0`, `hard_exclude_leakage=0.0`, `score_monotonic=1.0`

## Extracted Strategies

| # | Symptom | Solution | Type | Verdict |
|---|---------|----------|------|---------|
| 1 | Curated essay/concept page outranked by lexically-overlapping bulk page (chat/daily) by exactly one position. | Tune `DEFAULT_SOURCE_BOOSTS` curated-tier multipliers upward (`originals/` 1.5→2.0, `concepts/` 1.3→1.6, `writing/` 1.4→1.8, add `essays/`=1.8). | code_fix | **marginal** (+0.02 train) |
| 2 | (after Strategy 1 still falls short) — apply MORE magnitude. | Aggressive curated boost (`originals/` 2.0→3.5, `concepts/` 2.5, `writing/` 3.0, `essays/` 3.0). | code_fix | **harmful** (-0.02 train, -0.03 val; shifted within-curated rank ordering wrong) |
| 3 | Source-boost map predates a data namespace rename — `wintermute/chat/` was unmapped (factor 1.0) while equivalent `openclaw/chat/` was at 0.5. | Add `wintermute/chat/`=0.5 to bulk tier; revert iter 2 magnitudes back to iter 1 values. | code_fix | **ineffective** (registered correctly but defeated by ~9× adversarial keyword density) |
| 4 | (after Strategy 3) — shift fusion weight to vector path (semantic, less sensitive to keyword density). | Cosine blend ratio `0.7*rrf + 0.3*cosine` → `0.4*rrf + 0.6*cosine`; `COMPILED_TRUTH_BOOST` 2.0 → 3.0. | code_fix | **ineffective** (D1 +0.01, qual +0.005, but no cases crossed pass threshold — adversarial chat body verbatim-contains query → high cosine too) |
| 5 | All independent-modality + fusion-blend tuning exhausted at ~0.42 train ceiling. Gold appears at rank 2 of top-5; bulk distractor steals rank 1. | **Structural redesign**: add 9th node `rerank_results` (Claude Haiku 4.5 cross-encoder, post-dedup, top-K=10) for joint (query, document) scoring. Bypass when `detail='high'`. | workflow_fix | **effective** (+0.46 train, +0.566 val) |
| 6 | LLM judge keying off raw scores; rerank fall-through paths (LLM failed / no API key / opts.skip) returned upstream cosine-blended scores that aren't monotonic in dedup-output order. | Extract `enforceMonotonicScores` helper; apply on every fall-through return path of the rerank function. | code_fix | **marginal** (~10 cases per-case-monotonic flipped to 1; net 0 train flips on this seed; cleanup) |
| 7 | Bare `\bwhen\b` regex in TEMPORAL_PATTERNS over-classified process-questions ("when does gbrain suggest...") as temporal → `detail=high` → rerank bypassed → bulk wins. | Narrow the regex to require a past-tense verb anchor (when did/was/were/had/happened/started/launched/met/etc). | code_fix | **marginal** (+0.02 train, 1 fail→pass on case 0002) |
| 8 | Bridge's `_categoryOptions` for `hard_exclude_bypass` set both `include_slug_prefixes` AND `detail=high`. The two mechanisms are independent: include-prefixes lets test/archive/* into results; `detail=high` bypasses source-boost AND rerank. Bundling them silently disabled rerank for users who only wanted the include-opt-in. | Decouple — keep `include_slug_prefixes` only, drop `detail=high`. | code_fix | **effective** (+0.06 train, +0.034 val, 3 cases flipped fail→pass) |

## Trajectory

**Factual.** Iters 1-4 attempted constant-multiplier tuning on the existing 8-node graph. All four converged at train ≈0.42 because the synthesized chat distractors contained ~9× verbatim repetition of query terms, producing both high lexical (ts_rank) AND high semantic (cosine) similarity that no constant-multiplier could overcome. Stagnation triggered at iter 3 (INCREMENTAL — re-curate and continue) and again at iter 4 (REDESIGN — structural change required). Iter 5 added a `rerank_results` node (cross-encoder via Haiku 4.5) that scores query-document pairs jointly. Single change: train 0.42→0.88, val 0.367→0.933 (target 0.918 EXCEEDED on val). Iters 6-8 were targeted bug-fixes on the redesign: monotonic-score enforcement on fall-through paths, intent-classifier regex tightening, and decoupling the include-prefixes flag from the temporal-bypass flag in the bridge harness. Final: train 0.94, val 0.967 — both axes exceed target.

**Recommended.** For a future hybrid-retrieval project with adversarial-density distractors:
1. **Skip constant-multiplier tuning** when the failure mode is "distractor wins position 1 by exactly one rank under high keyword AND semantic similarity". The multiplier ceiling is bounded by raw signal density; 2-3 iterations of magnitude tuning will not break it.
2. **Go directly to a structural change**: add a cross-encoder rerank node after dedup. For TypeScript/Bun pipelines, Claude Haiku 4.5 via Anthropic SDK is the lowest-friction implementation (single LLM call per query, ~10s wall-clock, no model-deployment infrastructure). For higher-throughput needs, ONNX-Runtime with BAAI/bge-reranker-base is the next tier.
3. **On every return path of the rerank function**, re-assign scores as `ceiling - i*step` so downstream judge prompts and deterministic monotonicity checks read score as a rank signal.
4. **Bypass rerank ONLY for genuinely temporal queries**; tighten any `\bwhen\b`-style regex to require a past-tense verb anchor.
5. **Keep per-category dispatch flags decoupled**: include-prefixes and temporal-bypass are independent mechanisms — never bundle them.
6. **Verify with both train and val at every structural change**; inspect per-case traces (not just summary aggregates) to catch asymmetries like "summary monotonic_rate=1.0 but per-case fail-counts > 0".

## Extracted Skills

| # | Name | Evidence |
|---|------|----------|
| 1 | Cross-encoder rerank as structural escape | iter 5: workflow_fix added 9th node, train +0.46, val +0.566 |
| 2 | Monotonic score reassignment on rerank fall-through | iter 6: code_fix on rerank.ts, all 5 fall-through paths fixed |
| 3 | Decouple-dispatch-flags rule | iter 8: bridge `_categoryOptions` decoupled, 3 cases flipped pass |
| 4 | Intent-regex tightening rule | iter 7: TEMPORAL_PATTERNS narrowed, 1 case flipped pass |
| 5 | Constant-multiplier-ceiling diagnostic | iters 1-4 anti-pattern: 4 iterations of magnitude tuning all hit the same 0.42 ceiling |

These are surfaced as `recommended_skills` (rec-1, rec-2) in the per-session entries of `.mega/feedback/projects/optim-20260506T044210468/curation-learnings.json` and will be materialized as global Claude skills via `mega-skill-synth` in Step 7c.

## Recommendations for Next Project

When the diagnostic signature is "gold at rank 2, bulk distractor at rank 1, identical across both retrieval modalities" — skip the magnitude/blend tuning phase entirely and go straight to cross-encoder rerank. The structural lever is what 4 iterations of tuning could not reach; recognizing the signal earlier saves ~50% of the iteration budget. Pair the redesign with `enforceMonotonicScores` from day one (don't wait for the judge to flag it post-hoc) and audit per-category dispatch options for silent flag-bundling before committing.
