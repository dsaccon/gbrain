"""Data loader for the mega `hybrid_query` structuring run.

Route B: the synthesis workers already wrote `train.jsonl` and `val.jsonl`
into this directory. This loader reads them as-is — no transformation, no
re-splitting, no shuffling. Each line is one ranked-retrieval example with
a `brain_seed` describing the per-example corpus the evaluator should
materialize before calling `hybridSearch`.
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List

_DATA_DIR = os.path.dirname(os.path.abspath(__file__))


def _read_jsonl(path: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:  # pragma: no cover
                raise ValueError(
                    f"{path}:{line_no} — invalid JSON: {exc.msg}"
                ) from exc
    return rows


def load_data(split: str = "train", seed: int = 42) -> List[Dict[str, Any]]:
    """Return the list of examples for the requested split.

    The synthesized JSONL files are already split + ordered. `seed` is
    accepted for interface parity with the structurer contract but is
    not used here: stable order + DB-side determinism is enforced
    upstream by the synthesis workers.
    """
    if split not in ("train", "val"):
        raise ValueError(f"split must be 'train' or 'val', got {split!r}")
    path = os.path.join(_DATA_DIR, f"{split}.jsonl")
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Expected synthesized split at {path}; data workers should have "
            f"written it before the structurer ran."
        )
    return _read_jsonl(path)


def load_documents() -> List[Dict[str, Any]]:
    """Return reference documents if a Document Store applies.

    `hybrid_query` does NOT use a global document corpus. Each example
    in train.jsonl / val.jsonl carries its own per-example `brain_seed`
    under `metadata.brain_seed.pages[]`, which is the corpus the
    evaluator materializes into a fresh PGLite brain per example.
    """
    path = os.path.join(_DATA_DIR, "document.jsonl")
    if not os.path.exists(path):
        return []
    return _read_jsonl(path)


if __name__ == "__main__":  # pragma: no cover
    train = load_data("train")
    val = load_data("val")
    print(f"train: {len(train)} examples")
    print(f"val:   {len(val)} examples")
    if train:
        first = train[0]
        print(f"keys:  {sorted(first.keys())}")
        print(f"input[0]: {first.get('input')!r}")
        print(f"expected_output[0]: {first.get('expected_output')!r}")
