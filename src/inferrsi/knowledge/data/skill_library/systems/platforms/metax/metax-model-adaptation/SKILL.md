---
name: metax-model-adaptation
description: Prepare a model for MetaX serving and verify checkpoint loading and fixed-input outputs on the actual runtime.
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
        "scope": "Classify model startup and output problems by checkpoint, configuration, runtime, or evaluator."
      },
      "limitations": [
        "Procedure guidance; no chip, runtime or service combination is qualified."
      ]
    }
---

# Prepare a model for MetaX serving and verify checkpoint loading and fixed-input outputs on the actual runtime

1. Freeze the model revision, local model directory, tokenizer, expected task, inference engine checkout and target Python. Inspect configuration and available weight files before launching. Resolve an ambiguous model path with the user and keep the chosen files fixed across checks.
2. Confirm that the target engine recognizes the architecture and configured dtype or quantization mode. Record the actual import paths and package versions. For a conversion, keep original weights, record the conversion tool and inputs, and validate the converted artifact separately.
3. Start a single request path with the required input type and explicit generation limits. Distinguish weight-loading errors, allocation or unsupported-operator errors, and request-format errors. Record the first failing stage and the effective runtime settings.
4. After readiness, issue a small frozen set of fixed requests. Check that the response names the expected model, has a valid output, and meets the case's objective rubric. Record attempted, completed, invalid, and judged requests separately. A transport success alone leaves model quality open.
5. Use the same dataset and scoring for any later comparison. When a rubric or response is missing, leave that case inconclusive and preserve the observed failure or omission.
