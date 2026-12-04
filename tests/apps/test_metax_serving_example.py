"""CPU regression tests for the MetaX example's serving evidence contract."""

import http.server
import os
import socket
import subprocess
import sys
import threading
from pathlib import Path

import pytest

EXAMPLE = Path(__file__).resolve().parents[2] / "examples/metax_sglang_text_serving"
pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Owned Linux service")

STUB = r"""
import http.server
import json
import os
import pathlib
import sys
import time
import urllib.request

args = sys.argv[1:]
if args and args[0] == "-c":
    print(json.dumps({"origin": os.environ["STUB_ORIGIN"], "executable": sys.executable}))
    sys.exit(0)
if args and args[0] == "-m":
    url = args[args.index("--base-url") + 1]
    with urllib.request.urlopen(url + "/health", timeout=2) as response:
        assert response.status == 200
    if args[1] == "sglang.benchmark.serving":
        data = {"output_throughput": 1.0}
        if "STUB_COMPLETED" in os.environ:
            data["completed"] = int(os.environ["STUB_COMPLETED"])
        pathlib.Path(args[args.index("--output-file") + 1]).write_text(json.dumps(data) + "\n")
    else:
        count = int(os.environ["STUB_QUALITY_COUNT"])
        output = pathlib.Path.home() / "fixture-run_eval-gsm8k.json"
        output.write_text(json.dumps([{"response": {"choices": [{}]}}] * count))
        print(f"Score: {os.environ['STUB_SCORE']}")
        print(f"Wrote {count} raw request/response records to {output}")
    sys.exit(0)

if os.environ.get("STUB_NEVER_BINDS"):
    time.sleep(20)

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()

    def log_message(self, *_args):
        pass

http.server.HTTPServer(("127.0.0.1", int(os.environ["PORT"])), Handler).serve_forever()
"""


@pytest.fixture
def stub(tmp_path):
    path = tmp_path / "stub"
    path.write_text(f"#!{sys.executable}\n{STUB}", encoding="utf-8")
    path.chmod(0o755)
    return path


def _free_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def _run(stub, mode, port, *args, **overrides):
    output = stub.parent / "result.json"
    env = {**os.environ, "HOME": str(stub.parent), "STUB_ORIGIN": str(stub), **overrides}
    env.pop("INFERRSI_RESULT_PATH", None)
    env.pop("SGLANG_SOURCE", None)
    return subprocess.run(
        [
            sys.executable, str(EXAMPLE / f"{mode}.py"),
            "--serve-script", str(stub), "--python", str(stub),
            "--model-path", "synthetic", "--port", str(port), "--ready-timeout", "5",
            "--gpus", "0",
            "--output", str(output), *args,
        ],
        env=env, capture_output=True, text=True, timeout=20,
    ), output


@pytest.mark.parametrize("completed", ["4", "1", None])
def test_trial_requires_actual_request_completion(stub, completed):
    env = {} if completed is None else {"STUB_COMPLETED": completed}
    result, output = _run(stub, "trial", _free_port(), "--num-prompts", "4", **env)
    assert (result.returncode == 0) is (completed == "4"), result.stderr
    if completed == "4":
        assert output.is_file()


def test_trial_rejects_foreign_healthy_listener(stub):
    class Foreign(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()

        def log_message(self, *_args):
            pass

    with http.server.HTTPServer(("127.0.0.1", 0), Foreign) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            result, output = _run(
                stub, "trial", server.server_port, "--num-prompts", "4",
                STUB_NEVER_BINDS="1", STUB_COMPLETED="4",
            )
            assert result.returncode != 0
            assert not output.exists()
        finally:
            server.shutdown()
            thread.join()


@pytest.mark.parametrize(("completed", "score", "accepted"), [
    ("4", "0.95", True),
    ("1", "0.95", False),
    ("4", "1.2", False),
])
def test_quality_requires_valid_score_and_complete_records(stub, completed, score, accepted):
    dataset = stub.parent / "data.jsonl"
    dataset.write_text('{"question":"Fixture question","answer":"Fixture answer"}\n' * 4)
    result, output = _run(
        stub, "quality", _free_port(), "--data-path", str(dataset), "--num-examples", "4",
        "--min-accuracy", "0.90",
        STUB_QUALITY_COUNT=completed, STUB_SCORE=score,
    )
    assert (result.returncode == 0) is accepted, result.stderr
    if accepted:
        assert output.is_file()


def test_standalone_quality_can_report_a_score_without_a_threshold(stub):
    dataset = stub.parent / "data.jsonl"
    dataset.write_text('{"question":"Fixture question","answer":"Fixture answer"}\n')
    result, output = _run(
        stub, "quality", _free_port(), "--data-path", str(dataset), "--num-examples", "1",
        STUB_QUALITY_COUNT="1", STUB_SCORE="0.65",
    )
    assert result.returncode == 0, result.stderr
    assert output.is_file()
