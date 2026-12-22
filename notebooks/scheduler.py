"""Share Kaggle session slots between Santa training and other notebooks (e2d-*, project seperated_model).

Every tick:
  1. count the account's active kernels (RUNNING / QUEUED); other projects always come first,
  2. collect finished Santa shards (download output, merge into work/best.csv, replayed),
  3. publish the merged state as private dataset <user>/santa26-elf-state,
  4. launch Santa shards only into free slots: free = max_active - others - ours - reserve,
  5. stop launching once our total would rank in the top --rank (then continue by hand).
Santa runs are short (--hours, default 3) so slots come back to the other project quickly.

  python notebooks/scheduler.py tick              # one pass
  python notebooks/scheduler.py loop --every 20   # forever, one pass every 20 minutes
"""
import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from elf.sim import check, load_puzzles, load_submission, write_submission  # noqa: E402
from harvest import harvest, http_code, retry  # noqa: E402

COMP = "santa-2026"
PREFIX = "santa26-elf-"
LEGACY = "santa26-elf-train"
STATE = "santa26-elf-state"
COLAB = "santa26-elf-colab"
ACTIVE = ("RUNNING", "QUEUED", "NEW")
STATE_FILE = os.path.join(ROOT, "work/scheduler_state.json")
BEST = os.path.join(ROOT, "work/best.csv")


def log(*a):
    msg = f"[{dt.datetime.now():%Y-%m-%d %H:%M:%S}] " + " ".join(str(x) for x in a)
    print(msg, flush=True)
    with open(os.path.join(ROOT, "work/scheduler.log"), "a", encoding="utf-8") as f:
        f.write(msg + "\n")


def status_of(api, ref):
    try:
        s = str(getattr(api.kernels_status(ref), "status", "")).upper()
        return s.split(".")[-1]
    except Exception as e:
        return "UNKNOWN:" + repr(e)[:60]


def accel(api, ref, st):
    """'cpu', 'gpu' or 'tpu' (cached). Kaggle counts CPU sessions separately from GPU/TPU ones."""
    c = st.setdefault("accel", {})
    if ref not in c:
        import tempfile
        d = tempfile.mkdtemp()
        try:
            api.kernels_pull(ref, path=d, metadata=True, quiet=True)
            m = json.load(open(os.path.join(d, "kernel-metadata.json")))
            c[ref] = "tpu" if m.get("enable_tpu") else "gpu" if m.get("enable_gpu") else "cpu"
        except Exception:
            c[ref] = "cpu"
        finally:
            shutil.rmtree(d, ignore_errors=True)
    return c[ref]


def recent_kernels(api, hours=36):
    out, page = [], 1
    cutoff = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(hours=hours)
    while page <= 5:
        ks = api.kernels_list(mine=True, page=page, page_size=100)
        if not ks:
            break
        for k in ks:
            t = getattr(k, "last_run_time", None) or getattr(k, "lastRunTime", None)
            if isinstance(t, str):
                t = dt.datetime.fromisoformat(t.replace("Z", "")[:19])
            if t is not None and getattr(t, "tzinfo", None):
                t = t.replace(tzinfo=None)
            if t is None or t >= cutoff:
                out.append(k.ref)
        page += 1
    return out


def merge(P, files):
    best = load_submission(BEST) if os.path.exists(BEST) else {}
    gain = 0
    for f in files:
        if not os.path.exists(f):
            continue
        for pid, prog in load_submission(f).items():
            if pid in P and (pid not in best or len(prog) < len(best[pid])) and check(P[pid], prog)[0]:
                gain += len(best[pid]) - len(prog) if pid in best else 0
                best[pid] = prog
    ids = sorted(P)
    write_submission(BEST, best, ids)
    write_submission(os.path.join(ROOT, "submission.csv"), best, ids)
    return sum(len(best[k]) for k in ids), gain


def rank_score(api, rank, team):
    try:
        lb = api.competition_leaderboard_view(COMP)
        sc = sorted(float(r.score) for r in lb if not (team and getattr(r, "team_name", None) == team))
        return sc[rank - 1]
    except Exception as e:
        log("leaderboard unavailable:", repr(e)[:120])
        return None


def publish_state(api, user, total):
    d = os.path.normpath(os.path.join(ROOT, "build", "state_ds"))
    import tempfile; os.makedirs(os.path.join(tempfile.gettempdir(), ".kaggle", "uploads"), exist_ok=True)
    os.makedirs(d, exist_ok=True)
    shutil.copy(BEST, os.path.join(d, "best.csv"))
    json.dump({"title": STATE, "id": f"{user}/{STATE}", "licenses": [{"name": "CC0-1.0"}]},
              open(os.path.join(d, "dataset-metadata.json"), "w"))
    budget = [1200]  # harvesting just before this often leaves us rate-limited (429)
    try:
        retry(lambda: api.dataset_status(f"{user}/{STATE}"), budget)
        exists = True
    except Exception as e:
        if http_code(e) not in (403, 404):
            raise
        exists = False
    if exists:
        retry(lambda: api.dataset_create_version(d, version_notes=f"total {total}", quiet=True), budget)
    else:
        retry(lambda: api.dataset_create_new(d, public=False, quiet=True), budget)
    for _ in range(20):  # wait until the new version is usable as an input
        time.sleep(15)
        try:
            if "ready" in str(api.dataset_status(f"{user}/{STATE}")).lower():
                break
        except Exception:
            pass


def launch(api, user, slug, shard, hours, secs, accel="cpu"):
    out = os.path.join(ROOT, "build", slug)
    subprocess.run([sys.executable, os.path.join(ROOT, "notebooks/make_kaggle_kernel.py"), "--user", user,
                    "--state", f"{user}/{STATE}", "--hours", str(hours), "--secs", str(secs),
                    "--slug", slug, "--shard", shard, "--out", out, "--accel", accel], check=True, capture_output=True)
    res = api.kernels_push(out)
    err = getattr(res, "error", None)
    if err:
        log("push refused", slug, ":", err)
        return False
    return True


def launch_research(api, user, hours, secs, slug=f"{PREFIX}research", shard="0/2", accel="cpu"):
    out = os.path.join(ROOT, "build", slug)
    subprocess.run([sys.executable, os.path.join(ROOT, "notebooks/make_research_kernel.py"), "--user", user,
                    "--state", f"{user}/{STATE}", "--alts", f"{user}/santa26-elf-alts", "--hours", str(hours),
                    "--secs", str(secs), "--out", out, "--slug", slug, "--shard", shard, "--accel", accel],
                   check=True, capture_output=True)
    res = api.kernels_push(out); err = getattr(res, "error", None)
    if err: log("push refused", slug, ":", err); return False
    return True


def harvest_due(st, every_hours, now):
    """Cloud ticks keep no state and GitHub starts them hours apart, so each one harvests."""
    if every_hours <= 0:
        return False
    return bool(st.get("stateless")) or now.timestamp() - st.get("last_harvest", 0) > every_hours * 3600


def tick(a, api, user, P, st):
    refs = set(recent_kernels(api)) | {f"{user}/{PREFIX}s{i}" for i in range(a.shards)} | {f"{user}/{LEGACY}", f"{user}/{PREFIX}research", f"{user}/{PREFIX}rtpu"}
    stat = {r: status_of(api, r) for r in refs}
    ours = {r: s for r, s in stat.items() if r.split("/")[1].startswith(PREFIX)}
    others_active = [r for r, s in stat.items() if r not in ours and s in ACTIVE and accel(api, r, st) == "cpu"]
    ours_active = [r for r, s in ours.items() if s in ACTIVE]
    log(f"other CPU sessions active {len(others_active)} {sorted(r.split('/')[1] for r in others_active)} | "
        f"santa active {sorted(r.split('/')[1] for r in ours_active)}")

    # collect finished Santa runs once
    files = []
    for r, s in ours.items():
        if s == "COMPLETE":  # always re-collect: a kernel may have been re-run by hand
            out = os.path.join(ROOT, "work/kaggle_out", r.split("/")[1])
            shutil.rmtree(out, ignore_errors=True)
            os.makedirs(out)
            try:
                api.kernels_output(r, path=out)
                files += [os.path.join(out, "best.csv"), os.path.join(out, "submission.csv")]
            except Exception as e:
                log("output download failed", r, repr(e)[:120])
                continue
            st["collected"][r] = True
        elif s in ("ERROR", "CANCELACKNOWLEDGED", "CANCELREQUESTED") and not st["collected"].get(r):
            log("santa run ended with", s, r)
            st["collected"][r] = True
    # public frontier: shortest program of every recently run public notebook
    hgain = 0
    now = dt.datetime.now(dt.timezone.utc)
    if harvest_due(st, a.harvest_hours, now):
        # about once a day: 60 days, 20 pages (found +2 on 2026-12-04)
        broad = now.hour < 4
        _, hgain = harvest(api, P, BEST, days=60 if broad else 2, pages=20 if broad else 2, log=log)
        st["last_harvest"] = now.timestamp()
    # results pushed by the Colab notebook (private dataset <user>/santa26-elf-colab)
    cdir = os.path.join(ROOT, "work", "colab_out")
    try:
        shutil.rmtree(cdir, ignore_errors=True)
        api.dataset_download_files(f"{user}/{COLAB}", path=cdir, unzip=True, quiet=True)
        files.append(os.path.join(cdir, "best.csv"))
    except Exception:
        pass
    total, gain = merge(P, files + [os.path.join(ROOT, "work/local_best.csv"), os.path.join(ROOT, "data/public_best.csv")])
    log(f"santa total {total} (gain this tick {gain})")
    gain += hgain
    if gain or not st.get("published"):
        publish_state(api, user, total)
        st["published"] = total
        log("state dataset updated")

    bar = rank_score(api, a.rank, a.team)
    if bar is not None:
        log(f"leaderboard place {a.rank}: {bar:.0f}; we are {total - bar:+.0f}")
        if total <= bar and not a.target_score:
            log(f"TOP {a.rank} REACHED: no more automatic launches, continue by hand")
            st["stopped"] = True
    if a.target_score:
        log(f"target {a.target_score}: {total - a.target_score:+d} to go")
        if total <= a.target_score:
            log(f"TARGET {a.target_score} REACHED: no more automatic launches")
            st["stopped"] = True
    if st.get("stopped"):
        return

    # TPU: reserved for Santa (its TPU VM host has many CPU cores): research kernel, the other half of the puzzles
    tref = f"{user}/{PREFIX}rtpu"
    if a.tpu and ours.get(tref) not in ACTIVE:
        ok = (launch(api, user, f"{PREFIX}rtpu", "0/1", a.tpu_hours, a.secs, accel="tpu") if a.tpu_mode == "anneal"
              else launch_research(api, user, a.tpu_hours, a.research_secs, slug=f"{PREFIX}rtpu", shard="1/2", accel="tpu"))
        if ok:
            st["collected"][tref] = False; log("launched santa26-elf-rtpu (TPU research)", f"{a.tpu_hours} h")
        else:
            log("TPU busy: retry next tick")

    ours_active = [r for r in ours_active if not r.endswith((f"{PREFIX}tpu2", f"{PREFIX}rtpu"))]
    free = a.max_active - len(others_active) - len(ours_active) - a.reserve
    # research kernel (new methods, CP-SAT recombination): always one running while a slot is free
    rref = f"{user}/{PREFIX}research"
    if a.research and ours.get(rref) not in ACTIVE:
        if free > 0 and launch_research(api, user, a.research_hours, a.research_secs):
            free -= 1; st["collected"][rref] = False; log("launched", rref.split("/")[1], f"{a.research_hours} h")
        elif free <= 0:
            log("research kernel waiting for a free slot")
    idle = [i for i in range(a.shards) if ours.get(f"{user}/{PREFIX}s{i}") not in ACTIVE]
    idle.sort(key=lambda i: st["last_launch"].get(str(i), 0))
    for i in idle[:max(0, free)]:
        slug = f"{PREFIX}s{i}"
        if not launch(api, user, slug, f"{i}/{a.shards}", a.hours, a.secs):
            continue
        st["collected"][f"{user}/{slug}"] = False
        st["launched"][f"{user}/{slug}"] = True
        st["last_launch"][str(i)] = time.time()
        log("launched", slug, f"shard {i}/{a.shards}", f"{a.hours} h")
    if free <= 0:
        log(f"no free slot (limit {a.max_active}, reserve {a.reserve}): waiting for the other project")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["tick", "loop"])
    ap.add_argument("--every", type=float, default=20, help="minutes between ticks (loop)")
    ap.add_argument("--max-active", type=int, default=5, help="account-wide concurrent sessions to plan with")
    ap.add_argument("--reserve", type=int, default=1, help="slots always left free for the other project")
    ap.add_argument("--shards", type=int, default=4, help="Kaggle CPU shards, launched only into slots other projects leave free")
    ap.add_argument("--hours", type=float, default=3.0)
    ap.add_argument("--secs", type=float, default=30)
    ap.add_argument("--rank", type=int, default=3)
    ap.add_argument("--team", default=None)
    ap.add_argument("--tpu", type=int, default=1, help="1: keep one Santa TPU session running")
    ap.add_argument("--tpu-mode", choices=["anneal", "research"], default="anneal",
                    help="anneal: triwalk + wj over all puzzles (R21 weights); research: CP-SAT recombination")
    ap.add_argument("--tpu-hours", type=float, default=8.5, help="Kaggle TPU sessions stop at 9 h")
    ap.add_argument("--research", type=int, default=1, help="1: keep the research kernel (new methods) running")
    ap.add_argument("--research-hours", type=float, default=11.0)
    ap.add_argument("--research-secs", type=float, default=400)
    ap.add_argument("--harvest-hours", type=float, default=3, help="merge public notebook outputs this often (0: off)")
    ap.add_argument("--target-score", type=int, default=0, help="keep going until total <= this (overrides the rank stop)")
    a = ap.parse_args()

    from kaggle.api.kaggle_api_extended import KaggleApi
    api = KaggleApi()
    api.authenticate()
    user = api.get_config_value("username")
    os.makedirs(os.path.join(ROOT, "work"), exist_ok=True)
    # cloud runs (GitHub Actions) start from an empty checkout: fetch puzzles and the latest merged state
    pz = os.path.join(ROOT, "data", "puzzles.csv")
    if not os.path.exists(pz):
        api.competition_download_file(COMP, "puzzles.csv", path=os.path.dirname(pz), quiet=True)
        z = pz + ".zip"
        if os.path.exists(z):
            import zipfile
            zipfile.ZipFile(z).extractall(os.path.dirname(pz))
    bootstrapped = False
    if not os.path.exists(BEST):
        try:
            api.dataset_download_files(f"{user}/{STATE}", path=os.path.join(ROOT, "work"), unzip=True, quiet=True)
            log("bootstrap: state downloaded from", f"{user}/{STATE}")
            bootstrapped = True
        except Exception as e:
            log("bootstrap: no state dataset yet", repr(e)[:100])
    P = load_puzzles(pz)
    st = json.load(open(STATE_FILE)) if os.path.exists(STATE_FILE) else {}
    for k in ("collected", "launched", "last_launch"):
        st.setdefault(k, {})
    if bootstrapped:
        st["published"] = True  # state dataset is already the starting point: publish only on gain
        st["stateless"] = True
    while True:
        failed = False
        try:
            tick(a, api, user, P, st)
        except Exception as e:
            import traceback; log("tick failed:", traceback.format_exc()[-800:]); failed = True
        json.dump(st, open(STATE_FILE, "w"), indent=1)
        if a.cmd == "tick" and failed:
            sys.exit(1)  # show the workflow run as failed
        if a.cmd == "tick" or st.get("stopped"):
            break
        time.sleep(a.every * 60)


if __name__ == "__main__":
    main()
