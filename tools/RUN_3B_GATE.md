# Reproduce the frozen 3B CPU gate

Use the official [llama.cpp b13548 CPU build](https://github.com/ggml-org/llama.cpp/releases/tag/b13548).
The Ubuntu x64 archive SHA-256 is
`ea0c732567beda2c65be51c31c452db904b911b94f651e3f4c03e265969bb727`.

```sh
python3 -m tools.fetch_3b_checkpoint
llama-server -m .atlas/local-model/coder-3b.gguf --host 127.0.0.1 \
  --port 8176 --alias qwen-coder-3b -ngl 0 -t 3 -c 2048 -np 1
```

From a second terminal:

```sh
python3 -m tools.model_capability_gate --model qwen-coder-3b
```

The fetcher checks exact range headers, reuses complete local parts, and
checks the publisher's complete model size and SHA-256 before atomically
publishing the local artifact. The ranges and weights are disposable local
files, not versioned or guaranteed to survive a workspace reset. Plan for
roughly twice the model's size on disk during assembly. Publish only verified
result summaries and never the weights.

The [gate](MODEL_CAPABILITY_GATE.md) remains unchanged. A passing score permits
a matched diagnostic replay, not a claim that memory has improved coding.
The [history-dependent protocol](HISTORY_NECESSITY_PROTOCOL.md) defines the
separate experiment needed to test a memory advantage.
