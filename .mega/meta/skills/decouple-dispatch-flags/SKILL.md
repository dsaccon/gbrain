---
name: decouple-dispatch-flags
description: Each user-facing pipeline flag must correspond to exactly one mechanism. Never bundle two mechanisms behind a single category-dispatch flag — bundling silently disables half the pipeline for users who only wanted the other half.
provenance:
  source: mega-skill-synthesis
  evaluator_ids: [optim-20260506T044210468]
  iteration: 8
  cluster_id: cluster-2
  member_rec_ids: [rec-1@f61bfb56]
  member_fingerprints:
    - f61bfb56b2cf0fbbc6e6caad4e4374c3ec28b8be4fc31501d165d2f612a985dd
  cluster_fingerprint: 1943da54dea16cafe69443c18c9053ee58388384dbbffed76a8d90e6bf62da38
  created_at: 2026-05-06T12:52:30Z
---

# decouple-dispatch-flags

A category-dispatch flag (think: "include test/ pages", "temporal mode on", "all-chunks mode") encodes one user intent. When two pipeline mechanisms get attached to the same flag, users who flip the flag to invoke ONE intent silently get the other one too — and the other one often disables a stage that would have produced the right answer.

This is a design-time skill. It fires when reviewing or building a pipeline where user-facing modes/flags compose multiple internal switches.

## When to use

Invoke this skill when:
- Designing a new user-facing flag, mode enum, or category dispatch in a retrieval/ranking/generation pipeline.
- Auditing existing dispatch code for silent bundling (look for any flag whose handler sets two or more orthogonal pipeline switches).
- Diagnosing a mode that "doesn't work as advertised" — users opt into a permissive mode but get a stricter result, or vice versa.

Do NOT invoke this skill for genuinely composite features where bundling is the *contract* (e.g. a "high-quality" mode that intentionally enables three quality stages together — that's documented as a bundle, not a dispatch).

## The decoupling rule

**Each user-facing flag corresponds to exactly one pipeline mechanism.** If the user wants two mechanisms, they pass two flags. If the system wants to compose them, that's an internal preset that resolves to two atomic flags before reaching the pipeline.

**Test for a violation:** read the flag's handler. If it mutates two or more orthogonal stages of the pipeline (e.g. ranking AND filtering, or scoring AND post-processing), it's bundled.

**Test for a pseudo-violation:** if both stages mutate the same data type at the same stage (e.g. two boost factors both applied to the keyword score), that's a single mechanism with two parameters — fine.

## Worked example

A retrieval system shipped a `hard_exclude_bypass` category in its bridge config. The handler set two switches:
- `detail = high` (intent: temporal-bypass; disables source-boost AND cross-encoder rerank).
- `include_slug_prefixes = HARD_EXCLUDE_PREFIXES` (intent: opt test/ and archive/ INTO results).

A user who only wanted to OPT IN to test/archive results (intent #2) silently flipped `detail = high` (intent #1). The cross-encoder rerank that would have surfaced the curated answer didn't fire. The metric stayed flat. After splitting into two flags (`include_excluded_prefixes` and `temporal_bypass`), the train metric lifted +0.06 in one fix.

The lesson is not "don't have category dispatches" — they're useful for ergonomics — but "every category must be a thin wrapper over orthogonal switches; the user can always opt into one without the other."

## Refactor recipe

When you find a bundled flag:

1. Identify each orthogonal switch the flag mutates (call them `s1`, `s2`, ..., `sN`).
2. Promote each `si` to its own user-facing flag.
3. If the original flag name was useful as a preset, keep it but document it as `flag_X = s1=true, s2=true` and add a stderr warning the first time the preset path runs (so users can audit).
4. Update any callers that depended on the old bundle to either pass the explicit flags OR opt into the documented preset.
5. Add a regression test that verifies invoking ONLY `s1` does not also flip `s2`.

## Anti-example

A "verbose mode" flag in a CLI that sets log level AND enables a debug-only side-channel. This LOOKS like bundling but is a single user intent ("show me more information") expressed in two places. The fix isn't decoupling — it's renaming if the contract is unclear, or splitting only if users genuinely need one without the other.

## Expected effect

Catch silent-dispatch-bundling bugs before they ship to users. Especially relevant for any pipeline with per-category options that compose user-mode flags. The class of bug is silent because the system runs without errors; only the metric or the absent feature gives it away.

## What this skill does NOT cover

- Naming conventions for the flags themselves (use a separate naming guide).
- Backward-compatibility strategies for splitting an existing public API (release notes + deprecation cycle, separate concern).
- Whether to expose a flag at all — assumes the decision to expose is already made.
