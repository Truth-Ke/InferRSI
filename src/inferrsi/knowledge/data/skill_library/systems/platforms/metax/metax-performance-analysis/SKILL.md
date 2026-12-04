---
name: metax-performance-analysis
description: Diagnose MetaX serving performance by separating workload stages and mapping trace observations to a controlled follow-up.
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
        "scope": "Attribute serving delay before proposing one bounded optimization candidate."
      },
      "limitations": [
        "Procedure guidance; no chip, runtime or service combination is qualified."
      ]
    }
---

# Diagnose MetaX serving performance by separating workload stages and mapping trace observations to a controlled follow-up

1. Freeze the serving workload, revisions, graph mode, device placement and quality gate. Split the question into prefill, decode, queueing, communication or host startup. Separate throughput, request latency and per-token latency.
2. Check that the source trace represents the measured run. For graph replay, align capture windows with comparable requests and record fallback or recapture. Do not compare profiled and unprofiled timings as though they had equal overhead.
3. Find the largest relevant time intervals before ranking kernels. Link host gaps to launches, CPU preparation or queueing and accelerator gaps to dependencies, transfer, communication or compute. Check overlap instead of summing concurrent event durations.
4. Select one follow-up that distinguishes the leading hypothesis. For a kernel bottleneck, open the operator profiling workflow and carry over actual shapes. For communication, hold logical workload fixed and validate the device group. For serving queueing, vary only the chosen scheduling input under a frozen load.
5. Report the evidence, observed boundaries, alternative explanation and next check. Tie any throughput claim to a comparable end-to-end result and the corresponding quality record.
