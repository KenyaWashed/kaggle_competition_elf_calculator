# Santa 2026 – The Elf Calculator

Code for the Kaggle competition [santa-2026](https://www.kaggle.com/competitions/santa-2026):
write the shortest arithmetic programs (48 registers, `+ - * /`) that produce every target of 1,000 puzzles.
Score = total number of instructions (lower is better).

## Layout

| path | what |
|---|---|
| `elf/sim.py` | exact referee: load puzzles/submissions, validate, score |
| `elf/search.py`, `elf/solver.py` | from-scratch constructive solver (numba meet-in-the-middle, depth ≤ 5, plus `q*m+r` decomposition) |
| `engines/triwalk.cpp` | value-set annealing engine (goodpjw2008, Apache-2.0, see `engines/NOTICE.md`) |
| `train.py` | training loop: anneal best programs, keep strictly shorter replay-verified ones, stop at a score or leaderboard rank |
| `notebooks/santa2026_train.ipynb` | Kaggle notebook running `train.py` for ~11 h (`make_notebook.py` regenerates it) |
| `data/` | `public_best.csv` (best public programs plus our gains, 124,139 on 2026-12-22). Put the competition files `puzzles.csv`, `practice_puzzles.csv` here yourself: the rules do not allow redistributing them, so they are git-ignored |

## Run locally (Linux / WSL)

```bash
g++ -O3 -march=native -std=c++20 -o bin/triwalk engines/triwalk.cpp
python3 train.py --hours 8 --jobs 11 --secs 30                # fixed time
python3 train.py --hours 1000 --stop-rank 3 --team "<team>"   # stop once we would be top 3
```

State is kept in `work/best.csv` (every improvement is written immediately), `submission.csv` is always valid and replayed.

## Run on Kaggle (automated, from your machine)

```bash
python notebooks/make_kaggle_kernel.py --user <kaggle user>   # self-contained private kernel, code embedded
kaggle kernels push -p build/kaggle_kernel                     # ~11.3 h run on Kaggle CPUs
python notebooks/kaggle_cycle.py status
python notebooks/kaggle_cycle.py collect   # download output, merge into work/best.csv, compare with leaderboard place 3
python notebooks/kaggle_cycle.py chain     # collect + upload best.csv as private dataset santa26-elf-state + start next run
```

`kaggle_cycle.py` exits with code 3 once our total would be in the top 3: then stop the loop and train by hand.

## Sharing Kaggle slots with other projects (e2d-*, seperated_model)

```bash
python notebooks/scheduler.py loop --every 20 --max-active 5 --reserve 1 --shards 4 --hours 3
```

Each pass counts the account's RUNNING/QUEUED kernels. Other projects always come first: Santa shards
(`santa26-elf-s0..s3`, 3 h each, one puzzle shard each) are only launched into
`max_active - others - santa - reserve` free slots. Finished shards are downloaded, replayed and merged into
`work/best.csv`, which is published as the private dataset `santa26-elf-state` that the next shards start from.
The loop stops launching once our total would be in the top `--rank` (default 3). Log: `work/scheduler.log`.

### Current compute split (2026-12-03)

* Kaggle CPU: shared with the other project (e2d-*): up to 4 Santa shards, only into free slots, 1 slot always left free.
* Kaggle TPU: reserved for Santa (`santa26-elf-tpu`, 8.5 h, all puzzles, uses the TPU VM's host CPU cores).
* Local: `bash run_local.sh` in WSL, 6 threads (Ryzen 5 5500U: 6 cores / 12 threads).
* Optional Google Colab: `notebooks/santa26_colab_train.ipynb` publishes to private dataset `santa26-elf-colab`,
  merged by the scheduler (needs the browser tab open, so not used by default).

### Scheduler without a laptop: GitHub Actions

`.github/workflows/santa_scheduler.yml` runs `scheduler.py tick` every 30 min on GitHub. On an empty checkout it
downloads `puzzles.csv` and the merged state (`santa26-elf-state`) itself. Setup: push the repo, then add repository
secrets `KAGGLE_USERNAME` and `KAGGLE_KEY` (Settings → Secrets and variables → Actions). When it runs, stop the local
`scheduler.py loop` so two schedulers do not launch at the same time.

## Run on Kaggle (manual upload)

1. New notebook → upload `notebooks/santa2026_train.ipynb`.
2. Add inputs: competition `santa-2026`, dataset `asteriospanoras/santa-2026-elf-programs-and-experiments`,
   and (for chaining) a private dataset with the previous run's `best.csv`.
3. Internet on (to clone this repo), optional secrets `KAGGLE_USERNAME` / `KAGGLE_KEY` for the top-3 stop rule.
4. Save & Run All (commit). Output: `best.csv`, `submission.csv`.

## Status (2026-12-02)

* Constructive solver alone: ~4–10 instructions per target (far from the frontier, useful as a fallback / for new ideas).
* Start point: public best 125,258. Leaderboard top 3 at that date: 123,123 / 123,176 / 123,269.
