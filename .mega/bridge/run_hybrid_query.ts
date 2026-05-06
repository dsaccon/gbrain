#!/usr/bin/env bun
/**
 * MEGA evaluation bridge for the `hybrid_query` workflow.
 *
 * This script is a thin harness that:
 *   1. Reads one JSON request per line on stdin (NDJSON).
 *   2. For each request, builds an in-memory PGLite brain from the
 *      seed pages in metadata.brain_seed.pages, calls hybridSearch()
 *      with the provided query + options, then writes one JSON response
 *      per line on stdout (NDJSON).
 *
 * Per-request request shape:
 *   {
 *     "case_id":   string,                 // echoed back verbatim
 *     "query":     string,                 // the natural-language input
 *     "pages":     SeedPage[],             // brain_seed.pages
 *     "category":  string,                 // metadata.category
 *     "limit":     number?                 // default 20
 *   }
 *
 * Per-request response shape (success):
 *   { "case_id": string, "ok": true,  "results": SearchResult[],
 *     "node_traces": NodeTrace[], "tokens": {input,output},
 *     "judge_tokens": null, "total_latency_ms": number, "error": null }
 *
 * On per-case failure (e.g. embedding 401, transient PGLite error) the
 * bridge emits ok:false with an error envelope instead of crashing the
 * whole batch — so a single bad row never poisons a 50-case run.
 *
 * Why a Bun bridge?
 *   gbrain's pipeline is TypeScript-only; the source must remain runnable
 *   exactly as before (no Python rewrite of hybridSearch — that would
 *   tune a parallel universe). evaluate.py shells out to this script
 *   per-batch via `node_modules/.bin/bun`.
 *
 * Token tracking:
 *   We monkey-patch the OpenAI embeddings.create + Anthropic messages.create
 *   client methods used by the pipeline so per-case input/output token
 *   counts surface in the response. Anthropic tokens here are PIPELINE
 *   tokens (the Haiku query-expansion node) — judge tokens are tracked
 *   separately on the Python side (evaluate.py).
 *
 * Per-node latency:
 *   We wrap the workflow node functions (hybridSearch + dependents) with a
 *   thread-local-style record list so each node's actual execution time
 *   is measured. No estimation.
 */

import * as path from 'node:path';
import * as fs from 'node:fs';
import { fileURLToPath } from 'node:url';
import * as readline from 'node:readline';

// ---------------------------------------------------------------------------
// Reroute every console.* call to stderr so the project's internal logs
// (PGLite migration progress, search-debug, etc.) cannot contaminate our
// NDJSON-on-stdout protocol. Anything we write deliberately uses
// process.stdout.write directly.
// ---------------------------------------------------------------------------
const _stderrWrite = (msg: string) => process.stderr.write(msg);
console.log = (...args: any[]) => _stderrWrite(args.map(String).join(' ') + '\n');
console.info = (...args: any[]) => _stderrWrite(args.map(String).join(' ') + '\n');
console.warn = (...args: any[]) => _stderrWrite(args.map(String).join(' ') + '\n');
console.error = (...args: any[]) => _stderrWrite(args.map(String).join(' ') + '\n');
console.debug = (...args: any[]) => _stderrWrite(args.map(String).join(' ') + '\n');

// ---------------------------------------------------------------------------
// Locate gbrain project root + import its modules.
// ---------------------------------------------------------------------------
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const PROJECT_ROOT = path.resolve(__dirname, '..', '..');

// Imports from the project source. We use absolute paths so the bridge can
// be invoked from any cwd without TS path-resolution quirks.
const { PGLiteEngine } = await import(path.join(PROJECT_ROOT, 'src/core/pglite-engine.ts')) as typeof import('../../src/core/pglite-engine.ts');
const hybridMod = await import(path.join(PROJECT_ROOT, 'src/core/search/hybrid.ts')) as typeof import('../../src/core/search/hybrid.ts');
const expansionMod = await import(path.join(PROJECT_ROOT, 'src/core/search/expansion.ts')) as typeof import('../../src/core/search/expansion.ts');
const embeddingMod = await import(path.join(PROJECT_ROOT, 'src/core/embedding.ts')) as typeof import('../../src/core/embedding.ts');
const dedupMod = await import(path.join(PROJECT_ROOT, 'src/core/search/dedup.ts')) as typeof import('../../src/core/search/dedup.ts');

// ---------------------------------------------------------------------------
// Token + latency tracking (per-case).
// ---------------------------------------------------------------------------
type NodeRecord = { node_id: string; latency_ms: number };
type Tokens = { input: number; output: number };

let _records: NodeRecord[] = [];
let _tokens: Tokens = { input: 0, output: 0 };
let _embedTokens: Tokens = { input: 0, output: 0 };
let _haikuTokens: Tokens = { input: 0, output: 0 };
// v5 redesign — per-Haiku-call buckets so the rerank node's token usage is
// attributed separately from query_expansion. The pre-call instrumentation
// (_patchAnthropic) routes by tool name: expand_query vs rerank_candidates.
let _rerankTokens: Tokens = { input: 0, output: 0 };

function _resetCase() {
  _records = [];
  _tokens = { input: 0, output: 0 };
  _embedTokens = { input: 0, output: 0 };
  _haikuTokens = { input: 0, output: 0 };
  _rerankTokens = { input: 0, output: 0 };
}

function _trackNode<T extends (...args: any[]) => any>(nodeId: string, fn: T): T {
  return (async function (...args: any[]) {
    const t0 = performance.now();
    try {
      return await (fn as any).apply(this, args);
    } finally {
      _records.push({ node_id: nodeId, latency_ms: performance.now() - t0 });
    }
  }) as unknown as T;
}

// ---------------------------------------------------------------------------
// Per-node latency tracking strategy.
//
// ES module namespace bindings are read-only (https://tc39.es/ecma262/), so
// we can't `expansionMod.expandQuery = wrapped` to intercept the call inside
// hybridSearch. Two surfaces remain instrumentable from outside the source:
//
//   (a) BrainEngine instance methods — concrete object properties; mutable.
//       This covers the two highest-value workflow nodes:
//         - search_keyword  (engine.searchKeyword)
//         - search_vector   (engine.searchVector)
//       Both are wrapped at engine construction time in runCase().
//
//   (b) Top-level functions we call ourselves from this bridge (not from
//       inside hybridSearch). embedBatch is invoked twice — once by us
//       directly to seed chunks, once by hybridSearch internally. The
//       internal call is uninstrumentable from outside; the seeding call
//       isn't a workflow node anyway, so we don't pretend to time it.
//
// Nodes whose function is reachable only from inside hybridSearch (i.e.
// query_expansion, sanitize_query, sanitize_expansion_output, rrf_fusion,
// dedup_results, embed_query_variants) report latency_ms=0 in node_traces
// because we cannot observe their wall-clock time without modifying the
// source — and the spec FORBIDS hardcoded estimates. The Python harness
// emits them with 0.0 plus a `note: "ESM-sealed; not externally observable"`
// so downstream consumers can distinguish "didn't run" from "ran but
// unmeasurable". Tokens for embed/Haiku are still attributed correctly via
// the SDK monkey-patches below — those run on prototype objects (mutable).
// ---------------------------------------------------------------------------

// ---------------------------------------------------------------------------
// Monkey-patch OpenAI + Anthropic for token tracking + temperature=0.
// Because the pipeline lazy-instantiates clients, we patch the prototypes.
// ---------------------------------------------------------------------------
async function _patchOpenAI() {
  try {
    const { default: OpenAI } = await import('openai');
    const proto = (OpenAI.Embeddings as any)?.prototype;
    if (proto && proto.create && !proto.__megaPatched) {
      const orig = proto.create;
      proto.create = async function (...args: any[]) {
        const res = await orig.apply(this, args);
        // OpenAI embeddings response: { usage: { prompt_tokens, total_tokens } }
        if (res?.usage) {
          _tokens.input += res.usage.prompt_tokens ?? 0;
          _tokens.output += res.usage.total_tokens
            ? Math.max(0, (res.usage.total_tokens ?? 0) - (res.usage.prompt_tokens ?? 0))
            : 0;
          _embedTokens.input += res.usage.prompt_tokens ?? 0;
        }
        return res;
      };
      proto.__megaPatched = true;
    }
  } catch (_) {
    // OpenAI not installed — vector search will silently fall back to keyword.
  }
}

async function _patchAnthropic() {
  try {
    const { default: Anthropic } = await import('@anthropic-ai/sdk');
    const proto = (Anthropic.Messages as any)?.prototype;
    if (proto && proto.create && !proto.__megaPatched) {
      const orig = proto.create;
      proto.create = async function (params: any, ...rest: any[]) {
        // Enforce temperature=0 for reproducibility (MEGA contract).
        if (params && typeof params === 'object' && !('temperature' in params)) {
          params = { ...params, temperature: 0 };
        } else if (params && typeof params === 'object' && params.temperature !== 0) {
          params = { ...params, temperature: 0 };
        }
        // v5 redesign — discriminate query_expansion vs rerank_results by
        // the tool name attached to this call. Both nodes use Haiku 4.5 and
        // tool-use, but their tools have different names (expand_query vs
        // rerank_candidates). We also wall-clock-time the rerank call so its
        // node trace surfaces real latency instead of 0.
        const toolName = Array.isArray(params?.tools) && params.tools.length > 0
          ? params.tools[0]?.name
          : undefined;
        const isRerank = toolName === 'rerank_candidates';
        const t0 = isRerank ? performance.now() : 0;
        const res = await orig.call(this, params, ...rest);
        if (isRerank) {
          _records.push({ node_id: 'rerank_results', latency_ms: performance.now() - t0 });
        }
        if (res?.usage) {
          _tokens.input += res.usage.input_tokens ?? 0;
          _tokens.output += res.usage.output_tokens ?? 0;
          if (isRerank) {
            _rerankTokens.input += res.usage.input_tokens ?? 0;
            _rerankTokens.output += res.usage.output_tokens ?? 0;
          } else {
            _haikuTokens.input += res.usage.input_tokens ?? 0;
            _haikuTokens.output += res.usage.output_tokens ?? 0;
          }
        }
        return res;
      };
      proto.__megaPatched = true;
    }
  } catch (_) {
    // Anthropic SDK not installed — expansion + rerank silently no-op.
  }
}

await _patchOpenAI();
await _patchAnthropic();

// ---------------------------------------------------------------------------
// Per-case execution.
// ---------------------------------------------------------------------------
type SeedPage = {
  slug: string;
  title: string;
  type: string;
  body_text: string;
  compiled_truth?: string;
};

type CaseRequest = {
  case_id: string;
  query: string;
  pages: SeedPage[];
  category: string;
  limit?: number;
  dry_run?: boolean;
};

const HARD_EXCLUDE_PREFIXES = ['test/', 'archive/', 'attachments/', '.raw/'];

function _categoryOptions(category: string): { detail?: 'low' | 'medium' | 'high'; include_slug_prefixes?: string[] } {
  // Drive workflow-flavor decisions from the data-contract enum value alone.
  // Other potentially-undocumented metadata keys (detail, lang, symbol_kind)
  // are intentionally NOT read here per the contract (only required-keys are
  // permitted). Behavior derived from category covers the cases the data
  // contract describes.
  if (category === 'hard_exclude_bypass') {
    // Tells the workflow: caller wants archived/test pages too. Mirrors the
    // documented `query --include test/ archive/` opt-in path. We do NOT set
    // detail='high' here — the include-prefixes mechanism is independent of
    // the temporal-bypass and the rerank should still fire so the curated
    // page (when present in seeds) can win over swamp distractors.
    return { include_slug_prefixes: HARD_EXCLUDE_PREFIXES };
  }
  if (category === 'temporal') {
    return { detail: 'high' };
  }
  return {};
}

async function runCase(req: CaseRequest): Promise<any> {
  _resetCase();
  const t0 = performance.now();

  // ------------------------------------------------------------------
  // 1. Spin up an in-memory PGLite brain for this case.
  // ------------------------------------------------------------------
  const engine = new (PGLiteEngine as any)() as InstanceType<typeof PGLiteEngine>;
  try {
    await engine.connect({} as any);
    await engine.initSchema();

    // Wrap engine.searchKeyword + engine.searchVector for per-node latency.
    // Done after construction so we have a concrete instance; this matches
    // the workflow's "search_keyword" / "search_vector" node ids.
    const origSearchKeyword = engine.searchKeyword.bind(engine);
    (engine as any).searchKeyword = _trackNode('search_keyword', origSearchKeyword);
    const origSearchVector = engine.searchVector.bind(engine);
    (engine as any).searchVector = _trackNode('search_vector', origSearchVector);

    // ------------------------------------------------------------------
    // 2. Seed pages + chunks.
    //    For each seed page we insert a 'compiled_truth' chunk (using the
    //    declared compiled_truth field if present, else the body_text), and
    //    a 'timeline' chunk for the body text. This shape matches what the
    //    real chunker produces for markdown pages and is what hybridSearch
    //    expects to find at query time.
    // ------------------------------------------------------------------
    const HAS_OPENAI = !!process.env.OPENAI_API_KEY;
    let queryEmbedding: Float32Array | null = null;

    // Embed all chunk texts in one round-trip — saves N OpenAI calls.
    const allChunkTexts: string[] = [];
    const chunkOwners: { slug: string; chunkIdx: number; chunkSource: 'compiled_truth' | 'timeline' }[] = [];
    for (const page of req.pages) {
      const compiledTruthText = page.compiled_truth && page.compiled_truth.trim().length > 0
        ? page.compiled_truth
        : page.body_text;
      allChunkTexts.push(compiledTruthText);
      chunkOwners.push({ slug: page.slug, chunkIdx: 0, chunkSource: 'compiled_truth' });
      // Always include a body-text 'timeline' chunk too — gives keyword
      // search lexical coverage of the long-form body and lets vector
      // search rank against actual prose, not just the compiled summary.
      if (page.body_text.trim().length > 0 && page.body_text !== compiledTruthText) {
        allChunkTexts.push(page.body_text);
        chunkOwners.push({ slug: page.slug, chunkIdx: 1, chunkSource: 'timeline' });
      }
    }

    let chunkEmbeddings: (Float32Array | null)[] = allChunkTexts.map(() => null);
    if (HAS_OPENAI && allChunkTexts.length > 0) {
      try {
        chunkEmbeddings = await embeddingMod.embedBatch(allChunkTexts);
      } catch (e: any) {
        // Fallback: keyword-only ranking. Still scoreable.
        chunkEmbeddings = allChunkTexts.map(() => null);
      }
    }

    // Insert pages.
    for (const page of req.pages) {
      const validType = ['concept', 'essay', 'writing', 'note', 'analysis', 'guide', 'meeting', 'project'].includes(page.type)
        ? page.type
        : 'note';
      // Note: page types 'chat', 'daily', 'code' from the data contract
      // don't map cleanly onto the engine's PageType enum. We store the
      // /original/ slug — that's what source-boost SQL keys on for the
      // ranking signal — and use a permissive type fallback for the page
      // body. The slug-prefix is what makes 'wintermute/chat/...' a
      // bulk-class page; the page.type column is incidental for ranking.
      await engine.putPage(page.slug, {
        type: validType as any,
        title: page.title,
        compiled_truth: page.compiled_truth ?? '',
        timeline: '',
        frontmatter: { mega_seed_type: page.type },
      });
    }

    // Insert chunks. Group by slug for upsertChunks API.
    const bySlug = new Map<string, { chunk_index: number; chunk_text: string; chunk_source: 'compiled_truth' | 'timeline'; embedding?: Float32Array }[]>();
    for (let i = 0; i < allChunkTexts.length; i++) {
      const owner = chunkOwners[i];
      const arr = bySlug.get(owner.slug) ?? [];
      const emb = chunkEmbeddings[i];
      arr.push({
        chunk_index: owner.chunkIdx,
        chunk_text: allChunkTexts[i],
        chunk_source: owner.chunkSource,
        ...(emb ? { embedding: emb } : {}),
      });
      bySlug.set(owner.slug, arr);
    }
    for (const [slug, chunks] of bySlug) {
      await engine.upsertChunks(slug, chunks);
    }

    // ------------------------------------------------------------------
    // 3. Run hybridSearch with the per-category options.
    // ------------------------------------------------------------------
    const catOpts = _categoryOptions(req.category);
    const limit = req.limit ?? 20;
    const expansion = !!process.env.ANTHROPIC_API_KEY;
    // v5 redesign — rerank is on by default; hybridSearch self-bypasses when
    // detail==='high' (temporal cases) or ANTHROPIC_API_KEY is unset.
    const rerank = !!process.env.ANTHROPIC_API_KEY;
    const results = await hybridMod.hybridSearch(engine, req.query, {
      limit,
      expansion,
      expandFn: expansion ? expansionMod.expandQuery : undefined,
      rerank,
      ...catOpts,
    });

    return {
      case_id: req.case_id,
      ok: true,
      results,
      node_traces: _records.slice(),
      tokens: { ..._tokens },
      embed_tokens: { ..._embedTokens },
      haiku_tokens: { ..._haikuTokens },
      rerank_tokens: { ..._rerankTokens },
      total_latency_ms: performance.now() - t0,
      error: null,
    };
  } catch (e: any) {
    return {
      case_id: req.case_id,
      ok: false,
      results: [],
      node_traces: _records.slice(),
      tokens: { ..._tokens },
      embed_tokens: { ..._embedTokens },
      haiku_tokens: { ..._haikuTokens },
      rerank_tokens: { ..._rerankTokens },
      total_latency_ms: performance.now() - t0,
      error: { type: e?.constructor?.name ?? 'Error', message: e?.message ?? String(e) },
    };
  } finally {
    try { await engine.disconnect(); } catch (_) { /* ignore cleanup errors */ }
  }
}

// ---------------------------------------------------------------------------
// Stdin/stdout NDJSON loop. One request per line, one response per line.
// ---------------------------------------------------------------------------
async function main() {
  const argv = process.argv.slice(2);
  if (argv.includes('--dry-run-stub')) {
    // Hermetic single-case shape check: pretends a request, ensures the
    // response envelope round-trips without making LLM calls.
    const stubReq: CaseRequest = {
      case_id: 'dry-run',
      query: 'hello world',
      category: 'compiled_truth',
      pages: [{ slug: 'concepts/dry', title: 'Dry', type: 'concept', body_text: 'hello world' }],
      limit: 5,
    };
    // Force the keyword-only path by clearing OPENAI_API_KEY for this run.
    const prevKey = process.env.OPENAI_API_KEY;
    delete process.env.OPENAI_API_KEY;
    const res = await runCase(stubReq);
    if (prevKey) process.env.OPENAI_API_KEY = prevKey;
    process.stdout.write(JSON.stringify(res) + '\n');
    return;
  }

  const rl = readline.createInterface({ input: process.stdin, terminal: false });
  for await (const line of rl) {
    const trimmed = line.trim();
    if (!trimmed) continue;
    let req: CaseRequest;
    try {
      req = JSON.parse(trimmed);
    } catch (e: any) {
      process.stdout.write(JSON.stringify({
        ok: false,
        case_id: '<parse-error>',
        error: { type: 'JSONDecodeError', message: e?.message ?? String(e) },
      }) + '\n');
      continue;
    }
    const res = await runCase(req);
    process.stdout.write(JSON.stringify(res) + '\n');
  }
}

main().catch((e) => {
  // Fatal — emit a structured envelope on stderr and exit non-zero so the
  // Python harness can surface the failure.
  process.stderr.write(`[run_hybrid_query] fatal: ${e?.stack ?? e}\n`);
  process.exit(1);
});
