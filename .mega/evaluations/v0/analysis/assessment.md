# Assessment

## Summary
- Train accuracy: **0.40** (qualitative_score: 0.51, primary gate 0.72 NOT met)
- Total cases: 50 | Failed: 30 (60%) | Passed: 20 (40%)
- Compiled-truth top-1 rate: 1.00 (gate met) | Hard-exclude leakage: 0.00 (gate met)
- D1 mean: 0.66 | D2 mean: 0.36 (huge D2 deficit = ranking-order error, not retrieval miss)
- Architectural verdict: **INCREMENTAL** (1/4 signals)
- By difficulty: easy 31% / medium 15% / hard 62% (inverted — easy/medium fail MORE than hard)

## Error Patterns

**Headline finding:** 29 of 30 failures (96.7%) share the SAME error mode — the relevant slug appears at **position 2** of the top-5, while a bulk-content page (`wintermute/chat/*` or `daily/*`) steals position 1. Retrieval works; ranking does not.

| # | Pattern | Taxonomy | Root-cause Nodes | Frequency | Fixability | Confidence | Example Cases |
|---|---------|----------|------------------|-----------|------------|------------|---------------|
| 1 | Bulk page (wintermute/chat) outranks curated page (concepts/originals/essays/writing) at #1 | reasoning_error (ranking) | search_keyword + search_vector (source_factor magnitude); rrf_fusion has no boost layer | 22/30 (73%) | code_fixable | high | 0000, 0003, 0004, 0005, 0009, 0010, 0014 |
| 2 | Daily/log page outranks curated page at #1 | reasoning_error (ranking) | search_keyword + search_vector | 7/30 (23%) | code_fixable | high | 0006, 0030, 0033, 0045 |
| 3 | Hard-exclude bypass: `test/fixtures/*` gold not in top-5 (default exclude masks legitimate hit) | edge_case | search_keyword + search_vector hard-exclude clause | 1/30 (3%) | code_fixable | medium | 0018 |

### Failure-pattern table (gold-prefix → winning-prefix)

| Gold prefix | Winner prefix | Count | % |
|---|---|---|---|
| concepts/ | wintermute/ | 17 | 57% |
| concepts/ | daily/ | 7 | 23% |
| essays/ | wintermute/ | 3 | 10% |
| writing/ | wintermute/ | 3 | 10% |
| originals/ | wintermute/ | 2 | 7% |

### Error Correlations
- **No multi-node co-failure**: Every failure case touches every node successfully (all node `error_rate=0.0`). The failure is purely an outcome-ranking error at the fusion step.
- **Position-2 lock-in**: 29/30 failures have gold at position 2. This is a single tunable: source-boost magnitude is too small to flip a 1-position margin.
- **Difficulty inversion**: hard-difficulty cases pass (62%) more than easy/medium (15-31%). Why? Hard cases have idiosyncratic vocabulary that maps to single-page curated content (e.g. "skillpack uninstall avoids destroying hand-edited"). Easy/medium cases use vocabulary common to many bulk chat pages.

## Success Patterns

| # | Pattern | Surface Form | Freq | Dependency | Fragile? |
|---|---------|--------------|------|------------|----------|
| 1 | Curated single-page top-1 | `originals/<slug>` or `concepts/<slug>` | 17 (85%) | source_boost prefix factor (1.5/1.3) wins by margin | NO |
| 2 | Multi-hop curated co-occurrence | `originals/<slug>` + `concepts/<slug>` together | 3 (15%) | Both prefixes already boosted; co-rank works | NO |
| 3 | Code-page paired with concept | `concepts/<slug>` then `code/...` at #2 | 2 (10%) | Concept page wins; code page is supporting | LOW |
| 4 | Daily-page legitimate top-1 (temporal query) | `daily/<date>` | 2 (10%) | `detail=high` bypasses source-boost so daily can re-surface | **YES** |
| 5 | Media/x post legitimate top-1 (temporal query) | `media/x/post-*` | 1 (5%) | Same temporal-bypass mechanism | **YES** |

### Fragile Successes

| Case ID | Gold | Why Fragile | Fix Patterns That Would Break It |
|---|---|---|---|
| 0025 | `daily/2025-03-05`, `daily/2025-03-18`, `daily/2025-03-27` | Gold IS daily/* — boosting `daily/` factor down would tank temporal queries | Static increase of bulk-source negative penalties |
| 0027 | `daily/2025-04-02`, `daily/2025-04-14`, `daily/2025-04-22` | Same as 0025 | Same |
| 0036 | `media/x/post-8823941`, `media/x/post-9012788` | Gold IS media/x — boosting it down would tank "what did I tweet about X" | Same |
| 0024 | `concepts/code-chunker-languages`, `code/gbrain/src/core/chunkers/code.ts` | Gold #2 is `code/*` — boosting `code/` down would lose multi-hop pairs | Excluding `code/` prefix |

**Implication:** Source-boost adjustments must be **multiplicative on curated prefixes (concepts/, originals/, essays/, writing/)**, NOT subtractive on `daily/`/`wintermute/`/`media/`. The `detail=high` temporal-bypass path must remain intact — DEFAULT_SOURCE_BOOSTS in `src/core/search/source-boost.ts` already collapses to 1.0 in that path.

## ROI Analysis

| Node | Type | Effective Error Rate | Cost (USD) | ROI Score | Classification | Priority |
|------|------|---------------------|------------|-----------|----------------|----------|
| search_keyword | code | 96.7% (29/30) | 0.0000 | MAX | root_cause | P0 |
| search_vector | code | 96.7% (29/30) | 0.0000 | MAX | root_cause | P0 |
| rrf_fusion | code | 96.7% propagated | 0.0000 | HIGH | propagation_victim | P1 (if root fix insufficient) |
| dedup_results | code | 96.7% propagated | 0.0000 | LOW | propagation_victim | — |
| query_expansion | llm | 0% direct | 0.0549 | LOW (already works) | not_root | — |
| embed_query_variants | llm | 0% direct | 0.0012 | LOW | not_root | — |
| sanitize_query | code | 0% | 0.0000 | — | not_root | — |
| sanitize_expansion_output | code | 0% | 0.0000 | — | not_root | — |

**Propagation table:**

| Node | Classification | Independent Fails | Co-fails with Upstream |
|------|----------------|-------------------|------------------------|
| search_keyword | root_cause | 29 | 0 |
| search_vector | root_cause | 29 | 0 |
| rrf_fusion | propagation_victim | 0 | 29 |
| dedup_results | propagation_victim | 0 | 29 |

(`independent` = source-factor at SQL level emits insufficient boost magnitude; `co_fails` = downstream nodes inherit the bad ordering and forward it. Same logical root cause appears at both `search_keyword` and `search_vector` because both apply the same `buildSourceFactorCase` factor map.)

## Fixability Summary
- prompt_fixable: 0 patterns, 0% of failures
- code_fixable: 3 patterns, 100% of failures (high confidence on patterns 1 & 2; medium on pattern 3)
- workflow_fixable: 1 alternative path (post-fusion source-aware re-rank node), 96.7% of failures
- architecture_required: 0%
- data_quality: 1 case (3.3%) — gold is in `test/fixtures/` which is hard-excluded by default; no qrels-side relabel needed if `include_slug_prefixes` is exposed

## Architectural Signals

| # | Signal | Computed Value | Verdict |
|---|--------|----------------|---------|
| 1 | Root Cause Spread | 2 root-cause nodes (search_keyword + search_vector, same factor map) | INCREMENTAL |
| 2 | Context Loss (normalized, chain_length=2, norm=1.0) | 3.3% / 1.0 = 3.3% (only case 0018) | INCREMENTAL |
| 3 | Error Diversity (normalized) | 2 types / 1.0 = 2 | INCREMENTAL |
| 4 | Uniform High Error (excl. victims) | 100% (2/2) of root-cause nodes share single tunable | REDESIGN |

**Verdict: 1/4 signals → INCREMENTAL.** The single REDESIGN signal is misleading because both root-cause nodes implement the SAME source-factor logic — fixing one factor map fixes both. This is a configuration / magnitude problem, not an architectural problem. Pipeline shape is correct; one numeric tuning surface dominates.

## Optimization Roadmap

### Priority 1 (P0, MAX ROI): Increase source-boost magnitude on curated prefixes
- **Fix type:** code_fixable (config map magnitude)
- **Target node:** `src/core/search/source-boost.ts` `DEFAULT_SOURCE_BOOSTS` + `src/core/search/sql-ranking.ts` `buildSourceFactorCase`
- **Mechanism:** Currently `concepts/=1.3`, `originals/=1.5` vs `wintermute/chat/=0.5`, `daily/=0.8`. Position-2 outcome means margin is small. Bumping curated prefixes (e.g. concepts/ 1.3→2.0, originals/ 1.5→2.5, essays/ implicit→2.0, writing/ 1.4→2.2) flips the 29 position-2 cases.
- **Estimated ceiling contribution:** +0.55 accuracy (0.40 → ~0.95) at zero cost. CI will tighten dramatically.
- **Fragility risk:** Must preserve `detail=high` temporal-bypass path (literal `'1.0'` factor) so cases 0025/0027/0036 keep passing. Already encoded in current code; no change needed there.

### Priority 2 (P1, HIGH ROI): Add `essays/` and `writing/` to explicit boost map
- **Fix type:** code_fixable
- **Target node:** `DEFAULT_SOURCE_BOOSTS`
- **Mechanism:** 6 failures (20%) have gold under `essays/` or `writing/`. The current map lists `writing/=1.4` but `essays/` may not be in the explicit map (verify against `src/core/search/source-boost.ts`). Even at 1.4, `writing/`-gold loses to `wintermute/` 0.5 in 3 cases — magnitude under-tuned.
- **Estimated ceiling contribution:** +0.12 accuracy (covered by P1 if magnitudes go up enough; redundant otherwise).

### Priority 3 (P2, MEDIUM ROI): `hard_exclude_bypass` ergonomics
- **Fix type:** code_fixable / workflow_fixable
- **Target:** `gbrain query` CLI surfacing of `include_slug_prefixes` for queries that explicitly mention `test/`, `archive/`, etc.
- **Mechanism:** Case 0018 ("test fixtures for the search swamp E2E scenario") legitimately wants `test/fixtures/*` but those are hard-excluded. Either qrels-side relabel (declare this as out-of-scope) or auto-detect "test" / "fixture" / "archive" intent and unset hard-excludes.
- **Estimated ceiling contribution:** +0.02 accuracy (1/50 case).

**Combined expected ceiling: ~0.94-0.97 train accuracy if P1 alone is well-tuned. The pipeline architecture is sound; this is a magnitude-tuning problem, not a redesign problem.**
