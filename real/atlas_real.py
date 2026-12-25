"""Memory for an open language model, on real text and code. Made for Kaggle's two free T4s.

    prep                      download and build the data
    train look|random         train one memory; `look` practises on look-alikes, `random` does not
    find NAME                 store the long history and find; NAME: look random bm25 bge qwen
    report                    read answers, score everything, write results.json

A passage goes through the first layers of a frozen model (with small LoRA changes) and becomes a
key, a worth, a gist and 16 slots: vectors the frozen model can read as if they were words. The
equations are those of neural/model2.py. Training sees at most 160 passages at once. It is told
the question, the answer, and whether it takes one look or two; never which passage was needed.
"""
import ast
import glob
import hashlib
import json
import math
import os
import pickle
import random
import re
import string
import subprocess
import sys
import sysconfig
import time

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

FAKE = os.environ.get("ATLAS_FAKE") == "1"            # tiny random models, for testing the code
QUICK = os.environ.get("ATLAS_QUICK") == "1"          # real models, a few steps: the smoke test
WORK = os.environ.get("ATLAS_WORK", "/kaggle/working")
HOURS = float(os.environ.get("ATLAS_HOURS", "4"))
LM, EMB, BGE = "Qwen/Qwen3-0.6B", "Qwen/Qwen3-Embedding-0.6B", "BAAI/bge-small-en-v1.5"
DEV = "cuda" if torch.cuda.is_available() else "cpu"
LAYERS, H, KEY, SLOTS, RANK = (2, 32, 16, 4, 4) if FAKE else (18, 512, 256, 16, 16)
P_LEN, Q_LEN = (48, 24) if FAKE else (192, 64)
BATCH = 24 if FAKE else int(os.environ.get("ATLAS_BATCH", "160"))
SIZES = (60, 200) if FAKE else (1000, 3000) if QUICK else (1000, 10_000, 50_000, 200_000)
TESTS = dict(squad=12, joined=8, code=6, absent=6) if FAKE or QUICK else dict(squad=300, joined=300, code=200, absent=200)
TOP = 4


def path(name):
    os.makedirs(WORK, exist_ok=True)
    return os.path.join(WORK, name)


def say(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ---------------------------------------------------------------- data

def norm_text(s):
    s = "".join(c if c not in string.punctuation else " " for c in s.lower())
    return " ".join(w for w in s.split() if w not in ("a", "an", "the"))


def functions():
    """Functions with a docstring from the Python code installed here: (package, module, source
    without the docstring, name, first sentence of the docstring)."""
    out, seen = [], set()
    roots = {sysconfig.get_paths()["stdlib"], sysconfig.get_paths()["purelib"]}
    files = sorted({f for r in roots for f in glob.glob(r + "/**/*.py", recursive=True)})
    random.Random(0).shuffle(files)
    limit, began = 400 if FAKE or QUICK else 60_000, time.time()
    for f in files:
        if len(out) >= limit or time.time() - began > 600:
            break
        if re.search(r"/tests?/|test_|/_vendor/|/idlelib/", f):
            continue
        try:
            text = open(f, encoding="utf8").read()
            if len(text) > 300_000:
                continue
            tree, lines = ast.parse(text), text.splitlines()
        except (SyntaxError, ValueError, OSError, RecursionError):
            continue
        short = re.sub(r"^.*?(site-packages/|dist-packages/|/python3[^/]*/)", "", f)
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or node.name.startswith("__"):
                continue
            doc = ast.get_docstring(node)
            if not doc or len(node.body) < 2:
                continue
            first = re.split(r"(?<=[.!?])\s|\n\s*\n", " ".join(doc.split("\n\n")[0].split()))[0]
            size = node.end_lineno - node.lineno
            if not 6 <= len(first.split()) <= 40 or not 4 <= size <= 60 or node.name.lower() in first.lower():
                continue
            body = lines[node.lineno - 1:node.body[0].lineno - 1] + lines[node.body[1].lineno - 1:node.end_lineno]
            source = "\n".join(body)
            mark = hashlib.md5(re.sub(r"\s+", "", source).encode()).digest()
            if mark not in seen:
                seen.add(mark)
                out.append((short.split("/")[0], short, f"# {short}\n{source}", node.name, first))
    return out


def junk():
    """Real output that nobody will ask about."""
    out = []
    for cmd in ("pip list", "ls -lR /usr/lib/python3* | head -20000", "df -h",
                "ls -lR /etc | head -5000", "cat /proc/cpuinfo", "cat /proc/meminfo"):
        text = subprocess.run(cmd, shell=True, capture_output=True, text=True, errors="replace").stdout
        lines = text.splitlines()
        out += ["\n".join(lines[i:i + 8]) for i in range(0, len(lines), 8)]
    return [x for x in out if x.strip()]


def load(kind):
    if FAKE:
        r, names = random.Random(7), [f"zor{i}" for i in range(6000)]
        rows = []
        if kind == "squad":
            for part, at in (("train", 0), ("validation", 1500)):      # other names in the test
                rows.append([dict(title=f"{part}{t}", context=f"Topic {t} item {names[at + i]} lives in {names[5999 - at - i]} town.",
                                  question=f"Where does {names[at + i]} live?", answers=dict(text=[names[5999 - at - i]]))
                             for t in range(100) for i in range(t * 8, t * 8 + 8)][:800 if at == 0 else 200])
            return rows
        for part in range(2):                               # fresh pairs, too many to learn by heart
            some = [r.sample(range(300) if part == 0 else range(300, 600), 9) for _ in range(12_000 if part == 0 else 60)]
            rows.append([dict(question=f"Who made the thing of {names[x[0]]}?", answer=names[x[2]], type="bridge",
                              supporting_facts=dict(title=[names[x[0]], names[x[1]]]),
                              context=dict(title=[names[x[0]], names[x[1]], names[x[3]], names[x[5]], names[x[7]]],
                                           sentences=[[f"{names[x[0]]} owns {names[x[1]]}."], [f"{names[x[1]]} was made by {names[x[2]]}."],
                                                      [f"{names[x[3]]} owns {names[x[4]]}."], [f"{names[x[5]]} was made by {names[x[6]]}."],
                                                      [f"{names[x[7]]} was made by {names[x[8]]}."]])) for i, x in enumerate(some)])
        return rows
    from datasets import load_dataset
    name = ("rajpurkar/squad_v2",) if kind == "squad" else ("hotpotqa/hotpot_qa", "distractor")
    try:
        d = load_dataset(*name)
    except Exception as e:                                  # some versions refuse the original files
        say("loading the converted copy instead:", type(e).__name__)
        at = f"hf://datasets/{name[0]}@refs%2Fconvert%2Fparquet/{(name + ('squad_v2',))[1]}"
        d = load_dataset("parquet", data_files={k: f"{at}/{k}/*.parquet" for k in ("train", "validation")})
    if QUICK:
        d = {k: v.select(range(min(len(v), 3000))) for k, v in d.items()}
    return [d["train"], d["validation"]]


def prep():
    if os.path.exists(path("data.pkl")):
        return say("data is ready")
    text, group, index = [], [], {}

    def add(t, g):
        t = t.strip()
        if t not in index:
            index[t] = len(text)
            text.append(t)
            group.append(g)
        return index[t]
    data = dict(train=dict(squad=[], joined=[], code=[]), test=dict(squad=[], joined=[], code=[]))
    for part, rows in zip(("train", "test"), load("squad")):
        for r in rows:
            i = add(r["title"].replace("_", " ") + ". " + r["context"], ("squad", part, r["title"]))
            if r["answers"]["text"]:
                data[part]["squad"].append(dict(q=r["question"].strip(), a=sorted(set(r["answers"]["text"])), gold=[i]))
    for part, rows in zip(("train", "test"), load("joined")):
        for n, r in enumerate(rows):
            if n >= 40_000:
                break
            titles, sents = r["context"]["title"], r["context"]["sentences"]
            ids = [add(t + ". " + "".join(s), ("joined", part, t)) for t, s in zip(titles, sents)]
            gold = [ids[titles.index(t)] for t in dict.fromkeys(r["supporting_facts"]["title"]) if t in titles]
            a = r["answer"]
            if r["type"] != "bridge" or a.lower() in ("yes", "no") or len(gold) != 2:
                continue
            has = [f" {norm_text(a)} " in f" {norm_text(text[g])} " for g in gold]
            if sum(has) != 1:                                # exactly one of the two holds the answer
                continue
            if part == "test" and any(group[g][1] == "train" for g in gold):
                continue                                     # seen in practice
            data[part]["joined"].append(dict(q=r["question"].strip(), a=[a], gold=[gold[has.index(False)], gold[has.index(True)]], near=ids))
    for package, module, source, name, first in functions():
        part = "test" if hashlib.md5(package.encode()).digest()[0] % 5 == 0 else "train"
        i = add(source, ("code", part, module))
        data[part]["code"].append(dict(q=f"What is the name of the function that does this: {first}", a=[name], gold=[i], code=True))
    waste = [add(j, ("junk", "train" if n % 2 else "test", "")) for n, j in enumerate(junk()[:6000])]
    data.update(text=text, group=group, junk=waste)
    pickle.dump(data, open(path("data.pkl"), "wb"))
    say("passages", len(text), {p: {k: len(v) for k, v in data[p].items()} for p in ("train", "test")}, "junk", len(waste))


# ---------------------------------------------------------------- models

def tokenizer(name):
    if FAKE:
        from tokenizers import Tokenizer, models, pre_tokenizers, trainers
        from transformers import PreTrainedTokenizerFast
        t = Tokenizer(models.WordLevel(unk_token="<unk>"))
        t.pre_tokenizer = pre_tokenizers.Whitespace()
        t.train_from_iterator(pickle.load(open(path("data.pkl"), "rb"))["text"], trainers.WordLevelTrainer(
            vocab_size=20000, special_tokens=["<pad>", "<unk>", "<eos>"]))
        return PreTrainedTokenizerFast(tokenizer_object=t, pad_token="<pad>", unk_token="<unk>", eos_token="<eos>")
    from transformers import AutoTokenizer
    t = AutoTokenizer.from_pretrained(name)
    if t.pad_token is None:
        t.pad_token = t.eos_token
    return t


def lm(name, layers=None, head=False):
    from transformers import AutoModel, AutoModelForCausalLM
    cls = AutoModelForCausalLM if head else AutoModel
    if FAKE:
        from transformers import Qwen3Config
        torch.manual_seed(0)
        m = cls.from_config(Qwen3Config(vocab_size=20001, hidden_size=64, intermediate_size=96, num_hidden_layers=layers or 3,
                                        num_attention_heads=4, num_key_value_heads=2, head_dim=16))
    else:
        m = cls.from_pretrained(name)
        if layers:                                          # cut here, as options for it differ by version
            m.layers = m.layers[:layers]
            m.config.num_hidden_layers = layers
        m = m.half() if DEV == "cuda" else m.float()
    for p in m.parameters():
        p.requires_grad_(False)
    return m.to(DEV).eval()


def auto():
    return torch.autocast("cuda", dtype=torch.float16, enabled=DEV == "cuda")


class Lora(nn.Module):
    def __init__(self, base):
        super().__init__()
        self.base = base
        self.a = nn.Parameter(torch.randn(base.in_features, RANK) / math.sqrt(RANK) * .1)
        self.b = nn.Parameter(torch.zeros(RANK, base.out_features))

    def forward(self, x):
        return self.base(x) + ((x @ self.a.to(x.dtype)) @ self.b.to(x.dtype)) * 2


def unit(x):
    return F.normalize(x, dim=-1)


class Memory(nn.Module):
    def __init__(self):
        super().__init__()
        self.enc = lm(LM, LAYERS)
        for layer in self.enc.layers:
            for name in ("q_proj", "v_proj"):
                setattr(layer.self_attn, name, Lora(getattr(layer.self_attn, name)))
        d = self.enc.config.hidden_size
        self.inn = nn.Linear(d, H)
        self.mix = nn.TransformerEncoder(nn.TransformerEncoderLayer(H, 8, 2 * H, 0., "gelu", batch_first=True, norm_first=True),
                                         2, enable_nested_tensor=False)
        self.ask = nn.Parameter(torch.randn(4 + SLOTS, H) * .2)
        self.pool = nn.MultiheadAttention(H, 8, batch_first=True)
        self.key, self.start, self.want = nn.Linear(4 * H, KEY), nn.Linear(4 * H, KEY), nn.Linear(4 * H, H)
        self.worth, self.slot = nn.Linear(4 * H, 1), nn.Sequential(nn.LayerNorm(H), nn.Linear(H, d))
        self.f0, self.f1 = nn.Linear(2 * H + 2 * KEY, KEY), nn.Sequential(nn.Linear(2 * H + 2 * KEY, 2 * H), nn.GELU(), nn.Linear(2 * H, KEY))
        self.beta, self.beta1 = nn.Parameter(torch.tensor(math.log(20.))), nn.Parameter(torch.tensor(math.log(10.)))
        self.null, self.null1 = nn.Parameter(torch.tensor(.3)), nn.Parameter(torch.tensor(0.))
        nn.init.constant_(self.worth.bias, 2.)
        nn.init.normal_(self.f1[2].weight, std=.002)
        self.size = float(self.enc.embed_tokens.weight.float().std())            # how large word vectors are

    def forward(self, ids, mask, slots=False):
        with auto():
            h = self.enc(input_ids=ids, attention_mask=mask, use_cache=False).last_hidden_state
        h = self.mix(self.inn(h.float()), src_key_padding_mask=mask == 0)
        n = 4 + SLOTS if slots else 4
        got, _ = self.pool(self.ask[:n].expand(len(ids), -1, -1), h, h, key_padding_mask=mask == 0, need_weights=False)
        x = got[:, :4].flatten(1)
        out = dict(key=unit(self.key(x)), start=unit(self.start(x)), want=self.want(x), worth=self.worth(x)[:, 0])
        if slots:
            out["slots"] = self.slot(got[:, 4:] + self.ask[4:]) * self.size
        return out

    def follow(self, q, p):
        """The next question, from the first one and the memory it found."""
        x = torch.cat([F.layer_norm(q["want"], (H,)), F.layer_norm(p["want"], (H,)), q["start"] * 8, p["key"] * 8], -1)
        return unit(self.f0(x) + self.f1(x))

    def mine(self):
        return {k: v for k, v in self.state_dict().items() if not k.startswith("enc.") or k.endswith((".a", ".b"))}


def pad(rows, value, left=False):
    n = max(map(len, rows))
    ids = torch.full((len(rows), n), value, dtype=torch.long)
    mask = torch.zeros(len(rows), n, dtype=torch.long)
    for i, r in enumerate(rows):
        at = slice(n - len(r), n) if left else slice(0, len(r))
        ids[i, at], mask[i, at] = torch.tensor(r), 1
    return ids.to(DEV), mask.to(DEV)


# ---------------------------------------------------------------- training

class Histories:
    """Short practice histories of BATCH passages and questions about them."""

    def __init__(self, data, look, seed):
        self.d, self.look, self.r = data, look, random.Random(seed)
        self.by, self.of = {}, {}
        for i, g in enumerate(data["group"]):
            if g[0] in ("squad", "code") and g[1] == "train":
                self.by.setdefault(g[0], {}).setdefault(g[2], []).append(i)
        for kind in ("squad", "code"):
            for q in data["train"][kind]:
                self.of.setdefault(q["gold"][0], []).append(q)
        self.words = {}

    def norm(self, i):
        if i not in self.words:
            self.words[i] = f" {norm_text(self.d['text'][i])} "
        return self.words[i]

    def holds(self, q, i):
        if q.get("code"):
            return f"def {q['a'][0]}(" in self.d["text"][i]
        return any(f" {norm_text(a)} " in self.norm(i) for a in q["a"] if norm_text(a))

    def passages(self, kind, n):
        groups, out = self.by[kind], []
        names = list(groups)
        if self.look:                                        # a few articles or modules, whole
            while len(out) < n and names:
                g = groups[names.pop(self.r.randrange(len(names)))]
                out += self.r.sample(g, min(len(g), n // 4))
        else:                                                # each from somewhere else
            for g in self.r.sample(names, min(n, len(names))):
                out.append(self.r.choice(groups[g]))
            everything = [i for g in groups.values() for i in g] if len(out) < n else []
            out += self.r.sample(everything, min(n - len(out), len(everything)))
        return out[:n]

    def next(self):
        kind = self.r.choices(("squad", "joined", "code"), (.4, .4, .2))[0]
        n = BATCH - BATCH // 10
        if kind == "joined":
            pool, ids, qs = self.d["train"]["joined"], [], []
            while len(ids) < n - 9:
                q = self.r.choice(pool)
                if len(qs) < 48:
                    qs.append(q)
                ids += q["near"] if self.look else q["gold"]
        else:
            ids = self.passages(kind, n)
            qs = [self.r.choice(self.of[i]) for i in ids if i in self.of]
            self.r.shuffle(qs)
            qs = qs[:64]
            gone = [q for q in self.r.sample(self.d["train"][kind], min(6, len(self.d["train"][kind]))) if q["gold"][0] not in ids]
            qs = qs + gone                                   # their passage is not here: "unknown"
        ids = list(dict.fromkeys(ids))[:BATCH - 4]
        ids += self.r.sample(self.d["junk"], min(BATCH - len(ids), BATCH // 10, len(self.d["junk"])))
        self.r.shuffle(ids)
        holds = np.array([[self.holds(q, i) for i in ids] for q in qs])
        links = None
        if kind == "joined":
            names = [f" {norm_text(self.d['group'][i][2])} " if self.d["group"][i][0] == "joined" else None for i in ids]
            says = np.array([[t is not None and len(t) > 3 and t in self.norm(i) for t in names] for i in ids])
            links = says | says.T
            np.fill_diagonal(links, False)
        return kind, ids, qs, holds, links


def find_loss(m, p, q, holds, two, links=None):
    """Equations of neural/model2.py. holds [Q, N]: does the passage contain the answer?
    links [N, N]: does either passage name the title of the other? Two looks are likelier to go
    along a link. It is read off the texts; which passages a question needs is never told."""
    kept, beta, n = F.logsigmoid(p["worth"]), m.beta.exp(), len(p["key"])
    no = torch.where(holds, 0., -30.)
    known = holds.any(1)
    empty = (beta * m.null).expand(len(holds), 1)
    if not two:
        s = beta * q["key"] @ p["key"].T + kept
        c = torch.cat([s, empty], 1).log_softmax(1)
        good = torch.where(known, (c[:, :n] + no + kept).logsumexp(1), c[:, n])
        # The first of two looks must be a sound search by itself. Left alone it can point anywhere
        # while the second look guesses, which works in short histories only.
        b1 = m.beta1.exp()
        c = torch.cat([b1 * q["start"] @ p["key"].T + kept, (b1 * m.null1).expand(len(holds), 1)], 1).log_softmax(1)
        also = torch.where(known, (c[:, :n] + no + kept).logsumexp(1), c[:, n])
        return -good.mean() - .5 * also.mean(), s
    b1 = m.beta1.exp()
    s1 = b1 * q["start"] @ p["key"].T + kept
    top, i = s1.topk(min(32, n), 1)
    c = torch.cat([top, (b1 * m.null1).expand(len(top), 1)], 1).log_softmax(1)
    q2 = m.follow({k: v[:, None].expand(-1, i.shape[1], -1) for k, v in q.items() if k in ("want", "start")},
                  dict(want=p["want"][i], key=p["key"][i]))
    s2 = beta * q2 @ p["key"].T + kept
    s2 = s2.scatter(2, i[..., None], -1e4)                    # a second look must bring something new
    t = torch.cat([s2, empty[:, None].expand(-1, i.shape[1], 1)], -1).log_softmax(-1)
    yes = (c[:, :-1] + (t[..., :n] + (no + kept)[:, None] + torch.where(links[i], 0., -4.)).logsumexp(-1)).logsumexp(1)
    nothing = torch.logaddexp(c[:, -1], (c[:, :-1] + t[..., n]).logsumexp(1))
    last = s2[torch.arange(len(i)), c[:, :-1].argmax(1)].clone()
    first = i[torch.arange(len(i)), c[:, :-1].argmax(1)]
    last[torch.arange(len(i)), first] = last.max(1).values.detach() + 1       # the first one is read too
    return -torch.where(known, yes, nothing).mean(), last


class Reader:
    """The frozen model. It reads slots as if they were words, or the passages themselves."""

    def __init__(self):
        self.m, self.t = lm(LM, head=True), tokenizer(LM)
        self.words = self.m.get_input_embeddings()
        self.eos = self.t.eos_token_id
        enc = lambda s: self.t(s, add_special_tokens=False)["input_ids"] or [self.eos]
        self.enc, self.before = enc, enc("Memories:")

    def parts(self, slots, tails):
        """slots [Q, S, D] and token lists that follow them -> input vectors and masks, left aligned."""
        ids, mask = pad(tails, self.eos)
        head = self.words(torch.tensor(self.before, device=DEV)).float().expand(len(slots), -1, -1)
        x = torch.cat([head, slots, self.words(ids).float()], 1)
        one = torch.ones(len(slots), head.shape[1] + slots.shape[1], dtype=torch.long, device=DEV)
        return x, torch.cat([one, mask], 1), ids, one.shape[1]

    def loss(self, slots, prompts, targets):
        """-log P(target | slots, prompt)"""
        tails = [a + b for a, b in zip(prompts, targets)]
        x, mask, ids, at = self.parts(slots, tails)
        with auto():
            out = self.m.model(inputs_embeds=x, attention_mask=mask, use_cache=False).last_hidden_state[:, at - 1:-1]
            want = torch.zeros_like(ids, dtype=torch.bool)
            for i, (a, b) in enumerate(zip(prompts, targets)):
                want[i, len(a):len(a) + len(b)] = True
            logit = self.m.lm_head(out[want])
        return F.cross_entropy(logit.float(), ids[want])

    def prompt(self, q):
        return self.enc(f"\nQuestion: {q}\nShort answer:")

    @torch.no_grad()
    def from_slots(self, slots, questions, new=16):
        out = []
        for a in range(0, len(questions), 32):
            prompts = [self.prompt(q) for q in questions[a:a + 32]]
            ids, mask = pad(prompts, self.eos, left=True)     # slots first, so padding sits between
            s = slots[a:a + 32]
            head = self.words(torch.tensor(self.before, device=DEV)).float().expand(len(s), -1, -1)
            x = torch.cat([head, s.float(), self.words(ids).float()], 1)
            m = torch.cat([torch.ones(len(s), head.shape[1] + s.shape[1], dtype=torch.long, device=DEV), mask], 1)
            out += self.write(x.to(self.words.weight.dtype), m, new)
        return out

    def write(self, x, m, new):
        """Greedy words, one at a time (no version-dependent generate options)."""
        at = m.cumsum(1).sub(1).clamp(min=0)
        with auto():
            r = self.m(inputs_embeds=x, attention_mask=m, position_ids=at, use_cache=True)
        said, done = [], torch.zeros(len(x), dtype=torch.bool, device=DEV)
        stop = {self.eos, *(self.t.convert_tokens_to_ids(w) for w in ("<|im_end|>", "<|endoftext|>") if not FAKE)}
        for _ in range(new):
            w = r.logits[:, -1].argmax(-1)
            for s in stop:
                done |= w == s
            said.append(torch.where(done, self.eos, w))
            if done.all():
                break
            m = torch.cat([m, torch.ones_like(m[:, :1])], 1)
            with auto():
                r = self.m(input_ids=w[:, None], attention_mask=m, position_ids=m.sum(1, keepdim=True) - 1,
                           past_key_values=r.past_key_values, use_cache=True)
        return [self.t.decode(s, skip_special_tokens=True).split("\n")[0].strip() for s in torch.stack(said, 1).tolist()]

    @torch.no_grad()
    def from_text(self, passages, questions, new=16):
        out = []
        for a in range(0, len(questions), 16):
            rows = []
            for ps, q in zip(passages[a:a + 16], questions[a:a + 16]):
                text = "\n\n".join(f"[{i + 1}] {p}" for i, p in enumerate(ps))
                text = f"{text}\n\nAnswer the question from the passages above, in a few words and nothing else. " \
                       f"If they do not hold the answer, say unknown.\nQuestion: {q}"
                if not FAKE:
                    text = f"<|im_start|>user\n{text}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
                rows.append(self.enc(text)[-(200 if FAKE else 1400):])
            ids, mask = pad(rows, self.eos, left=True)
            out += self.write(self.words(ids), mask, new)
        return out


def train(variant):
    data, tok = pickle.load(open(path("data.pkl"), "rb")), tokenizer(LM)
    torch.manual_seed(0)
    m, reader = Memory(), Reader()
    if DEV == "cuda":
        m.enc.gradient_checkpointing_enable(gradient_checkpointing_kwargs=dict(use_reentrant=False))
        m.enc.train()                                       # only so that checkpointing is on; no dropout
    mine = [p for p in m.parameters() if p.requires_grad]
    say(variant, "trainable", sum(p.numel() for p in mine))
    opt = torch.optim.AdamW(mine, 3e-4, weight_decay=.01)
    scaler = torch.amp.GradScaler("cuda", enabled=DEV == "cuda")
    budget = float(os.environ.get("ATLAS_SECONDS", "60")) if FAKE else 150. if QUICK else HOURS * 3600
    used, step, logs = 0., 0, []
    old = [path(f"{variant}.pt")] + glob.glob(f"/kaggle/input/**/{variant}.pt", recursive=True)
    for f in old:
        if os.path.exists(f) and not QUICK:
            c = torch.load(f, map_location=DEV, weights_only=False)
            m.load_state_dict(c["m"], strict=False)
            opt.load_state_dict(c["opt"])
            scaler.load_state_dict(c["scaler"])
            used, step = c["used"], c["step"]
            say(variant, "goes on from", f, "after", round(used / 60), "minutes")
            break
    h = Histories(data, variant == "look", seed=1000 + step)
    r = random.Random(step)
    ids_of = lambda texts, n: [x[:n] or [reader.eos] for x in tok(texts, add_special_tokens=False)["input_ids"]]

    def save():
        torch.save(dict(m=m.mine(), opt=opt.state_dict(), scaler=scaler.state_dict(), used=used, step=step), path(f"{variant}.tmp"))
        os.replace(path(f"{variant}.tmp"), path(f"{variant}.pt"))
    began, saved, most = time.time(), time.time(), int(os.environ.get("ATLAS_STEPS", "25")) if FAKE else 10 ** 9
    while used + time.time() - began < budget and step < most:
        part = (used + time.time() - began) / budget
        for g in opt.param_groups:
            g["lr"] = 3e-4 * min(1, (step + 1) / 200) * (.02 + .98 * .5 * (1 + math.cos(math.pi * min(1, part))))
        kind, ids, qs, holds, links = h.next()
        two = kind == "joined"
        p = m(*pad(ids_of([data["text"][i] for i in ids], P_LEN), reader.eos), slots=True)
        q = m(*pad(ids_of(["Question: " + x["q"] for x in qs], Q_LEN), reader.eos))
        yes = torch.tensor(holds, device=DEV)
        find, s = find_loss(m, p, q, yes, two, torch.tensor(links, device=DEV) if two else None)
        # read: a few questions, from the slots of what was found
        few = r.sample(range(len(qs)), min(len(qs), 4 if FAKE else 20))
        best = s[few].topk(TOP, 1).indices.clone()
        for row, j in enumerate(few):                       # early on, make sure the answer is there
            if holds[j].any() and r.random() > part * 1.5 and not yes[j, best[row]].any():
                best[row, r.randrange(TOP)] = int(r.choice(np.flatnonzero(holds[j]).tolist()))
        goal = [reader.enc(" " + (r.choice(qs[j]["a"]) if yes[j, best[row]].any() else "unknown"))[:16] + [reader.eos]
                for row, j in enumerate(few)]
        read = reader.loss(p["slots"][best].flatten(1, 2), [reader.prompt(qs[j]["q"]) for j in few], goal)
        # retell: a memory should be able to say its own passage again
        some = r.sample(range(len(ids)), 2 if FAKE else 8)
        retell = reader.loss(p["slots"][some], [reader.enc("\nPassage:")] * len(some),
                             ids_of([data["text"][ids[j]] for j in some], 20 if FAKE else 64))
        worth = p["worth"].sigmoid()
        loss = find + .5 * read + .3 * retell + .5 * worth.mean()
        opt.zero_grad(set_to_none=True)
        scaler.scale(loss).backward()
        scaler.unscale_(opt)
        nn.utils.clip_grad_norm_(mine, 1.)
        scaler.step(opt)
        scaler.update()
        step += 1
        trash = torch.tensor([data["group"][i][0] == "junk" for i in ids], device=DEV)
        known = yes.any(1)
        hit = yes.gather(1, s.argsort(1, descending=True)[:, :2 if two else 1]).any(1)
        logs.append(dict(kind=kind, find=float(find), hit=float(hit[known].float().mean()) if known.any() else None, read=float(read),
                         retell=float(retell), keep=float(worth[~trash].mean()), keep_junk=float(worth[trash].mean()) if trash.any() else None))
        if step % (5 if FAKE or QUICK else 50) == 0:
            mean = lambda k, w=None: round(float(np.mean([x[k] for x in logs[-150:] if x[k] is not None and w in (None, x["kind"])] or [0])), 3)
            if DEV == "cuda":
                logs[-1]["memory"] = torch.cuda.max_memory_allocated() / 2 ** 30
            line = dict(step=step, minutes=round((used + time.time() - began) / 60, 1), **{f"hit_{w}": mean("hit", w) for w in ("squad", "joined", "code")},
                        **{k: mean(k) for k in ("find", "read", "retell", "keep", "keep_junk")},
                        **({"gigabytes": round(logs[-1]["memory"], 1)} if DEV == "cuda" else {}), beta=round(float(m.beta.exp()), 1), null=round(float(m.null), 3))
            if not math.isfinite(line["find"] + line["read"] + line["retell"]):
                raise SystemExit("training broke down: the loss is not a number")
            say(variant, json.dumps(line))
            open(path(f"{variant}_log.jsonl"), "a").write(json.dumps(line) + "\n")
        if time.time() - saved > 600:
            now = time.time()
            used, began = used + now - began, now
            save()
            saved = now
    used += time.time() - began
    save()
    say(variant, "done after", step, "steps")


# ---------------------------------------------------------------- the long history

def history(data):
    """Questions about held-out articles, films and packages, and one growing history. The first
    SIZES[0] passages hold everything the questions need; the rest is other real text and code."""
    r = random.Random(500)
    tests = []
    titles = sorted({data["group"][q["gold"][0]][2] for q in data["test"]["squad"]})
    r.shuffle(titles)
    away = set(titles[:max(1, len(titles) // 5)])           # articles that never enter the history
    is_away = lambda q: data["group"][q["gold"][0]][2] in away
    for kind in ("squad", "joined", "code"):
        pool = [q for q in data["test"][kind] if kind != "squad" or not is_away(q)]
        tests += [dict(q, kind=kind) for q in r.sample(pool, min(TESTS[kind], len(pool)))]
    pool = [q for q in data["test"]["squad"] if is_away(q)]
    tests += [dict(q, kind="absent", gold=[]) for q in r.sample(pool, min(TESTS["absent"], len(pool)))]
    need = list(dict.fromkeys(g for q in tests for g in q["gold"]))
    have = set(need)
    rest = [i for i, g in enumerate(data["group"]) if i not in have and not (g[0] == "squad" and g[2] in away)]
    near = [i for i in rest if data["group"][i][1] == "test"]
    r.shuffle(near)
    r.shuffle(rest)
    line = list(dict.fromkeys(need + rest))[:max(SIZES)]
    first = line[:max(SIZES[0], len(need))]
    r.shuffle(first)
    return tests, first + line[len(first):]


def second_text(data, tests, best):
    return [q["q"] + " " + data["text"][b] if q["kind"] == "joined" else q["q"] for q, b in zip(tests, best)]


def pack(first, then, two):
    """What gets read: for two looks the best of the first, then the best of the second."""
    if not two:
        return [int(x) for x in then[:TOP]]
    return ([int(first[0])] + [int(x) for x in then if x != first[0]])[:TOP]


def find(name):
    data = pickle.load(open(path("data.pkl"), "rb"))
    tests, line = history(data)
    texts = [data["text"][i] for i in line]
    sizes = [n for n in SIZES if n <= len(line)]
    if len(line) not in sizes and len(line) < max(SIZES):
        sizes.append(len(line))
    out, began = dict(name=name, sizes=sizes, seconds={}, found={}, top={}), time.time()
    if name == "bm25":
        from sklearn.feature_extraction.text import CountVectorizer
        cv = CountVectorizer(token_pattern=r"[A-Za-z0-9]+", dtype=np.float32)
        x = cv.fit_transform(texts).tocsr()

        def scores(queries, n):
            d = x[:n]
            size = np.asarray(d.sum(1)).ravel()
            df = np.asarray((d > 0).sum(0)).ravel()
            idf = np.log(1 + (n - df + .5) / (df + .5)).astype(np.float32)
            y = d.copy()
            y.data = y.data * 2.2 / (y.data + 1.2 * (.25 + .75 * np.repeat(size, np.diff(y.indptr)) / size.mean()))
            q = (cv.transform(queries) > 0).astype(np.float32).multiply(idf).tocsr()
            return torch.tensor((q @ y.T).toarray())
        for n in sizes:
            s = scores([q["q"] for q in tests], n)
            first = s.topk(TOP + 1, 1).indices
            then = scores(second_text(data, tests, [line[i] for i in first[:, 0]]), n).topk(TOP + 1, 1).indices
            out["found"][n] = [pack(a.tolist(), (b if q["kind"] == "joined" else a).tolist(), q["kind"] == "joined") for a, b, q in zip(first, then, tests)]
            out["top"][n] = s.max(1).values.tolist()
    elif name in ("bge", "qwen"):
        tok = tokenizer(BGE if name == "bge" else EMB)
        if FAKE:
            m = lm(EMB)
        elif name == "bge":
            from transformers import AutoModel
            m = AutoModel.from_pretrained(BGE).to(DEV).half().eval() if DEV == "cuda" else AutoModel.from_pretrained(BGE).eval()
        else:
            m = lm(EMB)
        ask = (lambda q: "Represent this sentence for searching relevant passages: " + q) if name == "bge" else \
            (lambda q: "Instruct: Given a question, retrieve passages or code that answer it\nQuery:" + q)

        @torch.no_grad()
        def embed(rows, longest):
            order, got = np.argsort([len(x) for x in rows]), None
            for a in range(0, len(rows), 128):
                at = order[a:a + 128]
                t = tok([rows[i] for i in at], truncation=True, max_length=longest, padding=True, return_tensors="pt",
                        return_token_type_ids=False)
                t = {k: v.to(DEV) for k, v in t.items()}
                h = m(**t).last_hidden_state
                if name == "bge":
                    v = h[:, 0]
                else:                                       # the last real token, whatever the padding side
                    where = (t["attention_mask"] * torch.arange(h.shape[1], device=DEV)).argmax(1)
                    v = h[torch.arange(len(h), device=DEV), where]
                if got is None:
                    got = torch.empty(len(rows), v.shape[1], dtype=torch.float16 if DEV == "cuda" else torch.float32)
                got[torch.tensor(at)] = unit(v.float()).to(got.dtype).cpu()
                if a % 25_600 == 0:
                    say(name, a, "of", len(rows))
            return got.to(DEV)
        # the same first tokens of a passage as our memory sees; the end mark is part of the count
        keys = embed(texts, P_LEN)
        keys, q1 = keys.float(), embed([ask(q["q"]) for q in tests], 128).float()
        for n in sizes:
            s = q1 @ keys[:n].T
            first = s.topk(TOP + 1, 1).indices
            q2 = embed([ask(t) for t in second_text(data, tests, [line[i] for i in first[:, 0].tolist()])], 320)
            then = (q2.float() @ keys[:n].T).topk(TOP + 1, 1).indices
            out["found"][n] = [pack(a.tolist(), (b if q["kind"] == "joined" else a).tolist(), q["kind"] == "joined") for a, b, q in zip(first, then, tests)]
            out["top"][n] = s.max(1).values.float().tolist()
    else:
        find_ours(name, data, tests, line, texts, sizes, out)
    out["seconds"]["total"] = round(time.time() - began)
    json.dump(out, open(path(f"found_{name}.json"), "w"))
    say(name, "done in", out["seconds"]["total"], "s")


@torch.no_grad()
def find_ours(name, data, tests, line, texts, sizes, out):
    tok, m = tokenizer(LM), Memory().eval()
    m.load_state_dict(torch.load(path(f"{name}.pt"), map_location=DEV, weights_only=False)["m"], strict=False)
    eos = tok.eos_token_id

    def encode(rows, longest, slots=False, note=False):
        ids = [x[:longest] or [eos] for x in tok(rows, add_special_tokens=False)["input_ids"]]
        order, got = np.argsort([len(x) for x in ids]), {}
        for a in range(0, len(ids), 128):
            at = torch.tensor(order[a:a + 128])
            for k, v in m(*pad([ids[i] for i in at], eos), slots=slots).items():
                if k not in got:
                    got[k] = torch.empty(len(ids), *v.shape[1:])
                got[k][at] = v.float().cpu()
            if note and a % 25_600 == 0:
                say(name, a, "of", len(ids))
        return got
    p = encode(texts, P_LEN, note=True)
    p = {k: p[k].to(DEV) for k in ("key", "worth", "want")}
    q = {k: v.to(DEV) for k, v in encode(["Question: " + x["q"] for x in tests], Q_LEN).items()}
    two = torch.tensor([x["kind"] == "joined" for x in tests], device=DEV)
    gold = {line.index(g) for x in tests for g in x["gold"]}
    trash = torch.tensor([data["group"][i][0] == "junk" for i in line], device=DEV)
    kept = p["worth"] > 0
    out["kept"] = dict(needed=float(kept[sorted(gold)].float().mean()), junk=float(kept[trash].float().mean()) if trash.any() else None, all=float(kept.float().mean()))
    beta, b1 = m.beta.exp(), m.beta1.exp()
    out["knows"], reader = {}, Reader()
    out["slots"] = {}
    for n in sizes:
        g = F.logsigmoid(p["worth"][:n]).masked_fill(~kept[:n], -1e4)
        s0 = beta * q["key"] @ p["key"][:n].T + g
        s1 = b1 * q["start"] @ p["key"][:n].T + g
        first = s1.topk(1, 1).indices
        q2 = m.follow(q, dict(want=p["want"][first[:, 0]], key=p["key"][first[:, 0]]))
        s2 = beta * q2 @ p["key"][:n].T + g
        s = torch.where(two[:, None], s2, s0)
        then = s.topk(TOP + 1, 1).indices
        found = [pack(a, b, bool(t)) for a, b, t in zip(first.tolist(), then.tolist(), two.tolist())]
        out["found"][n] = found
        top = torch.where(two, torch.minimum(s2.max(1).values - beta * m.null, s1.max(1).values - b1 * m.null1), s0.max(1).values - beta * m.null)
        out["top"][n] = top.tolist()
        # answers from the vectors alone; the slots are made again here only to save space
        need = sorted({i for f in found for i in f})
        slot = encode([texts[i] for i in need], P_LEN, slots=True)["slots"]
        where = {i: j for j, i in enumerate(need)}
        rows = torch.stack([slot[[where[i] for i in f]].flatten(0, 1) for f in found])
        out["slots"][n] = reader.from_slots(rows.to(DEV), [x["q"] for x in tests])
        say(name, n, "found and read")


# ---------------------------------------------------------------- the report

def f1(said, answers):
    best = 0.
    for a in answers:
        x, y = norm_text(said).split(), norm_text(a).split()
        same = sum(min(x.count(w), y.count(w)) for w in set(x))
        if same:
            best = max(best, 2 * same / (len(x) + len(y)))
    return best


def auc(yes, no):
    yes, no = np.array(yes), np.array(no)
    return float(((yes[:, None] > no[None]).mean() + .5 * (yes[:, None] == no[None]).mean())) if len(yes) and len(no) else None


def report():
    data = pickle.load(open(path("data.pkl"), "rb"))
    tests, line = history(data)
    reader, results = Reader(), dict(tests={k: sum(q["kind"] == k for q in tests) for k in TESTS}, history=len(line), systems={})
    names = [n for n in ("look", "random", "bm25", "bge", "qwen") if os.path.exists(path(f"found_{n}.json"))]
    for name in names:
        r = json.load(open(path(f"found_{name}.json")))
        rows = {}
        for n in map(str, r["sizes"]):
            row, found = {}, [[line[i] for i in f] for f in r["found"][n]]
            answers = reader.from_text([[data["text"][i][:1200] for i in f] for f in found], [q["q"] for q in tests])
            for kind in ("squad", "joined", "code"):
                at = [i for i, q in enumerate(tests) if q["kind"] == kind]
                mean = lambda v: round(float(np.mean(v)), 4) if v else None
                row[kind] = dict(best=mean([found[i][0] == tests[i]["gold"][0] for i in at]),
                                 found=mean([set(tests[i]["gold"]) <= set(found[i]) for i in at]),
                                 answer_found=mean([tests[i]["gold"][-1] in found[i] for i in at]),
                                 text_f1=mean([f1(answers[i], tests[i]["a"]) for i in at]))
                if "slots" in r:
                    row[kind]["vector_f1"] = mean([f1(r["slots"][n][i], tests[i]["a"]) for i in at])
            of = lambda k: [r["top"][n][i] for i, q in enumerate(tests) if q["kind"] == k]
            row["absent"] = dict(auc=auc(of("squad"), of("absent")))
            if "slots" in r:
                row["absent"].update(says_unknown=float(np.mean(np.array(of("absent")) < 0)), wrongly=float(np.mean(np.array(of("squad")) < 0)))
            rows[n] = row
            say(name, n, json.dumps(row))
        results["systems"][name] = dict(rows=rows, seconds=r["seconds"], kept=r.get("kept"))
        json.dump(results, open(path("results.json"), "w"), indent=1)
    for f in glob.glob(path("*_log.jsonl")):
        results.setdefault("logs", {})[os.path.basename(f)] = [json.loads(x) for x in open(f)]
    json.dump(results, open(path("results.json"), "w"), indent=1)
    say("results.json is ready")


if __name__ == "__main__":
    what = sys.argv[1]
    dict(prep=prep, train=train, find=find, report=report)[what](*sys.argv[2:])
