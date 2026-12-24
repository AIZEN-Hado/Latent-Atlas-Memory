# Agent test: does checked memory help a real coding agent? (not yet run)

Footprints find stale memories ([REAL_CODE.md](REAL_CODE.md)). This test asks the question that
matters: after a library upgrade, does an agent finish more tasks with them?

## Design

- **Tasks.** Documentation examples that worked in release A of a library, with their printed
  output recorded there. The agent must produce code that runs in release B and prints the
  same output, after normalising number formatting. Half the tasks have memories that broke
  between A and B, and half have memories that still work, so excess caution costs points.
- **Libraries.** New ones, not used in any earlier tuning or test, fixed before any run.
- **Conditions.** One fixed model and prompt, with one attempt plus one retry after seeing
  the error:
  1. no memory: the task and the library version only
  2. plain memory: also the remembered code
  3. checked memory: also Atlas's status, the missing names and the library's hints
- **Measures.** Tasks passed; how often remembered code was run and failed; tokens used.
  95% intervals by bootstrap over tasks.
- **Gate.** Condition 3 passes more tasks than condition 2, with the whole interval above zero.
  On tasks whose memory still works, it passes at least as many as condition 2.

## Size and cost

About 200 tasks, 3 conditions and up to 2 calls each: roughly 1,200 model calls and 2 to 3
million tokens. Cost depends on the model chosen. It needs the owner's approval and a model
reached without pasting a key into chat, such as a connected AI gateway.
