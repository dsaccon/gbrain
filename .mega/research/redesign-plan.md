# Redesign Plan — `hybrid_query` (post-iter-4 stagnation)

## Trigger

- 3 consecutive iterations stagnant at train=0.42, val=0.333.
- Scientist verdict: **REDESIGN** (assessment at `.mega/evaluations/v4/analysis/assessment.md`).
- Single concentrated failure mode (29/29 failures): rank-1 inversion where a
  bulk-tier distractor (chat/, daily/, media/x/) outranks the curated expected
  page that is itself recalled at rank 2 or 3. Both `search_keyword` (ts_rank)
  and `search_vector` (cosine) place the distractor first; RRF cannot recover
  when both votes agree.

## Current architecture (8 nodes)

```
sanitize_query → query_expansion → sanitize_expansion_output
                ↓
              query_variants
                ↓
     ┌──────────┴──────────┐
embed_query_variants     search_keyword
     ↓                      │
search_vector × N           │
     └──────────┬──────────┘
                ↓
            rrf_fusion
                ↓
            dedup_results
                ↓
            SearchResult[]
```

Score-flow: `ts_rank * source_factor` (keyword path) and
`cosine * source_factor` (vector path) are **independent multiplicative
signals**. RRF + cosine re-score blend two scalars per (query, doc) pair.
There is no node that scores the (query, doc) pair **jointly**.

## Why magnitudes are exhausted

- Bulk chat bodies contain query phrases ~9× verbatim → ts_rank is 5–10× the
  curated value. cosine on those bodies is ~0.05–0.10 above the curated value.
- `source_factor` is a constant multiplier per-prefix. To flip rank-1, the
  multiplier must exceed the raw-score differential.
- Iter 1 raised curated boosts to 2.0/1.6/1.8/1.8 (gain: +0.02 train).
- Iter 2 went to 3.5; broke intra-curated rank order (regression).
- Iter 3 added bulk negative-boost (no-op).
- Iter 4 shifted RRF blend 0.7/0.3 → 0.4/0.6 + lifted COMPILED_TRUTH_BOOST
  2.0 → 3.0 (no-op). Vector path also loses on these adversarial chat bodies
  because the chat embedding sits near the query embedding.
- Realistic ceiling on this synthesized data with constant multipliers:
  ~0.42. The named cheatmap lever (cross-encoder rerank) is the only
  remaining structural option.

## Proposed change

Add ONE new node, `rerank_results` (LLM type), as the **9th and final
post-dedup stage**. It operates on the joint (query, doc) pair via a single
Claude Haiku 4.5 call, returning the reordered slug+chunk_id list of the
top-K candidates.

### New architecture

```
sanitize_query → query_expansion → sanitize_expansion_output
                ↓
              query_variants
                ↓
     ┌──────────┴──────────┐
embed_query_variants     search_keyword
     ↓                      │
search_vector × N           │
     └──────────┬──────────┘
                ↓
            rrf_fusion
                ↓
            dedup_results
                ↓
        rerank_results  ← NEW (LLM, Haiku 4.5, temp=0)
                ↓
            SearchResult[]
```

### Node spec — `rerank_results`

| Field | Value |
|-------|-------|
| `id` | `rerank_results` |
| `type` | `llm` |
| `file` | `src/core/search/rerank.ts` (new) |
| `function` | `rerankResults` |
| `model` | `claude-haiku-4-5-20251001` |
| `temperature` | 0 (enforced by bridge monkey-patch) |
| `max_tokens` | 400 |
| `input` | `(query, top_K_candidates)` where K = `min(10, deduped.length)` |
| `output` | reordered SearchResult[] (rerank applied to top K, tail of list preserved) |
| `tool_use` | `rerank_candidates` tool with `ranked_slug_ids: string[]` |
| `gated when` | `detail === 'high'` (preserves temporal-bypass for 3 fragile cases) OR API key missing OR call fails (graceful fallback) |

### Why LLM-as-cross-encoder vs ONNX cross-encoder

Both options were considered. Rationale for LLM:

- **No new heavy deps.** `@anthropic-ai/sdk` is already in the project; ONNX
  models would require `onnxruntime-node` (~80MB binary) + a 100–400MB model
  file inside the eval-bridge process.
- **Joint scoring property is what matters.** The cheatmap's wisdom step 1
  centers on "score (query, document) pairs jointly rather than independently."
  An LLM that reads query + N candidates simultaneously and emits a ranking
  satisfies that property as cleanly as a fine-tuned cross-encoder. This is
  the canonical pattern used by Cohere Rerank, Voyage Rerank, RankGPT,
  RankLLM in the SOTA literature.
- **Same provider as `query_expansion`.** Existing token-tracking + temp=0
  monkey-patch in `.mega/bridge/run_hybrid_query.ts` works without changes.
- **Failure modes are well-understood.** Hallucinated slugs not in candidate
  set → drop. Call fails → fall through to pre-rerank ranking. Same defensive
  pattern as `expandQuery`.

### Why post-dedup (vs replacing dedup)

- Dedup's compiled-truth guarantee + per-page caps are functioning correctly
  (compiled_truth_top1_rate = 1.0 in iter 4). The dedup-output is a clean,
  deduplicated, page-level top-K — exactly what a reranker wants as input.
- Inserting rerank BEFORE dedup would force the LLM to look at duplicate
  chunks of the same page, wasting tokens.

## Expected impact on error categories

From assessment.md:

| Pattern | Frequency | Mechanism | Rerank cure? |
|---------|-----------|-----------|--------------|
| `bulk_chat_outranks_curated` | 22/29 (76%) | chat body has query verbatim → high ts_rank + high cosine | **Yes** — joint scorer reads query "what I said about thin harness fat skills" + chat dump that mentions "thin harness fat skills" 9× alongside the actual essay; LLM picks the essay |
| `bulk_daily_outranks_curated` | 7/29 (24%) | daily note body has query phrase | **Yes** — same mechanism |

The 3 fragile temporal successes (0025, 0027, 0036) come in via
`category=temporal` → bridge sets `detail='high'` → reranker is bypassed.
Their existing rank order is preserved.

## Cost/latency budget

| Metric | Pre-redesign (iter 4) | Post-redesign (estimated) | Δ |
|--------|----------------------|---------------------------|---|
| avg latency / case | 119ms | ~720ms | +600ms (+5×) |
| total tokens / case | ~1040 (Haiku 21k+62 / OpenAI 283 = avg ~1040 across 50 cases) | ~1640 | +600 (+58%) |
| total cost / case | $0.00112 | ~$0.00200 | +$0.00088 (+78%) |
| total run cost (50 cases, train) | $0.056 | ~$0.10 | +$0.044 |

**Assumptions:**
- Rerank input ≈ original query (~30 tokens) + 10 candidates × ~50 tokens
  body preview = ~530 input tokens. Output ≈ JSON list of 10 slugs ≈ 100
  output tokens. Haiku 4.5 pricing $0.80/M input, $4.00/M output:
  $0.000424 + $0.000400 ≈ $0.0008/case.
- Latency: Haiku 4.5 typical p50 ≈ 500–800ms for ~600 token round-trip.
- Reranker bypassed for `detail=high` cases (~6/50) → effective avg slightly
  lower than the +600ms quoted.

**Trade-off justification:** The pipeline is at a hard ceiling at 0.42 train
accuracy. Constant-multiplier tuning has been demonstrated unable to break
through. The ~5× latency increase and ~2× cost increase is bounded
(max 1 LLM call, max 400 tokens output, max 10 candidates). This is the
single recommended cheatmap lever and matches industry-standard
"rerank-after-retrieve" architecture (Cohere/Voyage rerank-3 patterns).

**Bounded design:** No agentic loop. Single LLM call with hard token cap.
Top-K = 10 (not unbounded). Candidate set comes from already-deduped
results (no rerunning of retrieval).

## Risk assessment

| Risk | Likelihood | Mitigation |
|------|-----------|-----------|
| LLM hallucinates slug not in candidates | medium | Drop hallucinated entries; if final ranked list is empty, fall through to pre-rerank order |
| LLM call fails (network, rate-limit, 5xx) | low | try/catch returning original list; same pattern as `expandQuery` |
| LLM ranks bulk pages first anyway | low | Haiku 4.5 with strict prompt naming the gold-vs-bulk distinction explicitly; if it still fails, that's a corpus-level issue (would have to give up redesign) |
| Temporal-bypass broken for 0025/0027/0036 | low | Reranker is gated on `detail !== 'high'`; bridge passes `detail='high'` for `category='temporal'` cases. Confirmed in `.mega/bridge/run_hybrid_query.ts:_categoryOptions` |
| Latency budget overrun for production callers (not eval) | medium | Reranker is opt-in via `opts.rerank` flag, default ON in bridge; production callers can set false. PRD documents the new opt. |
| Cost increase visible to users with many queries | low | Eval-only impact for now; gbrain users can opt out via `opts.rerank=false` |

## Validation plan

Run train + val concurrently:

```bash
mkdir -p .mega/logs
uv run python .mega/evaluate.py --data train --output .mega/evaluations/v5/      > .mega/logs/eval-train.log 2>&1 &
uv run python .mega/evaluate.py --data val   --output .mega/evaluations/v5_val/  > .mega/logs/eval-val.log 2>&1 &
wait
```

**Accept criterion:** val ≥ bestScore × 0.95 = 0.367 × 0.95 = 0.348.

If val is below, revert via `git checkout` on modified files.

## Files modified

- `src/core/search/rerank.ts` (NEW) — rerank node implementation
- `src/core/search/hybrid.ts` — wire reranker after dedup
- `src/core/search/expansion.ts` — refactor: extract Anthropic client builder shared by expansion + rerank (or keep separate; both use `new Anthropic()`)
- `.mega/bridge/run_hybrid_query.ts` — pass `rerankFn` through to `hybridSearch`
- `.mega/scan-result.json` — append `rerank_results` node
- `.mega/prd/prd-hybrid_query.md` — update Pipeline Architecture mermaid + node table
