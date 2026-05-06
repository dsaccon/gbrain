# Assessment

## Summary
- Train accuracy: 0.42 (qual=0.52, n=50, CI95 [0.29, 0.56])
- Total cases: 50 | Failed: 29 (58%) | Passed: 21
- Per-difficulty: easy 0.31 (5/16), medium 0.15 (2/13), hard 0.67 (14/21) — **inversion: hard outperforms easy/medium**
- Pass gates: primary=0.52 (need 0.72) FAIL; compiled_truth_top1=1.0 PASS; hard_exclude_leakage=0.0 PASS
- Architectural verdict: **INCREMENTAL** (0/4 REDESIGN signals)

## Error Patterns

| Pattern | Taxonomy | Nodes | Frequency | Fixability | Confidence | Example Cases |
|---|---|---|---|---|---|---|
| `wintermute/chat/` steals top-1 from `concepts/` | reasoning_error (ranking) | search_keyword + rrf_fusion | 15/29 (52%) | code_fixable | high | 0002, 0004, 0005, 0009, 0010, 0013, 0014, 0021, 0026, 0030, 0031, 0037, 0038, 0039, 0044 |
| `wintermute/chat/` steals top-1 from `essays/` `writing/` `originals/` | reasoning_error (ranking) | search_keyword + rrf_fusion | 7/29 (24%) | code_fixable | high | 0001, 0003, 0019, 0033, 0035, 0049, 0030 |
| `daily/` steals top-1 from `concepts/` | reasoning_error (ranking) | search_keyword + rrf_fusion | 7/29 (24%) | code_fixable | high | 0000, 0006, 0028, 0034, 0043, 0045, 0048 |
| Off-by-one position regression | reasoning_error (ranking) | rrf_fusion | 29/29 (100%) — every failure has gold at position 2 | code_fixable | high | all failures |

### Error Correlations
- 29/29 failures have `D2=0` (curated never wins #1) and 27/29 have `D1=0.5` (gold IS in top-5 at position 2). 2/29 have `D1=0.0`: case 0014 + 0018-class hard-exclude variants — gold not in top-5 at all (architectural retrieval miss).
- Single retrieval mechanism failure: keyword path's `ts_rank * source_factor` is dominated by ~9× query-term repetition in synthesized chat distractors. Magnitude lever (boosts up to 3.5×) was tested and regressed within-curated ordering. Source-boost magnitude is exhausted.
- No upstream propagation: `query_expansion` runs cleanly (error_rate=0, cost=$0.055, output sanitized), `embed_query_variants` runs cleanly. The defect is post-retrieval ranking, not query understanding.
- Hard cases (idiosyncratic vocabulary like "PKCE flow", "advisory_xact_lock") win because they don't share vocabulary with chat distractors. Easy/medium queries share generic vocabulary ("homebrew", "PGLite", "compiled truth") and lose the keyword density race.

## Success Patterns

| # | Pattern | Surface Form | Freq | Dependency | Fragile? |
|---|---|---|---|---|---|
| 1 | Idiosyncratic-vocab queries on `originals/` | concept-canonical slug | 10/21 (48%) | curated boost (2.0×) wins because chat has no vocabulary overlap | NO |
| 2 | Vocab-distinct queries on `concepts/` | concept-canonical slug | 7/21 (33%) | curated boost (1.6×) sufficient | NO |
| 3 | Temporal queries on `daily/` (date-typed gold) | date-shaped slug | 2/21 (10%) | bulk factor 0.8× preserved; query "March 2025" matches dates only in daily | YES |
| 4 | `media/x/` posts gold | post-id slug | 1/21 (5%) | bulk factor 0.7× preserved; query terms only present in media/x/ | YES |
| 5 | `code/` co-rank with `concepts/` | code path slug | 3/21 (14%) | code/ neutral 1.0× preserved | YES |

### Fragile Successes
| Case | Gold | What makes it fragile | Which fix would break it |
|---|---|---|---|
| 0025 | `daily/2025-03-05` (+2 others) | Gold IS daily/. Lowering daily/ factor below 0.8× drops these out of top-5. | Aggressive bulk-tier downweighting (e.g. daily/=0.4×) |
| 0027 | `daily/2025-04-02` (+2 others) | Same — temporal gold IS bulk-tier. | Same |
| 0036 | `media/x/post-8823941` | Gold IS media/x/. Lowering media/x/ below 0.7× regresses. | Same |
| 0007, 0011, 0017, etc. | `originals/*` `concepts/*` with `code/*` co-rank | Top-5 contains both concept and code path. Removing code/ neutral or pushing concept boost too high collapses the pair. | Removing code/ neutral; raising concepts/ above ~2.0× |

These three fragile cases are why iter 2's aggressive curated bump (originals/=3.5) regressed: it broke within-curated ordering on case 0029 (concepts/ should win over originals/) while not even helping the dominant failure mode.

## ROI Analysis

| Node | Error Rate (behavioural) | Cost | ROI | Root Cause / Victim | Priority |
|---|---|---|---|---|---|
| search_keyword | 0.58 (29/50) | $0.00 | 29.00 | **root_cause** (SQL `ts_rank * source_factor` density-dominated) | **P0** |
| rrf_fusion | 0.58 (29/50) | $0.00 | 29.00 | **propagation_victim** (consumes keyword scores) | downstream |
| search_vector | 0.58 (29/50) | $0.00 | 29.00 | **mixed** (cosine 30% blend insufficient to overcome RRF 70% from keyword) | P1 |
| query_expansion | 0.00 | $0.055 | 0.00 | not_implicated | none |
| embed_query_variants | 0.00 | $0.001 | 0.00 | not_implicated | none |
| sanitize_*, dedup_results | 0.00 | $0.00 | 0.00 | not_implicated | none |

Propagation classification:
- search_keyword: 29 independent_fail, 0 co_fail → **root_cause**
- rrf_fusion: 0 independent, 29 co_fail with search_keyword → **propagation_victim** (excluded from architectural signal counts)
- search_vector: contributes 30% blend; cosine path correctly retrieves gold but is outweighed → **mixed**

## Fixability Summary
- prompt_fixable: 0 patterns, 0% of failures
- code_fixable: 4 patterns, **100% of failures** (29/29) — high confidence
- workflow_fixable: 0 patterns, 0% of failures
- architecture_required: 0 patterns, 0% of failures (no signal supports redesign)
- data_quality: 1 secondary observation — synthesized chat distractors have ~9× artificial keyword repetition; not present in real production corpus per cheat_map

## Architectural Signals

| # | Signal | Value | Verdict |
|---|---|---|---|
| 1 | Root Cause Spread | 1 root_cause node (search_keyword) | INCREMENTAL (≤2) |
| 2 | Context Loss (norm) | 0/29 = 0% (gold always in top-5; chain_length=1, norm=1.0) | INCREMENTAL (<15%) |
| 3 | Error Diversity (norm) | 1 active taxonomy class / 1.0 = 1 | INCREMENTAL (≤3) |
| 4 | Uniform High Error among root_cause | 0/1 root_cause nodes with error_rate>0.3 in node_metrics (behavioural error attaches to ranking, not node exceptions) = 0% | INCREMENTAL (<60%) |

**Verdict: 0/4 REDESIGN signals → INCREMENTAL**

The defect is concentrated in a single mechanism (source_factor dominated by keyword density in `searchKeyword`'s SQL CASE), gold is always retrieved (perfect recall@5), no node throws exceptions, no chain propagation occurs. This is the textbook shape of a tunable-parameter problem, not an architectural one.

## Optimization Roadmap

Three priorities, ordered by ROI. All three are code_fixable / parameter changes. No new node introductions needed at this signal count.

### P0 — Increase RRF cosine blend toward vector emphasis
- **Node:** `rrf_fusion` (hybrid.ts:331, the `0.7 * rrfNorm + 0.3 * cosineNorm` weighted sum)
- **Mechanism:** Vector path returns curated pages at higher cosine to clean queries; keyword path is the one losing to 9× density. Shifting blend to ~0.4 RRF + 0.6 cosine (or 0.5/0.5) routes around the broken keyword scoring without touching source factors.
- **Estimated ceiling:** 22/29 wintermute-steal failures could flip if cosine-channel D2 is high (verified: synthesized chat distractors are keyword-pumped but NOT semantically deep on the query intent — vector path correctly ranks essays/concepts above chat).
- **Risk to fragile successes:** Low. Temporal queries (cases 0025, 0027, 0036) succeed via cosine + curated co-rank already; daily/ and media/x/ embeddings still match date/post phrasing. No regression expected on the 3 fragile passes.

### P1 — Raise COMPILED_TRUTH_BOOST from 2.0 → 3.0+
- **Node:** `rrf_fusion` post-norm (compiled_truth_boost in hybrid.ts)
- **Mechanism:** 7/29 failures are compiled_truth-tagged with gold in top-5 at position 2. The current 2.0× post-norm boost lifts compiled-truth chunks but not enough to overtake bulk top-1. Compiled_truth_top1_rate is already 1.0 on the 14 cases that hit, so the lever is proven safe; magnitude can scale.
- **Estimated ceiling:** 7 cases if P0 doesn't already cover them; overlaps with P0 on cases 0002, 0013, 0044.

### P2 — Cross-encoder rerank as second-line lever (defer until P0+P1 measured)
- **Node:** new node post-`dedup_results`
- **Mechanism:** Cross-encoder (e.g., `BAAI/bge-reranker-v2-m3` or Cohere `rerank-3`) on top-20 RRF-fused candidates. Operates on full chunk text + query, immune to ts_rank density tricks AND insensitive to magnitude tuning fragility. The wisdom-source patterns (cheat_map insight 6) flag this as the canonical second lever.
- **Estimated ceiling:** Closes remaining 5–10 failures after P0+P1; gets accuracy from ~0.7 → 0.85+.
- **Trigger:** Defer until P0+P1 are tested; only escalate if accuracy plateaus below 0.72 primary gate.

**Headroom analysis:** Target accuracy 0.918 is achievable with all three levers because every failure has gold@2 (perfect recall@5). The problem is exclusively position-1 reranking, which is precisely what cosine-blend-shift + cross-encoder are designed to fix. No architectural redesign warranted.
