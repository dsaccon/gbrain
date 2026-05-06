---
name: pivot-ranking-ceiling
description: Detect when scalar/blend tuning of retrieval ranking has hit a structural ceiling and pivot to a structural redesign (cross-encoder rerank, joint scoring) instead of continuing to tune multipliers or fusion ratios.
provenance:
  source: mega-skill-synthesis
  evaluator_ids: [optim-20260506T044210468]
  iteration: 8
  cluster_id: cluster-1
  member_rec_ids: [rec-1@d88742bd, rec-1@d30b1f6f]
  member_fingerprints:
    - d88742bd6585a2dba445002e6b6445ad6b8db4e08db2ac165dbf28b1d9b1d470
    - d30b1f6fe2cdac56789938010347381a24b8295a7490d840e45b5be2684822c9
  cluster_fingerprint: d1cdbce7fe0f359280b66e1ad8cc94a4f83b40e60be73c6dc8286faf693a5a6e
  created_at: 2026-05-06T12:52:30Z
---

# pivot-ranking-ceiling

When tuning a retrieval ranker's scalar weights or fusion blend stops moving the metric across multiple iterations, the underlying signal is bounded by a property no scalar can overcome. Stop tuning. Change the mechanism.

This skill packages two diagnostic rubrics for retrieval-ranking optimization. Both fire on the same symptom (metric plateau across iterations) but have different proximate causes and prescribe different structural pivots.

## When to use

Invoke this skill while iterating on retrieval ranking parameters (boost factors, fusion ratios, score weights, similarity thresholds) when the train metric appears stuck. The two sections below correspond to two distinct ceiling shapes; check which one matches your evidence before pivoting.

Skip this skill on the FIRST attempt to tune a parameter — the rule fires only after 2-3 attempts converge to the same ceiling.

## Detect constant-multiplier ceiling and pivot

**Purpose.** Recognize when tuning a single multiplicative factor on a retrieval ranker has plateaued because the underlying signal is bounded by a raw data property (lexical density, token frequency, chunk length), and pivot to a structural change rather than continuing to tune the multiplier.

**When this rule fires.** After 2-3 consecutive iterations of magnitude tuning on the same scalar (e.g. boost factor, score weight, threshold) all converge to the same train ceiling. If the eval distractors share a property the multiplier cannot overcome (e.g. ~9x keyword repetition vs ~1x in the curated source), no magnitude will rerank them.

**Diagnostic checklist:**
1. Are the last 2-3 iterations tuning the SAME scalar? (Different mechanism each iter is not a ceiling — it's exploration.)
2. Did all 2-3 attempts converge to within ~0.02 of each other on the train metric?
3. Inspect the top wrong predictions — do they share a raw lexical/structural property the curated source pages lack?

If all three are yes: stop tuning. The signal is bounded by the property.

**Pivots that work:**
- Add a query-aware feature the multiplier was approximating (e.g. cross-encoder rerank).
- Introduce a hard rule that gates the path the multiplier was scaling (e.g. exclude rows with token-density above a threshold from the candidate set entirely).
- Change the candidate pool itself (different recall stage) so the distractors don't make it to ranking.

**Worked example.** Iters 1-3 of one optimization run tuned `DEFAULT_SOURCE_BOOSTS` magnitudes 1.5 → 2.0 → 3.5 → revert. All three plateaued at train=0.42. Inspection of failures showed chat distractors with ~9x keyword repetition vs the curated `originals/` pages' ~1x — no magnitude in the boost CASE could compete with the keyword score's natural dominance. The pivot at iter ~6 (cross-encoder rerank) lifted train to 0.88 in one iteration.

**Anti-example.** First attempt at tuning a new boost moved train from 0.30 to 0.42. This is normal early progress, not a ceiling. Continue tuning.

**Expected effect.** Save 2-3 wasted iterations on doomed magnitude tuning. Earlier pivot to redesign hits the train target faster.

## Detect agreed-on-wrong-rank failure and add joint scoring

**Purpose.** Recognize when independent (keyword × source-factor) AND (cosine × source-factor) both place the same distractor at rank 1 — fusion-blend tuning cannot recover because both modalities agree on the wrong answer before fusion. Cross-encoder rerank that scores (query, document) pairs jointly is the structural escape.

**When this rule fires.** After a fusion/RRF blend retune (e.g. 0.7/0.3 → 0.4/0.6, or compiled-truth boost 2.0 → 3.0) fails to move the metric, AND the distractor body literally contains the query phrases verbatim. Both keyword and vector embedding put it at rank 1; weighting either path harder still picks it.

**Diagnostic checklist:**
1. Run dry-run scoring of the keyword path and the vector path INDEPENDENTLY (no fusion) on a failing case.
2. Does the same distractor sit at rank 1 in both paths?
3. Does inspection show the distractor body contains the query phrases verbatim or near-verbatim?

If yes to all three: fusion is structurally incapable of helping. The modalities agree, so any weighted blend of them also agrees. Stop tuning fusion.

**Pivots that work:**
- Add a cross-encoder reranker as a second-stage scorer over the top-K candidates. The cross-encoder sees the (query, doc) pair jointly and can reward the source that *answers* the query rather than the one that *contains* the query.
- Add a query-class-aware feature (e.g. negative weights on chat-style sources for entity queries).
- Use a learned-to-rank model that receives both modality scores plus side features (source type, recency, length) so the ranker has more degrees of freedom than a scalar blend.

**Worked example.** Iter 4 of one optimization run tuned the cosine blend ratio (0.7/0.3 → 0.4/0.6) and the compiled-truth boost (2.0 → 3.0) on the assumption that more vector-path weight would help. It didn't, because the synthesized chat distractor body literally contained the query phrases verbatim — its embedding was also near the query embedding. Both modalities agreed on the wrong rank, and fusion couldn't unrank. The cross-encoder rerank at iter 6 lifted train to 0.88.

**Anti-example.** Keyword path picks the distractor; cosine path picks the curated answer. Fusion CAN help here — the modalities disagree, so reweighting the disagreeing path is a valid lever. Rule does not fire.

**Expected effect.** Skip the RRF retuning iteration when modalities agree; go directly to cross-encoder redesign. Net savings: 1 iteration per case.

## How the two rules compose

Both rules detect "metric plateau across iterations" but the *cause* is different:

| Rule | Cause | Pivot |
|------|-------|-------|
| Constant-multiplier ceiling | One scalar dominates the signal; data property exceeds tunable range | Add a different feature/mechanism (cross-encoder, hard filter, candidate-pool change) |
| Agreed-on-wrong-rank | Both retrieval modalities agree on the wrong document | Joint scoring (cross-encoder rerank) over top-K |

In practice the two often co-occur: if both modalities agree AND the distractor's lexical density exceeds the boost magnitude, the fix is the same (cross-encoder rerank), but you reach it faster if you can name which symptom you're seeing.

## What this skill does NOT cover

- Recall/candidate-pool problems (use a candidate-recall skill or expand top-K).
- Initial parameter-search strategies (grid, Bayesian) — this skill assumes you're already past the search phase and into refinement.
- Cold-start tuning where you have no baseline yet — give the scalars at least one honest attempt before applying these rules.
