"""MetaX discovery tests: static parser text and mocked branches only.

The real-hardware case is skipped unless `mx-smi` is installed; a passing test
here never certifies a device, a model or a serving configuration.
"""

import json
import shutil
import sys
from pathlib import Path

import pytest

from inferrsi.apps.cli import main
from inferrsi.apps.host import prepared_environment
from inferrsi.apps.host.platforms import metax as metax_platform
from inferrsi.apps.host.platforms.metax import _mx_smi_records

PROJECT = Path(__file__).resolve().parents[2]

MX_SMI_L = """mx-smi  version: 2.3.4

GPU#0    MXC500      0000:08:00.0   Available (UUID: GPU-f0e27b94)
GPU#1    MXC500      0000:09:00.0   Available (UUID: GPU-9b13893a)
"""

MIXED_MODELS = """mx-smi  version: 2.3.4

GPU#0    MXC500     0000:08:00.0   Available (UUID: GPU-f0e27b94)
GPU#1    MXC5000    0000:09:00.0   Available (UUID: GPU-9b13893a)
"""

DUPLICATE_ROWS = """mx-smi  version: 2.3.4

GPU#0     MXC500     0000:08:00.0   Available
GPU#00    MXC500     0000:09:00.0   Available
"""


def test_mx_smi_parser_reads_device_rows_only():
    assert _mx_smi_records(MX_SMI_L) == [
        {"id": "0", "name": "MXC500"},
        {"id": "1", "name": "MXC500"},
    ]


def test_mx_smi_parser_retains_complete_device_uuid():
    uuid = "00000000-0000-0000-0000-000000000001"
    assert _mx_smi_records(f"GPU#0 MXC500 0000:01:00.0 Available (UUID: GPU-{uuid})") == [
        {"id": "0", "name": "MXC500", "uuid": f"gpu-{uuid}"},
    ]


def test_mx_smi_parser_accepts_a_row_without_a_uuid_annotation():
    assert _mx_smi_records("GPU#3 MXC500 0000:08:00.0 Available\n") == [
        {"id": "3", "name": "MXC500"}
    ]


def test_mx_smi_parser_canonicalizes_numeric_device_ids():
    assert _mx_smi_records("GPU#00 MXC500 0000:08:00.0 Available\n") == [
        {"id": "0", "name": "MXC500"}
    ]


@pytest.mark.parametrize(
    "text",
    [
        "",
        "mx-smi  version: 2.3.4\n",
        "GPU#x MXC500 0000:08:00.0 Available\n",
        "GPU#0\n",
        # The old parser accepted this two-token line as a device.
        "GPU#0 watts\n",
        "GPU#0 MXC500 Available\n",
        "GPU#0 MXC500 08:00.0 Available\n",
        "GPU#0 MXC500 0000:08:00.0\n",
        "GPU#0 MXC500 0000:08:00.0 Available extra\n",
        "GPU#0 MXC500 0000:08:00.0 Available (UUID: GPU-f0e27b94\n",
    ],
)
def test_mx_smi_parser_ignores_non_device_text(text):
    assert _mx_smi_records(text) == []


def _mocked(*, stdout=MX_SMI_L, returncode=0, stderr=""):
    return lambda argv: {
        "argv": argv,
        "returncode": returncode,
        "stdout": stdout,
        "stderr": stderr,
    }


def test_mocked_metax_selection_is_verified():
    result = metax_platform.inspect_metax(
        device_ids=("0",), device_model="MXC500", command=_mocked()
    )
    assert result["status"] == "available"
    assert result["selection_verified"] is True
    assert result["probe"]["argv"] == ["mx-smi", "-L"]
    assert [item["id"] for item in result["devices"]] == ["0", "1"]


def test_mocked_metax_short_model_alias_matches_the_reported_name():
    result = metax_platform.inspect_metax(
        device_ids=("0",), device_model="C500", command=_mocked()
    )
    assert result["status"] == "available"
    assert result["selection_verified"] is True


def test_mocked_metax_accepts_mixed_models_without_a_requested_model():
    stdout = (
        "GPU#0 MX-Next_A.2 0000:01:00.0 Available\n"
        "GPU#1 MetaX NextGen X2 0000:02:00.0 Available\n"
    )
    result = metax_platform.inspect_metax(
        device_ids=("0", "1"), command=_mocked(stdout=stdout)
    )
    assert result["selection_verified"] is True
    assert [device["name"] for device in result["devices"]] == [
        "MX-Next_A.2", "MetaX NextGen X2",
    ]


def test_mocked_metax_model_alias_never_matches_a_prefix():
    # C50 is not an alias of C500, and C500 is not a prefix match for C5000.
    shorter = metax_platform.inspect_metax(
        device_ids=("0",), device_model="C50", command=_mocked()
    )
    assert shorter["status"] == "device_model_mismatch"
    assert shorter["selection_verified"] is False
    longer = metax_platform.inspect_metax(
        device_ids=("1",), device_model="C500", command=_mocked(stdout=MIXED_MODELS)
    )
    assert longer["status"] == "device_model_mismatch"
    assert longer["selection_verified"] is False


def test_mocked_metax_id_and_model_must_match_the_same_row():
    # Device 0 is an MXC500 and device 1 is an MXC5000.
    other = metax_platform.inspect_metax(
        device_ids=("0",), device_model="MXC5000", command=_mocked(stdout=MIXED_MODELS)
    )
    assert other["status"] == "device_model_mismatch"
    same = metax_platform.inspect_metax(
        device_ids=("1",), device_model="MXC5000", command=_mocked(stdout=MIXED_MODELS)
    )
    assert same["status"] == "available"
    assert same["selection_verified"] is True


def test_mocked_metax_requested_ids_are_canonicalized():
    result = metax_platform.inspect_metax(
        device_ids=("00",), device_model="MXC500", command=_mocked()
    )
    assert result["status"] == "available"
    assert result["selection_verified"] is True


def test_mocked_metax_ambiguous_device_rows_are_unavailable():
    result = metax_platform.inspect_metax(
        device_ids=("0",), command=_mocked(stdout=DUPLICATE_ROWS)
    )
    assert result["status"] == "unavailable"
    assert result["selection_verified"] is False
    assert "duplicate 0" in result["reason"]


def test_mocked_metax_can_select_an_unambiguous_device_from_a_partial_inventory():
    stdout = DUPLICATE_ROWS + "GPU#1 MX-Other 0000:02:00.0 Available\n"
    result = metax_platform.inspect_metax(device_ids=("1",), command=_mocked(stdout=stdout))
    assert result["selection_verified"] is True


def test_mocked_metax_ambiguous_requested_ids_are_unavailable():
    result = metax_platform.inspect_metax(device_ids=("0", "00"), command=_mocked())
    assert result["status"] == "unavailable"
    assert result["selection_verified"] is False
    assert "duplicate 0" in result["reason"]


def test_mocked_metax_absent_id_is_unavailable():
    result = metax_platform.inspect_metax(
        device_ids=("7",), device_model=None, command=_mocked()
    )
    assert result["status"] == "unavailable"
    assert "7" in result["reason"]
    assert result["selection_verified"] is False


def test_mocked_metax_empty_output_is_unavailable_with_a_reason():
    result = metax_platform.inspect_metax(device_ids=(), command=_mocked(stdout=""))
    assert result["status"] == "unavailable"
    assert result["selection_verified"] is False
    assert result["devices"] == []
    assert "No device records parsed" in result["reason"]


def test_mocked_metax_unknown_output_is_unavailable_with_a_reason():
    result = metax_platform.inspect_metax(
        device_ids=(), command=_mocked(stdout="mx-smi  version: 2.3.4\nno devices found\n")
    )
    assert result["status"] == "unavailable"
    assert result["selection_verified"] is False
    assert "No device records parsed" in result["reason"]


def test_mocked_metax_model_mismatch():
    result = metax_platform.inspect_metax(
        device_ids=(), device_model="C600", command=_mocked()
    )
    assert result["status"] == "device_model_mismatch"
    assert result["selection_verified"] is False


def test_mocked_metax_failed_probe_is_unavailable_with_a_reason():
    result = metax_platform.inspect_metax(
        device_ids=(), device_model=None, command=_mocked(returncode=1, stderr="driver error")
    )
    assert result["status"] == "unavailable"
    assert result["selection_verified"] is False
    assert "exit code 1" in result["reason"]
    assert "driver error" in result["reason"]


def test_mocked_metax_missing_tool_is_unavailable_with_a_reason():
    result = metax_platform.inspect_metax(
        device_ids=(),
        device_model=None,
        command=_mocked(returncode=None, stderr="Executable not found"),
    )
    assert result["status"] == "unavailable"
    assert result["selection_verified"] is False
    assert "mx-smi" in result["reason"]
    assert "Executable not found" in result["reason"]


def test_mocked_metax_inspection_keeps_compatibility_unverified(monkeypatch):
    def command(argv):
        if "-c" in argv:
            stdout = json.dumps({"python": "test", "packages": {"sglang": "test"}})
        else:
            stdout = MX_SMI_L
        return {"argv": argv, "returncode": 0, "stdout": stdout, "stderr": ""}

    monkeypatch.setattr(prepared_environment, "_command", command)
    monkeypatch.setattr(
        prepared_environment, "repository_identity", lambda path: {"available": True}
    )
    report = prepared_environment.inspect_environment(
        ".", "sglang", "metax", device_ids=("0",), device_model="C500"
    )
    assert report["device"]["status"] == "available"
    assert report["device"]["selection_verified"] is True
    assert report["compatibility"] == "unverified"


@pytest.mark.skipif(
    shutil.which("mx-smi") is None or not (PROJECT / ".git").exists(),
    reason="Requires a real MetaX host and a git checkout",
)
def test_actual_metax_doctor_reports_devices(capsys):
    result = main([
        "doctor", "--repo", str(PROJECT), "--repo-type", "sglang",
        "--backend", "metax", "--python", sys.executable,
    ])
    environment = json.loads(capsys.readouterr().out)
    assert result == 0
    assert environment["device"]["status"] == "available"
    assert environment["device"]["selection_verified"] is True
    assert environment["device"]["devices"]
    assert environment["compatibility"] == "unverified"
    assert "sglang" in environment["target_python"]["environment"]["packages"]
    assert environment["repository_pack"]["backend_compatibility"]["metax"] == "unverified"
