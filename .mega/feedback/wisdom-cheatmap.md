<!-- mega-code-skill-root: /home/ubuntu/.local/share/mega-code/skills -->

> **Skills installed at:** `/home/ubuntu/.local/share/mega-code/skills`
> For every `Reference: {skill-name}/...` in the workflow below, read the
> file at `<skill-root>/<skill-name>/...` directly. Example:
> `Read("/home/ubuntu/.local/share/mega-code/skills/python-pro/SKILL.md")`.
>
> Skill install status for this session:
> - ai-engineer: installed
> - azure-ai: installed
> - azure-search-documents-dotnet: installed
> - azure-search-documents-py: installed
> - azure-search-documents-ts: installed
> - backtesting-trading-strategies: installed
> - chunking-strategy: installed
> - cloudflare-vectorize: installed
> - content-quality-auditor: installed
> - cross-validation-setup: installed
> - data-extractor: installed
> - deep-learning-pytorch: installed
> - distributed-training-setup: installed
> - elasticsearch-best-practices: installed
> - embedding-strategies: installed
> - exa-core-workflow-a: installed
> - exa-core-workflow-b: installed
> - exa-policy-guardrails: installed
> - exa-reference-architecture: installed
> - exa-reliability-patterns: installed
> - find-keywords: installed
> - google-gemini-embeddings: installed
> - hybrid-search-implementation: installed
> - hyperparameter-tuner: installed
> - langchain4j-rag-implementation-patterns: installed
> - langchain4j-vector-stores-configuration: installed
> - memory-lancedb-pro-openclaw: installed
> - mistral-core-workflow-b: installed
> - mixed-precision-trainer: installed
> - model-evaluation-metrics: installed
> - model-explainability-tool: installed
> - ollama-setup: installed
> - optuna-study-creator: installed
> - perplexity-observability: installed
> - pytorch-model-trainer: installed
> - rag-architect: installed
> - rag-engineer: installed
> - rag-implementation: installed
> - similarity-search-patterns: installed
> - site-crawler: installed
> - sklearn-pipeline-builder: installed
> - swift-settingskit: installed
> - tavily-crawl: installed
> - tavily-extract: installed
> - tensorflow-model-trainer: installed
> - tensorflow-savedmodel-creator: installed
> - tensorflow-serving-setup: installed
> - tuning-hyperparameters: installed
> - vector-index-tuning: installed
> - vertex-infra-expert: installed
> - web-search: installed

---

# Wisdom Curation

Read each Reference BEFORE executing the step — it contains
domain knowledge (APIs, schemas, patterns) that saves trial-and-error.

## step-1: Implement Cross-Encoder Re-ranking
<!-- wisdom_id: d5bf34c9f60cca2c:b37bb381d0bb072a:6416e9671d9e9213 -->

- **P**: Combine dense vector search with sparse BM25 retrieval and apply reranking models.
  **C**: Users report that simple keyword search returns irrelevant results or lacks semantic understanding.
  **R**: Retrieval pipeline delivers high-precision context to the LLM.
  Reference: `rag-architect/SKILL.md#### 3. Hybrid Search (Vector + BM25) L96-127`
  Reference: `rag-architect/SKILL.md#### 4. Reranking Top-K Results L129-140`
  Reference: `rag-engineer/SKILL.md#Hybrid Search L80-90`
  Reference: `rag-engineer/SKILL.md#Same retrieval strategy for all query types L311-318`
  Reference: `similarity-search-patterns/SKILL.md#### Template 3: pgvector with PostgreSQL L389-430`
  Reference: `similarity-search-patterns/SKILL.md#### Template 4: Weaviate Implementation L511-536`

- **P**: Implement retrieval logic using hybrid search, Multi-Query, HyDE, or Parent Document patterns. Apply reranking methods like Cross-Encoders or Cohere Rerank to reorder result relevance.
  **C**: Users report the AI 'hallucinates' or provides outdated information from internal docs.
  **R**: Retrieved documents satisfy both lexical overlap and semantic intent.
  Reference: `rag-implementation/SKILL.md#Advanced RAG Patterns L135-260`
  Reference: `rag-implementation/SKILL.md#Retrieval Optimization L387-458`

- **P**: Configure hybrid retrieval using both vector and BM25 search mechanisms. Implement cross-encoder reranking to improve the relevance of recalled memories.
  **C**: Retrieved memories included in the context appear random or unrelated to the query.
  Reference: `memory-lancedb-pro-openclaw/SKILL.md#Full Production Configuration L97-159`
  Reference: `memory-lancedb-pro-openclaw/SKILL.md#Hybrid Retrieval Internals L360-391`

- **P**: Use neural cross-encoder models to re-evaluate the relevance of top search candidates. Sort the final fused candidate set based on deep semantic interaction between the query and document content.
  **C**: Users report that simple keyword search returns irrelevant results or lacks semantic understanding.
  **R**: A single, unified ranked list of documents is produced.
  Reference: `hybrid-search-implementation/SKILL.md#Template 2: PostgreSQL Hybrid Search L216-245`
  Reference: `hybrid-search-implementation/SKILL.md#Template 4: Custom Hybrid RAG Pipeline L531-547`
  Reference: `similarity-search-patterns/SKILL.md#### Template 1: Pinecone Implementation L121-155`

- **P**: Combine disparate search scores from vector and keyword models into a single ranked list. Apply Reciprocal Rank Fusion (RRF) or linear interpolation to normalize and merge result sets.
  **C**: Users report that simple keyword search returns irrelevant results or lacks semantic understanding.
  **R**: A single, unified ranked list of documents is produced.
  Reference: `hybrid-search-implementation/SKILL.md#Template 1: Reciprocal Rank Fusion L45-110`
  Reference: `hybrid-search-implementation/SKILL.md#Template 2: PostgreSQL Hybrid Search L199-212`
  Reference: `hybrid-search-implementation/SKILL.md#Template 3: Elasticsearch Hybrid Search L348-396`
  Reference: `hybrid-search-implementation/SKILL.md#Template 4: Custom Hybrid RAG Pipeline L499-529`

- **P**: Break documents into retrievable segments using fixed-size, semantic, or structure-aware chunking methods.
  **C**: Users report that simple keyword search returns irrelevant results or lacks semantic understanding.
  **R**: Document segments are small enough for model token limits while retaining local context.
  Reference: `embedding-strategies/SKILL.md#Template 4: Chunking Strategies L181-324`
  Reference: `rag-architect/SKILL.md#### 1. Chunking Documents L42-60`
  Reference: `rag-implementation/SKILL.md#Document Chunking Strategies L262-319`

- **P**: Divide extracted document elements into semantic chunks suitable for Retrieval-Augmented Generation (RAG) and LLM context windows. Group related text under relevant headings to maintain context continuity during vector embedding.
  **C**: Users report that simple keyword search returns irrelevant results or lacks semantic understanding.
  **R**: Document data exists as discrete, size-constrained chunks that preserve semantic boundaries.
  Reference: `data-extractor/SKILL.md#Chunking for AI/RAG L207-235`
  Reference: `data-extractor/SKILL.md#Document Corpus Builder L479-526`

- **P**: Reduce retrieved text to only the most relevant segments to fit within LLM limits. Filter out low-relevance chunks that may confuse the generation model.
  **C**: Users report that simple keyword search returns irrelevant results or lacks semantic understanding.
  **R**: Apply intelligent context compression and semantic relevance filtering to agent inputs.
  Reference: `rag-engineer/SKILL.md#Contextual Compression L102-112`
  Reference: `rag-engineer/SKILL.md#Cramming maximum context into LLM prompt L239-246`

## step-2: Optimize Hybrid Fusion Weights
<!-- wisdom_id: 5164950d1f477fcf:eb62b7e0413eb7d8:5164950d1f477fcf -->

- **P**: Configure and initialize database schemas for combined vector and full-text retrieval. Enable required extensions like pgvector in PostgreSQL or dense_vector types in Elasticsearch.
  **C**: Users report that simple keyword search returns irrelevant results or lacks semantic understanding.
  Reference: `hybrid-search-implementation/SKILL.md#Template 2: PostgreSQL Hybrid Search L125-148`
  Reference: `hybrid-search-implementation/SKILL.md#Template 3: Elasticsearch Hybrid Search L265-288`

- **P**: Analyze the model architecture, specific hyperparameters, and evaluation metrics required for optimization. Select an appropriate search strategy between grid search, random search, or Bayesian optimization based on computational constraints.
  **C**: The model training loss fails to converge or exhibits extreme instability.
  Reference: `tuning-hyperparameters/SKILL.md#Best Practices L57-58`
  Reference: `tuning-hyperparameters/SKILL.md#How It Works L24-24`

- **P**: Select an appropriate chunking strategy from levels 1 through 5 based on document complexity and structure. Determine initial chunk size, overlap percentages, and specific separators or embedding thresholds.
  **C**: Users report that simple keyword search returns irrelevant results or lacks semantic understanding.
  Reference: `chunking-strategy/SKILL.md#Implement Chunking Pipeline L50-72`
  Reference: `chunking-strategy/SKILL.md#Validate Chunk Quality L74-105`

- **P**: Generate production-ready code and configurations for cross-validation setup. Apply industry best practices for data preparation, model training, and hyperparameter tuning within a cross-validation loop.
  **C**: Model accuracy is stagnant and requires automated parameter optimization.
  Reference: `hyperparameter-tuner/SKILL.md#Instructions L29-35`
  Reference: `hyperparameter-tuner/SKILL.md#Output L50-55`

- **P**: Generate production-ready code and configurations for cross-validation setup. Apply industry best practices for data preparation, model training, and hyperparameter tuning within a cross-validation loop.
  **C**: The search space and strategy have been defined but no implementation exists.
  Reference: `tuning-hyperparameters/SKILL.md#Best Practices L59-59`
  Reference: `tuning-hyperparameters/SKILL.md#How It Works L25-26`

- **P**: Generate production-ready code and configurations for cross-validation setup. Apply industry best practices for data preparation, model training, and hyperparameter tuning within a cross-validation loop.
  **C**: A user explicitly requests assistance with 'optuna study creator' or 'optuna creator'.
  Reference: `optuna-study-creator/SKILL.md#Instructions L29-35`
  Reference: `optuna-study-creator/SKILL.md#Output L50-55`

## step-3: Apply Curated Chunk Boosts
<!-- wisdom_id: 71cc5407679e1954:b37bb381d0bb072a:15882ced317da024 -->

- **P**: Implement attribute-based filtering to narrow search results based on document metadata like category, date, or author. Configure index mappings to support structured data fields alongside vector embeddings.
  **C**: Users report that simple keyword search returns irrelevant results or lacks semantic understanding.
  **R**: Search results are strictly constrained to documents matching specific metadata criteria.
  Reference: `langchain4j-vector-stores-configuration/SKILL.md#Set Up Metadata Filtering L104-125`
  Reference: `rag-engineer/SKILL.md#Metadata Filtering L113-123`
  Reference: `rag-engineer/SKILL.md#Pure semantic search without metadata pre-filtering L166-173`

- **P**: Implement multi-stage retrieval pipelines using vector databases like Pinecone or pgvector. Apply chunking strategies and hybrid search combining vector similarity with BM25 keyword matching.
  **C**: The system loses all indexed knowledge every time the application process restarts.
  **R**: Search results are strictly constrained to documents matching specific metadata criteria.
  Reference: `similarity-search-patterns/SKILL.md#### Template 1: Pinecone Implementation L47-120`
  Reference: `similarity-search-patterns/SKILL.md#### Template 2: Qdrant Implementation L165-245`
  Reference: `similarity-search-patterns/SKILL.md#### Template 3: pgvector with PostgreSQL L291-388`
  Reference: `similarity-search-patterns/SKILL.md#### Template 4: Weaviate Implementation L432-510`

- **P**: Re-evaluate a large set of candidate documents using a high-precision model. Order the final context based on exact query-document relevance scores.
  **C**: Highly relevant documents appear in the candidate set but not in the top results.
  **R**: A single, unified ranked list of documents is produced.
  Reference: `rag-engineer/SKILL.md#Using first-stage retrieval results directly L215-222`

- **P**: Configure Qdrant collection parameters for specific optimization targets like speed, memory, or recall. Tune Qdrant search parameters including ef_search and rescoring.
  **C**: Qdrant collection performance does not meet production SLAs.
  **R**: Qdrant collections are configured with optimal HNSW and quantization settings.
  Reference: `vector-index-tuning/SKILL.md#Template 3: Qdrant Index Configuration L287-405`

- **P**: Define explicit schema mappings and data types for Elasticsearch fields. Configure field parameters to control indexing and storage behavior.
  **C**: Users report unexpected search results for exact match queries on text fields.
  **R**: Schema definitions match query patterns precisely.
  Reference: `elasticsearch-best-practices/SKILL.md#Field Types L73-80`
  Reference: `elasticsearch-best-practices/SKILL.md#Mapping Best Practices L20-24`

## Required Skills

The following skills are available in `environment/skills/`
and MUST be consulted for this task:

- `rag-architect`
- `rag-engineer`
- `similarity-search-patterns`
- `rag-implementation`
- `memory-lancedb-pro-openclaw`
- `hybrid-search-implementation`
- `embedding-strategies`
- `data-extractor`
