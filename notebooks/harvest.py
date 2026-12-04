"""Harvest public programs: download outputs of recently run public notebooks of the competition, replay every
program, keep the shortest valid one per puzzle, merged into work/best.csv (+ submission.csv).

  python notebooks/harvest.py [--days 3] [--pages 3]
Importable: harvest(api, P, best_path, days, pages, log) -> (total, gain)
"""
import argparse
import csv
import datetime as dt
import glob
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from elf.sim import check, load_puzzles, load_submission, write_submission  # noqa: E402

csv.field_size_limit(2**31 - 1)
COMP = "santa-2026"


def read_programs(path, P):
    out = {}
    try:
        with open(path, newline="", encoding="utf-8") as f:
            r = csv.reader(f)
            head = next(r)
            if len(head) < 2 or "id" not in head:
                return out
            iid = head.index("id")
            ip = head.index("program") if "program" in head else None
            if ip is None:
                return out
            for row in r:
                if len(row) > max(iid, ip) and row[iid] in P:
                    try:
                        out[row[iid]] = json.loads(row[ip])
                    except Exception:
                        pass
    except Exception:
        pass
    return out


def harvest(api, P, best_path, days=3, pages=3, log=print, own_prefix="santa26-elf-"):
    best = load_submission(best_path) if os.path.exists(best_path) else {}
    base_dir = os.path.join(ROOT, "external", "harvest")
    os.makedirs(base_dir, exist_ok=True)
    cutoff = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(days=days)
    refs = []
    for page in range(1, pages + 1):
        try:
            ks = api.kernels_list(competition=COMP, sort_by="dateRun", page=page, page_size=50)
        except Exception as e:
            log("harvest: list failed", repr(e)[:100])
            break
        for k in ks:
            t = getattr(k, "last_run_time", None)
            if isinstance(t, str):
                t = dt.datetime.fromisoformat(t.replace("Z", "")[:19])
            if t is not None and getattr(t, "tzinfo", None):
                t = t.replace(tzinfo=None)
            if (t is None or t >= cutoff) and own_prefix not in k.ref:
                refs.append(k.ref)
    gain = 0
    took = {}
    for ref in refs:
        d = os.path.join(base_dir, ref.replace("/", "__"))
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        try:
            api.kernels_output(ref, path=d, quiet=True)
        except TypeError:
            try:
                api.kernels_output(ref, path=d)
            except Exception:
                continue
        except Exception:
            continue
        for f in glob.glob(os.path.join(d, "**", "*.csv"), recursive=True):
            if os.path.getsize(f) > 200 * 2**20:
                continue
            for pid, prog in read_programs(f, P).items():
                if pid not in best or len(prog) < len(best[pid]):
                    if check(P[pid], prog)[0]:
                        gain += (len(best[pid]) - len(prog)) if pid in best else 0
                        best[pid] = prog
                        took[ref] = took.get(ref, 0) + 1
        shutil.rmtree(d, ignore_errors=True)  # keep disk small; programs live in best.csv
    ids = sorted(P)
    if all(k in best for k in ids):
        write_submission(best_path, best, ids)
        write_submission(os.path.join(ROOT, "submission.csv"), best, ids)
    total = sum(len(best[k]) for k in ids if k in best)
    log(f"harvest: {len(refs)} public notebooks, gain {gain}, from {took}")
    return total, gain


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=float, default=3)
    ap.add_argument("--pages", type=int, default=3)
    a = ap.parse_args()
    from kaggle.api.kaggle_api_extended import KaggleApi
    api = KaggleApi()
    api.authenticate()
    P = load_puzzles(os.path.join(ROOT, "data", "puzzles.csv"))
    total, gain = harvest(api, P, os.path.join(ROOT, "work", "best.csv"), a.days, a.pages)
    print("total", total, "gain", gain)


if __name__ == "__main__":
    main()
