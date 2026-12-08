# cancho-quantum

**Live page: <https://alpibrusl.github.io/cancho-quantum/>**

A small quantum state-vector simulator written in [cancho](https://github.com/alpibrusl/cancho),
built to test whether cancho's linear resources and capability-typed
effects fit quantum information. Status: pre-PoC, milestones M0 to M3 of the plan
in `docs/qubit-types.md`, plus more gates, sampling, OpenQASM input,
algorithms (`docs/features-results.md`), noise by sampling (`docs/noise-results.md`) and exact
noise on the density matrix (`docs/density-results.md`).

- `docs/index.html`: the landing page (for humans, for agents, a gallery of what runs, what is refused and what is planned). It is built by a cancho program, `tools/site/` (`sh scripts/site.sh`; `--check` fails if it has drifted from the tools); `scripts/build_site.py` is the reference implementation it is compared with byte for byte (`python3 scripts/check_site.py`). Serve it with GitHub Pages from `/docs`.
- `docs/llms.txt`, `docs/agent-prompt.md`: the same facts for agents
- `docs/qubit-types.md`: M0 design and the must-reject list
- `docs/m1-results.md`: M1 results (simulator, diff against Qiskit)
- `docs/m2-results.md`: M2 results (linear `Qubit`, the must-reject list)
- `docs/features-results.md`: Y, RX, RY, P, SWAP, Toffoli, controlled phase; `sample`; OpenQASM 2.0 input; QFT, Grover, Bernstein-Vazirani, Deutsch-Jozsa
- `docs/density-results.md`: the exact density matrix (`dm N`, up to 10 qubits), checked against Qiskit's DensityMatrix
- `docs/benchmark.md`: where `qsim` stands against Qiskit Aer and Statevector (speed, memory, the density matrix); build with `--backend llvm` for large circuits, it is 3 to 6 times faster than the default
- `docs/idle-noise.md`: T1/T2 decay while a qubit waits, a gate runs, or it waits for a partner (`coher`, `wait`, `time1`, `time2`, `sched`), checked against Qiskit Aer's thermal-relaxation channel
- `docs/calibration.md`: a real device's published calibration (`ibm_perth`, 2024-05-27) read into a profile, checked against Qiskit Aer's noise model built from the same snapshot (`scripts/calibration_import.py`, `check_calibration.py`)
- `docs/noise-profile.md`: per-qubit and per-pair gate error, asymmetric readout, and a device-style JSON profile file (`tools/qprofile.cho`; `profiles/example_5q.json` has invented numbers)
- `docs/noise-results.md`: five channels, readout error and a gate-noise model, by trajectories, checked against exact density matrices
- `docs/fpga.md`: `tools/fpga/` counts `qsim`'s samples in an FPGA histogram and plays a circuit's schedule as timed pulses, checked by an analyzer in the same FPGA (Tang Nano 20K; counts equal, spacings exact; not about speed)
- `docs/m3-results.md`: M3 results (byte-identical across backends and architectures; provenance)
- `docs/shor.md`, `examples/shor`: Shor's algorithm factors a toy RSA modulus (15 to 247, up to 19 qubits) from gates, rebuilds the private key and decrypts; the circuit checked against Qiskit, the measured bits against the exact distribution (`scripts/check_shor.py`)

![The Bell-pair circuit](docs/img/bell-circuit.svg)

![Worst amplitude error against Qiskit, per circuit](docs/img/error-per-circuit.svg)

**What is cancho and what is Python.** The simulator (`src/`) and the tools (`tools/`: `qprofile`, which
turns a device-style JSON noise profile into `qsim` operations; `qcalib`, which turns a published IBM calibration into
such a profile; and `qcconv`, which writes a `.qc` circuit as a compiled cancho circuit or as OpenQASM, run by `sh scripts/regen.sh`) are cancho, with no Python and no file or network access (`cancho authority` says so). Python is only the
test and site tooling: the Qiskit and Aer references that act as independent oracles, the checks and the landing-page builder. `scripts/noise_profile.py`, `calibration_import.py`, `qc_to_cho.py` and `qc_to_qasm.py` are reference
implementations the cancho tools are differentially tested against, not what you run.

The hardware analysis (`tools/hw/`, one program: `hw model|gof|mitigate|predict|rates|fit JOB`) is cancho too; it needs files, process spawning and the clock (not narrowed), and uses cancho-stats, cancho-ml and cancho-opt by spawning their `stats`, `ml` and `opt` binaries (`hw fit` is `opt minimize` on `hw misfit`, the optimiser scipy supplied to `hw_fit.py`). `scripts/hw_*.py` remain as the reference it is compared with (`scripts/check_hw.py`). Still Python: submitting to IBM (`hw_spike.py`, `hw_model.py fetch`: Qiskit and a key), `hw_summary.py`, and `hw_fit.py`'s `--per-qubit-readout`.

```sh
cancho build tools/qprofile.cho --std -o qprofile
cancho build tools/qcalib.cho --std -o qcalib
./qcalib < profiles/raw/ibm_perth_props_2024-05-27.json > perth.json       # IBM's published calibration -> a profile
(cat perth.json; echo ---; printf 'dm 3\nh 0\ncx 0 1\ncx 1 2\npurity\n') | ./qprofile | ./qsim   # the circuit, with its noise
```

```sh
cancho build src/*.cho --std -o qsim
printf 'n 2\nh 0\ncx 0 1\n' | ./qsim          # a Bell state

pip install qiskit numpy qiskit-aer qiskit-ibm-runtime   # the last two only for the idle-noise and calibration checks
python3 scripts/gen_reference.py              # regenerate tests/diff/*.ref
CANCHO=path/to/cancho python3 scripts/check_diff.py [--backend llvm]
```

`check_diff.py` is the M1 gate: amplitudes within 1e-12 of Qiskit on every
circuit in `tests/diff/`, measurement bits exact, and the programs in
`tests/trap/` must stop. It needs a cancho built from compiler revision
`3fa3fbb` or later.

`scripts/check_types.py` is the M2 gate: the fixtures in `tests/reject/`
must be refused with exactly the rule tags they name, and the ones in
`tests/accept/` must compile and behave as stated.

`scripts/check_determinism.py [--arm64]` is the M3 gate: every circuit runs
interpreted and compiled, on both backends (and aarch64 under `qemu-user`
with `--arm64`), and the output bytes must match
`tests/golden/outputs.sha256`.

`scripts/check_qasm.py` checks the OpenQASM reader: each file in `tests/qasm/`
is read by Qiskit's parser and by `qsim` and must mean the reference, and
the circuits are written back out by Qiskit and fed to `qsim`. 120 seeded random circuits of `sx`, `sxdg`, `id`, `u2`, `u3`, `u`, `cx` and `h` (the gates of a device's basis and of a general rotation) are written by Qiskit and must give its statevector to 1e-12; three deliberate bugs in the reader (`sx` as `sx` dagger, the order of the `u3` rotations, the angle of `u2`) are each caught.

`examples/vqe/` is a variational quantum eigensolver (`vqe`, `vqe-energy`, `vqe-gradient`, `vqe-sampled`: also with shot noise and read-out error) built on `opt minimize` (BFGS with the exact parameter-shift gradient, Nelder-Mead, or SPSA for the sampled energy) from cancho-opt; `scripts/check_vqe.py` checks it against numpy and scipy (`examples/vqe/README.md`). `examples/qaoa/` is QAOA for MaxCut on a six-vertex graph with the same optimiser (`scripts/check_qaoa.py`, `examples/qaoa/README.md`).

`scripts/check_noise.py` averages noisy runs over thousands of seeds and compares the result with an exact density-matrix calculation.

`scripts/check_schedule.py` checks `sched` against Qiskit's ASAP scheduler.
`scripts/idle_curve.py` writes the T1/T2 decay curves the page shows.
`scripts/check_calibration.py` checks the real-device profile against Aer; `scripts/check_tools.py` checks the cancho tools (`tools/`) against their Python reference implementations.
`scripts/check_profile.py` checks the noise-profile converter and the simulator's use of it against Qiskit.
