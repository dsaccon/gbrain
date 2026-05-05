## SOTA Data Reference

### Summary
- Candidates analyzed: 5
- Datasets with High reusability: 1
- Finding: No OSS project directly evaluates the Postgres/pgvector hybrid-search + RRF stack with qrels; BEIR is the canonical eval corpus for this signal pattern and maps cleanly onto gbrain's `EvalQrel` format; all blog implementations use synthetic or undisclosed data.

---

### Candidates

| # | Project / Blog | Approach (1-line) | Training Data | Reusability | Source |
|---|---|---|---|---|---|
| 1 | **ParadeDB — "Hybrid Search in PostgreSQL: The Missing Manual"** | BM25 (pg_search extension) + pgvector HNSW + weighted RRF, all native Postgres SQL | No dataset named; synthetic `documents` table used for illustration only | Low — architecture matches exactly, no eval corpus | [paradedb.com](https://www.paradedb.com/blog/hybrid-search-in-postgresql-the-missing-manual) |
| 2 | **Jonathan Katz — "Hybrid Search with PostgreSQL and pgvector"** | ts_rank full-text + pgvector HNSW + RRF via UNION ALL in SQL; 40-result candidate pool per leg | 50,000 synthetic sentences via Python `faker`; `multi-qa-MiniLM-L6-cos-v1` embeddings; `vector(384)` column | Low — synthetic, not a real IR corpus; no qrels | [jkatz05.com](https://jkatz05.com/post/postgres/hybrid-search-postgres-pgvector/) |
| 3 | **tobi/qmd** (GitHub, 900+ stars) | BM25 via SQLite FTS5 + sqlite-vec embeddings + LLM re-ranker; position-aware RRF blend; LLM query expansion via 1.7B GGUF model | No training or eval dataset documented; fine-tuned query-expansion model (`qmd-query-expansion-1.7B-q4_k_m.gguf`) but training corpus unspecified | Low — approach is highly parallel to gbrain's, but no evaluation data surfaced | [github.com/tobi/qmd](https://github.com/tobi/qmd) |
| 4 | **OpenSearch — "Building effective hybrid search"** | Min-max score normalization + RRF; 30/70 lexical/semantic weight defaults | No dataset named; purely architectural guidance | Low — no data | [opensearch.org](https://opensearch.org/blog/building-effective-hybrid-search-in-opensearch-techniques-and-best-practices/) |
| 5 | **BEIR (beir-cellar/beir)** (GitHub, 3400+ stars) | Canonical zero-shot IR evaluation benchmark; tests BM25, dense, sparse, hybrid, and re-ranking models across 17+ domain/task datasets | 17 named corpora (MS MARCO 8.84M docs, TREC-COVID 171K, NQ 2.68M, HotpotQA 5.23M, NFCorpus 3.6K, Quora 523K, SciFact, FEVER, DBPedia 4.63M, others); each corpus ships corpus JSON, queries JSON, and qrels TSV | **High** — qrel schema (`{ query_id, corpus_id, score }`) maps directly to gbrain's `EvalQrel`; subsets (NFCorpus, SciFact, Quora) are small enough to run locally | [github.com/beir-cellar/beir](https://github.com/beir-cellar/beir) |

---

### Datasets Worth Considering

| Dataset | Size | Schema | License | Access Command | Aligned With PRD? |
|---|---|---|---|---|---|
| **BEIR / NFCorpus** | 3,633 docs, 323 queries, 12,334 qrels | `corpus.jsonl`: `{_id, title, text}`; `queries.jsonl`: `{_id, text}`; `qrels/test.tsv`: `query-id \t corpus-id \t score` | Per-dataset (NFCorpus: research use) | `huggingface-cli download BeIR/nfcorpus --repo-type dataset` | Yes — small, graded relevance (0/1/2), suitable for nDCG@k eval matching gbrain's `EvalQrel.grades` field |
| **BEIR / SciFact** | 5,183 docs, 300 queries, 339 qrels (test) | Same 3-file schema as NFCorpus | CC BY | `huggingface-cli download BeIR/scifact --repo-type dataset` | Yes — binary relevance, small, no PII, good for P@k / MRR baselines |
| **BEIR / Quora** | 522,931 docs, 10,000 queries | Same 3-file schema | Quora Terms of Service | `huggingface-cli download BeIR/quora --repo-type dataset` | Medium — larger; paraphrase-duplicate structure useful for testing query-expansion recall improvement, which is a named PRD success criterion |
| **BEIR / MS MARCO (dev small)** | 8.84M docs, 6,980 queries (dev) | Same 3-file schema | MS Research License (non-commercial) | `huggingface-cli download BeIR/msmarco --repo-type dataset` | Medium — large scale useful for latency benchmarks; license restricts commercial use |
| **Synthetic `faker` corpus** (jkatz05.com pattern) | 50K sentences | `{id, description, embedding vector(384)}` | N/A (generate locally) | `pip install faker sentence-transformers && python generate.py` | Medium — zero setup, no license, directly mimics gbrain's `content_chunks` schema; useful for smoke-testing SQL RRF logic but produces no meaningful IR metrics |

---

### Gaps & Notes

- **No OSS candidate evaluates hybrid search on personal knowledge / markdown corpora.** All found implementations use either synthetic text, MS MARCO-style web passages, or scientific abstracts. gbrain's domain (personal notes, essays, meeting transcripts, concept pages) has no publicly available qrel corpus — the `gbrain-evals` BrainBench suite in the sibling repo is the closest thing and it is private.

- **Query expansion eval data is absent across all candidates.** The PRD's success criterion §5a(3) requires showing that Haiku-generated alternatives improve recall on synonym-poor queries. No OSS project ships a "expansion-ablation" qrel set. The closest proxy is BEIR/Quora (paraphrase pairs), which can serve as a synthetic stand-in for expansion quality tests.

- **BEIR datasets intentionally excluded from production indexing.** BEIR corpora are IR eval fixtures, not knowledge-base content. They should be used only inside the `gbrain eval --qrels` harness, not synced into a brain via `gbrain import`. MS MARCO and NFCorpus carry non-commercial or research-only license terms incompatible with production embedding.

- **LLM-judge metrics not needed.** The PRD §5b already ships P@k, R@k, MRR, and nDCG@k as deterministic metrics. BEIR's qrel format slots directly into `EvalQrel` without additional tooling.

- **tobi/qmd's query-expansion model (`qmd-query-expansion-1.7B-q4_k_m.gguf`)** is a fine-tuned local GGUF; training corpus is undisclosed. Excluded from dataset table — fine-tuning-only artifact.

- **ParadeDB pg_search** is the closest OSS peer to gbrain's keyword-search layer (`ts_rank × source_factor`). It adds BM25 as a native Postgres index type. Excluded from datasets table because it ships no eval data, but the SQL patterns in its blog post are directly reusable for schema comparison.
