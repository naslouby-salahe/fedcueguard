# C99 Edge Inference Reference

Standalone zero-allocation C99 inference benchmarks matching FedCueGuard's serialized binary formats:

- `compact_bench.c`: Parses and scores serialized compact cyclic-fern `detector.bin` releases (`fedcueguard release`).
- `forest_bench.c`: Reference packed-preorder tree-ensemble scorer for size/RAM/latency comparison.

## Build

```bash
gcc -O3 -std=c99 -Wall -Wextra -Wpedantic edge/compact_bench.c -o compact_O3 -lm
gcc -Os -std=c99 -Wall -Wextra -Wpedantic edge/compact_bench.c -o compact_Os -lm
gcc -O3 -std=c99 -Wall -Wextra -Wpedantic edge/forest_bench.c -o forest_O3 -lm
```

## Usage

Run against a serialized detector and binary feature matrix (`uint64 n_windows`, followed by `float32[n_windows * n_cols]`):

```bash
./compact_O3 detector.bin windows.bin 3 39 100 100 predictions.csv
```
