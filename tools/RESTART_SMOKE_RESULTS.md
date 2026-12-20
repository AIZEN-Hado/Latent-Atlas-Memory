# Restart harness: CPU smoke results

These are **wiring results**, not evidence that Atlas improves a coding agent.
The public toy cases choose between four one-line patches; they are not the
sealed repository tasks described in [the pilot plan](RESTART_RECOVERY_PILOT.md).

Each of 12 cases is replayed across three arms. All memory arms have a
768-byte serialized evidence cap. The store closes and reopens between
ingest and recall; the scripted worker runs in a separate process per arm.
The model arm gets a fresh stateless request per trial and the same supplied
task and version information. A local grader applies only prewritten patch
templates and checks behavior on five integer inputs. Model output is not
executed as code. The public tests exercise revoked evidence, stale versions,
and serialized packet bounds. This is not a sealed security isolation model.

| Runner | No memory | Flat lexical | Exact verified scope |
| --- | ---: | ---: | ---: |
| Scripted | 6/12 | 6/12 | 12/12 |
| Qwen2.5-Coder-0.5B-Instruct, CPU, Q4_K_M | 6/12 | 6/12 | 6/12 |

The exact-scope retrieval gain did not translate into model decisions: the
model chose identity in every trial. It did choose all four requested actions
on direct-instruction sanity controls, so the response schema did not force
identity. Model requests consumed 1,296, 1,962 and 1,455 prompt tokens across
the 12 runs per arm, respectively; no response was malformed. Do not retune
on these cases and then call them held out. A more capable model, a different
evidence format, and stronger real tasks are distinct hypotheses to test.

## Reproduce

Scripted checks (no model install required):

```sh
python3 -m unittest discover -s tests/unit
python3 -m unittest test_memory
python3 -m tools.restart_dry_run
```

Model smoke: the [Qwen GGUF](https://huggingface.co/Qwen/Qwen2.5-Coder-0.5B-Instruct-GGUF)
was pinned to revision `ebb2015119c907b064c512bf053e945850b5875f`, file
`qwen2.5-coder-0.5b-instruct-q4_k_m.gguf`, with
[llama.cpp b13548](https://github.com/ggml-org/llama.cpp/releases/tag/b13548).
Serve the file locally, CPU only, and use the same alias:

```sh
llama-server -m /path/to/model.gguf --host 127.0.0.1 --port 8176 \
  --alias atlas-qwen-coder-0.5b -ngl 0 -t 2 -c 2048 -np 1
python3 -m tools.restart_model_smoke --model atlas-qwen-coder-0.5b
python3 -m tools.restart_model_smoke --model atlas-qwen-coder-0.5b --positive-control
```

Seed 73 and temperature zero were used. Each arm was offered the same byte
limit but retrieved different amounts of evidence. No model weights, source
archives, or credentials are published. No GPU was used.
