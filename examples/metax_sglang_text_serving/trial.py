#!/usr/bin/env python3
"""Start SGLang on MetaX, run one fixed benchmark, write the result, stop it.

The script is an InferRSI trial command template: it starts the serve script as
a supervised child through the repository's serving helper, waits for /health
on a listener this trial owns, runs the benchmark client from
sglang.benchmark.serving, writes the metrics JSON to --output and always
terminates the service group before returning. A benchmark that does not report
its completed request count, or completes fewer requests than requested, fails
the trial instead of leaving a partial result.

Result contract: {"metrics": {"<key>": <positive number>, ...},
                  "requests": {"requested": N, "completed": N, "failed": 0}}
plus metadata. No performance claim is made here; the caller freezes the
workload and gates.
"""

import argparse
import json
import math
import os
import subprocess
import sys
from pathlib import Path

from _metax_demo import (
    LOOPBACK,
    child_environment,
    parse_gpu_ids,
    resolve_sglang_source,
    running_service,
    verify_target_python,
)

HERE = Path(__file__).resolve().parent

def benchmark_requests(result: dict, requested: int) -> dict[str, int]:
    """Require the SGLang benchmark's completed request count."""
    completed = result.get("completed")
    if type(completed) is not int or completed != requested:
        raise SystemExit(
            f"benchmark reported {completed!r} completed requests, expected {requested}"
        )
    if result.get("num_prompts", requested) != requested or result.get("failed_requests", 0) != 0:
        raise SystemExit("benchmark reported a different workload or failed requests")
    return {"requested": requested, "completed": completed, "failed": 0}


def last_json_line(path: Path) -> dict:
    if not path.is_file():
        raise SystemExit(f"benchmark wrote no result file at {path}")
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not lines:
        raise SystemExit(f"benchmark wrote no result line to {path}")
    try:
        result = json.loads(lines[-1])
    except json.JSONDecodeError as exc:
        raise SystemExit(f"benchmark result in {path} is not JSON: {exc}") from exc
    if not isinstance(result, dict):
        raise SystemExit(f"benchmark result in {path} is not a JSON object")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve-script", default=str(HERE / "serve.sh"))
    parser.add_argument("--model-path", required=True)
    parser.add_argument("--gpus", required=True)
    parser.add_argument("--tp-size", type=int, help="Defaults to the number of selected GPUs")
    parser.add_argument("--port", type=int, default=30000)
    parser.add_argument("--served-model-name", default="model")
    parser.add_argument("--server-arg", action="append", default=[])
    parser.add_argument("--python", default=os.environ.get("SGLANG_PYTHON", sys.executable))
    parser.add_argument(
        "--sglang-source",
        default=os.environ.get("SGLANG_SOURCE", ""),
        help="Target checkout's python/ directory; serve, benchmark and import probe "
             "must resolve sglang from this tree.",
    )
    parser.add_argument("--num-prompts", type=int, default=256)
    parser.add_argument("--input-len", type=int, default=1024)
    parser.add_argument("--output-len", type=int, default=256)
    parser.add_argument("--max-concurrency", type=int, default=32)
    parser.add_argument("--warmup-requests", type=int, default=1,
                        help="Warmup sequences before the timed run; raise it to "
                             "cover the target concurrency and avoid paying "
                             "first-batch JIT in the measured window.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--ready-timeout", type=float, default=2400)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    try:
        gpus = parse_gpu_ids(args.gpus, args.tp_size)
        args.tp_size = len(gpus.split(","))
        source = resolve_sglang_source(args.sglang_source)
    except ValueError as exc:
        parser.error(str(exc))
    if args.num_prompts <= 0:
        parser.error("--num-prompts must be a positive integer")

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    details_path = output.with_suffix(".bench.jsonl")
    if details_path.exists():
        details_path.unlink()

    environment = child_environment(
        dict(os.environ),
        model_path=args.model_path,
        gpus=gpus,
        tp_size=args.tp_size,
        port=args.port,
        served_model_name=args.served_model_name,
        python=args.python,
        source=source,
    )
    sglang_origin = verify_target_python(args.python, environment, source)

    serve_argv = [args.serve_script, *args.server_arg]
    bench_argv = [
        args.python, "-m", "sglang.benchmark.serving",
        "--backend", "sglang",
        "--base-url", f"http://{LOOPBACK}:{args.port}",
        "--model", args.served_model_name,
        "--tokenizer", args.model_path,
        "--dataset-name", "random",
        "--random-input-len", str(args.input_len),
        "--random-output-len", str(args.output_len),
        "--random-range-ratio", "1",
        "--num-prompts", str(args.num_prompts),
        "--max-concurrency", str(args.max_concurrency),
        "--warmup-requests", str(args.warmup_requests),
        "--seed", str(args.seed),
        "--output-file", str(details_path),
    ]

    with running_service(
        serve_argv, environment, output.with_suffix(".serve.log"), args.port, args.ready_timeout
    ) as cleanup:
        completed = subprocess.run(bench_argv, env=environment, timeout=3600)
        if completed.returncode != 0:
            raise SystemExit(f"benchmark client exited with {completed.returncode}")
        result = last_json_line(details_path)

    requests = benchmark_requests(result, args.num_prompts)

    metrics = {
        key: result[key]
        for key in (
            "output_throughput", "request_throughput", "total_throughput",
            "mean_ttft_ms", "mean_tpot_ms", "mean_e2e_latency_ms",
            "completed", "accept_length",
        )
        if type(result.get(key)) in (int, float) and math.isfinite(result[key]) and result[key] > 0
    }
    if "output_throughput" not in metrics:
        raise SystemExit("benchmark reported no finite positive output throughput")
    payload = {
        "metrics": metrics,
        "requests": requests,
        "conditions": {
            "model": args.model_path,
            "gpus": gpus,
            "tp_size": args.tp_size,
            "sglang_source": str(source) if source is not None else None,
            "sglang_import": sglang_origin,
            "dataset": "random",
            "input_len": args.input_len,
            "output_len": args.output_len,
            "num_prompts": args.num_prompts,
            "max_concurrency": args.max_concurrency,
            "warmup_requests": args.warmup_requests,
            "seed": args.seed,
        },
        "serve_argv": serve_argv,
        "bench_argv": bench_argv,
        "server_cleanup": cleanup,
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(metrics, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
