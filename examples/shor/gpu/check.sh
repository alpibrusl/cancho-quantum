#!/bin/sh
# `shor-gpu` against `shor`, from the repository root, on a machine with a Metal GPU (CI has none):
#     sh examples/shor/gpu/check.sh /path/to/shor /path/to/shor-gpu
# For each modulus and base: the two print the same bytes; with --check 1 every measured bit is the CPU's (the
# program's own test) and no amplitude differs by 0.001 or more (this script's). Then three refusals. The bases
# are ones that reach the quantum part.
set -u
CPU=${1:?usage: check.sh SHOR SHOR_GPU}
GPU=${2:?usage: check.sh SHOR SHOR_GPU}
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
failed=0
bad() { echo "FAIL $*"; failed=1; }

for case in 15:7 21:2 35:2 55:2 77:2 143:2 247:2; do
    n=${case%:*}
    a=${case#*:}
    "$CPU" --modulus "$n" --a "$a" --seed 11 > "$T/cpu" || bad "$n: shor exited $?"
    "$GPU" --modulus "$n" --a "$a" --seed 11 > "$T/gpu" || bad "$n: shor-gpu exited $?"
    cmp -s "$T/cpu" "$T/gpu" || bad "$n: the two print different lines"
    grep -q '"y":' "$T/gpu" || bad "$n: the quantum part did not run"
    "$GPU" --modulus "$n" --a "$a" --seed 11 --check 1 > "$T/chk" || bad "$n: --check 1 exited $?"
    worst=$(sed -n 's/.*"worst_difference_1e9":\([0-9]*\).*/\1/p' "$T/chk")
    [ -n "$worst" ] && [ "$worst" -lt 1000000 ] || bad "$n: amplitudes differ (worst, in 1e-9: ${worst:-none})"
    echo "$n a=$a worst_difference_1e9=$worst"
done

for args in "--modulus 14" "--modulus 4097" "--modulus 899 --check 1"; do
    # shellcheck disable=SC2086
    "$GPU" $args > /dev/null 2>&1
    [ $? -eq 2 ] || bad "'$args' was not refused"
done

[ $failed -eq 0 ] && echo "shor-gpu agrees with shor"
exit $failed
