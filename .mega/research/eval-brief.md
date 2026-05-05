# Eval Brief — `hybrid_query`

## 1. Task Framing

- Task type: ranked retrieval (information retrieval). The workflow takes a natural-language query and returns a slug-keyed ranked list. `[source: prd-hybrid_query.md §1]`
- Primary output(s) to be judged:
  - Ranked list of slugs (`SearchResult[].slug`) — the principal axis.
  - Position 0 chunk (`chunk_source == "compiled_truth"` for non-`detail=high` queries) — assertion-grade check. `[source: prd §5a.4]`

## 2. Metric Candidates

| Metric | Type | Definition or formula pointer | Why it fits this task | Source |
|--------|------|-------------------------------|-----------------------|--------|
| nDCG@k (graded) | deterministic / rank | `ndcgAtK(hits, grades, k)` | Primary IR metric when graded relevance is available; the standard for retrieval benchmarks. | `[source: src/core/search/eval.ts:131; benchmark-research.md §BEIR §MS-MARCO]` (primary) |
| Precision@k | deterministic / rank | `precisionAtK(hits, relevant, k)` | Direct measure of "fraction of top-k that are relevant"; readable, hard to game. | `[source: src/core/search/eval.ts:93; benchmark-research.md §1]` (primary) |
| Recall@k | deterministic / rank | `recallAtK(hits, relevant, k)` | Critical for query-expansion lift quantification; the Haiku expansion node exists to widen recall on synonym-poor queries. | `[source: src/core/search/eval.ts:103; prd §5a.3]` (primary) |
| MRR | deterministic / rank | `mrr(hits, relevant)` | Captures "how soon does the first relevant doc surface" — directly quantifies the swamp failure mode. | `[source: src/core/search/eval.ts:113; benchmark-research.md §MS-MARCO]` (primary) |
| Compiled-truth top-1 hit-rate | deterministic / position | For each row, check `hits[0]` is one of the `relevant` slugs AND its chunk is `compiled_truth`. Boolean. | Operationalizes prd §5a.4 (compiled-truth guarantee) and prd §5a.1 (swamp). | `[source: prd §5a.1, §5a.4; src/core/search/dedup.ts:168]` (primary) |
| Hard-exclude leakage | deterministic / set | Fraction of returned slugs whose prefix matches a default hard-exclude (`test/`, `archive/`, `attachments/`, `.raw/`) when `include_slug_prefixes` is unset. Lower is better. | Operationalizes prd §5a.5 (hard-exclude) — sanity check, gate on baseline. | `[source: prd §5a.5; src/core/search/sql-ranking.ts buildHardExcludeClause]` (diagnostic) |
| Latency p50 / p95 | deterministic / runtime | Wall-clock per query (ms), median + 95th percentile. | Cost / responsiveness target — the workflow has 1 LLM call (Haiku) + ≤2 embedding calls per query. | `[source: prd §8 expansion node, embedding.ts]` (secondary) |
| Cost per query | deterministic / runtime | Anthropic + OpenAI tokens × pricing. | Used for the cost-per-iteration tracker. | `[source: prd §3, §8]` (secondary) |

No LLM-judge metric is needed: every dimension above is computable from `(hits, relevant, grades)` plus runtime telemetry. `[source: src/core/search/eval.ts; prd §5b]`

## 3. Benchmarks Worth Aligning With

| Benchmark | Task match | Metric reported | Reference score | Link |
|-----------|-----------|-----------------|-----------------|------|
| BEIR (Natural Questions) | High — passage retrieval over a large corpus | nDCG@10 | BM25 = 0.305, Cohere best dense = 0.504 | `[source: benchmark-research.md §1; arxiv 2104.08663]` |
| BEIR (SciFact) | High — small smoke-test corpus | nDCG@10 | BM25 = 0.679, dense ≈ 0.65-0.70 | `[source: benchmark-research.md §1]` |
| MS MARCO Passage | High — keyword vs dense vs hybrid baseline | MRR@10 | BM25 tuned = 0.187, top hybrid = 0.43+ | `[source: benchmark-research.md §2; microsoft.github.io/msmarco]` |
| Hybrid Retrieval / TREC-COVID fusion paper | Medium — direct RRF vs single-modality comparison | nDCG@10 | RRF = 0.828 (+6.1% over dense, +14.9% over sparse) | `[source: benchmark-research.md §4; arxiv 2604.13728]` |
| MTEB Retrieval Subset | Medium — embedding-model selection reference | nDCG@10 | Gemini Embedding 2 leads at 67.71 | `[source: benchmark-research.md §5]` |

The BEIR / MS MARCO numbers are reference scores for sanity-checking that gbrain's keyword-only baseline is in the BM25 ballpark (≈0.30 nDCG@10) and the hybrid path lifts that ballpark by ≥5-10pts. Direct comparison is approximate (different corpora) but the relative ordering should hold.

## 4. Observed Eval Signals

From `src/core/search/eval.ts:runEval`: the existing harness scores `(hits, relevant, grades)` per query, returning per-query + mean P@k / R@k / MRR / nDCG@k. `k=5` default; `EvalConfig` lets the caller toggle strategy (`keyword | vector | hybrid`), expansion, RRF k, dedup thresholds. No explicit pass-fail gate is encoded; `runEval` returns the report and downstream code decides. `[source: src/core/search/eval.ts:172-212]`

From `src/commands/eval.ts`: the CLI surface adds A/B comparison (two `EvalConfig`s side-by-side). v0.25.0 adds `gbrain eval replay` which is a **proxy** metric (set-Jaccard@k between captured and current hits) — useful for regression detection but NOT IR ground-truth. `[source: src/commands/eval.ts; prd §5b]`

No `data-inspection.md` is available (`dataStatus == "synthesized"`). Observed-label-field analysis falls back to PRD §7 schema.

## 5. LLM-Judge vs Deterministic

Every output field in this workflow is structured (slug strings, numeric scores, chunk_source enum) — fully deterministic checks. `[source: prd §7 End-Output]`

| Output | Check | Mode |
|--------|-------|------|
| `SearchResult[].slug` rank order | set + rank arithmetic vs `relevant` | deterministic |
| `SearchResult[0].chunk_source` | string equality with `"compiled_truth"` (only for `detail != "high"`) | deterministic |
| `SearchResult[].score` ordering | monotonic check (descending) | deterministic |
| Hard-exclude prefix leakage | prefix string match vs `DEFAULT_HARD_EXCLUDES` | deterministic |

LLM-judge has **no role** in this workflow's eval. The downstream `query_expansion` node consumes Haiku, but the metric layer does not.

## 6. Pass Criteria Hints

None — eval-analysis will propose. Likely shape (for eval-analysis to refine):
- Primary gate: `mean_ndcg_at_k >= baseline_ndcg + Δ` (Δ to be set after v0 baseline measurement)
- Secondary gates: `mean_recall_at_k`, `compiled_truth_top1_rate`
- Sanity gates (don't drive optimization, halt if violated): hard-exclude leakage = 0 by default, latency p95 below a budget.

## 7. Open Questions

- Should the eval treat `expand=true` as a fixed config setting or ablate it (run both with-expansion and without-expansion baselines)? Eval-analysis to decide.
- For `metadata.grades` on synthesized rows, which grade scale (1-3 vs 0/1) should be canonical? eval-analysis to lock.
- Cross-encoder rerank (mentioned as an optimization surface in PRD §8) has no public benchmark integration in the existing harness; if it lands during optimization, eval-analysis must specify how it's tested.
