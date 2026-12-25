# Memory inside the network

A small network (`neural/model.py`) reads one 12-word sentence at a time and never sees two at
once. It turns each into a key, a value and a worth, stores what is worth keeping, and answers a
question from the 16 best matches. Its working size never changes. Facts are random, so they
cannot be in the weights; questions use other words than the fact did; facts get corrected.

## Pass marks, written before any history over 4,096 sentences was run

Trained on at most 1,024 sentences. Tested on 1,000, 10,000, 100,000 and 1,000,000 new ones,
1,000 questions each, with test seeds not used before. Same training code for two seeds; each
must pass.

1. Recall at 1,000,000 sentences is at least 85%.
2. It loses at most 10 points from 1,000 to 1,000,000.
3. At 1,000,000 it beats plain word search, which gets a perfect reader, by at least 10 points.
4. At 1,000,000 it is within 10 points of word search with a perfect dictionary and a perfect reader.
5. At 100,000, corrected facts: at least 80% for "now" and 75% for "before".
6. It keeps at least 99% of facts and stores at most 1.2 times as many sentences as there are facts.
7. A store of fixed size, the same keys and values in one matrix, falls at least 30 points behind
   at 10,000.

Amended before any history over 4,096 sentences was run: the first training let the network
shrink the worth of every memory together, as only ratios counted. `find` in `neural/model.py`
now includes the probability that the memory was kept. The first network goes on from its last
state for 1,000 steps with this change; the second is trained with it from the start.
