"""Resume the pinned public CPU model download; verify bytes before use."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import re
import subprocess

REVISION = "f74adce6aa16316c625447af059dbebe4983757c"
URL = ("https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct-GGUF/"
       f"resolve/{REVISION}/qwen2.5-coder-3b-instruct-q4_k_m.gguf")
DIGEST = "724fb256bec1ff062b2f65e4569e871ad2e95ab2a3989723d1769c54294730b7"
SIZE = 2104932800
CHUNK = 32 * 1024 * 1024


def segment(folder, index):
    first = index * CHUNK
    last = min(first + CHUNK, SIZE) - 1
    count = last - first + 1
    part = folder / f"{index:03}.bin"
    headers = folder / f"{index:03}.headers"
    for _ in range(3):
        if part.is_file() and part.stat().st_size == count and headers.is_file():
            if re.search(rf"^content-range: bytes {first}-{last}/{SIZE}\s*$",
                         headers.read_text(), re.I | re.M):
                return part
        subprocess.run(["curl", "--http1.1", "-fsSL", "--max-time", "85",
                        "--range", f"{first}-{last}", "-D", str(headers),
                        URL + f"?download=true&part={index}", "-o", str(part)], check=False)
    if part.is_file() and part.stat().st_size == count and headers.is_file() and re.search(
            rf"^content-range: bytes {first}-{last}/{SIZE}\s*$", headers.read_text(), re.I | re.M):
        return part
    raise RuntimeError(f"could not verify range {index}")


def blocks(path):
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            yield chunk


def fetch(cache):
    cache.mkdir(parents=True, exist_ok=True)
    completed = cache / "coder-3b.gguf"
    if completed.is_file():
        digest = sha256()
        for chunk in blocks(completed):
            digest.update(chunk)
        if completed.stat().st_size != SIZE or digest.hexdigest() != DIGEST:
            raise ValueError("existing model does not match publisher digest")
        return completed
    parts = cache / "ranges-3b"
    parts.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=7) as pool:
        segments = list(pool.map(lambda i: segment(parts, i), range((SIZE + CHUNK - 1) // CHUNK)))
    pending = completed.with_suffix(".assembling")
    digest = sha256()
    with pending.open("wb") as sink:
        for path in segments:
            for chunk in blocks(path):
                digest.update(chunk)
                sink.write(chunk)
    if pending.stat().st_size != SIZE or digest.hexdigest() != DIGEST:
        pending.unlink()
        raise ValueError("assembled model does not match publisher digest")
    pending.replace(completed)
    return completed


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path(".atlas/local-model"))
    args = parser.parse_args()
    print(fetch(args.cache))
