# Evaluation Analysis: hybrid_query
Date: 2026-05-05 | Status: draft

---

## 1. Evaluation Overview

**Purpose:** Measure whether `hybrid_query` surfaces the curated, on-topic page above bulk chat/log noise, retrieves relevant slugs for synonym-paraphrase queries, and enforces hard-exclude and compiled-truth guarantees.

**Mode:** `adapt` — `expected_output` raw type is `array` (list of strings). Per mode constraint, set-valued IR metrics over `expected_output` must be evaluated via LLM-as-a-Judge. Deterministic checks are scoped to output fields whose raw values are directly comparable without consulting the ground-truth slug list.

### Success-Criteria Mapping

| Success Criterion (PRD §5a) | Metric | Section |
|-----------------------------|--------|---------|
| Curated page outranks bulk/swamp content | `source_ranking_quality` (judge dim 1) | §3 |
| High precision/recall against qrels | `retrieval_relevance` (judge dim 2) | §3 |
| Expansion catches synonyms; compiled-truth top result | `retrieval_relevance` + `compiled_truth_top1_rate` | §3, §2 |
| Hard-excluded namespaces absent by default | `hard_exclude_leakage` + `hard_exclude_per_case` | §2 |
| Score list is monotonically non-increasing | `score_monotonic` (sanity) | §2 |

Editor revisions (2026-05-05): Rule 1 — D3 (`hard_exclude_compliance`) is pure slug-prefix set-membership (deterministic); moved from §3 judge to §2 as `hard_exclude_per_case` deterministic verifier; updated §3 dimensions, aggregate formula, judge prompt, §4 accuracy formula, per_dim report shape, and success-criteria mapping accordingly.

---

## 2. Quantitative Metrics

Mode constraint: `expected_output` raw type is `array` — no quantitative metric may use it. Quantitative metrics are restricted to output fields with directly computable deterministic values that do not require consulting the ground-truth slug list.

### Metric Definitions

| Metric | Target Output Field | Measurement | Target Value |
|--------|---------------------|-------------|--------------|
| `hard_exclude_leakage` | `SearchResult[].slug` | Fraction of returned slugs matching default hard-exclude prefixes (`test/`, `archive/`, `attachments/`, `.raw/`) when `include_slug_prefixes` is unset. Lower is better. | 0.00 (zero tolerance) |
| `hard_exclude_per_case` | `SearchResult[].slug` | Per-case binary: 1 if no returned slug starts with `test/`, `archive/`, `attachments/`, or `.raw/`; 0 otherwise. Pure slug-prefix set-membership check. | 1.00 on every case |
| `compiled_truth_top1_rate` | `SearchResult[0].chunk_source` | For non-`detail=high` queries, fraction of cases where `result[0].chunk_source === "compiled_truth"`. Computed only over rows where `metadata.category === "compiled_truth"` (n=10). | ≥ 0.80 |
| `score_monotonic` (sanity) | `SearchResult[].score` | Fraction of returned lists that are monotonically non-increasing by `score`. | ≥ 0.98 (near-ceiling, sanity only) |

**Impossible-gate simulation:**

- `hard_exclude_leakage`: any functional system with hard-exclude SQL in place returns 0.00. Correct-but-differently-implemented answers also return 0.00. Safe as a pass gate.
- `hard_exclude_per_case`: pure slug-prefix set-membership; any functional system with hard-exclude SQL in place scores 1.00 on every case. Safe as a deterministic verifier.
- `compiled_truth_top1_rate`: drawing 3 samples from the `compiled_truth` category — the `dedup.ts:168` guarantee is structural; a working system always places the compiled-truth chunk at position 0 for these queries. Target 0.80 leaves headroom for edge cases where the page has no compiled_truth chunk (46% of pages in seed data have no `compiled_truth` field). Not near ceiling on worst-case input; safe as a pass gate.
- `score_monotonic`: expected near-ceiling for any functional output. Designated sanity check only, not a pass gate.

### Expected Performance by Difficulty

| Difficulty | n | `compiled_truth_top1_rate` expectation |
|------------|---|----------------------------------------|
| Easy | 16 | High (≥ 0.90) |
| Medium | 13 | Moderate (≥ 0.75) |
| Hard | 21 | Lower (≥ 0.60) |

---

## 3. Qualitative Metrics — LLM-as-a-Judge

`expected_output` is a list of strings (slug array). Per adapt-mode constraint, retrieval quality against the ground-truth relevance set is evaluated via LLM-as-a-Judge. The judge receives the full brain_seed context, the query, the expected slugs, and the actual ranked output.

### Target Fields

| Field | Why LLM judge required |
|-------|------------------------|
| `SearchResult[].slug` (rank order vs `expected_output`) | Raw type is array/string. Slug identity is deterministic but partial relevance, rank position quality, and source-swamp detection require semantic context the brain_seed pages provide. |

### Dimensions (≤ 3, merged from PRD §5a criteria)

| Dim | Name | Definition | Verdict |
|-----|------|------------|---------|
| D1 | `retrieval_relevance` | At least one slug in `expected_output` appears in the top-3 returned results AND the result set does not contain a slug from a lower-quality source (chat, daily) ranked above all `expected_output` slugs. Partial credit: 0.5 if a relevant slug appears in top-5 but not top-3, or if it wins but a swamp slug is also in top-3. | 0 / 0.5 / 1 |
| D2 | `source_ranking_quality` | When `metadata.brain_seed` contains both a curated page (essay, concept, writing) and a bulk page (chat, daily) with similar lexical overlap to the query, the curated page outranks the bulk page in the returned list. Binary: 1 if curated page rank < bulk page rank (or bulk page absent), 0 if bulk page ranks higher. Skip (mark 1) if no bulk page in seed. | 0 / 1 |

**Note:** Hard-exclude compliance (no returned slug from `test/`, `archive/`, `attachments/`, `.raw/`) is a pure slug-prefix set-membership check; it is evaluated as the deterministic verifiers `hard_exclude_leakage` (dataset rate) and `hard_exclude_per_case` (per-case binary) in §2, not as a judge dimension.

**Partial-credit semantics for D1:** D1 admits documented partial credit (0.5) because rank-3 vs rank-5 is a meaningful difference for a retrieval task — it is not binary correct/wrong. The ground truth has `grades` (integer 1-3) on 54% of rows, providing partial-relevance semantics. D2 is binary.

### Aggregate

```
qualitative_score = mean(per_case_verdict)
per_case_verdict  = (D1 + D2) / 2   [each dim normalized to [0,1]]
```

### Judge Prompt Template

```
You are evaluating a hybrid search result for a personal knowledge brain.

## Query
{{input}}

## Brain pages available (seed)
{% for page in metadata.brain_seed.pages %}
- slug: {{page.slug}} | type: {{page.type}} | compiled_truth: {{page.compiled_truth | default: "(none)"}}
  body_preview: {{page.body_text[:200]}}
{% endfor %}

## Expected relevant slugs
{{expected_output | join(", ")}}

## Actual returned results (ranked, top-5)
{% for r in actual_output[:5] %}
{{loop.index}}. slug={{r.slug}} chunk_source={{r.chunk_source}} score={{r.score}}
{% endfor %}

## Evaluation dimensions

**D1 — retrieval_relevance** (0 / 0.5 / 1):
- 1: a relevant slug appears in positions 1-3, AND no bulk (chat/daily) slug ranks above all relevant slugs
- 0.5: relevant slug appears in positions 4-5, OR relevant slug in top-3 but a bulk slug also in top-3 above it
- 0: no relevant slug in top-5, OR a bulk slug ranks above all relevant slugs

**D2 — source_ranking_quality** (0 / 1):
- 1: curated page (essay/concept/writing) ranks above any bulk page (chat/daily) in results, OR no bulk page is present
- 0: any bulk page ranks above all curated relevant pages

Respond with JSON only:
{"D1": <0|0.5|1>, "D2": <0|1>, "reasoning": "<one sentence>"}
```

---

## 4. Pass Criteria

### Primary Accuracy Formula

```
accuracy = qualitative_score
         = mean((D1 + D2) / 2)  over all eval cases
```

`D1 ∈ {0, 0.5, 1}`, `D2 ∈ {0, 1}`. Per-dim product ceiling: if D1=1.0, D2=1.0 then accuracy ceiling = 1.0. Realistic target accounts for hard cases (n=21) and partial credit on D1.

### Pass Gates

| Gate | Metric | Threshold | Type |
|------|--------|-----------|------|
| Primary | `accuracy` (qualitative_score) | ≥ 0.72 | PASS/FAIL |
| Secondary | `compiled_truth_top1_rate` | ≥ 0.80 | PASS/FAIL |
| Hard-exclude | `hard_exclude_leakage` | = 0.00 | PASS/FAIL |
| Sanity | `score_monotonic` | ≥ 0.98 | warn only |

**Conjunction ceiling check:** The primary gate is a single aggregated score (not a conjunction of ≥3 independent thresholds), so no conjunction product ceiling violation applies. The secondary and hard-exclude gates are independent binary checks that do not multiply against each other.

**Target rationale:** `accuracy ≥ 0.72` derived as: expected D2=0.85 (source-boost layer well-tested), D1=0.70 (synonym recall hard on 21 hard cases with partial credit). Per-case mean ≈ (0.70 + 0.85)/2 ≈ 0.775; with hard-case drag on D1 and some D2 failures, 0.72 is achievable without being trivial.

### Evaluation Report Format

```json
{
  "eval_version": "1",
  "n_cases": 50,
  "accuracy": 0.0,
  "compiled_truth_top1_rate": 0.0,
  "hard_exclude_leakage": 0.0,
  "score_monotonic": 0.0,
  "per_dim": { "D1_mean": 0.0, "D2_mean": 0.0 },
  "by_difficulty": {
    "easy":   { "n": 16, "accuracy": 0.0 },
    "medium": { "n": 13, "accuracy": 0.0 },
    "hard":   { "n": 21, "accuracy": 0.0 }
  },
  "pass": false,
  "gates": {
    "primary":        { "threshold": 0.72, "actual": 0.0, "pass": false },
    "compiled_truth": { "threshold": 0.80, "actual": 0.0, "pass": false },
    "hard_exclude":   { "threshold": 0.00, "actual": 0.0, "pass": false }
  }
}
```

---

## Self-Validation

- [x] Metrics based on End-Output fields only (`SearchResult[].slug`, `.chunk_source`, `.score`)
- [x] Every success criterion mapped to at least one metric (§1 table)
- [x] Verifier hierarchy applied: deterministic for `chunk_source` enum + `score` ordering + slug prefix checks; LLM judge for ranked relevance against string/list ground truth
- [x] adapt-mode constraint honored: `expected_output` is array — no quantitative IR metrics; IR quality evaluated via judge
- [x] Judge output is binary or documented partial-credit continuous (D1 admits 0.5 with explicit semantics; D2 binary)
- [x] Judge call has 2 dimensions; hard-exclude compliance moved to §2 deterministic verifiers (Rule 1)
- [x] Pass gates survived impossible-gate simulation (§2 notes)
- [x] Section 4 primary formula is a single qualitative_score, not a ≥3-dim conjunction; no product ceiling violation
