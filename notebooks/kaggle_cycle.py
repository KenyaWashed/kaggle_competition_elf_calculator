"""One cycle of Kaggle training, run from your own machine (needs ~/.kaggle/kaggle.json).

  python notebooks/kaggle_cycle.py status
  python notebooks/kaggle_cycle.py collect          # download output, merge into work/best.csv, compare with leaderboard
  python notebooks/kaggle_cycle.py chain            # collect, upload best.csv as private dataset version, start next run
Stops chaining (exit code 3) once our total would be in the top --rank: then continue by hand.
"""
import argparse
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from elf.sim import check, load_puzzles, load_submission, write_submission  # noqa: E402

from kaggle.api.kaggle_api_extended import KaggleApi  # noqa: E402

COMP = "santa-2026"
SLUG = "santa26-elf-train"
STATE = "santa26-elf-state"


def merge_into_best(P, files, best_path):
    best = load_submission(best_path) if os.path.exists(best_path) else {}
    gain = 0
    for f in files:
        for pid, prog in load_submission(f).items():
            if pid in P and (pid not in best or len(prog) < len(best[pid])) and check(P[pid], prog)[0]:
                gain += (len(best[pid]) - len(prog)) if pid in best else 0
                best[pid] = prog
    ids = sorted(P)
    write_submission(best_path, best, ids)
    write_submission(os.path.join(ROOT, "submission.csv"), best, ids)
    return sum(len(best[k]) for k in ids), gain


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["status", "collect", "chain"])
    ap.add_argument("--rank", type=int, default=3)
    ap.add_argument("--team", default=None, help="our team name, excluded from the comparison")
    ap.add_argument("--hours", type=float, default=11.3)
    a = ap.parse_args()

    api = KaggleApi()
    api.authenticate()
    user = api.get_config_value("username")
    st = api.kernels_status(f"{user}/{SLUG}")
    status = str(getattr(st, "status", st))
    print("kernel status:", status)
    if a.cmd == "status":
        return

    if "COMPLETE" not in status.upper():
        print("run not finished yet")
        sys.exit(2)
    out = os.path.join(ROOT, "work/kaggle_out")
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    api.kernels_output(f"{user}/{SLUG}", path=out)
    P = load_puzzles(os.path.join(ROOT, "data/puzzles.csv"))
    files = [os.path.join(out, f) for f in ("best.csv", "submission.csv") if os.path.exists(os.path.join(out, f))]
    files.append(os.path.join(ROOT, "data/public_best.csv"))
    best_path = os.path.join(ROOT, "work/best.csv")
    total, gain = merge_into_best(P, files, best_path)
    print(f"our total: {total} (gain this cycle {gain})")

    lb = api.competition_leaderboard_view(COMP)
    scores = sorted(float(r.score) for r in lb if not (a.team and getattr(r, "team_name", None) == a.team))
    bar = scores[a.rank - 1]
    print(f"leaderboard place {a.rank}: {bar:.0f}  -> {'TOP ' + str(a.rank) + ' reached' if total <= bar else f'{total - bar:.0f} to go'}")
    if total <= bar:
        print("Top reached: stop the automatic loop and continue by hand.")
        sys.exit(3)
    if a.cmd != "chain":
        return

    # upload state as a private dataset (create once, then new versions) and start the next run on top of it
    ds_dir = os.path.join(ROOT, "build/state_ds")
    os.makedirs(ds_dir, exist_ok=True)
    shutil.copy(best_path, os.path.join(ds_dir, "best.csv"))
    meta = os.path.join(ds_dir, "dataset-metadata.json")
    exists = True
    try:
        api.dataset_status(f"{user}/{STATE}")
    except Exception:
        exists = False
    if not exists:
        import json
        json.dump({"title": STATE, "id": f"{user}/{STATE}", "licenses": [{"name": "CC0-1.0"}]}, open(meta, "w"))
        api.dataset_create_new(ds_dir, public=False, quiet=True)
    else:
        api.dataset_create_version(ds_dir, version_notes=f"total {total}", quiet=True)
    subprocess.run([sys.executable, os.path.join(ROOT, "notebooks/make_kaggle_kernel.py"), "--user", user,
                    "--state", f"{user}/{STATE}", "--hours", str(a.hours)], check=True)
    api.kernels_push(os.path.join(ROOT, "build/kaggle_kernel"))
    print("next run started")


if __name__ == "__main__":
    main()
