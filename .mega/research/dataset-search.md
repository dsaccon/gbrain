# Dataset Search Results

## Summary

- Candidates: 5
- High relevance: 3
- Medium relevance: 2
- Recommended strategy: Open data first (BEIR subset + MS MARCO) for IR evaluation, supplemented by synthetic qrels for the personal-knowledge-brain ranking specifics (source-boost, compiled-truth-guarantee) that no public dataset models.

## Dataset Candidates

| # | Name | Source | Size | Format | License | Relevance | Download Command |
| - | ---- | ------ | ---- | ------ | ------- | --------- | ---------------- |
| 1 | BEIR / Natural Questions (nq) | HuggingFace `BeIR/nq` | 764 MB (corpus 2.68M docs, 3,452 queries, qrels included in zip) | Parquet (HF) + JSONL/TSV (official zip) | CC-BY-SA 4.0 | High | `wget https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/nq.zip` or `huggingface-cli download BeIR/nq` |
| 2 | BEIR / SciFact | HuggingFace `BeIR/scifact` | 4.55 MB (5,183 docs, 1,109 queries) | Parquet (HF) + JSONL/TSV (official zip) | CC-BY-SA 4.0 | High | `wget https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/scifact.zip` or `huggingface-cli download BeIR/scifact` |
| 3 | BEIR / FiQA (Financial QA) | HuggingFace `BeIR/fiqa` | ~64K rows, small corpus | Parquet (HF) + JSONL/TSV | CC-BY-SA 4.0 | High | `wget https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/fiqa.zip` or `huggingface-cli download BeIR/fiqa` |
| 4 | MS MARCO Passage Retrieval | HuggingFace `mteb/msmarco` | 3.5 GB (8.84M passages, 503K train queries, 6,980 dev queries) | Parquet | License: Unspecified (verify before use; see microsoft.github.io/msmarco for terms) | High | `huggingface-cli download mteb/msmarco` |
| 5 | BEIR / Quora Duplicate Questions | HuggingFace `BeIR/quora` | 538K rows | Parquet (HF) + JSONL/TSV | CC-BY-SA 4.0 | Medium | `huggingface-cli download BeIR/quora` |

## Detailed Notes Per Candidate

### 1. BEIR/nq (Natural Questions)

The BEIR packaging of Google's Natural Questions is the strongest single match for this PRD's evaluation harness. The schema is `{_id, title, text}` for corpus and queries, with TSV qrels (`query-id, corpus-id, score`). This maps directly onto gbrain's `EvalQrel` format (`{query, relevant: string[]}`) after a one-step join. The 3,452 dev queries with ~1.2 relevant docs per query are realistic for evaluating P@k, R@k, MRR, and nDCG@k via `runEval`. The corpus (2.68M Wikipedia paragraphs) is a plausible stand-in for a large personal brain's `content_chunks` table. Auth: none required. The zip download bundles corpus + queries + qrels together.

### 2. BEIR/scifact

At 4.55 MB total, SciFact is the fastest dataset to integrate for smoke-testing the eval pipeline end-to-end. 5,183 documents and 1,109 queries with binary qrels. Same BEIR schema as NQ. Good for CI-gating the `gbrain eval --qrels` path without committing to a multi-GB corpus. CC-BY-SA 4.0, no auth.

### 3. BEIR/fiqa

FiQA (Financial Question Answering) has ~64K rows and covers a domain (personal finance, investment questions) that overlaps with knowledge-brain use cases. The qrels include graded relevance, making it directly suitable for nDCG@k. Useful for testing whether source-boost tuning generalizes beyond Wikipedia-like corpora. CC-BY-SA 4.0.

### 4. MS MARCO Passage Retrieval

The de-facto standard benchmark for passage ranking. 8.84M passages, 503K training queries with positive labels, and a 6,980-query dev set with human-annotated qrels. The scale (3.5 GB) means RRF-fusion and embedding latency benchmarks at production-representative corpus size are possible. The `mteb/msmarco` HF packaging is MTEB-compatible; the raw Microsoft release (https://microsoft.github.io/msmarco/) has fuller qrels (sparse; most passages have no label). License is unspecified in the HF card — the Microsoft Research license is academic/non-commercial only. **Verify before use in any commercial or training context.** No auth needed for download.

### 5. BEIR/quora (Quora Duplicate Questions)

538K question pairs with duplicate/non-duplicate labels. Models the query-expansion use case: given query Q, which alternative phrasings retrieve the same relevant documents? The PRD's `query_expansion` node generates `alternative_queries` to widen recall on "synonym-poor queries"; Quora duplicate pairs are a direct proxy for whether two phrasings are semantically equivalent and should retrieve the same docs. However, the corpus is question-pairs rather than document-chunks, so it requires transformation (treat each question as a document, duplicates as qrels) before it fits the `SearchResult[]` output schema. Medium relevance because of this shape mismatch.

## Download Instructions (High/Medium only)

**BEIR datasets (nq, scifact, fiqa, quora)** — no auth required:

```bash
wget https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/scifact.zip
unzip scifact.zip   # yields corpus.jsonl, queries.jsonl, qrels/test.tsv

wget https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/nq.zip
unzip nq.zip

wget https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/fiqa.zip

wget https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/quora.zip
```

Or via HuggingFace (Parquet, requires `pip install datasets`):

```bash
huggingface-cli download BeIR/scifact --repo-type dataset
huggingface-cli download BeIR/nq --repo-type dataset
huggingface-cli download BeIR/fiqa --repo-type dataset
```

**MS MARCO**:

```bash
huggingface-cli download mteb/msmarco --repo-type dataset
wget https://msmarco.z22.web.core.windows.net/msmarcoranking/collectionandqueries.tar.gz
```

**Post-download conversion for gbrain eval harness:**

```python
import csv, json
qrels = {}
with open("qrels/test.tsv") as f:
    for row in csv.DictReader(f, delimiter="\t"):
        qrels.setdefault(row["query-id"], []).append(row["corpus-id"])

queries_map = {q["_id"]: q["text"] for q in load_jsonl("queries.jsonl")}
output = [{"id": qid, "query": queries_map[qid], "relevant": docs}
          for qid, docs in qrels.items()]
json.dump({"version": 1, "queries": output}, open("qrels.json", "w"))
```

## Gap Analysis

- **Covered by existing data:** IR evaluation with keyword queries, passage-level relevance judgments (P@k, R@k, MRR, nDCG@k), RRF fusion benchmarking at scale, query-expansion synonym-recall testing via Quora pairs.
- **Requires synthesis:** (a) Source-boost ranking behavior — no public dataset has the `originals/ > concepts/ > writing/ > daily/ > chat/` namespace hierarchy that gbrain's source-aware SQL builds. Any evaluation of `buildSourceFactorCase` tuning requires a synthetic brain with realistic slug distributions. (b) Compiled-truth-guarantee dedup — public datasets have flat document corpora without gbrain's `chunk_source` taxonomy (`compiled_truth | timeline | body | code`). (c) Hard-exclude namespace filtering — `test/`, `archive/`, `attachments/` prefix filtering has no analog in BEIR/MARCO.
- **Recommended split:** 60% open data (BEIR/scifact for CI smoke tests, BEIR/nq + MS MARCO dev set for full IR-metric baselines) + 40% synthetic (a small seeded PGLite brain with realistic slug taxonomy to validate source-boost, compiled-truth, and hard-exclude logic — the pattern already used in `test/e2e/search-swamp.test.ts` and `test/e2e/search-exclude.test.ts`).
