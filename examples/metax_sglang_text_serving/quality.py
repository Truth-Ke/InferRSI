#!/usr/bin/env python3
"""Start SGLang on MetaX, run one GSM8K sample, gate on accuracy, stop it.

Quality script for an InferRSI trial: it owns the service lifetime, runs the
target checkout's own evaluator against a local GSM8K JSONL and exits nonzero
when the score falls below --min-accuracy or when the evaluator does not
evidence a complete, in-range result. The result JSON carries the actual score
and sample count so a report can cite them.
"""

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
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
SCORE = re.compile(r"^\s*Score:\s*(\S+)\s*$", re.MULTILINE)
RECORDS = re.compile(r"^Wrote ([0-9]+) raw request/response records to (.+)$", re.MULTILINE)


def evaluation_receipt(stdout: str, directory: Path, requested: int) -> dict:
    """Verify the MACA SGLang evaluator's fresh per-request output."""
    reported = RECORDS.findall(stdout)
    if len(reported) != 1:
        raise SystemExit("evaluator did not report one fresh request/response record file")
    count, filename = reported[0]
    path = Path(filename).resolve()
    if not path.is_relative_to(directory):
        raise SystemExit("evaluator reported request records outside its private directory")
    try:
        raw = path.read_bytes()
        records = json.loads(raw)
    except (OSError, ValueError) as exc:
        raise SystemExit(f"could not read evaluator request records: {exc}") from exc
    if not isinstance(records, list) or any(
        not isinstance(item, dict)
        or not isinstance(item.get("response"), dict)
        or not item["response"].get("choices") for item in records
    ):
        raise SystemExit("evaluator request records do not contain completed responses")
    if len(records) != int(count) or len(records) != requested:
        raise SystemExit(
            f"evaluator recorded {len(records)} responses, reported {count}, "
            f"and requested {requested}"
        )
    return {"samples": len(records), "records_sha256": hashlib.sha256(raw).hexdigest()}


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
        help="Target checkout's python/ directory; serve, evaluator and import probe "
             "must resolve sglang from this tree.",
    )
    parser.add_argument("--data-path", required=True, help="GSM8K test JSONL")
    parser.add_argument("--num-examples", type=int, default=200)
    parser.add_argument("--num-threads", type=int, default=16)
    parser.add_argument("--api", default="completion", choices=("chat", "completion"))
    parser.add_argument("--max-tokens", type=int, default=1024)
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--min-accuracy", type=float,
                        help="Minimum accuracy required for an InferRSI acceptance run")
    parser.add_argument("--ready-timeout", type=float, default=2400)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    try:
        gpus = parse_gpu_ids(args.gpus, args.tp_size)
        args.tp_size = len(gpus.split(","))
        source = resolve_sglang_source(args.sglang_source)
    except ValueError as exc:
        parser.error(str(exc))
    if args.num_examples <= 0:
        parser.error("--num-examples must be a positive integer")
    if args.min_accuracy is None and os.environ.get("INFERRSI_RESULT_PATH"):
        parser.error("--min-accuracy is required for an InferRSI acceptance run")
    if args.min_accuracy is not None and not 0.0 <= args.min_accuracy <= 1.0:
        parser.error("--min-accuracy must be within [0, 1]")

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)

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
    eval_argv = [
        args.python, "-m", "sglang.test.run_eval",
        "--base-url", f"http://{LOOPBACK}:{args.port}",
        "--model", args.served_model_name,
        "--eval-name", "gsm8k",
        "--api", args.api,
        "--num-examples", str(args.num_examples),
        "--num-threads", str(args.num_threads),
        "--max-tokens", str(args.max_tokens),
        "--temperature", str(args.temperature),
        "--gsm8k-data-path", args.data_path,
    ]

    with (
        running_service(serve_argv, environment, output.with_suffix(".serve.log"),
                        args.port, args.ready_timeout) as cleanup,
        tempfile.TemporaryDirectory(prefix="inferrsi-metax-eval-") as scratch,
    ):
        completed = subprocess.run(
            eval_argv, env={**environment, "HOME": scratch},
            timeout=7200, capture_output=True, text=True,
        )
        (output.parent / "quality.log").write_text(
            completed.stdout + completed.stderr, encoding="utf-8"
        )
        if completed.returncode != 0:
            raise SystemExit(f"evaluator exited with {completed.returncode}")
        match = SCORE.search(completed.stdout)
        if match is None:
            raise SystemExit("evaluator printed no Score line")
        try:
            score = float(match.group(1))
        except ValueError as exc:
            raise SystemExit("evaluator printed a non-numeric score") from exc
        if not math.isfinite(score) or not 0.0 <= score <= 1.0:
            raise SystemExit(f"evaluator score {score!r} is outside [0, 1]")
        receipt = evaluation_receipt(
            completed.stdout, Path(scratch).resolve(), args.num_examples
        )

    payload = {
        "quality": {
            "dataset": "gsm8k",
            "scorer": "sglang.test.run_eval",
            **receipt,
            "requested_samples": args.num_examples,
            "score": score,
            "min_accuracy": args.min_accuracy,
        },
        "conditions": {
            "model": args.model_path,
            "gpus": gpus,
            "tp_size": args.tp_size,
            "sglang_source": str(source) if source is not None else None,
            "sglang_import": sglang_origin,
        },
        "serve_argv": serve_argv,
        "eval_argv": eval_argv,
        "server_cleanup": cleanup,
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(payload["quality"], sort_keys=True))
    if args.min_accuracy is not None and score < args.min_accuracy:
        print(f"score {score} below min_accuracy {args.min_accuracy}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
