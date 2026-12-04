# MetaX (MACA) SGLang text serving

Use the example scripts to launch a single-node SGLang service, collect one
benchmark result, and run a GSM8K quality check. The scripts need Linux with a
readable `/proc`, an installed InferRSI package, a MACA environment, a prepared
SGLang checkout, and local model files. The quality check also needs a local
GSM8K JSONL file. Device discovery and service validation are separate steps.

## Check the runtime

Use the same SGLang interpreter and source checkout throughout the run. When
running an uninstalled checkout, set `SGLANG_SOURCE` to its Python package
directory. For InferRSI trial commands, the scripts resolve the Python package
from each trial checkout. Set `--sglang-source` if the checkout uses a different
package directory. In this single-node example, the GPU list must contain one distinct
device per tensor-parallel rank. If omitted, the rank count defaults to the number of selected devices. Confirm interconnect topology separately for
multi-GPU runs.

```bash
export SGLANG_PYTHON='<target-python>'
export SGLANG_SOURCE='<sglang-checkout>/python'
export MODEL_PATH='<local-model>'
export GPUS='<comma-separated-device-ids>'
export TP_SIZE='<tensor-parallel-rank-count>'

inferrsi doctor --repo '<sglang-checkout>' --repo-type sglang --backend metax \
  --python "$SGLANG_PYTHON" --device-ids "$GPUS"
```

Check the model names reported for the selected devices and the target package
versions. Add `--device-model` if the task requires a specific chip model. The reported
compatibility remains `unverified`. Confirm the workload, warmup, model revision,
and service flags in the accepted plan before collecting measurements.

## Supply trial commands

Use the same model, interpreter, device list, port, and candidate server
arguments for the candidate benchmark and its quality check. A baseline with
different server arguments or a different checkout needs its own explicit
command. Use a free loopback port and a fresh result path.

```bash
export PORT='<free-loopback-port>'

python trial.py --python "$SGLANG_PYTHON" --model-path "$MODEL_PATH" --gpus "$GPUS" \
  --tp-size "$TP_SIZE" --port "$PORT" --num-prompts '<frozen-request-count>' \
  --input-len '<frozen-input-length>' --output-len '<frozen-output-length>' \
  --max-concurrency '<frozen-concurrency>' --warmup-requests '<frozen-warmup-count>' \
  --seed '<frozen-seed>' --output '<result.json>'

python quality.py --python "$SGLANG_PYTHON" --model-path "$MODEL_PATH" --gpus "$GPUS" \
  --tp-size "$TP_SIZE" --port "$PORT" --data-path '<local-gsm8k-jsonl>' \
  --num-examples '<frozen-sample-count>' --min-accuracy '<frozen-accuracy-floor>' \
  --output '<quality.json>'
```

Pass any frozen server options to both commands with repeated
`--server-arg=<argument>`. If acceptance requires unchanged quality, collect
baseline and candidate quality with the same data and evaluation protocol. The
legacy runner invokes the task's quality command on the candidate only.

The benchmark must report a complete request count. The quality wrapper accepts a standalone score collection without a threshold. InferRSI acceptance runs require an explicit threshold. The wrapper expects
the target MACA SGLang evaluator to emit its per-request JSON records. It
verifies the count and retains the digest alongside the score. Use a target
build with that evaluator output.

## Preview the InferRSI task

Copy [task.yaml](task.yaml) to your run workspace. Fill the repository, model,
environment and command fields together. The YAML command fields accept argv
lists, so quote each path or argument as a separate list item. For each command,
use the resolved inputs above and set `--output` to `{result}`. Checkout, model,
Python and device CLI overrides change their corresponding task fields. Any
explicit argv in a command remains as written.

Fill the acceptance fields from the agreed freeze, including a local frozen
gate record at `acceptance.reference`. Follow the
[task input guide](../../docs/guides/task-input.md#frozen-gate-record) for its
format.

```bash
inferrsi task validate '<filled-task.yaml>' --json
inferrsi task preview '<filled-task.yaml>' --json
inferrsi plan --task '<filled-task.yaml>'
```

Check `complete` and `blockers` in the preview, then verify the effective command
arguments against the environment and the two source snapshots. Use
`inferrsi run --task` after the frozen gate agrees and task approval is recorded.
A successful smoke check establishes service reachability and cleanup. Report
performance or quality claims only with the accepted end-to-end evidence.
