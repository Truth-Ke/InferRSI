---
name: metax-distributed-parallel
description: Select and verify a topology-aware MetaX device group and an engine-supported serving parallelism configuration.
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
        "scope": "Bind ranks to authorized devices and validate tensor or other engine-supported parallelism."
      },
      "limitations": [
        "Procedure guidance; no chip, runtime or service combination is qualified."
      ]
    }
---

# Select and verify a topology-aware MetaX device group and an engine-supported serving parallelism configuration

1. Record the selected device IDs, rank count, model configuration, host boundaries and engine version. Use the MetaX tool's topology view for the selected group when the target provides it. Retain actual link observations and any unknown pairs.
2. Calculate whether the proposed tensor-parallel split obeys the engine's rules for attention heads, key/value heads, and any other dimension it shards. Where the engine supports key/value replication or uneven partitioning, verify that the requested mode actually selects that implementation.
3. Make the rank-to-device mapping explicit, including any visibility remapping between management-tool IDs and local process ranks. Validate the one-rank-per-device path first. For pipeline or expert parallelism, add an explicit stage or expert ownership map before launch.
4. Run a scoped communication or service smoke check on the exact group. Record effective ranks, timeouts, failed operations, and fallback paths. A service starting on one group provides no evidence for another topology.
5. When comparing parallel modes, freeze model, workload, backend and non-parallel settings. Measure correctness and end-to-end behavior separately. Report whether a communication effect was observed or remains a hypothesis.
