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
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from elf.sim import check, load_puzzles, load_submission, write_submission  # noqa: E402

csv.field_size_limit(2**31 - 1)
COMP = "santa-2026"


def http_code(e):
    return getattr(getattr(e, "response", None), "status_code", None) or getattr(e, "status", None)


def retry(fn, budget):
    """Call fn(); on HTTP 429 wait and try again. budget = [seconds of waiting left], shared between calls."""
    wait = 15
    while True:
        try:
            return fn()
        except Exception as e:
            if http_code(e) != 429 or budget[0] <= 0:
                raise
            ra = str((getattr(e.response, "headers", None) or {}).get("Retry-After", "")) if hasattr(e, "response") else ""
            pause = min(max(int(ra), 5) if ra.isdigit() else wait, budget[0])
            budget[0] -= pause
            time.sleep(pause)
            wait = min(wait * 2, 240)


def valid(puzzle, prog):
    """check() for untrusted programs: any malformed value counts as invalid."""
    try:
        return check(puzzle, prog)[0]
    except Exception:
        return False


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
                        prog = json.loads(row[ip])
                        if isinstance(prog, list):  # empty cells arrive as NaN (float)
                            out[row[iid]] = prog
                    except Exception:
                        pass
    except Exception:
        pass
    return out


def take(P, best, folder, ref, took):
    """Replay every program found in folder's CSV files; keep the shorter valid ones in best. Returns the gain."""
    gain = 0
    for f in glob.glob(os.path.join(folder, "**", "*.csv"), recursive=True):
        if os.path.getsize(f) > 200 * 2**20:
            continue
        for pid, prog in read_programs(f, P).items():
            if (pid not in best or len(prog) < len(best[pid])) and valid(P[pid], prog):
                gain += (len(best[pid]) - len(prog)) if pid in best else 0
                best[pid] = prog
                took[ref] = took.get(ref, 0) + 1
    return gain


def recent_datasets(api, cutoff, budget, pages, max_mb=60):
    """Public datasets about the competition updated since cutoff (they are often fresher than notebook outputs)."""
    refs = []
    for q in ("santa 2026", "elf calculator"):
        for page in range(1, pages + 1):
            ds = retry(lambda: api.dataset_list(search=q, sort_by="updated", page=page), budget)
            if not ds:
                break
            for d in ds:
                t = d.last_updated.replace(tzinfo=None) if d.last_updated else None
                name = (d.ref + " " + (d.title or "")).lower()
                if d.ref not in refs and ("santa" in name or "elf" in name) and "santa26-elf-" not in name \
                        and (t is None or t >= cutoff) and (d.total_bytes or 0) <= max_mb * 2**20:
                    refs.append(d.ref)
    return refs


def harvest(api, P, best_path, days=3, pages=3, log=print, own_prefix="santa26-elf-"):
    best = load_submission(best_path) if os.path.exists(best_path) else {}
    base_dir = os.path.join(ROOT, "external", "harvest")
    os.makedirs(base_dir, exist_ok=True)
    cutoff = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(days=days)
    refs = []
    budget = [900]  # seconds of rate-limit waiting per harvest
    failed = 0
    for page in range(1, pages + 1):
        try:
            ks = retry(lambda: api.kernels_list(competition=COMP, sort_by="dateRun", page=page, page_size=50), budget)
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
            retry(lambda: api.kernels_output(ref, path=d, quiet=True), budget)
        except Exception:
            failed += 1  # files downloaded before the error are still used
        gain += take(P, best, d, ref, took)
        shutil.rmtree(d, ignore_errors=True)  # keep disk small; programs live in best.csv
    try:
        dsets = recent_datasets(api, cutoff, budget, max(1, pages // 2))
    except Exception as e:
        log("harvest: dataset list failed", repr(e)[:100])
        dsets = []
    for ref in dsets:
        d = os.path.join(base_dir, "ds__" + ref.replace("/", "__"))
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        try:
            retry(lambda: api.dataset_download_files(ref, path=d, unzip=True, quiet=True), budget)
        except Exception:
            failed += 1
        gain += take(P, best, d, "dataset " + ref, took)
        shutil.rmtree(d, ignore_errors=True)
    ids = sorted(P)
    if all(k in best for k in ids):
        write_submission(best_path, best, ids)
        write_submission(os.path.join(ROOT, "submission.csv"), best, ids)
    total = sum(len(best[k]) for k in ids if k in best)
    log(f"harvest: {len(refs)} public notebooks, {len(dsets)} datasets ({failed} downloads failed), gain {gain}, from {took}")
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
