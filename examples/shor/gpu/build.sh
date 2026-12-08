#!/bin/sh
# Builds `shor-gpu` (macOS, Apple Silicon), from the repository root:
#     CANCHOGPU=/path/to/cancho-gpu sh examples/shor/gpu/build.sh [OUTDIR]
# CANCHOGPU is a checkout of https://github.com/alpibrusl/cancho-gpu: its Metal shim is compiled from there.
set -eu
: "${CANCHOGPU:?set CANCHOGPU to a checkout of cancho-gpu}"
CANCHO=${CANCHO:-cancho}
CC=${CC:-clang}
OUT=${1:-build}
mkdir -p "$OUT"
"$CC" -O2 -fobjc-arc -fno-exceptions -fno-objc-exceptions -c "$CANCHOGPU/shim/canchogpu-metal.mm" -o "$OUT/canchogpu-metal.o"
"$CANCHO" build src/complex.cho src/gates.cho src/state.cho src/measure.cho src/dump.cho src/profile.cho \
    examples/shor/circuit.cho examples/shor/gpu/shor_gpu.cho --std --backend llvm --emit obj -l metalgpu -L "$OUT" -o "$OUT/shor-gpu.o"
"$CC" "$OUT/shor-gpu.o" "$OUT/canchogpu-metal.o" -o "$OUT/shor-gpu" -framework Metal -framework Foundation
echo "built $OUT/shor-gpu"
