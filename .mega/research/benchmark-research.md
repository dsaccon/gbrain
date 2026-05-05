## Benchmark Research

### Summary
- Benchmarks/papers analyzed: 6
- High-alignment benchmarks: 3
- Usable metrics surfaced: nDCG@10, MRR@10, Recall@k, Precision@k, MAP, set-Jaccard@k
- Takeaway: BEIR is the canonical zero-shot IR benchmark (18 datasets, Apache 2.0, pip-installable) and maps directly onto the hybrid_query eval harness already in the codebase; MS MARCO Passage Ranking gives a concrete MRR@10 reference for keyword vs dense vs hybrid comparison; BRIGHT is the highest-signal gap detector for reasoning-heavy queries that keyword or vector retrieval alone fails.

---

### Candidates

| # | Benchmark / Paper | Year | Task | Dataset | Primary Metric | Baseline → SOTA | Alignment | Link |
| - | ----------------- | ---- | ---- | ------- | -------------- | --------------- | --------- | ---- |
| 1 | BEIR: A Heterogeneous Benchmark for Zero-shot Evaluation of Information Retrieval Models | 2021 (NeurIPS) | Zero-shot ad-hoc retrieval across 18 heterogeneous domains | 18 datasets (MSMARCO 8.84M docs, TREC-COVID 171K, SciFact 5K, DBPedia 4.63M, Quora 523K, HotpotQA 5.23M, and 12 more) | nDCG@10 (primary); Recall@100, MAP, MRR, P@k also computed | BM25 avg nDCG@10 = 0.409 → BGE = 0.497, Cohere = 0.504 | High | [arxiv](https://arxiv.org/abs/2104.08663) / [github](https://github.com/beir-cellar/beir) |
| 2 | MS MARCO Passage Ranking Leaderboard | 2018–ongoing | Passage ranking / re-ranking given BM25 top-1000 | MS MARCO passage collection (~8.8M passages, 808K training queries) | MRR@10 (primary); MAP, Recall@1000 | BM25 (tuned) MRR@10 = 0.187 → leaderboard leaders ~0.43+ | High | [leaderboard](https://microsoft.github.io/MSMARCO-Passage-Ranking-Submissions/leaderboard/) / [github](https://github.com/microsoft/MSMARCO-Passage-Ranking) |
| 3 | BRIGHT: A Realistic and Challenging Benchmark for Reasoning-Intensive Retrieval | 2024 | Retrieval requiring multi-step reasoning (coding, math, economics, psychology) | 1,385 real-world queries from StackExchange, LeetCode, math competitions | nDCG@10 | BM25 = 14.5 (short docs) / 11.4 (long docs) → Mira-Reasoning-Retrieval = 66.9 / 56.0 | Medium | [arxiv](https://arxiv.org/abs/2407.12883) / [huggingface](https://huggingface.co/datasets/xlangai/BRIGHT) |
| 4 | Hybrid Retrieval for COVID-19 Literature: Rank Fusion and Projection Fusion with Diversity Reranking | 2025 (arxiv) | Hybrid sparse+dense fusion (SPLADE + BGE) over scientific literature with RRF | TREC-COVID (171,332 docs, 50 expert queries, expanded to 400) | nDCG@10; ILD@10 (diversity); latency (ms) | Dense-only baseline → RRF fusion nDCG@10 = 0.828 (+6.1% vs dense-only, +14.9% vs sparse-only) | Medium | [arxiv](https://arxiv.org/abs/2604.13728) |
| 5 | MTEB: Massive Text Embedding Benchmark | 2022 (EACL 2023) | Text embedding evaluation across 56 tasks including retrieval (15 datasets) | 56 tasks, 15 retrieval datasets overlapping with BEIR; 1,000+ languages in MMTEB extension | nDCG@10 (retrieval category primary); task-specific metrics for others | BM25 (retrieval subset) competitive baseline; Gemini Embedding 2 leads at 67.71 nDCG@10 (retrieval subset avg, April 2026 leaderboard) | Medium | [arxiv](https://arxiv.org/abs/2210.07316) / [leaderboard](https://huggingface.co/spaces/mteb/leaderboard) |
| 6 | Query Expansion in the Age of Pre-trained and Large Language Models: A Comprehensive Survey | 2025 (arxiv) | Survey of query expansion evaluation across web search, biomedical, open-domain QA/RAG, code, and cross-lingual retrieval | References MS MARCO, TREC DL, BEIR, LoTTE as eval corpora | nDCG@10 (primary); Recall@1000 | Query2Doc expansion: 3–15% gains on MS MARCO/TREC DL over no-expansion baseline | Medium | [arxiv](https://arxiv.org/abs/2509.07794) |

---

### Datasets Worth Considering

| Dataset | Size | Schema | License | Access Command | Comes From |
| ------- | ---- | ------ | ------- | -------------- | ---------- |
| BEIR aggregate (18 datasets) | Varies: 5K–8.84M docs; 50–809K queries per split | JSONL: `{_id, title, text}` for corpus; `{_id, text}` for queries; TSV qrels `query_id doc_id relevance` | Apache 2.0 | `pip install beir` then dataset-specific ZIPs at `public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/<name>.zip` | BEIR paper |
| MS MARCO Passage | 8.84M passages, 808K training queries, 6,980 dev queries | TSV: passages + queries; JSON top-1000 BM25 candidates per query | MS Research License (free non-commercial) | `wget https://msmarco.z22.web.core.windows.net/msmarcoranking/collection.tar.gz` | MS MARCO Leaderboard |
| BRIGHT | 1,385 queries across 11 domains (coding, math, economics, psychology, etc.) | HuggingFace Dataset: `{query, pos_docs, neg_docs, domain}`; short and long document variants | Unspecified (publicly accessible via HF) | `from datasets import load_dataset; load_dataset("xlangai/BRIGHT")` | BRIGHT paper |
| TREC-COVID | 171,332 COVID-19 papers; 50 expert-annotated queries (expanded to 400) | JSONL corpus + CSV topics + TREC qrels | Public (NIST TREC standard) | Available via BEIR: `wget .../beir/datasets/trec-covid.zip` | BEIR / TREC 2020 |
| SciFact | 5,183 documents, 1,109 claims as queries | JSONL corpus + claim queries + rationale-level qrels | MIT License | `wget .../beir/datasets/scifact.zip` | BEIR |

---

### Metrics Worth Considering

| Metric | Definition (1-line or link) | Where Reported | Implementation Hint |
| ------ | --------------------------- | -------------- | ------------------- |
| nDCG@k | Normalized discounted cumulative gain: `DCG@k / IDCG@k` where `DCG@k = sum_i (2^rel_i - 1) / log2(i+1)`; handles graded relevance | BEIR, MTEB, BRIGHT, TREC-COVID paper, TREC DL | `from beir.retrieval.evaluation import EvaluateRetrieval` or use `src/core/search/eval.ts:131` (`ndcgAtK`) already in codebase |
| MRR@k | Mean Reciprocal Rank: `mean(1 / rank_of_first_relevant)` for k cutoff; binary relevance only | MS MARCO leaderboard; `src/core/search/eval.ts:113` | Already in codebase as `mrr(hits, relevant)` |
| Recall@k | Fraction of all relevant docs retrieved in top-k: `|relevant ∩ retrieved_k| / |relevant|` | BEIR (R@100), MS MARCO (R@1000), BRIGHT | Already in codebase as `recallAtK` |
| Precision@k | Fraction of top-k retrieved docs that are relevant: `|relevant ∩ retrieved_k| / k` | MS MARCO, BEIR, `src/core/search/eval.ts:93` | Already in codebase as `precisionAtK` |
| MAP | Mean Average Precision: mean of AP across queries where `AP = sum_k P@k * rel(k) / |relevant|` | MS MARCO; BEIR secondary | `pyserini` or `beir.retrieval.evaluation` |
| Set-Jaccard@k | `|A ∩ B| / |A ∪ B|` for result sets A (captured) and B (current) at cutoff k; proxy metric for retrieval stability | gbrain-evals / `eval replay` | Already in codebase via `eval-replay.ts` |
| ILD@k (Intra-List Diversity) | `1 - mean pairwise similarity among top-k results`; measures diversity of result set | TREC-COVID hybrid paper | Not in codebase; relevant only if diversity ranking is added |

---

### Gaps & Notes

1. **No personal knowledge retrieval benchmark exists.** Every benchmark above evaluates general web, scientific, or open-domain retrieval. The PRD's specific problem — a user's own notes, essays, and chat logs forming the corpus — has no published benchmark dataset or qrels file. The closest gap-filler is the internal BrainBench in `gbrain-evals` (closed, user-supplied qrels); no public analog was found.

2. **Source-aware boosting is unaddressed by all external benchmarks.** The PRD's headline evaluation criterion ("curated page outranks bulk chat noise") has no corresponding BEIR or MS MARCO metric. BEIR treats all documents equally. Measuring this requires a test corpus that contains both "curated" and "bulk noise" documents for the same topic — only constructable from a real brain with slug-typed content. The `test/e2e/search-swamp.test.ts` regression guard is the only existing artifact.

3. **RRF k-sensitivity not benchmarked against held-out data.** The codebase uses `RRF_K = 60` (canonical default from Cormack et al. 2009). The TREC-COVID hybrid fusion paper (candidate #4) is the closest external study validating RRF over hybrid sparse+dense; it does not tune k. No published paper benchmarks k sensitivity specifically on personal knowledge corpora.

4. **Query expansion quality lacks a direct benchmark.** The survey paper (candidate #6) documents that LLM-based query expansion achieves 3–15% nDCG gains on MS MARCO/TREC DL. However, no benchmark exists specifically for Haiku-class expansion quality on synonym-poor personal knowledge queries. Constructing synthetic qrel pairs (query → paraphrase → relevant slug) from an existing brain would fill this gap.

5. **BRIGHT is a partial proxy for the synonym-poor query case.** BRIGHT's reasoning-intensive queries fail BM25 badly (14.5 nDCG@10) and benefit significantly from LLM reasoning (+12.2 points). This mirrors the PRD's expansion use case. However, BRIGHT queries are code/math problems, not personal knowledge questions. Alignment is Medium rather than High.

6. **MTEB leaderboard data is dynamic.** The leaderboard scores cited above (Gemini Embedding 2 at 67.71) are from the live HuggingFace space as of May 2026; they change with new model submissions. Use the `mteb` Python package to fetch reproducible point-in-time numbers: `pip install mteb; python -m mteb run -m <model_id> -t <task_name>`.

7. **BEIR datasets with restricted access.** BioASQ, Signal-1M, TREC-NEWS, and Robust04 require manual registration/download rather than public ZIPs. The remaining 14 datasets are freely accessible via the `beir` pip package.

8. **MS MARCO leaderboard is semi-stagnant.** The leaderboard page loads dynamically (JavaScript-rendered); top entries likely exceed MRR@10 of 0.43 based on 2023-era systems, but the exact current top number was not extractable from a static fetch. The Anserini BM25 baseline (MRR@10 = 0.187–0.189, tuned) is the reproducible reference.
