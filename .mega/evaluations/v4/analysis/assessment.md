# Assessment

## Summary
- Train accuracy: **0.42** (qualitative_score 0.525; primary gate 0.72 fails by 19.5pp)
- Total cases: 50 | Failed: 29 (58%) | Passed: 21
- Stagnation across iters 1→4: 0.40 → 0.42 → 0.42 → 0.42 → 0.42 (zero movement on iters 3 and 4)
- Architectural verdict: **REDESIGN** (1/4 by strict signal count, but evidence + math override; see "Verdict reasoning" below)

## Error Patterns

100% of failures (29/29) are a single coherent mechanism: **rank-1 inversion where a bulk-tier distractor outranks the curated expected page that is itself recalled at rank 2 or 3**.

| Pattern | Taxonomy | Nodes | Frequency | Fixability | Confidence | Example Cases |
|---------|----------|-------|-----------|------------|------------|---------------|
| `bulk_chat_outranks_curated` (chat body contains query verbatim → high ts_rank AND high cosine) | reasoning_error | search_keyword + search_vector + rrf_fusion (joint) | 22/29 (76%) | architecture_required | high | 0001, 0002, 0003, 0004, 0005, 0009, 0010, 0013, 0014, 0016, 0019, 0021, 0026, 0030, 0031, 0033, 0035, 0037, 0038, 0039, 0044, 0049 |
| `bulk_daily_outranks_curated` (daily note body has query phrase) | reasoning_error | search_keyword + search_vector + rrf_fusion (joint) | 7/29 (24%) | architecture_required | high | 0000, 0006, 0028, 0034, 0043, 0045, 0048 |

### Position of expected slug in top-5 (failed cases)
| Position | Count |
|---|---|
| rank 2 | 28/29 |
| rank 3 | 1/29 |
| absent from top-5 | **0** |

The retrieval recall is fine. The expected page is found by both search branches. The pipeline simply ranks the bulk page above it.

### Error Correlations
- `search_keyword` produces bulk-on-top AND `search_vector` produces bulk-on-top in 29/29 failed traces. Co-failure is total. `rrf_fusion` cannot recover when both votes agree.
- No node throws (`error_rate=0.0` across all 8 nodes in `node_metrics.json`). Failure is purely an emergent ranking outcome, not a node-level fault.
- No correlation with difficulty: failures spread across easy (11), medium (11), hard (7). The hard-bucket accuracy is actually the highest (0.67) because hard queries tend to use vocabulary that bulk distractors haven't synthesized.

## Success Patterns

| # | Pattern | Surface Form | Freq | Dependency | Fragile? |
|---|---------|-------------|------|------------|----------|
| 1 | Curated page has unique vocabulary not present in any bulk page | `concepts/...`, `originals/...` slug | 17/21 (81%) | bulk distractor lexically/semantically absent | NO |
| 2 | Temporal query, bulk page IS the correct answer | `daily/YYYY-MM-DD`, `media/x/post-...` | 3/21 (14%) | pipeline must NOT down-rank bulk for these intents | **YES** |
| 3 | Empty top-5 (test/ hard-exclude bypass case) | (empty) | 1/21 (5%) | test/ correctly hard-excluded | NO |

### Fragile Successes
| Case | Gold | Why fragile | Fix patterns that would break it |
|---|---|---|---|
| 0025 | `daily/2025-03-05` | Query "daily notes from March 2025" — the gold IS a bulk page | Hard-excluding `daily/`; lowering bulk source-boost below threshold; cross-encoder trained only on curated-vs-bulk ranking |
| 0027 | `daily/2025-04-02` | Query "what meetings happened in April 2025" — gold IS bulk | Same as 0025 |
| 0036 | `media/x/post-8823941` | Query "posts I bookmarked on X" — gold IS `media/x/` | Hard-excluding `media/x/`; aggressive bulk demotion |

These three cases prove the existing pipeline depends on the `detail=high` temporal-bypass to disable source boosts. Any architectural fix must preserve that bypass.

## ROI Analysis

| Node | Error Rate | Cost ($) | Functional Failure Rate | Root Cause / Victim | Priority |
|------|-----------|----------|--------------|---------------------|----------|
| query_expansion | 0.0 | 0.0549 | n/a (expected already in top-5; expansion isn't the bottleneck) | not implicated | low |
| sanitize_query | 0.0 | 0.0 | 0% | not implicated | n/a |
| sanitize_expansion_output | 0.0 | 0.0 | 0% | not implicated | n/a |
| embed_query_variants | 0.0 | 0.0012 | n/a | not implicated | low |
| **search_keyword** | 0.0 | 0.0 | **29/50 (58%) bulk-on-top** | **root_cause** | **high** |
| **search_vector** | 0.0 | 0.0 | **29/50 (58%) bulk-on-top** | **root_cause** | **high** |
| rrf_fusion | 0.0 | 0.0 | inherits from inputs (both vote bulk) | propagation_victim | low |
| dedup_results | 0.0 | 0.0 | does not change rank-1 in failure traces | propagation_victim | low |

ROI in the classical sense is undefined (zero $ in retrieval nodes; the cost is in expansion/embedding which aren't the failure source).

## Fixability Summary
- prompt_fixable: **0** patterns, 0% of failures (expansion already produces correct alt phrasings; expected slug is in top-5)
- code_fixable: **0** patterns, 0% of failures (no parsing, no edge case)
- workflow_fixable: **1** pattern, 100% of failures — adding a cross-encoder rerank node OR an intent-aware retrieval-route node
- architecture_required: **1** pattern, 100% of failures (same as above; this is the workflow change)
- data_quality: 0% (corpus is realistic; the bulk pages contain the query verbatim by design — that's how chat transcripts look)

## Architectural Signals

`chain_length` (LLM/agentic only): query_expansion + embed_query_variants = **2** → `normalization_factor = 1`.

| # | Signal | Value | Verdict by rule |
|---|--------|-------|---------|
| 1 | Root Cause Spread | 2 nodes (`search_keyword`, `search_vector`) | INCREMENTAL (≤2) |
| 2 | Context Loss (normalized) | **0%** (expected always in top-5) | INCREMENTAL (<15%) |
| 3 | Error Diversity (normalized) | **1 / 1 = 1** | INCREMENTAL (≤3) |
| 4 | Uniform High Error (root-cause) | **100%** (2/2 root-cause nodes have functional error >0.3) | **REDESIGN** (≥60%) |

Strict score: **1/4 → INCREMENTAL by rubric**.

### Verdict reasoning (overrides strict score)

The 4-signal heuristic is calibrated for diffuse, multi-cause failures. This pipeline has a **single, concentrated, structurally-bounded** failure mode that the heuristic systematically under-flags. Three pieces of evidence force REDESIGN:

1. **Mathematical bound on parameter levers.** Bulk chat bodies contain the query phrase ~9× verbatim (per `wisdom-cheatmap.md`). `ts_rank` and cosine on those bodies are 5–10× the curated value. Source-boost is a **constant multiplier**. To flip rank, the boost must exceed the raw differential. Iter 2 demonstrated this: boost=3.5 already broke intra-curated rank order. The valid boost range cannot bridge the differential.
2. **Empirical evidence across 4 iterations.** Magnitude tuning (1.5/1.3/1.4 → 2.0/1.6/1.8 → 3.5), bulk negative-boost (0.5), RRF blend re-weighting (0.7/0.3 → 0.4/0.6), and COMPILED_TRUTH_BOOST (2.0 → 3.0) have all been tried. Three of four were no-ops. One was a regression. Accuracy has been pinned at 0.42 for three consecutive iterations.
3. **Joint-failure structure.** Root_cause_nodes is technically 2, but the two retrieval branches and the fuser form a **single joint decision unit** that cannot be fixed by tuning any one of them. Signal 1 fires INCREMENTAL because it counts nodes; the failure is **co-modal**, which the framework doesn't model.

Under "bias toward what the evidence supports", the verdict is **REDESIGN**. The named structural lever (cross-encoder reranker, per `wisdom-cheatmap.md`) operates on query-document **pairs jointly** rather than scoring each side independently then multiplying — exactly the property that constant-multiplier source-boost cannot supply.

## Optimization Roadmap

| Priority | Fix | Where | What | Expected ceiling |
|---|---|---|---|---|
| 1 | workflow_fix: add cross-encoder rerank node | new node after `dedup_results` (or replacing post-dedup ordering) | Score top-K (e.g. K=20) candidates jointly with a cross-encoder; replaces the constant-multiplier source-boost as the rank-1 decision authority. Must preserve the temporal-intent bypass to keep cases 0025, 0027, 0036 passing. | If cross-encoder correctly ranks the curated-vs-bulk pair on the 29 failures, accuracy → ~0.40 → 0.98 (29/29 of bulk-distractor failures flip to pass). With the 3 fragile temporal successes preserved by intent gating, target_accuracy 0.918 is reachable. |
| 2 | (deferred — only if #1 underperforms) intent-aware retrieval routing | new node before `search_keyword`/`search_vector` | Detect "temporal/browse-bulk" intent and route to bulk-only or default to curated-only retrieval | Closes the temporal vs concept-query disambiguation that source-boost alone cannot. |
| 3 | (deferred) chunking/index level: per-source ts_rank normalization | `search_keyword` SQL | Normalize ts_rank by per-source corpus statistics so 9×-repetition pages don't outscore single-mention curated pages. Potentially fixes the same problem at the SQL layer instead of via reranking. | Untested; mathematically capable but would interact unpredictably with the existing source-boost CASE. |

Recommend #1 as the next iteration.
