---
name: tighten-temporal-regex
description: Anchor temporal-intent regex patterns to past-tense verb forms or temporal noun phrases (last week, history of, X happened) so syntactically temporal but semantically procedural queries ("when does X work", "when should I upgrade") don't trigger false-positive temporal dispatch.
provenance:
  source: mega-skill-synthesis
  evaluator_ids: [optim-20260506T044210468]
  iteration: 8
  cluster_id: cluster-3
  member_rec_ids: [rec-2@df55c2a4]
  member_fingerprints:
    - df55c2a47192f90ca950fac3aa362038cc0a4900ffa6de9fbcb783060861c720
  cluster_fingerprint: f76a7db5156b172210227e6eebf60087c5bd42349c92e21047b1eaa13be0394d
  created_at: 2026-05-06T12:52:30Z
---

# tighten-temporal-regex

Bare token regexes in intent classifiers (e.g. `\bwhen\b` matching ANY occurrence of "when") generate false-positive intent matches for queries that look temporal at the lexical level but aren't temporal at the semantic level. Anchor patterns to evidence that the user actually wants past-event recall, not a procedural answer.

## When to use

Invoke this skill when:
- Building or auditing a rule-based intent classifier (regex/keyword) that routes queries to specialized retrieval modes (temporal, entity, multi-hop, code-symbol, etc.).
- A specific class of queries gets misrouted — typical signature is "the right answer exists in the corpus but the wrong retrieval path was taken because the dispatch fired on a surface keyword."
- You don't have a learned intent classifier and don't want to add one yet (keep the rule-based dispatcher; just tighten its rules).

Do NOT invoke this skill for fully learned classifiers — those need data-driven retraining, not regex changes.

## The tightening rule

A bare lexical token (`\bwhen\b`, `\bhistory\b`, `\blast\b`) matches both the intent you want AND many you don't. Replace it with a pattern that captures EVIDENCE of the intent:

| Loose pattern | Tight pattern | Why |
|---------------|---------------|-----|
| `\bwhen\b` | `\b(last \w+ ago\|happened\|did .* happen\|was .* released\|history of)\b` | Bare "when" matches "when does X work" (procedural). Anchored forms require past-event evidence. |
| `\bhistory\b` | `\bhistory of\b\|\b\w+ history\b` | "history" alone matches "browser history setting". Anchor to a noun phrase. |
| `\blast\b` | `\blast (week\|month\|year\|N \w+s)\b\|\blast time\b` | "last" alone matches "last argument". Anchor to a temporal unit. |

The pattern: bare token alone is too permissive; require the token to appear in a phrase that *only* makes sense for the intent.

## Worked example

An intent classifier had `TEMPORAL_PATTERNS` that included a bare `\bwhen\b`. The query "when does gbrain suggest Supabase" matched the temporal pattern, flipped the dispatch to `detail=high`, which bypassed the cross-encoder rerank stage. The bulk-content distractors won. After narrowing the regex to require a past-tense verb anchor (`\bwhen (did\|was\|were)\b`, `\bwhen .* happened\b`), the procedural query no longer matched and the cross-encoder rerank surfaced the right answer. One case flipped fail → pass.

## Tightening recipe

1. Inventory every regex in the intent classifier. List the intent it's supposed to capture.
2. For each pattern, write 5-10 queries that match the pattern. How many of them actually want that intent? If <80%, the pattern is too loose.
3. Identify the EVIDENCE that distinguishes the desired intent from the false positives. Often it's:
   - Past-tense verb (`did`, `was`, `happened`, `released`)
   - Temporal noun phrase (`last week`, `Q3 2024`, `the time when`)
   - Specific event vocabulary (`announcement`, `launch`, `release`, `commit`, `incident`)
4. Rewrite the pattern as a disjunction of evidence-bearing phrases, not a single bare token.
5. Add 5-10 negative test cases (queries that should NOT match) to your fixture set so a future loose-rewrite gets caught.

## Anti-example

A query "when did v0.22 ship" SHOULD route to temporal — the past-tense verb `did` is the evidence. Don't tighten so far that real temporal queries miss. Validate the new regex against both the procedural false-positive set AND the temporal true-positive set.

## Expected effect

Reduce auto-intent over-classification. Earlier discovery of process-vs-temporal ambiguity in rule-based intent classifiers. In the cited optimization run, one tightening flipped one case fail → pass without regressing any others.

## What this skill does NOT cover

- Replacing the rule-based classifier with a learned one (different scope).
- Multilingual intent classification (the rule-pack here is English-specific).
- Tightening NON-temporal patterns; the same principle applies but the evidence vocabulary differs (entity intent → proper-noun anchor, code intent → backtick or symbol-shape anchor, etc.).

## Cross-reference

Pairs naturally with `decouple-dispatch-flags` — once your tightened regex is correct, make sure the dispatch it invokes does only ONE thing, not three bundled ones.
