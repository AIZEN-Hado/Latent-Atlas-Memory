# A stricter patch format fixed syntax, not repairs

The frozen [paired protocol](PATCH_FORMAT_PROTOCOL.md) used Qwen2.5-Coder 3B
on CPU with identical task text, the same seed and completion cap, and the
same checker in both arms. The [llama.cpp server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)
returned the forced singleton against a contrary request, confirming
the grammar setting was active. The ordinary arm used a JSON schema; the
experimental arm restricted the expression inside that same JSON key.

| Output interface | Usable expressions | Tasks fully correct | Checks passed |
| --- | ---: | ---: | ---: |
| JSON schema | 2/4 | 0/4 | 5/16 |
| Expression grammar | 4/4 | 0/4 | 9/16 |

The grammar fixed both unusable outputs, but neither became a correct repair:
one treated empty intervals as positive length, and one chose lexical rather
than length order. The both-above case also exposed a semantic error in both
arms: the candidate used ordinary OR where the task required exactly one.
These checks within a task are not independent results.

Neither arm qualified. The grammar is worthwhile as a formatting control,
not as evidence of better reasoning or memory. Do not keep tuning or retesting
on these four fixtures and call the next score held out. The next live memory
trial needs a model or solver that can first pass independent behavior tests.
A non-model pilot can continue independently to measure retrieval quality
and verified behavioral replay under matched histories. No GPU or spending.
