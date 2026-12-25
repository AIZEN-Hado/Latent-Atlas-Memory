"""Writes atlas_real.ipynb: the engine and the cells that run it. python build_notebook.py"""
from pathlib import Path

import nbformat as nb

here = Path(__file__).parent
engine = (here / "atlas_real.py").read_text()
text = nb.v4.new_markdown_cell
code = nb.v4.new_code_cell
cells = [
    text("""# Memory for an open model, on real text and code
**Before you run:** in the panel on the right set **Accelerator: GPU T4 x2** and **Internet: On**
(both need a verified phone number). Then press **Save Version → Save & Run All (Commit)**. It runs
for about 6 to 8 hours in the background, so you can close the page.

**Afterwards:** open the finished version, go to **Output**, download **results.json** and attach it
in the chat. No key, token or password is needed anywhere. If a session is cut off, add its output
as an input to this notebook and run it again: training goes on from where it stopped."""),
    code("%%writefile atlas_real.py\n" + engine),
    code('''import json, os, shutil, subprocess, sys, time
from collections import deque

FAKE = os.environ.get("ATLAS_FAKE") == "1"
WORK = os.environ.get("ATLAS_WORK", "/kaggle/working")
HOURS = os.environ.get("ATLAS_HOURS", "4")            # training time; both memories train at once

if not FAKE:
    import torch, transformers
    GPUS = torch.cuda.device_count()
    print("GPUs:", [torch.cuda.get_device_name(i) for i in range(GPUS)], "| transformers", transformers.__version__)
    assert GPUS, "No GPU. Set Accelerator to GPU T4 x2 in the panel on the right, then run again."
    try:
        import urllib.request
        urllib.request.urlopen("https://huggingface.co", timeout=20)
    except Exception as e:
        raise SystemExit(f"No internet ({e}). Switch Internet on in the panel on the right, then run again.")
    if tuple(int(x) for x in transformers.__version__.split(".")[:2]) < (4, 51):
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "transformers"], check=True)
else:
    GPUS = 1


def run(*jobs, work=WORK, **env):
    """Run jobs side by side, one per GPU, and show their last line now and then."""
    waiting, going, began, shown = deque(jobs), {}, time.time(), 0
    os.makedirs(work, exist_ok=True)
    while waiting or going:
        for gpu in range(GPUS):
            if gpu not in going and waiting:
                job = waiting.popleft()
                log = os.path.join(work, "log_" + job.replace(" ", "_") + ".txt")
                e = dict(os.environ, ATLAS_WORK=work, CUDA_VISIBLE_DEVICES=str(gpu), TOKENIZERS_PARALLELISM="false",
                         PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True", **env)
                going[gpu] = (job, log, subprocess.Popen([sys.executable, "-u", "-W", "ignore", "atlas_real.py", *job.split()],
                                                         stdout=open(log, "w"), stderr=subprocess.STDOUT, env=e))
        time.sleep(1 if FAKE else 5)
        last = lambda log: ([x for x in open(log, errors="replace").read().splitlines() if x.strip()] or ["starting"])
        for gpu, (job, log, p) in list(going.items()):
            if p.poll() is not None:
                del going[gpu]
                if p.returncode:
                    for _, _, other in going.values():
                        other.terminate()
                    raise RuntimeError(f"'{job}' failed:\\n" + "\\n".join(last(log)[-25:]))
                print(f"[{(time.time() - began) / 60:.0f} min] {job}: finished. {last(log)[-1][:300]}", flush=True)
        if time.time() - shown > (20 if FAKE else 600):
            shown = time.time()
            for job, log, _ in going.values():
                print(f"[{(time.time() - began) / 60:.0f} min] {job}: {last(log)[-1][:400]}", flush=True)'''),
    text("## 1. Smoke test (about 15 minutes)\nEvery stage once, with real models and little data. If something is wrong, it stops here."),
    code('''smoke = os.path.join(WORK, "smoke")
for batch in ("160", "112", "80"):
    shutil.rmtree(smoke, ignore_errors=True)
    try:
        run("prep", work=smoke, ATLAS_QUICK="1")
        run("train look", "train random", work=smoke, ATLAS_QUICK="1", ATLAS_BATCH=batch)
        break
    except RuntimeError as e:
        if "out of memory" not in str(e).lower() or batch == "80":
            raise
        print("Too much for this GPU at", batch, "passages; trying fewer.")
run("find look", "find bge", "find bm25", "find qwen", work=smoke, ATLAS_QUICK="1", ATLAS_BATCH=batch)
run("report", work=smoke, ATLAS_QUICK="1", ATLAS_BATCH=batch)
shutil.copy(os.path.join(smoke, "results.json"), os.path.join(WORK, "smoke_results.json"))
shutil.rmtree(smoke)
print("Smoke test passed with", batch, "passages at once.")'''),
    text("## 2. Data"),
    code('run("prep")\nprint(open(os.path.join(WORK, "log_prep.txt")).read()[-600:])'),
    text("## 3. Train both memories\n`look` practises on look-alikes, `random` on random mixes. Everything else is the same."),
    code('run("train look", "train random", ATLAS_HOURS=HOURS, ATLAS_BATCH=batch)'),
    text("## 4. The long history\nUp to 200,000 real passages, against word search and two meaning-based searches."),
    code('run("find look", "find random", "find qwen", "find bge", "find bm25", ATLAS_BATCH=batch)'),
    text("## 5. Results"),
    code('''run("report", ATLAS_BATCH=batch)
r = json.load(open(os.path.join(WORK, "results.json")))
r["batch"] = batch
json.dump(r, open(os.path.join(WORK, "results.json"), "w"), indent=1)
print(f"{'system':8}{'history':>9} | one fact  two facts  code | answers from vectors | unknown (AUC)")
for name, s in r["systems"].items():
    for n, x in s["rows"].items():
        f = lambda v: "   -  " if v is None else f"{100 * v:5.1f} "
        print(f"{name:8}{int(n):>9} | {f(x['squad']['found'])}    {f(x['joined']['found'])}   {f(x['code']['found'])}| {f(x['squad'].get('vector_f1'))}              | {f(x['absent']['auc'])}")
if os.path.exists(os.path.join(WORK, "data.pkl")):
    os.remove(os.path.join(WORK, "data.pkl"))
print("\\nDone. Download results.json from the Output tab and attach it in the chat.")'''),
]
book = nb.v4.new_notebook(cells=cells, metadata=dict(kernelspec=dict(name="python3", display_name="Python 3", language="python"),
                                                    language_info=dict(name="python")))
nb.validate(book)
nb.write(book, here / "atlas_real.ipynb")
print("wrote", here / "atlas_real.ipynb")
