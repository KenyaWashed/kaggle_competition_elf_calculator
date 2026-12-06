"""Training loop: anneal the current best program of each puzzle and keep every strictly shorter, replay-verified result.

Stdlib only, so it runs the same on Kaggle, Linux and WSL.

  python train.py --hours 11.5 --jobs 4                       # anneal for a fixed time
  python train.py --hours 1000 --stop-rank 3                  # stop when our score would be in the top 3

Sources merged at start (shortest valid program per puzzle wins): --best (our state), then every --base file.
Every improvement is written to --best at once, and submission.csv is refreshed.
"""
import argparse
import json
import os
import random
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from elf.sim import check, load_puzzles, load_submission, write_submission  # noqa: E402

CONFIGS = [
    "--cap 1 --T 0.2 --rb 0.6 --deep 0.1",
    "--cap 1 --T 0.2 --rb 0.85 --deep 0.4",
    "--cap 2 --T 0.2 --rb 0.6 --deep 0.1",
    "--cap 2 --T 0.2 --rb 0.85 --deep 0.4",
    "--cap 3 --T 0.2 --rb 0.85 --deep 0.2",
    "--cap 2 --T 0.2 --rb 0.85 --deep 0",
    "--rb 0.85 --deep 0.4 --pu0 0.02 --pu1 0.0005",
]


def encode(pid, p, prog):
    head = ["P", pid, len(p["start"]), *p["start"], len(p["targets"]), *p["targets"], p["limit"], p["registers"], len(prog)]
    return " ".join(map(str, head)) + "\n" + "".join("%s %d %d %d\n" % tuple(x) for x in prog)


def parse_results(text):
    """All R (shorter) and V (equal-length) blocks: list of (pid, program)."""
    out, lines, k = [], text.split("\n"), 0
    while k < len(lines):
        ln = lines[k].split()
        if ln and ln[0] in ("R", "V") and len(ln) >= 4:
            pid, n = ln[1], int(ln[3])
            prog = []
            for t in range(n):
                op, i, j, d = lines[k + 1 + t].split()
                prog.append([op, int(i), int(j), int(d)])
            out.append((pid, prog))
            k += n + 1
        else:
            k += 1
    return out


WJ_STRATEGIES = [("anneal", 1000), ("anneal_seeded", 700), ("incremental_seeded", 700), ("compact_rotate", 300), ("anneal", 700)]


def wj_job(p, tapes, rounds, seed):
    """Input block of Wang Jakie's strategies (engines/wangjakie, Apache-2.0)."""
    t = sorted(set(p["targets"]))
    rows = [f"{p['limit']} {p['registers']} {rounds} 0 {seed % 2**32}",
            " ".join(map(str, (len(p["start"]), *p["start"]))),
            " ".join(map(str, (len(t), *t))), str(len(tapes))]
    for tape in tapes:
        rows.append(str(len(tape)))
        rows += ["%s %d %d %d" % tuple(x) for x in tape]
    return "\n".join(rows) + "\n"


def parse_wj(text, pid):
    out = []
    for line in text.splitlines():
        tok = line.split()
        if len(tok) >= 1:
            try:
                prog = [[tok[i], int(tok[i + 1]), int(tok[i + 2]), int(tok[i + 3])] for i in range(1, len(tok), 4)]
            except (ValueError, IndexError):
                continue
            out.append((pid, prog))
    return out


def leaderboard_rank_score(comp, rank, exclude_team=None):
    """Score held by `rank`-th place (excluding our own team), via the Kaggle API. None if unavailable."""
    try:
        from kaggle.api.kaggle_api_extended import KaggleApi
        api = KaggleApi()
        api.authenticate()
        rows = api.competition_leaderboard_view(comp)
        scores = []
        for r in rows:
            name = getattr(r, "team_name", None) or getattr(r, "teamName", None)
            if exclude_team and name == exclude_team:
                continue
            scores.append(float(getattr(r, "score")))
        scores.sort()
        return scores[rank - 1] if len(scores) >= rank else None
    except Exception as e:  # no internet / no credentials
        print("leaderboard check unavailable:", repr(e)[:200], flush=True)
        return None


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument("--puzzles", default=os.path.join(here, "data/puzzles.csv"))
    ap.add_argument("--base", nargs="*", default=[os.path.join(here, "data/public_best.csv")])
    ap.add_argument("--best", default=os.path.join(here, "work/best.csv"))
    ap.add_argument("--submission", default=os.path.join(here, "submission.csv"))
    ap.add_argument("--exe", default=os.path.join(here, "bin/triwalk"))
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
    ap.add_argument("--secs", type=float, default=30.0, help="seconds per anneal run")
    ap.add_argument("--hours", type=float, default=11.0)
    ap.add_argument("--min-len", type=int, default=20, help="skip puzzles already shorter than this")
    ap.add_argument("--stop-score", type=int, default=0, help="stop once total <= this")
    ap.add_argument("--stop-rank", type=int, default=0, help="stop once total <= score of this leaderboard place")
    ap.add_argument("--team", default=None, help="our team name, excluded from the leaderboard comparison")
    ap.add_argument("--lb-every", type=float, default=30.0, help="minutes between leaderboard checks")
    ap.add_argument("--comp", default="santa-2026")
    ap.add_argument("--shard", default="0/1", help="i/n: only puzzles with index %% n == i")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--alts", nargs="*", default=[], help="other program files: different start points (lineage diversity)")
    ap.add_argument("--alt-excess", type=int, default=8, help="use alternatives at most this much longer than best")
    ap.add_argument("--alt-prob", type=float, default=0.5)
    ap.add_argument("--wj-dir", default=os.path.join(here, "bin"), help="folder with wj_<strategy> binaries")
    ap.add_argument("--wj-prob", type=float, default=0.5, help="share of runs given to Wang Jakie's strategies")
    ap.add_argument("--priority", default=os.path.join(here, "data/priority.csv"),
                    help="id,weight csv: extra sampling weight per puzzle (R21 residual-guided allocation); missing = 1")
    a = ap.parse_args()

    rnd = random.Random(a.seed)
    P = load_puzzles(a.puzzles)
    ids = sorted(P)
    si, sn = map(int, a.shard.split("/"))

    best = {}
    for src in ([a.best] if os.path.exists(a.best) else []) + [b for b in a.base if os.path.exists(b)]:
        sub = load_submission(src)
        n_imp = 0
        for pid, prog in sub.items():
            if pid not in P:
                continue
            if pid in best and len(prog) >= len(best[pid]):
                continue
            ok, _ = check(P[pid], prog)
            if ok:
                best[pid] = prog
                n_imp += 1
        print(f"merged {src}: {n_imp} programs taken", flush=True)
    missing = [k for k in ids if k not in best]
    if missing:
        raise SystemExit(f"no valid program for {len(missing)} puzzles, e.g. {missing[:3]} (give a full --base)")
    os.makedirs(os.path.dirname(a.best) or ".", exist_ok=True)
    write_submission(a.best, best, ids)
    write_submission(a.submission, best, ids)
    total = sum(len(best[k]) for k in ids)
    print(f"start total = {total}", flush=True)

    lock = threading.Lock()
    stats = {"runs": 0, "gain": 0, "improved": 0, "invalid": 0, "errors": 0,
             "tri_runs": 0, "wj_runs": 0, "gain_tri": 0, "gain_wj": 0}
    wj = [(s_, n_) for s_, n_ in WJ_STRATEGIES if os.path.exists(os.path.join(a.wj_dir, "wj_" + s_))]
    print("wj strategies available:", sorted({s_ for s_, _ in wj}), flush=True)
    tries = {k: 0 for k in ids}
    alts = {k: [] for k in ids}  # equal-length variants found while walking
    lineage = {k: [] for k in ids}  # other programs (public alternatives) to start from
    for src in a.alts:
        if not os.path.exists(src):
            continue
        n_alt = 0
        for pid, prog in load_submission(src).items():
            if pid in best and prog != best[pid] and len(prog) <= len(best[pid]) + a.alt_excess                     and prog not in lineage[pid] and check(P[pid], prog)[0]:
                lineage[pid].append(prog)
                n_alt += 1
        print(f"alternatives from {src}: {n_alt}", flush=True)
    t_end = time.time() + a.hours * 3600
    stop = threading.Event()
    target = {"score": a.stop_score or None}

    def total_now():
        return sum(len(best[k]) for k in ids)

    def check_stop():
        tot = total_now()
        if target["score"] is not None and tot <= target["score"]:
            print(f"STOP: total {tot} <= target {target['score']} -> hand over to manual training", flush=True)
            stop.set()

    if a.stop_rank:
        s = leaderboard_rank_score(a.comp, a.stop_rank, a.team)
        if s is not None:
            target["score"] = int(s) if target["score"] is None else min(target["score"], int(s))
            print(f"leaderboard place {a.stop_rank}: {s}", flush=True)
        check_stop()

    pool = [k for k in ids if int(k.split("_")[-1]) % sn == si and len(best[k]) >= a.min_len]
    prio = {}
    if a.priority and os.path.exists(a.priority):
        for line in open(a.priority).read().split()[1:]:
            k, v = line.split(",")
            prio[k] = float(v)
        print(f"priority weights from {a.priority}: {len(prio)}", flush=True)

    def pick():
        # favour long programs (more room) and puzzles tried less often
        w = [prio.get(k, 1.0) * (len(best[k]) ** 1.5) / (1 + tries[k]) ** 0.5 for k in pool]
        return rnd.choices(pool, weights=w)[0]

    def worker(wid):
        r = random.Random(rnd.random() + wid)
        while not stop.is_set() and time.time() < t_end:
            with lock:
                k = pick()
                tries[k] += 1
                if lineage[k] and r.random() < a.alt_prob:
                    start = r.choice(lineage[k])
                elif alts[k] and r.random() < 0.5:
                    start = r.choice(alts[k])
                else:
                    start = best[k]
            use_wj = bool(wj) and r.random() < a.wj_prob
            if use_wj:
                strat, rounds = r.choice(wj)
                tapes = [start] + ([best[k]] if start is not best[k] else [])
                if "seeded" in strat:
                    extra = [x for x in lineage[k] + alts[k] if x is not start]
                    r.shuffle(extra)
                    tapes += extra[:4]
                cmd = [os.path.join(a.wj_dir, "wj_" + strat)]
                text = "1\n" + wj_job(P[k], tapes, rounds, r.randrange(1, 2**31))
                tmo = a.secs * 6 + 300
            else:
                cfg = r.choice(CONFIGS)
                cmd = [a.exe, "--time", str(a.secs), "--seed", str(r.randrange(1, 10**9))] + cfg.split()
                text = encode(k, P[k], start)
                tmo = a.secs * 4 + 60
            try:
                res = subprocess.run(cmd, input=text, capture_output=True, text=True, timeout=tmo)
            except subprocess.TimeoutExpired:
                continue
            with lock:
                stats["runs"] += 1
                stats["wj_runs" if use_wj else "tri_runs"] += 1
            if res.returncode:
                with lock:
                    stats["errors"] += 1
                continue
            outs = parse_wj(res.stdout, k) if use_wj else parse_results(res.stdout)
            for pid, prog in outs:
                if pid != k:
                    continue
                ok, _ = check(P[k], prog)
                if not ok:
                    with lock:
                        stats["invalid"] += 1
                    continue
                with lock:
                    if len(prog) < len(best[k]):
                        g = len(best[k]) - len(prog)
                        best[k] = prog
                        alts[k] = []
                        tries[k] = 0
                        stats["gain"] += g
                        stats["improved"] += 1
                        write_submission(a.best + ".tmp", best, ids)
                        os.replace(a.best + ".tmp", a.best)
                        write_submission(a.submission, best, ids)
                        stats["gain_wj" if use_wj else "gain_tri"] += g
                        print(f"[{time.strftime('%H:%M:%S')}] {k}: -{g} -> {len(prog)}   total {total_now()}"
                              f"   ({'wj ' + strat if use_wj else 'triwalk'})", flush=True)
                        check_stop()
                    elif len(prog) == len(best[k]) and prog != best[k] and len(alts[k]) < 8:
                        alts[k].append(prog)
                    if start is not best[k] and start in lineage[k] and len(prog) < len(start):
                        lineage[k][lineage[k].index(start)] = prog  # keep walking that lineage

    def reporter():
        last_lb = time.time()
        while not stop.is_set() and time.time() < t_end:
            time.sleep(60)
            with lock:
                print(f"[{time.strftime('%H:%M:%S')}] total {total_now()} runs {stats['runs']} improved {stats['improved']} "
                      f"gain {stats['gain']} invalid {stats['invalid']} errors {stats['errors']} | tri {stats['tri_runs']}/{stats['gain_tri']} "
                      f"wj {stats['wj_runs']}/{stats['gain_wj']}", flush=True)
            if a.stop_rank and time.time() - last_lb > a.lb_every * 60:
                last_lb = time.time()
                s = leaderboard_rank_score(a.comp, a.stop_rank, a.team)
                if s is not None:
                    with lock:
                        target["score"] = int(s) if not a.stop_score else min(a.stop_score, int(s))
                        check_stop()

    th = threading.Thread(target=reporter, daemon=True)
    th.start()
    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(worker, range(a.jobs)))
    stop.set()
    print(f"done: total {total_now()} ({stats})", flush=True)


if __name__ == "__main__":
    main()
