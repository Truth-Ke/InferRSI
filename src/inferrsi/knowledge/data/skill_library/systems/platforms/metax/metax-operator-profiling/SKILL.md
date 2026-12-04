---
name: metax-operator-profiling
description: Collect and interpret an isolated MACA operator profile for a fixed invocation and compare it with a matched control.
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
        "scope": "Profile one measured operator invocation with an available MACA tool."
      },
      "limitations": [
        "Procedure guidance; no chip, runtime or service combination is qualified."
      ]
    }
---

# Collect and interpret an isolated MACA operator profile for a fixed invocation and compare it with a matched control

1. Save the operator entry point, shape, dtype, layout, assigned device, selected kernel and reference implementation. Verify correctness on the same inputs before recording timings. Identify whether the observation concerns an eager invocation, a graph replay, or both.
2. Use the profiler already supported by the target MACA environment. A timeline capture can expose launch order and overlap. A kernel counter capture can help distinguish compute, memory or scheduling limitations. Record the tool, options, available counters and capture boundaries.
3. Fix warmup, synchronization and repeat policy. Keep initialization, compilation and first-use work outside the measured window unless startup is the subject. Record any profiler perturbation or fallback to another kernel.
4. Compare with a baseline under the same shapes and runtime conditions. Read kernel durations, launches or counters together with their definitions. Missing or unsupported counters limit the inference you can draw.
5. Return the raw artifact reference, the scoped measurement, one bottleneck hypothesis and the control that would distinguish it. A single-operator result is L1 evidence and supports no serving throughput conclusion.
