#!/usr/bin/env bash
# Build every search engine into bin/ (Linux / WSL / Kaggle / GitHub runners).
cd "$(dirname "$0")"
mkdir -p bin
g++ -O3 -march=native -std=c++20 -o bin/triwalk engines/triwalk.cpp
for s in anneal anneal_seeded incremental incremental_seeded compact_rotate; do
  g++ -O3 -march=native -std=c++17 -o "bin/wj_$s" "engines/wangjakie/$s.cpp" || echo "build failed: $s"
done
ls bin
