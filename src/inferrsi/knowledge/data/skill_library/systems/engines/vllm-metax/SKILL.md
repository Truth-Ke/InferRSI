---
name: vllm-metax
description: Align a vLLM and MetaX plugin stack, verify the selected runtime, and prepare a controlled serving check.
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
        "scope": "Check the vLLM-specific MACA build and registration boundary before model or kernel optimization."
      },
      "limitations": [
        "Procedure guidance; no chip, runtime or service combination is qualified."
      ]
    }
---

# Align a vLLM and MetaX plugin stack

1. Record the supplied vLLM checkout, MetaX integration revision, target Python and installed MACA stack. Identify which checkout supplies the vLLM import and which package or plugin registers the platform. Stop and resolve version or import ambiguity before serving.
2. Take install or build instructions from the selected source revision in the approved environment. Treat source builds and installed wheels as distinct conditions. Retain logs, package versions, effective import locations and the executable used by the service and client.
3. Use device discovery to check the assigned cards, then confirm the engine actually selects the MetaX integration on startup. Record the effective device mapping, operator or attention backend, graph mode and fallback lines. Engine readiness does not establish numerical equivalence.
4. Use a fixed request to check the served model and response schema. Freeze quality and workload before any performance comparison. For a custom operator, retain an unmodified route or fallback and validate both dispatch and numerical results.
5. Keep startup, quality, profiling and service evidence separate. Return the first stage that can be demonstrated and document any missing runtime facts.
