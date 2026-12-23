# Stage 1 results

Synthetic data only. No language model or real repository was used. Protocol and gate:
[EVALUATION.md](EVALUATION.md). Full numbers: `benchmarks/results/`.

## Version 2: held-out run, 200 worlds per family, scored once

A first attempt hit a time limit and wrote no output. The same frozen code and seed were
then run to completion.

| Gate condition | Result |
|---|---|
| 1. Net transfer beats every baseline | **Pass.** Closest: +0.126 (0.094 to 0.159) over nearest-episode voting |
| 2. Stale answers do not increase | **Pass.** 18 against 523, of 5,400 tasks |
| 3. Unsupported answers do not increase | **Pass.** 21 against 1,105 |
| 4. Overall score on `drift` beats every baseline | **Pass.** Closest: +0.477 (0.459 to 0.494) |
| 5. Net score on the `drift` slice beats every baseline | **Fail.** -0.167 (-0.223 to -0.111) against voting that discounts old episodes |

All five outcomes matched the predictions recorded before the run.

| Right / wrong / declined | Atlas | Voting | Voting, recent first |
|---|---:|---:|---:|
| Transfer to a new repo (1,600) | 1387 / 9 / 204 | 1358 / 182 / 60 | 1355 / 210 / 35 |
| Deciding condition changed (400) | 334 / 12 / 54 | 76 / 305 / 19 | 151 / 233 / 16 |
| Rare old exception (400) | 217 / 5 / 178 | 350 / 29 / 21 | 5 / 390 / 5 |
| Outcome silently changed (1,200) | 739 / 54 / 407 | 485 / 610 / 105 | 1025 / 140 / 35 |

### Reading it

- Atlas still does not give reliably more *right* transfer answers (+0.018, -0.004 to
  +0.041). It passes by giving far fewer wrong ones.
- Change detection took silent-drift tasks from 263 to 739 right. It cost rare exceptions,
  284 to 217 right, because an early cluster of incidents can look like an old regime.
- Confidence is roughly calibrated on development data: about 76% right at a mass of 0.7
  to 0.8. Rare exceptions often fall just short of the 0.8 cutoff. Of 178 declined, 146
  came with the right lead and 30 with a wrong one.
- Leads are weaker elsewhere: 370 right and 161 wrong on `inside`, and 297 right and 305
  wrong on `outside`. An agent must check a lead before using it.
- `outside` rules remain a weakness: 355 wrong transfer answers of 1,600, with 717 right.
- Recall refits the topic each time: about 20 ms at 25 episodes, 270 ms at 400 and 1 s at
  1,600 on this machine.

## Version 1 (superseded engine, 60 worlds)

Data: `benchmarks/results/stage1/`.

### Held-out run, 60 worlds, scored once

**The gate failed.** Condition 1 needed a net transfer gain with an interval above zero
against every baseline. Against plain nearest-episode voting it was +0.050 (95% interval
−0.006 to +0.106). Conditions 2 and 3 passed.

| Rules the engine can represent | Atlas | Nearest-episode voting |
|---|---:|---:|
| Transfer to a new repo: right / wrong / declined, of 480 | 419 / 2 / 59 | 427 / 34 / 19 |
| Old success after a deciding change: right, of 120 | 110 | 27 |
| Old rare exception: right, of 120 | 77 | 106 |
| Stale answers, of 1,620 tasks | 10 | 154 |
| Unsupported answers, of 1,620 tasks | 13 | 323 |
| Share of given answers that were right | 97.6% | 64.5% |

Evidence without permission, from the future or invented: none in any system. The run
aborts on the first case.

### What this supports

- Learned conditions mostly prevent stale and unsupported answers.
- They do not produce more right answers on ordinary transfer. The gain is fewer wrong ones.
- Atlas is worse at recalling rare exceptions. It declines where voting guesses right.
- It learns slowly. At a quarter of the history it answered 189 of 480 transfer tasks
  correctly (11 wrong), against 305 (92 wrong) for voting.

### Rules the engine cannot represent

Atlas gave 118 wrong transfer answers of 480, with 246 right. It is still overconfident
there. Its net gain over voting was +0.173 (+0.096 to +0.252). The recorded prediction
was no reliable gain, so that prediction was wrong.

### Rejected on development data

- A "none of these rules fit" hypothesis. Settings that removed wrong answers outside the
  vocabulary removed a similar share of right ones, and cost accuracy inside it.
- Declining when the best rule mispredicts too much history. Same tradeoff. With roughly
  20 usable observations per topic, a misshapen rule is hard to tell from noise.

### Limits

One agent wrote the engine and the fixture. The `inside` rules match the engine's
vocabulary, which favors it. Actions and conditions arrive as clean tokens, and exactly
one action works. Silent changes with no visible condition are not covered, nor are
dense vectors, latency at scale or a real coding agent. These results have been read, so
the next gated run needs a new seed.
