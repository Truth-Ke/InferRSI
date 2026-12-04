---
name: metax-device-health
description: Check assigned MetaX devices, MACA runtime readiness, and resource ownership before starting or retrying a workload.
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
        "scope": "Enumerate assigned devices and distinguish discovery, runtime access, and availability."
      },
      "limitations": [
        "Procedure guidance; no chip, runtime or service combination is qualified."
      ]
    }
---

# Check assigned MetaX devices

1. In the actual host or container, run `inferrsi doctor --repo <checkout> --backend metax --device-ids <ids> --python <python>`. Supply an expected model only if the task specifies one. Verify the requested IDs if supplied. Engine, SDK and occupancy checks are useful only when the task needs those facts.
2. If device discovery fails, trace the boundary in order. Check PCI visibility and the kernel driver on the host. Then check that the workload namespace sees the assigned devices and can run `mx-smi -L`. A PCI entry can establish hardware presence while device tooling remains unavailable.
3. Record the labelled driver and MACA versions from the target environment. When SDK tooling is installed, use `macainfo` as an additional runtime check. The SDK tool and management utility each report different facts. Record missing commands separately from failed commands.
4. Check process ownership and free memory on the assigned devices before starting or retrying. When a prior run leaked resources, use the run's ownership receipt to identify and clean its process group. Leave other workloads and shared driver state under operator control.
5. Report the selected devices, discovery state, runtime identity, and resource availability separately. Keep identifiers and process logs within the controlled evidence. A successful check authorizes no compatibility or performance claim.
