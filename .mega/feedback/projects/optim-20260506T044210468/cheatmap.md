<!-- mega-code-skill-root: /home/ubuntu/.local/share/mega-code/skills -->

> **Skills installed at:** `/home/ubuntu/.local/share/mega-code/skills`
> For every `Reference: {skill-name}/...` in the workflow below, read the
> file at `<skill-root>/<skill-name>/...` directly. Example:
> `Read("/home/ubuntu/.local/share/mega-code/skills/python-pro/SKILL.md")`.
>
> Skill install status for this session:
> - agenthub: installed
> - ai-engineer: installed
> - algolia-search: installed
> - azure-ai: installed
> - azure-search-documents-dotnet: installed
> - azure-search-documents-py: installed
> - azure-search-documents-ts: installed
> - chunking-strategy: installed
> - cloudflare-vectorize: installed
> - cloudflare-workers-ai: installed
> - content-quality-auditor: installed
> - convex-agents: installed
> - data-extractor: installed
> - embedding-strategies: installed
> - eval: installed
> - exa-core-workflow-a: installed
> - exa-core-workflow-b: installed
> - exa-known-pitfalls: installed
> - exa-policy-guardrails: installed
> - exa-reference-architecture: installed
> - google-gemini-embeddings: installed
> - hybrid-search-implementation: installed
> - langchain-rag: installed
> - langchain4j-rag-implementation-patterns: installed
> - langchain4j-vector-stores-configuration: installed
> - llm-app-patterns: installed
> - memory-lancedb-pro-openclaw: installed
> - meta-tags-optimizer: installed
> - mistral-core-workflow-b: installed
> - optimize-for-ai: installed
> - perplexity-observability: installed
> - rag-architect: installed
> - rag-engineer: installed
> - rag-implementation: installed
> - rank-tracker: installed
> - recommendation-engine: installed
> - search: installed
> - search-strategy: installed
> - similarity-search-patterns: installed
> - site-crawler: installed
> - source-management: installed
> - tavily-best-practices: installed
> - tavily-crawl: installed
> - tavily-extract: installed
> - tavily-search: installed
> - vector-index-tuning: installed
> - vertex-infra-expert: installed
> - web-search: installed

---

# Wisdom Curation

Read each Reference BEFORE executing the step — it contains
domain knowledge (APIs, schemas, patterns) that saves trial-and-error.

## step-1: Optimize hybrid search fusion and alpha weights
<!-- wisdom_id: 608c0eef0d24ddc7:b37bb381d0bb072a:608c0eef0d24ddc7 -->
<!-- wisdom_id: dd1afd7420dda90a:b37bb381d0bb072a:3dd859261e5478d6 -->

- **P**: Configure and initialize database schemas for combined vector and full-text retrieval. Enable required extensions like pgvector in PostgreSQL or dense_vector types in Elasticsearch.
  **C**: Users report that simple keyword search returns irrelevant results or lacks semantic understanding.
  Reference: `hybrid-search-implementation/SKILL.md#Template 2: PostgreSQL Hybrid Search L125-148`
  Reference: `hybrid-search-implementation/SKILL.md#Template 3: Elasticsearch Hybrid Search L265-288`

- **P**: Combine disparate search scores from vector and keyword models into a single ranked list. Apply Reciprocal Rank Fusion (RRF) or linear interpolation to normalize and merge result sets.
  **C**: Users report that simple keyword search returns irrelevant results or lacks semantic understanding.
  **R**: A single, unified ranked list of documents is produced.
  Reference: `hybrid-search-implementation/SKILL.md#Template 1: Reciprocal Rank Fusion L45-110`
  Reference: `hybrid-search-implementation/SKILL.md#Template 2: PostgreSQL Hybrid Search L199-212`
  Reference: `hybrid-search-implementation/SKILL.md#Template 3: Elasticsearch Hybrid Search L348-396`
  Reference: `hybrid-search-implementation/SKILL.md#Template 4: Custom Hybrid RAG Pipeline L499-529`

## step-2: Calibrate source-aware boost and re-ranking factors
<!-- wisdom_id: f716c98a8946a929:1a4679788b7807ca:94a51597882ec256 -->
<!-- wisdom_id: cf006c2dcd37619f:b37bb381d0bb072a:3dd859261e5478d6 -->
<!-- wisdom_id: 71cc5407679e1954:b37bb381d0bb072a:15882ced317da024 -->
<!-- wisdom_id: 8e4785e2b69626b2:96fc2942c10c8221:8e4785e2b69626b2 -->
<!-- wisdom_id: fd977c97b77673bd:1a4679788b7807ca:6416e9671d9e9213 -->
<!-- wisdom_id: 399c8f3c68c8164a:a75a33f57f7dd35d:3dd859261e5478d6 -->
<!-- wisdom_id: 69b23a6d70e49f65:0a4baff25786e3cc:3cdd1e6c0e28233c -->

- **P**: Implement retrieval logic using hybrid search, Multi-Query, HyDE, or Parent Document patterns. Apply reranking methods like Cross-Encoders or Cohere Rerank to reorder result relevance.
  **C**: Users report the AI 'hallucinates' or provides outdated information from internal docs.
  **R**: Retrieved documents satisfy both lexical overlap and semantic intent.
  Reference: `rag-implementation/SKILL.md#Advanced RAG Patterns L135-260`
  Reference: `rag-implementation/SKILL.md#Retrieval Optimization L387-458`

- **P**: Use neural cross-encoder models to re-evaluate the relevance of top search candidates. Sort the final fused candidate set based on deep semantic interaction between the query and document content.
  **C**: Users report that simple keyword search returns irrelevant results or lacks semantic understanding.
  **R**: A single, unified ranked list of documents is produced.
  Reference: `hybrid-search-implementation/SKILL.md#Template 2: PostgreSQL Hybrid Search L216-245`
  Reference: `hybrid-search-implementation/SKILL.md#Template 4: Custom Hybrid RAG Pipeline L531-547`
  Reference: `similarity-search-patterns/SKILL.md#### Template 1: Pinecone Implementation L121-155`

- **P**: Implement attribute-based filtering to narrow search results based on document metadata like category, date, or author. Configure index mappings to support structured data fields alongside vector embeddings.
  **C**: Users report that simple keyword search returns irrelevant results or lacks semantic understanding.
  **R**: Search results are strictly constrained to documents matching specific metadata criteria.
  Reference: `langchain4j-vector-stores-configuration/SKILL.md#Set Up Metadata Filtering L104-125`
  Reference: `rag-engineer/SKILL.md#Metadata Filtering L113-123`
  Reference: `rag-engineer/SKILL.md#Pure semantic search without metadata pre-filtering L166-173`

- **P**: Configure hybrid retrieval using both vector and BM25 search mechanisms. Implement cross-encoder reranking to improve the relevance of recalled memories.
  **C**: Retrieved memories included in the context appear random or unrelated to the query.
  Reference: `memory-lancedb-pro-openclaw/SKILL.md#Full Production Configuration L97-159`
  Reference: `memory-lancedb-pro-openclaw/SKILL.md#Hybrid Retrieval Internals L360-391`

- **P**: Implement multi-stage retrieval pipelines using vector databases like Pinecone or pgvector. Apply chunking strategies and hybrid search combining vector similarity with BM25 keyword matching.
  **C**: Users report the AI 'hallucinates' or provides outdated information from internal docs.
  **R**: Retrieval pipeline delivers high-precision context to the LLM.
  Reference: `ai-engineer/SKILL.md#Advanced RAG Systems L52-62`
  Reference: `ai-engineer/SKILL.md#Vector Search & Embeddings L75-82`

- **P**: Re-evaluate a large set of candidate documents using a high-precision model. Order the final context based on exact query-document relevance scores.
  **C**: Highly relevant documents appear in the candidate set but not in the top results.
  **R**: A single, unified ranked list of documents is produced.
  Reference: `rag-engineer/SKILL.md#Using first-stage retrieval results directly L215-222`

- **P**: Execute searches across all connected sources simultaneously to minimize latency. Rank and synthesize results based on relevance weights and authority hierarchies.
  **C**: Search performance is slow due to sequential source processing.
  **R**: Search results are returned with appropriate relevance ranking for the query type.
  Reference: `search-strategy/SKILL.md#Parallel Execution L208-222`
  Reference: `search-strategy/SKILL.md#Result Ranking L131-162`

## Required Skills

The following skills are available in `environment/skills/`
and MUST be consulted for this task:

- `rag-implementation`
- `hybrid-search-implementation`
- `similarity-search-patterns`
- `langchain4j-vector-stores-configuration`
- `rag-engineer`
- `memory-lancedb-pro-openclaw`
- `ai-engineer`
- `search-strategy`
