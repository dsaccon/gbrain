# Data Synthesis Brief — `hybrid_query`

## 1. I/O Schema

Target sample schema (per row in `train.jsonl` / `val.jsonl`):

- `input: string` — natural-language search query (≤500 chars after `sanitizeQueryForPrompt`). `[source: prd-hybrid_query.md §7]`
- `expected_output: string[]` — list of slugs of `pages` rows considered relevant for this query. Mirrors `EvalQrel.relevant`. `[source: src/core/search/eval.ts:25-26]`
- `metadata: object` (recommended fields):
  - `metadata.grades?: Record<slug, 1|2|3>` — graded relevance for nDCG (binary relevance otherwise). `[source: src/core/search/eval.ts:28-31]`
  - `metadata.difficulty: "easy" | "medium" | "hard"` — controls scenario-axis distribution.
  - `metadata.scenario: string` — short tag (`source_boost`, `synonym_recall`, `compiled_truth`, `hard_exclude_bypass`, `temporal`, `code_filter`, `empty_result_fallback`). Used for downstream slicing.
  - `metadata.brain_seed?: object` — when set, declares the synthetic brain pages this row needs to exist (slugs + page kinds + chunk text bodies). The evaluator seeds the brain before scoring. Schema below in §5.

⚠ Note: gbrain's workflow returns `SearchResult[]` keyed by slug. Synthesis must also seed a small brain so that the slugs in `expected_output` resolve. The brain seed is part of each row's metadata or shared at corpus load time. `[source: prd-hybrid_query.md §6, §7]`

## 2. Seed Examples (3-5)

Verbatim priors from `.mega/data/external/scifact/normalized.jsonl` — fact-check claims as queries paired with relevant scientific abstract IDs. `[source: external/scifact/normalized.jsonl:row-1..5]`

```
Example 1  [source: external/scifact/normalized.jsonl:row-1]
Input:  Basophils counteract disease development in patients with systemic lupus erythematosus (SLE).
Output: ["12670680"]

Example 2  [source: external/scifact/normalized.jsonl:row-2]
Input:  Ly6C hi monocytes have a lower inflammatory capacity compared to their Ly6C lo counterparts.
Output: ["7521113"]

Example 3  [source: external/scifact/normalized.jsonl:row-3]
Input:  The amount of publicly available DNA data doubles every 10 years.
Output: ["30655442"]
```

These priors are domain-distant (biomedical) but show the canonical query→relevant-id shape. Synthesis must adapt the shape to the personal-knowledge-brain domain (essays, concept pages, daily notes, chat logs).

Domain-target shape for synthesized rows:

```
Synthesized example (target shape)
Input:  what did I write about thin harness fat skills
Output: ["essays/thin-harness-fat-skills"]
metadata.grades: {"essays/thin-harness-fat-skills": 3, "concepts/agent-harness": 1}
metadata.scenario: source_boost
metadata.difficulty: medium
metadata.brain_seed: {pages: [...]}  // see §5
```

## 3. Scenario Axes & Coverage Targets

| Axis | Values to cover | Covered by external data? | Priority |
|------|-----------------|---------------------------|----------|
| Source boost | curated (`originals/`, `concepts/`, `writing/`) outranks bulk (`daily/`, `wintermute/chat/`, `media/x/`) | ✗ | H `[source: prd §5a.1]` |
| Synonym recall | paraphrase / synonym-poor queries vs literal-keyword | partial (Quora, NQ); not in priors | H `[source: prd §5a.3]` |
| Compiled-truth dedup | per-page summary chunk (`chunk_source: compiled_truth`) wins position 0 | ✗ | H `[source: prd §5a.4]` |
| Hard-exclude bypass | `include_slug_prefixes` opts `test/` / `archive/` / `attachments/` / `.raw/` back in | ✗ | M `[source: prd §5a.5]` |
| Detail levels | `low` / `medium` (default) / `high` (temporal bypass) | ✗ | M `[source: prd §7 detail field]` |
| Lang / symbol_kind code filter | `lang: typescript`, `symbol_kind: function/class/method` | ✗ | M `[source: prd §7]` |
| Graceful degradation | unset `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` | ✗ | L `[source: prd §5a.6]` |
| Query expansion impact | expansion-on vs expansion-off, expecting recall lift on synonym queries | partial (BEIR/Quora) | H `[source: prd §3, §5a.3]` |
| Empty-result fallback | queries that should auto-escalate `low → high` | ✗ | L `[source: prd §8 / hybrid.ts:240]` |
| Difficulty mix | easy (literal keyword) / medium (single paraphrase) / hard (multi-hop, abstract concept) | ✗ | H |

Volume target follows orchestration intensity (set in Block 5).

## 4. Style & Quality Priors

- Queries should sound like a tech founder / investor / engineer typing into a personal-brain search bar — mix bare keywords ("vercel"), partial phrases ("thin harness fat"), full sentences ("what did I decide about delegation"), and proper-noun lookups. `[source: prd §1, §7 example]`
- The PRD's swamp criterion is the dominant failure mode: a chat log full of the query terms should NOT outrank a curated essay. Hard cases must include both a curated page and a chat-log distractor with overlapping vocabulary. `[source: prd §5a.1, test/e2e/search-swamp.test.ts]`
- Slug taxonomy must reflect gbrain's namespace conventions: `originals/`, `concepts/`, `writing/`, `essays/`, `people/<slug>`, `companies/<slug>`, `daily/<YYYY-MM-DD>`, `wintermute/chat/<id>`, `media/x/<post-id>`, `code/<repo>/<path>`. `[source: prd §1, search/source-boost.ts DEFAULT_SOURCE_BOOSTS]`
- Avoid synthetic-looking queries ("test query 1", "lorem ipsum") — every input must be one a real user would type.

## 5. External Reference Material

- `.mega/data/external/scifact/normalized.jsonl` — 5 rows, BEIR/SciFact priors. Used for shape reference (query→relevant-id) and as anchors for ~5 of the synthesized hard-difficulty rows; out-of-domain content but sound graded-relevance pattern. `[source: external/scifact/normalized.jsonl:row-1..5]`

Brain-seed envelope each synthesized row should carry (so the evaluator can seed a synthetic brain at load time):

```
metadata.brain_seed = {
  pages: [
    {slug, title, type ("essay" | "concept" | "writing" | "daily" | "chat" | "code"),
     body_text, compiled_truth?: string, source_id?: string},
    ...
  ],
  // Distractor pages (relevant slugs PLUS at least one swamp-distractor when scenario=source_boost)
}
```

The corpus-level seed (the union of all `brain_seed.pages` across rows, deduped by slug) is what the evaluator ingests once before scoring; per-row qrels then test ranking against that fixed brain.

## 6. Synthesis Risks

- Risk: synthetic chat-log distractors may not look realistic; if too keyword-dense they trivialize the swamp test, if too sparse they fail to reproduce the failure mode the source-boost layer fixes. Target distractor content density ≈ 60-80% lexical overlap with the curated page. `[source: prd §5a.1]`
- Risk: graded relevance (`metadata.grades`) requires consistent grade scale across rows; rubric: 3=primary answer, 2=adjacent context, 1=tangential mention. Inconsistency would corrupt mean nDCG.
- Risk: duplicate slugs across `brain_seed.pages` from different rows must merge (last-write-wins on identical slug, or dedup at corpus-build time). Inconsistent bodies for the same slug would collapse the corpus to undefined behavior.
- Risk: 5 SciFact priors are out-of-domain (biomedical). They are useful only for the schema shape; downstream synthesis must NOT cite them as style anchors for the personal-knowledge-brain queries. `[source: external/scifact/normalized.jsonl]`
- Risk: hard-difficulty rows that exercise expansion (synonym recall) require Haiku to actually fire during eval; the cost is real but bounded (≤2 alternatives × 300 tokens × val_count).

## 7. Open Questions

- Should the synthetic brain be re-seeded per-row (slow, isolated) or once per evaluation run (fast, cross-contamination possible)? eval-analysis to decide.
- Whether to include `chunk_relations` (link graph) in `brain_seed` — enables backlink-boost to fire (`hybrid.ts:331`, `BACKLINK_BOOST_COEF = 0.05`) but adds setup complexity. Default OFF; enable only if backlink_boost is a top optimization target.
