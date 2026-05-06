<!-- mega-code-skill-root: /home/ubuntu/.local/share/mega-code/skills -->

> **Skills installed at:** `/home/ubuntu/.local/share/mega-code/skills`
> For every `Reference: {skill-name}/...` in the workflow below, read the
> file at `<skill-root>/<skill-name>/...` directly. Example:
> `Read("/home/ubuntu/.local/share/mega-code/skills/python-pro/SKILL.md")`.
>
> Skill install status for this session:
> - analyze: installed
> - analyzing-query-performance: installed
> - azure-ai-projects-dotnet: installed
> - batch-inference-pipeline: installed
> - building-classification-models: installed
> - cloudflare-workers-observability: installed
> - copilot-usage-metrics: installed
> - database-optimizer: installed
> - databricks-performance-tuning: installed
> - detecting-performance-regressions: installed
> - domain-ml: installed
> - embedding-strategies: installed
> - evaluating-machine-learning-models: installed
> - exa-observability: installed
> - exa-reliability-patterns: installed
> - go-concurrency-patterns: installed
> - google-ads-manager: installed
> - groq-core-workflow-b: installed
> - implementing-database-caching: installed
> - insforge-debug: installed
> - klingai-performance-tuning: installed
> - llm-app-patterns: installed
> - llm-evaluation: installed
> - llm-inference-batching-scheduler: installed
> - meta-tags-optimizer: installed
> - ml-model-training: installed
> - model-evaluation-metrics: installed
> - neon-postgres-egress-optimizer: installed
> - nlp-engineer: installed
> - nlp-pipeline-builder: installed
> - onnx-converter: installed
> - optimize: installed
> - optimizing-sql-queries: installed
> - performance-profiler: installed
> - performance-profiling: installed
> - performance-reporter: installed
> - prompt-engineer: installed
> - python-background-jobs: installed
> - rag-architect: installed
> - rag-engineer: installed
> - rag-implementation: installed
> - rank-tracker: installed
> - react-native-best-practices: installed
> - senior-computer-vision: installed
> - senior-data-engineer: installed
> - senior-ml-engineer: installed
> - skills-status: installed
> - sql-optimization: installed
> - sql-optimization-patterns: installed
> - sql-pro: installed
> - sql-query-optimization: installed
> - streaming-inference-setup: installed
> - train-test-splitter: installed
> - training-machine-learning-models: installed
> - tuning-hyperparameters: installed
> - typescript-expert: installed
> - validating-performance-budgets: installed
> - vector-index-tuning: installed
> - windsurf-performance-profiling: installed

---

# Wisdom Curation

Read each Reference BEFORE executing the step — it contains
domain knowledge (APIs, schemas, patterns) that saves trial-and-error.

## step-1: Select and load Cross-Encoder models in Bun

- **P**: Aggregate multiple individual inputs into a single batch tensor. Execute model inference on hardware accelerators using asynchronous data loading.
  **C**: GPU utilization remains low while request queues grow.
  **R**: Hardware accelerators operate at peak efficiency with minimized idle time.
  Reference: `domain-ml/SKILL.md#Code Pattern: Batched Inference L129-148`
  Reference: `domain-ml/SKILL.md#Common Mistakes L152-160`
  Reference: `domain-ml/SKILL.md#Critical Constraints L34-40`

- **P**: Execute incremental migrations from JavaScript to TypeScript. Evaluate and implement modern tooling like Biome, ESLint, Nx, or Turborepo.
  **C**: Legacy JavaScript codebases need type safety without a complete rewrite.
  Reference: `typescript-expert/SKILL.md#Migration Expertise L182-212`
  Reference: `typescript-expert/SKILL.md#Modern Tooling Expertise L237-272`
  Reference: `typescript-expert/SKILL.md#Monorepo Management L213-236`

- **P**: Evaluate trained NLP models on test datasets and export them for production deployment. Package models into standardized formats like ONNX for inference systems.
  **C**: Model deployment fails due to incompatible framework formats.
  Reference: `onnx-converter/SKILL.md#Instructions L31-34`
  Reference: `onnx-converter/SKILL.md#Output L52-54`

- **P**: Execute model fine-tuning and architecture selection for tasks like NER, classification, and QA. Optimize models using distillation, quantization, and pruning for production deployment.
  **C**: Data features are on different scales, leading to slow model convergence.
  **R**: Transformer models are fine-tuned for specific domain tasks with high F1 scores.
  Reference: `nlp-engineer/SKILL.md### MCP Tool Suite L115-119`
  Reference: `nlp-engineer/SKILL.md#Language modeling: L52-60`
  Reference: `nlp-engineer/SKILL.md#Model optimization: L203-211`

- **P**: Evaluate trained NLP models on test datasets and export them for production deployment. Package models into standardized formats like ONNX for inference systems.
  **C**: The fine-tuned model performance on unseen data is unknown.
  **R**: A performance report exists for the model on the test set.
  Reference: `nlp-pipeline-builder/SKILL.md#Commands L180-186`
  Reference: `nlp-pipeline-builder/SKILL.md#Integration with SpecWeave L156-178`

## step-2: Implement joint-scoring logic and temporal bypass

- **P**: Measure retrieval performance using metrics like precision, recall, and faithfulness.
  **C**: There is no objective data to prove that one embedding model is better than another.
  **R**: Retrieval metrics including context_precision and context_recall are measured and documented.
  Reference: `rag-architect/SKILL.md#### 5. Retrieval Evaluation L142-163`

- **P**: Track performance, quality, and cost metrics for LLM requests. Establish evaluation frameworks to score responses for groundedness, safety, and accuracy.
  **C**: Developers cannot determine if a change in chunking or retrieval strategy actually improved accuracy.
  **R**: Retrieval quality metrics like MRR, NDCG, and Recall@K are tracked.
  Reference: `rag-implementation/SKILL.md#Evaluation Metrics L498-542`

## step-3: Validate ranking improvement and performance

- **P**: Measure performance results after applying optimizations. Compare before and after metrics to validate improvements.
  **C**: Optimizations have been applied but delta improvement is not yet quantified.
  **R**: Performance improvements are verified with quantified delta measurements.
  Reference: `performance-profiler/SKILL.md#Before/After Measurement Template L103-115`
  Reference: `performance-profiler/SKILL.md#Best Practices L165-174`

- **P**: Calculate performance metrics including accuracy, precision, recall, and F1-score. Report model performance insights and suggest potential improvement strategies.
  **C**: There is no objective measure to determine if a model update is better than the previous version.
  **R**: Performance metrics are quantified and documented.
  Reference: `ml-model-training/SKILL.md#Evaluation Metrics L95-101`
  Reference: `ml-model-training/SKILL.md#Scikit-learn Training L56-58`

- **P**: Calculate performance metrics including accuracy, precision, recall, and F1-score. Report model performance insights and suggest potential improvement strategies.
  **C**: The model is trained but its predictive reliability is unknown.
  **R**: Performance metrics are quantified and documented.
  Reference: `building-classification-models/SKILL.md#How It Works L26-26`

- **P**: Execute the /eval-model command via the model-evaluation-suite plugin. Generate a comprehensive set of metrics including recall and custom KPIs.
  **C**: Model outputs are perceived as irrelevant by end-users but no quantitative metric exists Regressions in model quality occur after switching to a different deployment name Evaluation jobs are created but their current status (Running/Success/Failed) is unknown The team cannot compare performance across different datasets and model versions
  **R**: Quantitative performance metrics are successfully generated for the target models.
  Reference: `evaluating-machine-learning-models/SKILL.md#Example 1: Evaluating Model Accuracy L43-45`
  Reference: `evaluating-machine-learning-models/SKILL.md#How It Works L25-25`

- **P**: Build a reusable evaluation harness to calculate metrics for various parameter sets. Execute grid or binary searches to find optimal shape lists and bucket sizes.
  **C**: Manual tuning of batch parameters takes hours with marginal improvements.
  **R**: An automated evaluation infrastructure with constraint assertions is operational.
  Reference: `llm-inference-batching-scheduler/SKILL.md#Build Reusable Evaluation Infrastructure L54-62`
  Reference: `llm-inference-batching-scheduler/SKILL.md#Generation Length Bucketing L82-89`
  Reference: `llm-inference-batching-scheduler/SKILL.md#Parameter Search Strategy L64-73`
  Reference: `llm-inference-batching-scheduler/SKILL.md#Shape Selection Guidelines L74-81`

- **P**: Measure and monitor production search metrics including P50/P99 latency, QPS, and recall. Profile index build performance for varying batch sizes.
  **C**: Performance degrades over time as the index grows (data drift).
  **R**: Measure performance results after applying optimizations.
  Reference: `vector-index-tuning/SKILL.md#Template 4: Performance Monitoring L407-500`

- **P**: Track performance, quality, and cost metrics for LLM requests. Establish evaluation frameworks to score responses for groundedness, safety, and accuracy.
  **C**: API costs increase unexpectedly without a corresponding increase in user traffic.
  **R**: Compliance requirements demand a record of all interactions between users and LLMs.
  Reference: `llm-app-patterns/SKILL.md#4.1 Metrics to Track L517-541`
  Reference: `llm-app-patterns/SKILL.md#4.2 Logging & Tracing L543-589`
  Reference: `llm-app-patterns/SKILL.md#4.3 Evaluation Framework L591-636`

- **P**: Calculate performance metrics including accuracy, precision, recall, and F1-score. Report model performance insights and suggest potential improvement strategies.
  **C**: User requests performance analysis but does not specify which model instance to use.
  **R**: Model identifiers and specific metric targets are clearly defined.
  Reference: `evaluating-machine-learning-models/SKILL.md#Best Practices L60-60`
  Reference: `evaluating-machine-learning-models/SKILL.md#Example 2: Comparing Model Performance L52-54`
  Reference: `evaluating-machine-learning-models/SKILL.md#How It Works L26-26`

## Required Skills

The following skills are available in `environment/skills/`
and MUST be consulted for this task:

- `performance-profiler`
- `rag-architect`
- `ml-model-training`
- `building-classification-models`
- `rag-implementation`
- `domain-ml`
- `evaluating-machine-learning-models`
- `llm-inference-batching-scheduler`
