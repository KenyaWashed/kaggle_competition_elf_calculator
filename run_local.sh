#!/usr/bin/env bash
# Local training (Linux / WSL): anneal with 6 cores, starting from our best and from public alternative programs.
cd "$(dirname "$0")"
mkdir -p bin work
[ -x bin/triwalk ] || g++ -O3 -march=native -std=c++20 -o bin/triwalk engines/triwalk.cpp
E=external/santa_pub
ALTS=()
for f in $E/ds_tri/frontier_20nov.csv $E/ds_tri/frontier_22nov.csv $E/ds_tri/our_programs.csv \
         $E/ds_tri/public_frontier.csv $E/ds_best/public_day_ago.csv; do
  [ -f "$f" ] && ALTS+=("$f")
done
exec python3 train.py --base work/local_best.csv work/best.csv data/public_best.csv \
  --best work/local_best.csv --submission work/local_submission.csv --exe bin/triwalk \
  --jobs "${JOBS:-6}" --secs "${SECS:-300}" --hours 1000 --stop-score 120000 --alts "${ALTS[@]}"
