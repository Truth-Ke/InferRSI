"""MetaX (MACA) device discovery via mx-smi; no performance claims."""

import re

# `mx-smi -L` prints one device per line, for example:
#   GPU#<index> <reported model> <PCI BDF> <state> (UUID: GPU-<uuid>)
# The header line carries the mx-smi version instead of a device. A device row
# must carry a numeric index, a model name, a PCI BDF and a state; the trailing
# UUID annotation is optional for discovery. A complete UUID can identify
# the same device in separate environment snapshots.
_DEVICE_ROW = re.compile(
    r"^GPU#(?P<index>[0-9]+)\s+"
    r"(?P<name>\S.*?)[ \t]+"
    r"(?P<pci>[0-9A-Fa-f]{4}:[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2}\.[0-9A-Fa-f])\s+"
    r"(?P<state>[A-Za-z][A-Za-z0-9_-]*)"
    r"(?:\s+\(UUID:\s*(?P<uuid>[^)]*)\))?\s*$"
)
_UUID = re.compile(r"GPU-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.IGNORECASE)


def _canonical_id(value) -> str:
    """Normalize a numeric MetaX device ID so `0` and `00` name one device."""
    text = str(value).strip()
    return (text.lstrip("0") or "0") if text.isascii() and text.isdecimal() else text


def _mx_smi_records(stdout: str) -> list[dict]:
    """Read one record per strict `GPU#N <model> <pci> <state>` row of `mx-smi -L`."""
    records = []
    for line in stdout.splitlines():
        match = _DEVICE_ROW.match(line.strip())
        if match is not None:
            record = {"id": _canonical_id(match.group("index")), "name": match.group("name")}
            uuid = (match.group("uuid") or "").strip()
            if _UUID.fullmatch(uuid):
                record["uuid"] = uuid.lower()
            records.append(record)
    return records


def _duplicates(values) -> list[str]:
    seen = set()
    repeated = []
    for value in values:
        if value in seen and value not in repeated:
            repeated.append(value)
        seen.add(value)
    return repeated


def _model_key(value: str) -> str:
    """Return the exact MetaX alias key used to compare model names.

    Fold the vendor prefix and separators before comparing the complete model
    name. Short prefixes do not identify a model.
    """
    compact = re.sub(r"[\s_-]+", "", value.casefold())
    return compact.removeprefix("metax").removeprefix("mx")


def _probe_failure_reason(probe: dict) -> str:
    detail = (probe.get("stderr") or "").strip()
    if probe.get("returncode") is None:
        return f"mx-smi -L could not run: {detail or 'no executable or timeout'}"
    reason = f"mx-smi -L failed with exit code {probe['returncode']}"
    return f"{reason}: {detail}" if detail else reason


def inspect_metax(*, command, device_ids=(), device_model=None, **kwargs):
    # Imported lazily: the package __init__ imports this module for PLATFORM_PROBES.
    from . import parsed_tool_facts

    probe = command(["mx-smi", "-L"])
    requested_ids = [_canonical_id(value) for value in device_ids]
    device = parsed_tool_facts(
        probe,
        device_ids=tuple(requested_ids),
        device_model=None,
        tokens="mx-smi",
        records=_mx_smi_records,
    )
    if probe["returncode"] != 0:
        device["reason"] = _probe_failure_reason(probe)
        return device
    devices = device.get("devices", [])

    selected = [item for item in devices if not requested_ids or item["id"] in requested_ids]
    duplicate_ids = _duplicates(item["id"] for item in selected)
    if duplicate_ids:
        device["status"] = "unavailable"
        device["selection_verified"] = False
        device["reason"] = (
            "mx-smi device rows are ambiguous after ID normalization: "
            f"duplicate {', '.join(duplicate_ids)}"
        )
        return device
    duplicate_requests = _duplicates(requested_ids)
    if duplicate_requests:
        device["status"] = "unavailable"
        device["selection_verified"] = False
        device["reason"] = (
            "Requested device IDs are ambiguous after normalization: "
            f"duplicate {', '.join(duplicate_requests)}"
        )
        return device

    # Empty or unrecognized output and absent requested IDs leave no verified
    # selection. The generic helper keeps the tool status there; MetaX reports
    # discovery as unavailable instead.
    if device["status"] != "available":
        device["status"] = "unavailable"
        return device

    # MetaX checks the full name when the caller requests a model.
    requested_model = _model_key(device_model or "")
    if device_model and not requested_model:
        device["status"] = "device_model_mismatch"
        device["selection_verified"] = False
        device["reason"] = "Requested device model has no comparable MetaX token"
    elif requested_model and any(
        _model_key(item["name"]) != requested_model for item in selected
    ):
        device["status"] = "device_model_mismatch"
        device["selection_verified"] = False
        device["reason"] = (
            "Requested device model absent from the selected mx-smi records: "
            f"{device_model}"
        )
    return device


_VERSION_VALUE = r"[0-9]+(?:\.[0-9A-Za-z]+)+(?:[-+_][0-9A-Za-z.+_-]+)?"
# The MX-SMI tool version is recorded only under tool_version; it never stands
# in for the driver or MACA SDK version when those labelled fields are absent.
_MX_SMI_FIELDS = (
    ("driver_version", re.compile(rf"Kernel Mode Driver Version\s*:\s*({_VERSION_VALUE})")),
    ("maca_version", re.compile(rf"MACA Version\s*:\s*({_VERSION_VALUE})")),
    ("tool_version", re.compile(rf"\bMX-SMI\s+({_VERSION_VALUE})", re.IGNORECASE)),
)


def _mx_smi_versions(stdout: str) -> dict:
    """Read labelled version cells from the read-only `mx-smi` summary table."""
    versions = {}
    for line in stdout.splitlines():
        for cell in line.split("|"):
            for key, pattern in _MX_SMI_FIELDS:
                match = pattern.search(cell)
                if match is not None and key not in versions:
                    versions[key] = match.group(1)
    return versions


def inspect_runtime(command) -> dict:
    """Expose parsed MetaX versions only; the vendor table itself is not echoed."""
    probe = command(["mx-smi"])
    facts = {"status": "unavailable", "driver_version": None,
             "maca_version": None, "tool_version": None}
    if probe.get("returncode") != 0:
        return facts
    facts.update(_mx_smi_versions(probe.get("stdout") or ""))
    complete = facts["driver_version"] is not None and facts["maca_version"] is not None
    facts["status"] = "available" if complete else "incomplete"
    return facts
