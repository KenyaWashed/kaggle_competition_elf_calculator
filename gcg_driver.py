"""Slow cooling from rough starts (R38): seqsyn builds an independent program, fleongg's gcg engine cools it, and every
strictly shorter, replayed program is written to --best at once. Resumable: finished runs are logged in --log.

  python3 gcg_driver.py --engine <folder with gcg.cpp and anneal.cfg> --hours 2 --jobs 4 --secs 600
"""
import argparse
import csv
import itertools
import json
import os
import random
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from conex_driver import encode
from elf.sim import check, load_puzzles, load_submission, score, write_submission
from train import parse_results

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True)
    ap.add_argument("--puzzles", default=os.path.join(HERE, "data/puzzles.csv"))
    ap.add_argument("--best", default=os.path.join(HERE, "work/best.csv"))
    ap.add_argument("--log", default=os.path.join(HERE, "work/gcg_runs.csv"))
    ap.add_argument("--hours", type=float, default=2)
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    ap.add_argument("--secs", type=int, default=600)
    ap.add_argument("--max-ratio", type=float, default=3.9, help="only puzzles below this many instructions per target")
    ap.add_argument("--min-len", type=int, default=40)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    exe, syn = os.path.join(HERE, "bin/gcg"), os.path.join(HERE, "bin/seqsyn")
    P, best = load_puzzles(a.puzzles), load_submission(a.best)
    print("start", score(P, best), flush=True)
    done = {}
    if os.path.exists(a.log):
        for r in csv.DictReader(open(a.log)):
            done[r["id"]] = done.get(r["id"], 0) + 1
    else:
        with open(a.log, "w") as f:
            f.write("id,seed,start,end,best_before\n")
    ids = [k for k in P if a.min_len <= len(best[k]) < a.max_ratio * len(P[k]["targets"])]
    random.Random(a.seed).shuffle(ids)
    ids.sort(key=lambda k: done.get(k, 0))   # stable: least-run puzzles first, random within
    print(len(ids), "puzzles", flush=True)
    if not ids:
        return
    t_end, lock, it = time.time() + a.hours * 3600, threading.Lock(), itertools.cycle(ids)   # another pass with new seeds when time is left

    def one(k):
        with lock:
            seed = 1000 * a.seed + done.get(k, 0)
            done[k] = done.get(k, 0) + 1
        r = subprocess.run([syn, "--time", "5", "--budget", "2000000", "--seed", str(seed)],
                           input=encode(k, P[k], best[k]), capture_output=True, text=True, timeout=300)
        start = parse_results(r.stdout)[0][1]
        if not check(P[k], start)[0]:
            raise ValueError("invalid start")
        with tempfile.TemporaryDirectory() as d:
            job, out = os.path.join(d, "j"), os.path.join(d, "o")
            with open(job, "w") as f:
                f.write(f"J {k} {a.secs} {seed} {len(start)}\n" + "".join("%s %d %d %d\n" % tuple(x) for x in start))
            subprocess.run([exe, "--puzzles", a.puzzles, "--best", a.best, "--jobs", job, "--threads", "1", "--secs", str(a.secs),
                            "--cyc", str(a.secs), "--rb", "0.5", "--cfg", os.path.join(a.engine, "anneal.cfg"), "--repair", "20", "--out", out],
                           capture_output=True, text=True, timeout=a.secs * 2 + 300, check=True)
            progs = [p for i, p in parse_results(open(out).read()) if i == k and check(P[k], p)[0]] if os.path.exists(out) else []
        end = min(progs, key=len) if progs else None
        with lock:
            before = len(best[k])
            with open(a.log, "a") as f:
                f.write(f"{k},{seed},{len(start)},{len(end) if end else ''},{before}\n")
            if end and len(end) < before:
                best[k] = end
                write_submission(a.best + ".tmp", best, sorted(P))
                os.replace(a.best + ".tmp", a.best)
                print(f"[{time.strftime('%H:%M:%S')}] GAIN {k}: {before} -> {len(end)}   total {sum(map(len, best.values()))}", flush=True)

    def worker(_):
        while time.time() + a.secs < t_end:
            with lock:
                k = next(it)
            try:
                one(k)
            except Exception as e:
                print("failed", k, repr(e)[:200], flush=True)

    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(worker, range(a.jobs)))
    print("done", score(P, best), flush=True)


if __name__ == "__main__":
    main()
