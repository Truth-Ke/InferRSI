---
name: metax-sglang-readiness
description: Check MetaX MACA device selection and the SGLang serving stack before a smoke test or a controlled external-command comparison.
metadata:
  inferrsi: |
    {
      "status": "candidate",
      "origin": ["first-party"],
      "tags": ["metax", "maca", "sglang", "serving", "runtime"],
      "applicability": {
        "scope": "Single-node SGLang text serving on a prepared MetaX MACA host.",
        "input_contract": "Target SGLang checkout and Python, assigned device IDs, an optional expected chip model, and workload or smoke-test scope.",
        "produced_artifact": "Device discovery, runtime identity, service startup and request evidence, and an explicit readiness outcome."
      },
      "recommendations": [
        "Collect discovery and runtime facts in the same environment that launches the server.",
        "Check process ownership, the live endpoint, and request completion before interpreting serving metrics."
      ],
      "limitations": [
        "Device discovery and this procedure do not certify engine compatibility or performance.",
        "No locally qualified MACA and model combination is asserted."
      ]
    }
---

# Check MetaX SGLang readiness

Use this procedure when a prepared MACA host is available and you need to find
where a serving bring-up stops. Record the target checkout, interpreter,
and assigned device IDs before inspecting the host. Record an expected chip
model only when the task specifies one.

1. Run `inferrsi doctor --repo <checkout> --repo-type sglang --backend metax
   --device-ids <ids> --python <python>`. Check that each ID maps to a distinct
   reported device. Add `--device-model <model>` only when the task specifies
   a chip model. A tool failure, no valid
   rows or missing version fields is evidence about the inspection. Report
   what the tool could establish and keep unsupported compatibility claims open.
2. Compare the selected devices with the MACA and CUDA visibility settings
   used to launch the service. For single-node tensor parallelism, count
   distinct assigned devices and verify communication topology for the
   selected group. Retain SDK and driver facts plus versions of the SGLang,
   PyTorch, kernel, Triton and MCOPLIB packages where available. When Python
   uses a source checkout, verify the import origin as well.
3. Start the service on an owned loopback endpoint. Require service readiness
   and one real request to the expected model. Record startup, request and
   cleanup independently. A health response from a port with an existing
   listener supplies no evidence for the new process.
4. For a comparison, freeze the two source revisions, launch configuration,
   workload, warmup and quality rules before collecting candidate results. Use
   the same candidate configuration for performance and quality. Retain
   requested and completed request counts and reject incomplete observations
   according to the frozen criteria.

Keep device identifiers and raw runtime logs with controlled run evidence. If
the configured target or observed environment cannot be tied to the result,
leave the comparison inconclusive. The InferRSI MetaX SGLang example gives the
local CLI entry points for these checks.


## Related packaged procedures

Use `inferrsi skills show <name>` to open the procedure for the current stage.

| Stage | Skill ID |
| --- | --- |
| Device, driver and SDK readiness | `metax-device-health` |
| Model loading and fixed-input checks | `metax-model-adaptation` |
| Device topology and rank mapping | `metax-distributed-parallel` |
| Isolated MACA operator profiling | `metax-operator-profiling` |
| Correctness-gated operator tuning | `metax-operator-tuning` |
| Serving trace diagnosis | `metax-performance-analysis` |
| vLLM and MetaX integration | `vllm-metax` |
