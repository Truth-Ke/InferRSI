---
name: metax-operator-tuning
description: Tune a MACA kernel using correctness-first checks, fixed-shape measurements, and one testable change at a time.
metadata:
  inferrsi: |
    {
      "status": "candidate",
      "origin": [
        "first-party"
      ],
      "tags": [
        "metax",
        "maca"
      ],
      "applicability": {
        "scope": "Run a scoped tuning loop for an existing MACA operator or kernel."
      },
      "limitations": [
        "Procedure guidance; no chip, runtime or service combination is qualified."
      ]
    }
---

# Tune a MACA kernel using correctness-first checks

1. Identify the isolated operator and the reference implementation, then freeze shape coverage, dtype, layout and correctness tolerance. Confirm the allowed source and the target toolchain. Confirm whether the production path can fall back for unsupported shapes.
2. Run the reference and candidate correctness tests for representative inputs, boundaries and tail shapes before timing. Record build or launch failures with the exact configuration. A failed correctness check stops promotion of that candidate.
3. Choose one change supported by evidence, such as tile size, memory layout, reuse or pipeline depth. Rebuild in the same environment and retain which generated kernel actually ran. Keep a clean baseline available.
4. Measure both sides with matching warmup, synchronization, inputs and repetitions. Recheck correctness after each material change. Examine regressions or crossover shapes before considering any dispatch rule.
5. Preserve the surviving parameter range, failed directions, fallback and reproduction commands. Escalate to an end-to-end experiment only when the actual serving request reaches the tuned path and a frozen service gate exists.
