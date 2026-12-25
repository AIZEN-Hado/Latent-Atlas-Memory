# The test on real text and code

`real/atlas_real.ipynb`, for Kaggle's two free T4 GPUs. The equations of `neural/model2.py` on a
frozen Qwen3-0.6B: its first 18 layers with small LoRA changes turn a passage into a key, a worth,
a gist and 16 vectors that the same frozen model can read as if they were words.

Data: Wikipedia paragraphs with questions (SQuAD 2.0), questions that join two articles (HotpotQA,
bridge questions with one answer), and Python functions found by their docstring. Test articles
and packages are not used in training. Practice sees at most 160 passages at once; the test
history grows from 1,000 to 200,000. It is told the question, the answer and one look or two,
never which passage was needed. New here: two looks are nudged along passages that name each
other's title, as without it the first look learned nothing in a small rehearsal.

Rivals, on the same history: word search (BM25), bge-small, and Qwen3-Embedding-0.6B, which has
the same size as our model and was trained by its makers for search. For two looks they search
again with the question and the passage they found. The same model reads the best 4 for everyone.

## Pass marks, written before it was run

At the longest history, "found" meaning all needed passages are among the 4 that are read:

1. Look-alikes: from 1,000 to the longest, the memory that practised on look-alikes loses at most
   half as many points as the one that did not, for one fact. This is the main claim.
2. One fact: within 3 points of bge-small or better, and within 8 of Qwen3-Embedding.
3. Two facts: at least 5 points better than bge-small, and no worse than Qwen3-Embedding.
4. Answers from the vectors alone reach 80% of the F1 of answers from the text.
5. It keeps at least 98% of needed passages and at most 20% of the junk.
6. Telling absent from present (AUC): no worse than Qwen3-Embedding.

One run, one seed. A miss is reported as a miss.
