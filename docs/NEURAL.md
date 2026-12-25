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

## First network: misses

| Sentences | Memory | Word search, perfect reader | The same with a perfect dictionary |
|---|---|---|---|
| 1,000 | 100.0 | 46.4 | 100.0 |
| 10,000 | 98.2 | 33.1 | 99.9 |
| 100,000 | 90.6 | 25.2 | 99.4 |
| 1,000,000 | 57.6 | see below | |

Marks 1 and 2 fail. Reason, measured directly: the key of a fact about A and B equals the key of
the same fact about B and A (confused 51% of the time), and a few things are nearly the same to it.
A history of 1,024 sentences almost never holds such twins, so nothing taught the difference.

## Second version, frozen before it is trained

Half of the practice histories now draw their facts from 16 to 48 things and 2 to 8 relations.
Nothing else changes: same network, same longest practice history (1,024). Two seeds, from the
start, 4,500 steps each. Same seven marks, new test seed 200. Prediction: A-B against B-A
confusion falls under 1%, and recall at 1,000,000 passes 85%.

## Second version, seed 1: better, still misses

1,000: 100.0. 10,000: 99.6. 100,000: 97.7. 1,000,000: 87.7. Mark 1 passes. Mark 2 fails by 2.3
points, and mark 6 fails (it stores 19% of the filler). The prediction about A-B against B-A
failed: still 50% confused, as such twins stayed rare in practice. Seed 2 was not trained.

## Third version, frozen before it is trained

In the look-alike histories a quarter of the facts are followed by their swapped twin, and the
price of storage goes from .05 to .2. Nothing else changes. Seed 1 goes on from the second version
for 1,500 steps; seed 3 is trained from the start for 4,500. Same seven marks, new test seed 300.
Prediction: A-B against B-A under 2%, recall at 1,000,000 of at least 93%.

## Third version: prediction failed, not tested further

After 1,500 more steps full of swapped twins, A-B and B-A are still confused 48% of the time. So
it is the design: a key was a sum over words that could all see each other. Stopped there.

## Fourth version, frozen before it is trained

The network reads each sentence left to right, as language models do. Practice and price as in
the third version. Two seeds from the start (4 and 5), 4,500 steps each. Same seven marks, new
test seed 400. Prediction: A-B against B-A under 2%, recall at 1,000,000 of at least 93%.

## Fourth version: passes all seven marks, both seeds

Recall in percent, 1,000 questions each, test seed 400. Trained on at most 1,024 sentences.

| Sentences | Seed 4 | Seed 5 | Word search, perfect reader | The same with a perfect dictionary |
|---|---|---|---|---|
| 1,000 | 99.7 | 100.0 | 45.3 | 100.0 |
| 10,000 | 100.0 | 99.8 | 31.7 | 99.6 |
| 100,000 | 99.9 | 99.7 | 24.7 | 99.7 |
| 1,000,000 | 99.2 | 99.3 | 12.7 | 97.9 |

- It keeps every fact and stores 30.0% of the sentences; 30.0% are facts.
- Corrected facts at 100,000: now 100.0 and 99.4, before 99.6 and 99.6.
- A-B against B-A: 0.18% confused, both seeds.
- A question takes about 3.5 ms at 1,000,000 on two CPU cores, with an exact scan of the store.

What made the difference, in order: the find equation (recall 13% to 83% after the same steps),
practice on dense look-alikes (5% to 97% on 1,024 sentences), counting P(kept) (stops all worths
shrinking together), and reading left to right (58% and 88% to 99% at 1,000,000).

## Limits

- An invented language: 12-word sentences, one fact each, a fixed form. Not real text or code.
- One step only: no answer needs two facts joined.
- Every question has an answer. It has not been taught to say "I do not know".
- The store grows with what is kept. Only the working size is fixed; no fixed size can hold
  unlimited exact facts.
- Facts corrected more than 16 times are few in the test (6 to 14 questions) and do worse, 50 to
  80%. Merging of memories is not built yet.
- When questions reuse the words of the facts, plain word search does as well: 99.8 against 99.6
  at 100,000. The gain is in meaning, corrections and living inside the network, not in lookup.
- Mark 7 is weak evidence: the fixed-size store was not trained for that job.
- Word search fails here mainly because questions use other words. An embedding search was not
  compared; this network is in effect a trained one, joined to its writer and reader.
- Stored keys and values with nearest-neighbour lookup is known from Memorizing Transformers
  (2022). Learning to find from answers alone is known from REALM and RAG (2020).

# Joining facts, "I do not know" and merging

`neural/world2.py`, `model2.py`, `train2.py`, `merge.py`, `long2.py`. Some facts now point at
others, and some questions need two facts or have no answer. The network gets final answers and
how many reads a question takes, never which facts were needed.

What did not work first, on the way: with nothing else said, it guessed the second fact from its
own half of the question and never used the first (it found the first in 0.7% of cases). That
passes for skill in short histories. Decoys, a first question of its own that starts out vague,
and turning what was found back into words fixed it (90% after 400 steps).

## Pass marks, written before any history over 1,024 sentences was run

Trained on at most 1,024 sentences, from the weights of the fourth version. Two seeds. Test seed
500; 2,000 questions, 800 of them joining two facts; sizes 1,000 to 1,000,000. Each seed must pass.

1. One fact, answer exists: at least 95% at 1,000,000.
2. Two facts, answer exists: at least 90% at 100,000 and 85% at 1,000,000.
3. No answer exists: it says so in at least 90% at 1,000,000, and says so wrongly in at most 5%.
4. It keeps at least 99% of facts and at most 1% of the rest.
5. Merging: facts corrected more than 16 times, at least 90% at 100,000 (`--often`).
6. Merging costs at most 1 point on marks 1 and 2, and searches at least 15% fewer memories.

## Result: both networks pass all six marks

Percent right, test seed 500, 2,000 questions a size, after merging. Trained on at most 1,024
sentences. Search has a perfect dictionary and a perfect reader and gets one look (300 questions).

| Sentences | One fact | Two facts | No answer | Search, one fact | Search, two facts |
|---|---|---|---|---|---|
| 1,000 | 100.0 / 100.0 | 96.9 / 100.0 | 100.0 / 100.0 | 100.0 | 99.3 |
| 10,000 | 100.0 / 99.7 | 100.0 / 99.4 | 100.0 / 99.7 | 100.0 | 70.7 |
| 100,000 | 100.0 / 99.7 | 99.2 / 100.0 | 99.2 / 99.7 | 99.7 | 16.7 |
| 1,000,000 | 99.5 / 99.9 | 99.3 / 99.6 | 96.1 / 98.3 | 93.3 | 3.0 |

- It wrongly says "unknown" for at most 0.1% of single questions at any size.
- Every fact is kept and nothing else. Merging leaves 73% of the memories to be searched (45% when
  facts change often) and finds 183,941 and 182,496 groups where there are 179,878.
- Facts corrected more than 16 times, 192 questions over five histories: 17.2 / 20.3 before
  merging, 100.0 / 100.0 after. (The frozen mark used the first history, 30 questions.)
- Merging takes about four minutes at 300,000 memories, comparing all pairs on two CPU cores.

## What is not shown

- The language is still invented and simple. No real text, no code, no open model yet.
- Two facts, never three. It is told how many reads a question takes while learning.
- Search could also look twice. A search agent that reads, thinks and searches again was not
  compared, and is the fair rival for joined questions.
- "Search" here fails on size only for joined questions; for one fact it stays above 93%.
- The question types were chosen to exercise what was built.

## Related work found on 25 December 2026

Not read in full. Memorilla (arXiv 2610.21375): a trained module attends over a growing store of
vectors for a frozen language model. ElasticMem (2605.30690): stored keys and latent contents, with
learned retrieval. MemReasoner (2503.07903): two-step questions and longer contexts, trained end to
end. G-MemLLM (2602.00015): gated latent slots of fixed number. So memory as vectors, learned
retrieval and two steps are not new. Candidates for what is: practice on look-alikes so that short
training carries to histories 1,000 times longer, counting P(kept), and merging without labels by
two causes. Each needs a proper literature check and a test on real text.

## The fair rival: search that looks twice (`neural/rival.py`)

Joined questions, percent right, 300 a size, test seed 500. The agent splits the question and reads
perfectly. Added after the frozen test, so not one of its marks.

| Sentences | Our memory | Two looks, plain words | Two looks, perfect dictionary |
|---|---|---|---|
| 1,000 | 96.9 / 100.0 | 48.3 | 100.0 |
| 10,000 | 100.0 / 99.4 | 19.3 | 100.0 |
| 100,000 | 99.2 / 100.0 | 11.0 | 100.0 |
| 1,000,000 | 99.3 / 99.6 | 6.3 | 99.3 |

So the network ties with an ideal search agent that is handed the meaning of every word, and
beats one that is not. What it adds is learning those meanings, and what to look for next, from
answers alone. The 3.0 for search with one look overstated the lead. On real text the rival to beat
is a language model searching with good embeddings.
