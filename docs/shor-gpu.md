# `shor` on a GPU

`examples/shor/gpu/shor_gpu.cho` runs the quantum part of [`shor`](shor.md) on a Metal GPU. The circuit, the random
numbers and the classical part are `shor`'s; only the state vector moves, from `qsim`'s doubles on one CPU core to
single-precision floats on the GPU. Moduli up to 4095 (12 bits, 27 qubits). It does not change what
[`shor.md`](shor.md) section 6 says about real keys: each further bit here took 3 to 9 times as long.

```
CANCHOGPU=/path/to/cancho-gpu sh examples/shor/gpu/build.sh build      # macOS, Apple Silicon
./build/shor-gpu --modulus 899 --a 2 --seed 11
{"run":1,"a":2,"bits":"00110100011111010101","y":704044,"t":20,"period":140,"factor":31,"gates":133097}
{"modulus":899,"factors":[29,31],"runs":1,"qubits":23,"gates":133097}
```

## Measured

Apple M4 Max (40 GPU cores, 16 CPU cores, 64 GB), `--a 2 --seed 11`, one run of each, 2026-12-08. **The machine was
not idle**: leftover test processes were keeping most of its CPU cores busy (load average above 50). So the CPU has
two columns, processor time and elapsed time. The GPU column is elapsed time.

| modulus | bits | qubits | gates | GPU, s | CPU processor time, s | CPU elapsed, s |
|---|---|---|---|---|---|---|
| 247 = 13 x 19 | 8 | 19 | 60,491 | 0.9 to 1.3 | 15 | 29 |
| 437 = 19 x 23 | 9 | 21 | 91,521 | 3.4 to 3.9 | 93 | 203 |
| 899 = 29 x 31 | 10 | 23 | 133,097 | 16 to 17 | 541 | 904 |
| 1763 = 41 x 43 | 11 | 25 | 187,024 | 83 | not run | not run |
| 3599 = 59 x 61 | 12 | 27 | 511,820 (two runs) | 739 | not run | not run |

At 10 bits the GPU took about 1/30 of the CPU's processor time. That is one core of CPU code: `qsim` is not
threaded, so this is not the GPU against the whole processor. An idle-machine timing has not been taken.

3599 needed two runs of the circuit (the first `y` gave no period) and 1.3 GB of memory.

The CPU columns above 8 bits use a copy of `shor` with its limit of 255 raised; the program in this repository
refuses those moduli.

## How it is checked

`sh examples/shor/gpu/check.sh SHOR SHOR_GPU`, for 15, 21, 35, 55, 77, 143 and 247:

- the two programs print the same bytes;
- with `--check 1`, which runs `qsim` beside the GPU, every measured bit is the same, and the largest difference
  between two amplitudes was between 1.5e-5 and 5.3e-5;
- three refusals.

437 and 899 also printed the same bytes as the CPU, once each. **At 11 and 12 bits nothing was compared with the
CPU.** The factors multiply to the modulus, but that does not test the amplitudes: a wrong simulator can still reach
a factor by luck and the classical step.

CI has no Metal GPU and does not build or run any of this.

## How it works, and why not `.chx`

- A run of consecutive phase gates, the greater part of this circuit, is one sweep over the state: each amplitude
  adds the turns of the gates whose qubits are all 1, in 32-bit fixed point, and is multiplied once.
- Launches are queued and sent 200 at a time; a measurement waits for the device.
- The kernels are hand-written Metal, launched through cancho-gpu's shim, so this program makes foreign calls
  (`Ffi("libmetalgpu")`), unlike the rest of the repository. Nothing about the kernels is checked by cancho's
  compiler.
- cancho-gpu's own kernel language, `.chx`, was tried first. It cuts a tensor into tiles at fixed strides, so a
  gate on a low-numbered qubit gets tiny tiles: at 23 qubits a Hadamard took about 4.5 ms on qubit 0 against 0.15 to
  0.27 ms on a high qubit, and this circuit uses low qubits constantly.
