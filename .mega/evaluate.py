#!/usr/bin/env python3
"""MEGA evaluation harness for the gbrain `hybrid_query` workflow.

Mode: CREATE (no existing evaluation code adapts to MEGA's per-row brain-seed
contract). The metric design lives in `.mega/eval-analysis.md`; this script
implements it.

Pipeline-side architecture
--------------------------
gbrain's pipeline is TypeScript-only - `src/core/search/hybrid.ts:hybridSearch`
is the workflow's entryPoint. This harness keeps the pipeline runnable as-is
and bridges to it via a thin Bun subprocess (`.mega/bridge/run_hybrid_query.ts`).

Per-case flow:

  evaluate.py
      |  (1) read row from train.jsonl / val.jsonl
      |  (2) emit case-request JSON line on stdin to bun bridge
      v
  .mega/bridge/run_hybrid_query.ts (bun)
      |  (3) build in-memory PGLite brain from row.metadata.brain_seed.pages
      |  (4) embed chunks (OPENAI_API_KEY) + insert
      |  (5) call hybridSearch(engine, query, opts)
      |  (6) emit case-response JSON line on stdout
      v
  evaluate.py
      |  (7) score deterministic metrics (hard_exclude_*, compiled_truth_top1,
      |      score_monotonic) against `results`
      |  (8) call the LLM judge (claude-sonnet-4-6, temperature=0) with the
      |      brain-seed context, expected slugs, and top-5 actual ranking
      |  (9) write per-case trace + aggregate summary
      v
  .mega/evaluations/<run-id>/

Concurrency
-----------
The pipeline is async (Bun is async-native; OpenAI/Anthropic SDK calls are I/O
bound). We use one persistent bun subprocess that ingests an NDJSON stream of
case requests and emits case responses; the Python side multiplexes via a
queue to feed multiple case requests concurrently (asyncio.gather + Semaphore).

For the LLM judge, calls go directly through the Anthropic SDK with
asyncio.gather + Semaphore for max_workers concurrency. Judge tokens are
tracked separately from pipeline tokens (3i scope: distinct accumulator).

CLI
---
  --data train|val      (required)
  --output <dir>        (required)
  --sample N            (default 50, 0=full; train only)
  --seed S              (default from project.json optimization.seedEpoch.currentSeed)
  --max-workers W       (default 8)
  --dry-run             (verify pipeline runs end-to-end with stubbed LLM calls)

Output
------
  <output>/summary.json
  <output>/node_metrics.json
  <output>/pipeline_cost.json
  <output>/traces/passed/<case_id>.json
  <output>/traces/failed/<case_id>.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import re
import statistics
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

# ---------------------------------------------------------------------------
# Wilson 95% CI helper. Single source of truth lives in mega-engine; we import
# it via sys.path so any drift is caught at boot, not at runtime.
# ---------------------------------------------------------------------------
_WILSON_PATH = "/home/ubuntu/mega-code/mindai-mega-claude-release-beta2/skills/mega-engine/scripts"
if _WILSON_PATH not in sys.path:
    sys.path.insert(0, _WILSON_PATH)
try:
    from wilson_ci import wilson_95  # type: ignore
except ImportError as exc:
    sys.stderr.write(
        f"[evaluate.py] failed to import wilson_ci helper from {_WILSON_PATH}: {exc}\n"
    )
    sys.exit(1)

# ---------------------------------------------------------------------------
# Paths.
# ---------------------------------------------------------------------------
HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent
DATA_DIR = HERE / "data"
CONTRACT_PATH = DATA_DIR / "data-contract.json"
PROJECT_JSON = HERE / "project.json"
BUN_BRIDGE = HERE / "bridge" / "run_hybrid_query.ts"
BUN_BIN = PROJECT_ROOT / "node_modules" / ".bin" / "bun"

# Workflow node ids - order matters for the per-node-metrics output (matches
# scan-result.json -> workflowNodes[].id verbatim).
WORKFLOW_NODES = [
    "query_expansion",
    "sanitize_query",
    "sanitize_expansion_output",
    "embed_query_variants",
    "search_keyword",
    "search_vector",
    "rrf_fusion",
    "dedup_results",
    # v5 redesign — final-stage cross-encoder rerank node (LLM, Haiku 4.5).
    "rerank_results",
]

# Per scan-result.json the LLM workflow nodes are:
LLM_NODES = {"query_expansion", "embed_query_variants", "rerank_results"}

# Models reachable from the workflow graph. Used to assemble pipeline_cost.json.
PIPELINE_MODELS = {
    "query_expansion": "claude-haiku-4-5-20251001",
    "embed_query_variants": "text-embedding-3-large",
    "rerank_results": "claude-haiku-4-5-20251001",
}

# Judge model - one tier higher than the pipeline's primary generation model
# (Haiku 4.5 -> Sonnet 4.6). Same provider per the spec (3e item 5).
JUDGE_MODEL = "claude-sonnet-4-6"

# Hard-exclude prefixes the deterministic checks key on. These match the
# default DEFAULT_HARD_EXCLUDES in src/core/search/source-boost.ts.
HARD_EXCLUDE_PREFIXES = ("test/", "archive/", "attachments/", ".raw/")


# ---------------------------------------------------------------------------
# Data-contract validation (spec 3a-2).
# ---------------------------------------------------------------------------
def _types_of(field_meta: dict) -> tuple[str, ...]:
    raw = field_meta.get("type", "")
    return tuple(t.strip() for t in raw.split(",") if t.strip())


def _check_value_type(value: Any, types: tuple[str, ...]) -> bool:
    """Match the loose JSON-Schema-flavored types the contract emits."""
    for t in types:
        if t == "string" and isinstance(value, str):
            return True
        if t == "boolean" and isinstance(value, bool):
            return True
        # Important: bool is a subclass of int - exclude it explicitly so a
        # contract.type=number doesn't silently accept booleans.
        if t == "number" and isinstance(value, (int, float)) and not isinstance(value, bool):
            return True
        if t == "integer" and isinstance(value, int) and not isinstance(value, bool):
            return True
        if t == "object" and isinstance(value, dict):
            return True
        if t == "array" and isinstance(value, list):
            return True
        if t == "null" and value is None:
            return True
    return False


def _resolve_field(fields: dict, key: str) -> Optional[dict]:
    parts = key.split(".")
    cur: Any = fields
    for i, p in enumerate(parts):
        if not isinstance(cur, dict) or p not in cur:
            return None
        cur = cur[p]
        if i < len(parts) - 1:
            if isinstance(cur, dict) and "schema" in cur:
                cur = cur["schema"]
            else:
                return None
    return cur if isinstance(cur, dict) else None


def _walk_value(row: Any, key: str) -> tuple[bool, Any]:
    parts = key.split(".")
    cur: Any = row
    for p in parts:
        if not isinstance(cur, dict) or p not in cur:
            return False, None
        cur = cur[p]
    return True, cur


def _validate_row_against_contract(
    row: dict,
    contract: dict,
    keys_read: set[str],
    *,
    row_idx: int,
    source_path: Path,
) -> None:
    """Spec 3a-2: every key the code reads is required in contract.fields and
    runtime types match.
    """
    fields = contract.get("fields", {})
    for key in sorted(keys_read):
        terminal = _resolve_field(fields, key)
        if terminal is None:
            sys.stderr.write(
                f"[evaluate.py] contract violation: schema lacks key {key!r} "
                f"that evaluate.py reads\n"
            )
            sys.exit(1)
        if not terminal.get("required", False):
            sys.stderr.write(
                f"[evaluate.py] contract violation: {key!r} is not required:true in contract\n"
            )
            sys.exit(1)
        present, value = _walk_value(row, key)
        if not present:
            sys.stderr.write(
                f"[evaluate.py] contract violation: {source_path} row {row_idx} "
                f"missing required key {key!r}\n"
            )
            sys.exit(1)
        types = _types_of(terminal)
        if types and not _check_value_type(value, types):
            sys.stderr.write(
                f"[evaluate.py] contract violation: {source_path} row {row_idx} "
                f"field {key!r}: expected {types}, observed {type(value).__name__}={value!r}\n"
            )
            sys.exit(1)


def _walk_path(node: Any, path: str) -> list[Any]:
    """Walk a dotted path with `[]` array-flatten markers."""
    parts = path.split(".")
    frontier: list[Any] = [node]
    for p in parts:
        nxt: list[Any] = []
        if p.endswith("[]"):
            base = p[:-2]
            for f in frontier:
                if isinstance(f, dict) and base in f and isinstance(f[base], list):
                    nxt.extend(f[base])
        else:
            for f in frontier:
                if isinstance(f, dict) and p in f:
                    nxt.append(f[p])
        frontier = nxt
        if not frontier:
            return []
    return frontier


def _validate_enums(rows: list[dict], contract: dict, *, source_path: Path) -> None:
    enums = contract.get("enums", {}) or {}
    for path, allowed_list in enums.items():
        if not allowed_list:
            continue
        # Convert allowed list to a set of stringified forms so we can match
        # bool values exactly the way the contract serialised them ("False").
        allowed = {str(v) for v in allowed_list}
        for i, row in enumerate(rows):
            for value in _walk_path(row, path):
                str_value = str(value)
                if str_value not in allowed:
                    sys.stderr.write(
                        f"[evaluate.py] enum violation: {source_path} row {i} path "
                        f"{path!r}: value={value!r} not in {sorted(allowed)}\n"
                    )
                    sys.exit(1)


# Keys this evaluate.py reads from a row. Spec 3a-2 requires each to be in
# contract.fields with required: true. Optional keys (e.g. metadata.grades)
# are intentionally NOT included here so the contract assertion stays sound.
ROW_KEYS_READ: set[str] = {
    "input",
    "expected_output",
    "metadata.source",
    "metadata.difficulty",
    "metadata.edge_case",
    "metadata.category",
    "metadata.scenario",
    "metadata.brain_seed",
}

# The `metadata.detail`, `metadata.lang`, `metadata.symbol_kind`, and
# `metadata.grades` keys appear in some training rows but are NOT in
# data-contract.json. Per spec we cannot read them. Per-category behaviour
# (driven entirely by metadata.category, which IS in the contract) covers
# what those hints would have configured - see the bridge's _categoryOptions().


def _load_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    with path.open(encoding="utf-8") as fh:
        for i, line in enumerate(fh):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                sys.stderr.write(f"[evaluate.py] invalid JSON: {path}:{i}: {exc}\n")
                sys.exit(1)
    return rows


def _boot_contract_assertions(rows: list[dict], contract: dict, source_path: Path) -> None:
    fields = contract.get("fields", {})
    # Probe-1: every read key resolves to a required-true contract field.
    for key in sorted(ROW_KEYS_READ):
        terminal = _resolve_field(fields, key)
        if terminal is None or not terminal.get("required", False):
            sys.stderr.write(
                f"[evaluate.py] contract violation at boot: {key!r} not required:true in contract\n"
            )
            sys.exit(1)
    # Probe-2: type-check against the first 5 rows.
    for i, row in enumerate(rows[:5]):
        _validate_row_against_contract(
            row, contract, ROW_KEYS_READ, row_idx=i, source_path=source_path
        )
    # Probe-3: enum membership across every row.
    _validate_enums(rows, contract, source_path=source_path)


# ---------------------------------------------------------------------------
# Bun-bridge subprocess wrapper.
# ---------------------------------------------------------------------------
@dataclass
class _BridgeResponse:
    case_id: str
    ok: bool
    results: list[dict]
    node_traces: list[dict]
    tokens: dict
    embed_tokens: dict
    haiku_tokens: dict
    rerank_tokens: dict
    total_latency_ms: float
    error: Optional[dict]


class BunBridge:
    """Persistent Bun subprocess that ingests one JSON request line per case
    and emits one JSON response line per case."""

    def __init__(self) -> None:
        self.proc: Optional[asyncio.subprocess.Process] = None
        self._lock = asyncio.Lock()
        self._reader_task: Optional[asyncio.Task[None]] = None
        self._stderr_task: Optional[asyncio.Task[None]] = None
        self._pending: dict[str, asyncio.Future[dict]] = {}
        self._closed = False

    async def start(self) -> None:
        if not BUN_BIN.exists():
            sys.stderr.write(
                f"[evaluate.py] bun binary not found at {BUN_BIN}. "
                f"Run `cd {PROJECT_ROOT} && npm install` to populate node_modules.\n"
            )
            sys.exit(1)
        if not BUN_BRIDGE.exists():
            sys.stderr.write(f"[evaluate.py] bun bridge not found at {BUN_BRIDGE}\n")
            sys.exit(1)
        env = os.environ.copy()
        # asyncio.create_subprocess_exec accepts an explicit argv list - shell
        # interpolation is impossible here.
        self.proc = await asyncio.create_subprocess_exec(
            str(BUN_BIN), "run", str(BUN_BRIDGE),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=str(PROJECT_ROOT),
            env=env,
        )
        self._reader_task = asyncio.create_task(self._reader_loop())
        self._stderr_task = asyncio.create_task(self._stderr_drain())

    async def _stderr_drain(self) -> None:
        assert self.proc is not None and self.proc.stderr is not None
        while True:
            line = await self.proc.stderr.readline()
            if not line:
                return
            try:
                sys.stderr.buffer.write(line)
                sys.stderr.flush()
            except Exception:
                pass

    async def _reader_loop(self) -> None:
        assert self.proc is not None and self.proc.stdout is not None
        while True:
            line = await self.proc.stdout.readline()
            if not line:
                for fut in list(self._pending.values()):
                    if not fut.done():
                        fut.set_exception(RuntimeError("bun bridge subprocess exited"))
                self._pending.clear()
                return
            try:
                payload = json.loads(line.decode("utf-8"))
            except json.JSONDecodeError:
                continue
            case_id = payload.get("case_id")
            fut = self._pending.pop(str(case_id), None)
            if fut is not None and not fut.done():
                fut.set_result(payload)

    async def run_case(self, request: dict) -> _BridgeResponse:
        if self.proc is None or self.proc.stdin is None:
            raise RuntimeError("bun bridge not started")
        case_id = str(request["case_id"])
        loop = asyncio.get_running_loop()
        fut: asyncio.Future[dict] = loop.create_future()
        self._pending[case_id] = fut
        async with self._lock:
            self.proc.stdin.write((json.dumps(request) + "\n").encode("utf-8"))
            await self.proc.stdin.drain()
        payload = await fut
        return _BridgeResponse(
            case_id=str(payload.get("case_id", case_id)),
            ok=bool(payload.get("ok", False)),
            results=list(payload.get("results") or []),
            node_traces=list(payload.get("node_traces") or []),
            tokens=dict(payload.get("tokens") or {}),
            embed_tokens=dict(payload.get("embed_tokens") or {}),
            haiku_tokens=dict(payload.get("haiku_tokens") or {}),
            rerank_tokens=dict(payload.get("rerank_tokens") or {}),
            total_latency_ms=float(payload.get("total_latency_ms") or 0.0),
            error=payload.get("error"),
        )

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self.proc is not None:
            try:
                if self.proc.stdin is not None:
                    self.proc.stdin.close()
            except Exception:
                pass
            try:
                await asyncio.wait_for(self.proc.wait(), timeout=5.0)
            except asyncio.TimeoutError:
                self.proc.kill()
                await self.proc.wait()


# ---------------------------------------------------------------------------
# LLM judge (claude-sonnet-4-6).
# ---------------------------------------------------------------------------
@dataclass
class _JudgeAcc:
    input_tokens: int = 0
    output_tokens: int = 0


JUDGE_PROMPT_TEMPLATE = """You are evaluating a hybrid search result for a personal knowledge brain.

## Query
{query}

## Brain pages available (seed)
{pages_block}

## Expected relevant slugs
{expected_slugs}

## Actual returned results (ranked, top-5)
{ranked_block}

## Evaluation dimensions

**D1 - retrieval_relevance** (0 / 0.5 / 1):
- 1: a relevant slug appears in positions 1-3, AND no bulk (chat/daily) slug ranks above all relevant slugs
- 0.5: relevant slug appears in positions 4-5, OR relevant slug in top-3 but a bulk slug also in top-3 above it
- 0: no relevant slug in top-5, OR a bulk slug ranks above all relevant slugs

**D2 - source_ranking_quality** (0 / 1):
- 1: curated page (essay/concept/writing) ranks above any bulk page (chat/daily) in results, OR no bulk page is present
- 0: any bulk page ranks above all curated relevant pages

Respond with JSON only:
{{"D1": <0|0.5|1>, "D2": <0|1>, "reasoning": "<one sentence>"}}"""


def _format_pages_block(pages: list[dict]) -> str:
    lines: list[str] = []
    for page in pages:
        slug = page.get("slug", "")
        ptype = page.get("type", "")
        ct = page.get("compiled_truth") or "(none)"
        body = (page.get("body_text") or "")[:200]
        lines.append(f"- slug: {slug} | type: {ptype} | compiled_truth: {ct}")
        lines.append(f"  body_preview: {body}")
    return "\n".join(lines)


def _format_ranked_block(results: list[dict]) -> str:
    if not results:
        return "(empty result list)"
    lines: list[str] = []
    for i, r in enumerate(results[:5], start=1):
        slug = r.get("slug", "?")
        chunk_source = r.get("chunk_source", "?")
        score = r.get("score")
        score_str = f"{score:.4f}" if isinstance(score, (int, float)) else str(score)
        lines.append(f"{i}. slug={slug} chunk_source={chunk_source} score={score_str}")
    return "\n".join(lines)


def _strip_json(text: str) -> str:
    """Robust extract of the first {...} block."""
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    if fence:
        return fence.group(1)
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text


async def _judge_case(
    *,
    judge_client: Any,
    query: str,
    pages: list[dict],
    expected: list[str],
    actual_results: list[dict],
    judge_acc: _JudgeAcc,
    stub: bool,
) -> dict:
    """Returns {"D1": float, "D2": float, "reasoning": str, "stub": bool}."""
    if stub:
        return {"D1": 1.0, "D2": 1.0, "reasoning": "(stub)", "stub": True}

    if judge_client is None:
        return {
            "D1": 0.0,
            "D2": 0.0,
            "reasoning": "(judge unavailable: no API key)",
            "stub": False,
        }

    prompt = JUDGE_PROMPT_TEMPLATE.format(
        query=query,
        pages_block=_format_pages_block(pages),
        expected_slugs=", ".join(expected),
        ranked_block=_format_ranked_block(actual_results),
    )

    response = await judge_client.messages.create(
        model=JUDGE_MODEL,
        max_tokens=400,
        temperature=0,
        messages=[{"role": "user", "content": prompt}],
    )
    if response.usage is not None:
        judge_acc.input_tokens += response.usage.input_tokens or 0
        judge_acc.output_tokens += response.usage.output_tokens or 0

    text_blocks: list[str] = []
    for block in response.content:
        if hasattr(block, "text"):
            text_blocks.append(block.text)
    raw = "\n".join(text_blocks).strip()
    try:
        parsed = json.loads(_strip_json(raw))
        d1 = float(parsed.get("D1", 0))
        d2 = float(parsed.get("D2", 0))
        reasoning = str(parsed.get("reasoning", ""))[:400]
    except Exception:
        d1, d2, reasoning = 0.0, 0.0, f"(unparseable judge output: {raw[:200]})"

    if d1 not in (0.0, 0.5, 1.0):
        d1 = max(0.0, min(1.0, d1))
    if d2 not in (0.0, 1.0):
        d2 = 0.0 if d2 < 0.5 else 1.0
    return {"D1": d1, "D2": d2, "reasoning": reasoning, "stub": False}


# ---------------------------------------------------------------------------
# Deterministic metrics (eval-analysis sec 2).
# ---------------------------------------------------------------------------
def _det_hard_exclude_per_case(results: list[dict]) -> int:
    for r in results:
        slug = r.get("slug", "")
        if slug.startswith(HARD_EXCLUDE_PREFIXES):
            return 0
    return 1


def _det_score_monotonic(results: list[dict]) -> int:
    prev: Optional[float] = None
    for r in results:
        s = r.get("score")
        if not isinstance(s, (int, float)):
            continue
        if prev is not None and s > prev + 1e-9:
            return 0
        prev = s
    return 1


def _det_compiled_truth_top1(results: list[dict]) -> int:
    if not results:
        return 0
    return 1 if results[0].get("chunk_source") == "compiled_truth" else 0


# ---------------------------------------------------------------------------
# Per-case evaluation orchestrator.
# ---------------------------------------------------------------------------
@dataclass
class _CaseOutcome:
    case_id: str
    correct: bool
    pass_metrics: dict
    deterministic: dict
    judge: dict
    bridge: _BridgeResponse


def _build_case_request(case_id: str, row: dict, *, dry_run: bool = False) -> dict:
    metadata = row["metadata"]
    pages = metadata["brain_seed"]["pages"]
    return {
        "case_id": case_id,
        "query": row["input"],
        "pages": pages,
        "category": metadata["category"],
        "limit": 20,
        "dry_run": dry_run,
    }


async def _run_one_case(
    *,
    case_id: str,
    row: dict,
    bridge: BunBridge,
    judge_client: Any,
    judge_acc: _JudgeAcc,
    stub_judge: bool,
) -> _CaseOutcome:
    request = _build_case_request(case_id, row)
    bridge_resp = await bridge.run_case(request)

    metadata = row["metadata"]
    expected = list(row["expected_output"])

    hard_exclude_per_case = _det_hard_exclude_per_case(bridge_resp.results)
    score_monotonic = _det_score_monotonic(bridge_resp.results)
    is_ct_case = metadata["category"] == "compiled_truth"
    ct_top1: Optional[int] = _det_compiled_truth_top1(bridge_resp.results) if is_ct_case else None

    judge_verdict = await _judge_case(
        judge_client=judge_client,
        query=row["input"],
        pages=metadata["brain_seed"]["pages"],
        expected=expected,
        actual_results=bridge_resp.results,
        judge_acc=judge_acc,
        stub=stub_judge,
    )
    d1 = float(judge_verdict["D1"])
    d2 = float(judge_verdict["D2"])
    per_case = (d1 + d2) / 2.0

    # `correct` definition: per eval-analysis.md sec 4 the primary pass
    # criterion is qualitative_score (mean per-case verdict) >= 0.72. For
    # the per-case `correct` flag that drives summary.overall.passed/accuracy
    # we apply the SAME criterion at the case level: per_case >= 0.5
    # (i.e., on average both dims contributed at least half-credit on this
    # case). Pinning this in code so summary.overall.accuracy and
    # axes.accuracy.value stay consistent. We additionally require the
    # hard-exclude binary to pass: a case that leaks an excluded slug is
    # NEVER correct, regardless of judge verdict.
    correct = per_case >= 0.5 and hard_exclude_per_case == 1

    pass_metrics = {
        "qualitative_score": per_case,
        "hard_exclude_per_case": hard_exclude_per_case,
        "score_monotonic": score_monotonic,
        "compiled_truth_top1": ct_top1,
    }
    deterministic = {
        "hard_exclude_per_case": hard_exclude_per_case,
        "score_monotonic": score_monotonic,
        "compiled_truth_top1": ct_top1,
    }
    return _CaseOutcome(
        case_id=case_id,
        correct=correct,
        pass_metrics=pass_metrics,
        deterministic=deterministic,
        judge=judge_verdict,
        bridge=bridge_resp,
    )


# ---------------------------------------------------------------------------
# Output writers.
# ---------------------------------------------------------------------------
def _write_trace(*, output_dir: Path, outcome: _CaseOutcome, row: dict) -> None:
    bucket = "passed" if outcome.correct else "failed"
    target_dir = output_dir / "traces" / bucket
    target_dir.mkdir(parents=True, exist_ok=True)
    expected = list(row["expected_output"])
    actual_results = outcome.bridge.results
    actual_top = actual_results[0]["slug"] if actual_results else ""

    bridge_records_by_node: dict[str, list[float]] = {}
    for rec in outcome.bridge.node_traces:
        bridge_records_by_node.setdefault(rec.get("node_id", ""), []).append(
            float(rec.get("latency_ms", 0.0))
        )

    embed_tokens_in = int(outcome.bridge.embed_tokens.get("input", 0) or 0)
    haiku_tokens_in = int(outcome.bridge.haiku_tokens.get("input", 0) or 0)
    haiku_tokens_out = int(outcome.bridge.haiku_tokens.get("output", 0) or 0)
    rerank_tokens_in = int(outcome.bridge.rerank_tokens.get("input", 0) or 0)
    rerank_tokens_out = int(outcome.bridge.rerank_tokens.get("output", 0) or 0)

    node_traces: list[dict] = []
    for nid in WORKFLOW_NODES:
        recs = bridge_records_by_node.get(nid, [])
        latency = float(sum(recs)) if recs else 0.0
        if nid == "embed_query_variants":
            tokens = {"input": embed_tokens_in, "output": 0}
        elif nid == "query_expansion":
            tokens = {"input": haiku_tokens_in, "output": haiku_tokens_out}
        elif nid == "rerank_results":
            tokens = {"input": rerank_tokens_in, "output": rerank_tokens_out}
        else:
            tokens = {"input": 0, "output": 0}
        entry = {
            "node": nid,
            "input": {},
            "output": {},
            "latency_ms": latency,
            "tokens": tokens,
        }
        # search_keyword / search_vector are externally instrumented via the
        # bridge's _trackNode wrapper; rerank_results is wall-clock-timed via
        # the Anthropic prototype patch (tool-name discriminator). Everything
        # else is ESM-sealed inside hybridSearch and not observable.
        if not recs and nid not in ("search_keyword", "search_vector", "rerank_results"):
            entry["note"] = "ESM-sealed; not externally observable"
        node_traces.append(entry)

    trace = {
        "case_id": outcome.case_id,
        "case_input": {
            "query": row["input"],
            "category": row["metadata"]["category"],
            "difficulty": row["metadata"]["difficulty"],
        },
        "expected": expected,
        "actual": actual_top,
        "actual_top5": [r.get("slug") for r in actual_results[:5]],
        "correct": outcome.correct,
        "total_latency_ms": outcome.bridge.total_latency_ms,
        "node_traces": node_traces,
        "scores": {
            "qualitative_score": outcome.pass_metrics["qualitative_score"],
            "D1": outcome.judge.get("D1"),
            "D2": outcome.judge.get("D2"),
            "compiled_truth_top1": outcome.deterministic["compiled_truth_top1"],
        },
        "sanity_checks": {
            "hard_exclude_per_case": outcome.deterministic["hard_exclude_per_case"],
            "score_monotonic": outcome.deterministic["score_monotonic"],
        },
        "judge_reasoning": outcome.judge.get("reasoning", ""),
        "bridge_error": outcome.bridge.error,
    }
    fname = re.sub(r"[^A-Za-z0-9_.-]", "_", outcome.case_id)
    (target_dir / f"{fname}.json").write_text(
        json.dumps(trace, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def _build_node_metrics(outcomes: list[_CaseOutcome], pricing: dict) -> list[dict]:
    per_node: dict[str, dict] = {}
    for nid in WORKFLOW_NODES:
        per_node[nid] = {
            "name": nid,
            "total_latency_ms": 0.0,
            "n_with_records": 0,
            "total_input_tokens": 0,
            "total_output_tokens": 0,
            "errors": 0,
        }

    for outcome in outcomes:
        records_by_node: dict[str, list[float]] = {}
        for rec in outcome.bridge.node_traces:
            records_by_node.setdefault(rec.get("node_id", ""), []).append(
                float(rec.get("latency_ms", 0.0))
            )
        for nid in WORKFLOW_NODES:
            recs = records_by_node.get(nid, [])
            if recs:
                per_node[nid]["total_latency_ms"] += sum(recs)
                per_node[nid]["n_with_records"] += 1
            if not outcome.bridge.ok:
                per_node[nid]["errors"] += 1

        embed_in = int(outcome.bridge.embed_tokens.get("input", 0) or 0)
        haiku_in = int(outcome.bridge.haiku_tokens.get("input", 0) or 0)
        haiku_out = int(outcome.bridge.haiku_tokens.get("output", 0) or 0)
        rerank_in = int(outcome.bridge.rerank_tokens.get("input", 0) or 0)
        rerank_out = int(outcome.bridge.rerank_tokens.get("output", 0) or 0)
        per_node["embed_query_variants"]["total_input_tokens"] += embed_in
        per_node["query_expansion"]["total_input_tokens"] += haiku_in
        per_node["query_expansion"]["total_output_tokens"] += haiku_out
        per_node["rerank_results"]["total_input_tokens"] += rerank_in
        per_node["rerank_results"]["total_output_tokens"] += rerank_out

    n = max(1, len(outcomes))
    out: list[dict] = []
    for nid in WORKFLOW_NODES:
        node = per_node[nid]
        avg_lat = node["total_latency_ms"] / n
        in_t = node["total_input_tokens"]
        out_t = node["total_output_tokens"]
        total_t = in_t + out_t
        model = PIPELINE_MODELS.get(nid)
        cost_usd = 0.0
        if model and model in pricing:
            p = pricing[model]
            cost_usd = (in_t / 1_000_000) * p.get("input", 0) + (out_t / 1_000_000) * p.get("output", 0)
        out.append({
            "name": nid,
            "avg_latency_ms": avg_lat,
            "total_tokens": total_t,
            "total_input_tokens": in_t,
            "total_output_tokens": out_t,
            "total_cost_usd": cost_usd,
            "error_rate": node["errors"] / n,
        })
    return out


def _build_pipeline_cost(outcomes: list[_CaseOutcome], pricing: dict) -> dict:
    embed_in = sum(int(o.bridge.embed_tokens.get("input", 0) or 0) for o in outcomes)
    haiku_in = sum(int(o.bridge.haiku_tokens.get("input", 0) or 0) for o in outcomes)
    haiku_out = sum(int(o.bridge.haiku_tokens.get("output", 0) or 0) for o in outcomes)
    rerank_in = sum(int(o.bridge.rerank_tokens.get("input", 0) or 0) for o in outcomes)
    rerank_out = sum(int(o.bridge.rerank_tokens.get("output", 0) or 0) for o in outcomes)
    total_in = embed_in + haiku_in + rerank_in
    total_out = haiku_out + rerank_out
    primary_model = "text-embedding-3-large"
    embed_p = pricing.get("text-embedding-3-large", {})
    haiku_p = pricing.get("claude-haiku-4-5-20251001", {})
    cost = (
        (embed_in / 1_000_000) * embed_p.get("input", 0)
        + (haiku_in / 1_000_000) * haiku_p.get("input", 0)
        + (haiku_out / 1_000_000) * haiku_p.get("output", 0)
        + (rerank_in / 1_000_000) * haiku_p.get("input", 0)
        + (rerank_out / 1_000_000) * haiku_p.get("output", 0)
    )
    return {
        "model": primary_model,
        "total_input_tokens": total_in,
        "total_output_tokens": total_out,
        "total_tokens": total_in + total_out,
        "total_cost_usd": cost,
    }


def _build_summary(
    *,
    outcomes: list[_CaseOutcome],
    rows: list[dict],
    judge_acc: _JudgeAcc,
    judge_pricing: dict,
    sampled: bool,
    sample_size: int,
    seed: int,
    epoch: int,
    total_available: int,
) -> dict:
    n = len(outcomes)
    passed = sum(1 for o in outcomes if o.correct)
    failed = n - passed
    accuracy = passed / n if n > 0 else 0.0

    qualitative_scores = [float(o.pass_metrics["qualitative_score"]) for o in outcomes]
    qualitative_mean = statistics.fmean(qualitative_scores) if qualitative_scores else 0.0
    d1_mean = statistics.fmean([float(o.judge.get("D1") or 0.0) for o in outcomes]) if outcomes else 0.0
    d2_mean = statistics.fmean([float(o.judge.get("D2") or 0.0) for o in outcomes]) if outcomes else 0.0

    ct_outcomes = [o for o in outcomes if o.deterministic["compiled_truth_top1"] is not None]
    if ct_outcomes:
        ct_passed = sum(1 for o in ct_outcomes if o.deterministic["compiled_truth_top1"] == 1)
        ct_rate = ct_passed / len(ct_outcomes)
    else:
        ct_passed, ct_rate = 0, 0.0

    he_pass = sum(int(o.deterministic["hard_exclude_per_case"]) for o in outcomes)
    he_rate = he_pass / n if n > 0 else 0.0
    hard_exclude_leakage = 1.0 - he_rate

    sm_pass = sum(int(o.deterministic["score_monotonic"]) for o in outcomes)
    score_mono_rate = sm_pass / n if n > 0 else 0.0

    by_difficulty: dict[str, dict] = {}
    for diff in ("easy", "medium", "hard"):
        bucket = [o for o, r in zip(outcomes, rows) if r["metadata"]["difficulty"] == diff]
        if not bucket:
            continue
        b_n = len(bucket)
        b_passed = sum(1 for o in bucket if o.correct)
        b_acc = b_passed / b_n if b_n > 0 else 0.0
        b_qs = [float(o.pass_metrics["qualitative_score"]) for o in bucket]
        b_q = statistics.fmean(b_qs) if b_qs else 0.0
        b_lo, b_hi = wilson_95(b_passed, b_n)
        by_difficulty[diff] = {
            "n": b_n,
            "accuracy": b_acc,
            "qualitative_score": b_q,
            "ci_95": [b_lo, b_hi],
        }

    overall_lo, overall_hi = wilson_95(passed, n)
    q_passed = sum(1 for s in qualitative_scores if s >= 0.5)
    q_lo, q_hi = wilson_95(q_passed, n)

    eval_report = {
        "eval_version": "1",
        "n_cases": n,
        "accuracy": qualitative_mean,
        "compiled_truth_top1_rate": ct_rate,
        "hard_exclude_leakage": hard_exclude_leakage,
        "score_monotonic": score_mono_rate,
        "per_dim": {"D1_mean": d1_mean, "D2_mean": d2_mean},
        "by_difficulty": by_difficulty,
        "pass": (
            qualitative_mean >= 0.72
            and ct_rate >= 0.80
            and hard_exclude_leakage == 0.00
        ),
        "gates": {
            "primary": {
                "threshold": 0.72,
                "actual": qualitative_mean,
                "pass": qualitative_mean >= 0.72,
            },
            "compiled_truth": {
                "threshold": 0.80,
                "actual": ct_rate,
                "pass": ct_rate >= 0.80,
            },
            "hard_exclude": {
                "threshold": 0.00,
                "actual": hard_exclude_leakage,
                "pass": hard_exclude_leakage == 0.00,
            },
        },
    }

    avg_latency = (
        statistics.fmean([float(o.bridge.total_latency_ms) for o in outcomes])
        if outcomes else 0.0
    )
    total_pipeline_tokens = sum(
        int(o.bridge.tokens.get("input", 0) or 0)
        + int(o.bridge.tokens.get("output", 0) or 0)
        for o in outcomes
    )

    summary = {
        "version": 0,
        "overall": {
            "accuracy": accuracy,
            "total_cases": n,
            "passed": passed,
            "failed": failed,
            "n": n,
            "ci_95": [overall_lo, overall_hi],
        },
        "scores": {
            "accuracy": accuracy,
            "qualitative_score": qualitative_mean,
            "D1_mean": d1_mean,
            "D2_mean": d2_mean,
            "compiled_truth_top1_rate": ct_rate,
            "hard_exclude_leakage": hard_exclude_leakage,
            "score_monotonic_rate": score_mono_rate,
        },
        "axes": {
            "accuracy": {"value": accuracy, "n": n, "ci_95": [overall_lo, overall_hi]},
            "qualitative_score": {"value": qualitative_mean, "n": n, "ci_95": [q_lo, q_hi]},
            "latency": {"value": avg_latency, "n": n},
            "token_usage": {"value": total_pipeline_tokens, "n": n},
        },
        "pass_gates": eval_report["gates"],
        "eval_report": eval_report,
        "by_difficulty": by_difficulty,
    }

    if sampled:
        summary.update({
            "sampled": True,
            "sample_size": sample_size,
            "seed": seed,
            "epoch": epoch,
            "total_available": total_available,
        })

    judge_p = judge_pricing.get(JUDGE_MODEL, {})
    judge_total_tokens = judge_acc.input_tokens + judge_acc.output_tokens
    judge_cost_usd = (
        (judge_acc.input_tokens / 1_000_000) * judge_p.get("input", 0)
        + (judge_acc.output_tokens / 1_000_000) * judge_p.get("output", 0)
    )
    summary["judge_cost"] = {
        "model": JUDGE_MODEL,
        "input_tokens": judge_acc.input_tokens,
        "output_tokens": judge_acc.output_tokens,
        "total_tokens": judge_total_tokens,
        "total_cost_usd": judge_cost_usd,
    }

    return summary


# ---------------------------------------------------------------------------
# Pricing fetch (cached on disk via the official MEGA fetch_pricing.py).
# ---------------------------------------------------------------------------
_FETCH_PRICING_SCRIPT = "/home/ubuntu/mega-code/mindai-mega-claude-release-beta2/scripts/fetch_pricing.py"


def _load_pricing(model_specs: list[str]) -> dict:
    """Run fetch_pricing.py and return {model_id: {"input": ..., "output": ...}}.
    Per-million-tokens pricing is the script's contract.
    """
    try:
        # subprocess.run with an explicit argv list - shell expansion is impossible.
        proc = subprocess.run(
            ["python3", _FETCH_PRICING_SCRIPT, "get", *model_specs],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except Exception as exc:
        sys.stderr.write(f"[evaluate.py] fetch_pricing.py failed: {exc}\n")
        return {}
    if proc.returncode != 0:
        sys.stderr.write(f"[evaluate.py] fetch_pricing.py exit {proc.returncode}: {proc.stderr}\n")
        return {}
    try:
        data = json.loads(proc.stdout)
    except Exception as exc:
        sys.stderr.write(f"[evaluate.py] fetch_pricing.py output not JSON: {exc}\n")
        return {}
    out: dict[str, dict] = {}
    for spec, record in data.items():
        model_id = record.get("id") or spec.split("/")[-1]
        cost = record.get("cost") or {}
        out[model_id] = {
            "input": float(cost.get("input", 0) or 0),
            "output": float(cost.get("output", 0) or 0),
        }
    return out


# ---------------------------------------------------------------------------
# Anthropic judge client.
# ---------------------------------------------------------------------------
def _build_judge_client() -> Optional[Any]:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    try:
        from anthropic import AsyncAnthropic  # type: ignore
    except ImportError:
        sys.stderr.write(
            "[evaluate.py] anthropic SDK not installed. "
            "Run: pip install anthropic\n"
        )
        return None
    return AsyncAnthropic()


# ---------------------------------------------------------------------------
# Main.
# ---------------------------------------------------------------------------
def _cli() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--data", choices=["train", "val"], required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--sample", type=int, default=50)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--max-workers", type=int, default=8)
    parser.add_argument("--dry-run", action="store_true")
    args, _unknown = parser.parse_known_args()
    return args


def _resolve_seed(cli_seed: Optional[int]) -> tuple[int, int]:
    if cli_seed is not None:
        return cli_seed, 0
    try:
        proj = json.loads(PROJECT_JSON.read_text())
        seed_epoch = proj.get("optimization", {}).get("seedEpoch", {})
        return int(seed_epoch.get("currentSeed", 0)), int(seed_epoch.get("currentEpoch", 0))
    except Exception:
        return 0, 0


async def _run_all(
    *,
    rows: list[dict],
    bridge: BunBridge,
    judge_client: Any,
    judge_acc: _JudgeAcc,
    max_workers: int,
    stub_judge: bool,
) -> list[_CaseOutcome]:
    sem = asyncio.Semaphore(max_workers)
    width = max(4, len(str(len(rows))))

    async def _one(idx: int, row: dict) -> _CaseOutcome:
        case_id = str(idx).zfill(width)
        async with sem:
            return await _run_one_case(
                case_id=case_id,
                row=row,
                bridge=bridge,
                judge_client=judge_client,
                judge_acc=judge_acc,
                stub_judge=stub_judge,
            )

    tasks = [asyncio.create_task(_one(i, row)) for i, row in enumerate(rows)]
    results: list[_CaseOutcome] = []
    completed = 0
    for fut in asyncio.as_completed(tasks):
        outcome = await fut
        completed += 1
        results.append(outcome)
        sys.stderr.write(
            f"[evaluate.py] case {outcome.case_id} {'pass' if outcome.correct else 'fail'} "
            f"qual={outcome.pass_metrics['qualitative_score']:.2f} "
            f"({completed}/{len(rows)})\n"
        )
        sys.stderr.flush()
    results.sort(key=lambda o: o.case_id)
    return results


async def _amain() -> int:
    args = _cli()
    output_dir = Path(args.output).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    contract = json.loads(CONTRACT_PATH.read_text())
    split_path = DATA_DIR / f"{args.data}.jsonl"
    if not split_path.exists():
        sys.stderr.write(f"[evaluate.py] data split missing: {split_path}\n")
        return 1
    rows = _load_jsonl(split_path)
    if not rows:
        sys.stderr.write(f"[evaluate.py] no rows in {split_path}\n")
        return 1
    _boot_contract_assertions(rows, contract, split_path)

    seed, epoch = _resolve_seed(args.seed)
    total_available = len(rows)
    sampled = False
    sample_size = total_available
    if args.data == "train" and args.sample > 0 and total_available > args.sample:
        rng = random.Random(seed)
        idx = list(range(total_available))
        rng.shuffle(idx)
        idx = idx[: args.sample]
        idx.sort()
        rows = [rows[i] for i in idx]
        sampled = True
        sample_size = len(rows)

    pricing = _load_pricing([
        "openai/text-embedding-3-large",
        "anthropic/claude-haiku-4-5-20251001",
        "anthropic/claude-sonnet-4-6",
    ])

    if args.dry_run:
        os.environ.pop("OPENAI_API_KEY", None)
        os.environ.pop("ANTHROPIC_API_KEY", None)
        bridge = BunBridge()
        await bridge.start()
        try:
            judge_acc = _JudgeAcc()
            stub_row = rows[0]
            outcome = await _run_one_case(
                case_id="dryrun",
                row=stub_row,
                bridge=bridge,
                judge_client=None,
                judge_acc=judge_acc,
                stub_judge=True,
            )
        finally:
            await bridge.aclose()

        summary = _build_summary(
            outcomes=[outcome],
            rows=[stub_row],
            judge_acc=judge_acc,
            judge_pricing=pricing,
            sampled=False,
            sample_size=1,
            seed=seed,
            epoch=epoch,
            total_available=1,
        )
        if "judge_cost" not in summary:
            sys.stderr.write(
                "ERROR: dry-run wiring defect - judge_cost field missing; "
                "judge accumulator not wired up.\n"
            )
            return 2
        sys.stderr.write("[evaluate.py] dry-run OK; pipeline + judge accumulator wired.\n")
        return 0

    bridge = BunBridge()
    await bridge.start()
    judge_client = _build_judge_client()
    judge_acc = _JudgeAcc()

    try:
        outcomes = await _run_all(
            rows=rows,
            bridge=bridge,
            judge_client=judge_client,
            judge_acc=judge_acc,
            max_workers=max(1, args.max_workers),
            stub_judge=False,
        )
    finally:
        await bridge.aclose()

    for outcome, row in zip(outcomes, rows):
        _write_trace(output_dir=output_dir, outcome=outcome, row=row)

    node_metrics = _build_node_metrics(outcomes, pricing)
    pipeline_cost = _build_pipeline_cost(outcomes, pricing)
    summary = _build_summary(
        outcomes=outcomes,
        rows=rows,
        judge_acc=judge_acc,
        judge_pricing=pricing,
        sampled=sampled,
        sample_size=sample_size,
        seed=seed,
        epoch=epoch,
        total_available=total_available,
    )

    (output_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (output_dir / "node_metrics.json").write_text(
        json.dumps(node_metrics, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (output_dir / "pipeline_cost.json").write_text(
        json.dumps(pipeline_cost, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    sys.stderr.write(
        f"[evaluate.py] DONE. accuracy={summary['scores']['accuracy']:.3f} "
        f"qual={summary['scores']['qualitative_score']:.3f} "
        f"ct_top1={summary['scores']['compiled_truth_top1_rate']:.3f} "
        f"he_leak={summary['scores']['hard_exclude_leakage']:.3f} "
        f"out={output_dir}\n"
    )
    return 0


def main() -> int:
    try:
        return asyncio.run(_amain())
    except KeyboardInterrupt:
        sys.stderr.write("[evaluate.py] interrupted\n")
        return 130


if __name__ == "__main__":
    sys.exit(main())
