#!/usr/bin/env python3
"""`examples/shor` against Qiskit and numpy (docs/shor.md, section 5).

    CANCHO=path/to/cancho python3 scripts/check_shor.py [--long]

  1. The circuit is modular multiplication, judged by Qiskit alone. The operations `shor --ops K` prints for
     a^(2^K) mod N are read into a Qiskit circuit. Qiskit's Statevector then evolves one state that is a superposition,
     with distinct amplitudes, of every valid input: control 0 or 1, x < N, b = 0, ancilla 0. The result must be the
     same amplitudes moved to |x> -> |a^(2^K)·x mod N> where the control is 1, and left in place where it is 0.
     This is for N = 15, 21 and 35, every K.
  2. `qsim`'s gates apply those operations as Qiskit does: the amplitudes `--ops K` prints equal Qiskit's for the same
     circuit on the same state (H on the control and on every qubit of x) to 1e-10.
  3. The bits come from the right distribution. The first run's y over many seeds is compared with the exact
     distribution of phase estimation, computed with numpy from the period, which is found here by brute force: the
     oracle may know the answer, the program may not. The comparison is a chi-square over pooled bins, and no y of
     probability zero may appear. For N = 15 (a = 7) and N = 21 (a = 2).
  4. It decrypts. For moduli of two primes, a ciphertext made here with pow(m, e, N): the factors and the plaintext must
     be right. `--long` adds 247 = 13 · 19, the largest, on 19 qubits.
  5. Refusals: status 2 and a message, never a trap.
"""
import json
import math
import os
import subprocess
import sys
import tempfile

import numpy as np
from qiskit import QuantumCircuit
from qiskit.circuit.library import MCPhaseGate
from qiskit.quantum_info import Statevector

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CANCHO = os.environ.get("CANCHO", "cancho")
LONG = "--long" in sys.argv
bad = 0


def check(name, ok, detail=""):
    global bad
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f": {detail}"))
    if not ok:
        bad += 1


def build():
    exe = os.path.join(tempfile.mkdtemp(prefix="shor-"), "shor")
    files = [os.path.join(ROOT, f) for f in ("src/complex.cho", "src/gates.cho", "src/state.cho", "src/measure.cho", "src/dump.cho",
                                            "src/profile.cho", "examples/shor/circuit.cho", "examples/shor/shor.cho")]
    r = subprocess.run([CANCHO, "build", *files, "--std", "-o", exe], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"cannot build examples/shor:\n{r.stderr[-1000:]}")
    return exe


SHOR = build()


def run(*args):
    return subprocess.run([SHOR, *map(str, args)], capture_output=True, text=True)


def angle(m, d):
    # the program's `gates.angle(2m, 2^d)`: pi * num / den, in that order
    return math.pi * (2 * m) / (1 << d)


def read_ops(text):
    lines = text.splitlines()
    head = lines[0].split()
    qubits, multiplier = int(head[1]), int(head[3])
    ops, amps = [], {}
    for line in lines[1:]:
        w = line.split()
        if w[0] == "op":
            ops.append(tuple(int(v) for v in w[1:]))
        elif w[0] == "amp":
            amps[int(w[1])] = complex(float(w[2]), float(w[3]))
    return qubits, multiplier, ops, amps


def circuit_of(qubits, ops):
    qc = QuantumCircuit(qubits)
    for kind, a, b, c, m, d in ops:
        if kind == 1:
            qc.h(a)
        elif kind == 2:
            qc.x(a)
        elif kind == 3:
            qc.cx(a, b)
        elif kind == 4:
            qc.p(angle(m, d), a)
        elif kind == 5:
            qc.cp(angle(m, d), a, b)
        elif kind == 6:
            qc.append(MCPhaseGate(angle(m, d), 2), [a, b, c])
        elif kind == 7:
            qc.cswap(a, b, c)
        else:
            raise ValueError(kind)
    return qc


# 1 and 2: the circuit, by Qiskit, and qsim's application of it
rng = np.random.default_rng(20261207)
for modulus, a in ((15, 7), (21, 2), (35, 2)):
    n = modulus.bit_length()
    control = 2 * n + 2
    worst = 0.0
    wrong = []
    for k in range(2 * n):
        r = run("--modulus", modulus, "--a", a, "--ops", k)
        if r.returncode:
            wrong.append(f"K={k}: status {r.returncode} {r.stderr}")
            continue
        qubits, mult, ops, amps = read_ops(r.stdout)
        if mult != pow(a, 1 << k, modulus) or qubits != 2 * n + 3:
            wrong.append(f"K={k}: multiplier {mult}, qubits {qubits}")
        qc = circuit_of(qubits, ops)
        # 1: every valid input at once, each with its own amplitude
        dim = 1 << qubits
        start = np.zeros(dim, dtype=complex)
        want = np.zeros(dim, dtype=complex)
        for ctl in (0, 1):
            for x in range(modulus):
                amp = complex(rng.normal(), rng.normal())
                start[x | ctl << control] = amp
                y = mult * x % modulus if ctl else x
                want[y | ctl << control] = amp
        norm = np.linalg.norm(start)
        got = Statevector(start / norm).evolve(qc).data
        err = np.max(np.abs(got - want / norm))
        if err > 1e-10:
            wrong.append(f"K={k}: Qiskit says the circuit is not multiplication by {mult} (max error {err:.2e})")
        # 2: qsim against Qiskit on H|0> on the control and x
        prep = QuantumCircuit(qubits)
        prep.h(control)
        for q in range(n):
            prep.h(q)
        ref = Statevector(prep.compose(qc)).data
        mine = np.array([amps.get(i, 0j) for i in range(dim)])
        worst = max(worst, float(np.max(np.abs(ref - mine))))
    check(f"N={modulus} a={a}: every c_u(a^(2^K)) is |x> -> |a^(2^K) x mod N>, by Qiskit ({2 * n} circuits)", not wrong, "; ".join(wrong[:3]))
    check(f"N={modulus} a={a}: qsim's amplitudes equal Qiskit's for the same operations (worst {worst:.1e})", worst <= 1e-10, f"{worst:.2e}")


# 3: the distribution of the first run's y
def exact_distribution(modulus, a, t):
    r = 1
    while pow(a, r, modulus) != 1:
        r += 1
    size = 1 << t
    probs = np.zeros(size)
    ks = np.arange(size)
    for j in range(r):
        sel = (ks % r) == j
        vec = np.zeros(size, dtype=complex)
        vec[ks[sel]] = 1.0
        # amplitude of y: (1/2^t) sum_k e^{-2 pi i k y / 2^t}, which is the FFT
        probs += np.abs(np.fft.fft(vec) / size) ** 2
    return probs, r


for modulus, a, shots in ((15, 7, 1500), (21, 2, 600)):
    n = modulus.bit_length()
    t = 2 * n
    probs, period = exact_distribution(modulus, a, t)
    counts = np.zeros(1 << t)
    for seed in range(1, shots + 1):
        r = run("--modulus", modulus, "--a", a, "--seed", seed, "--runs", 1)
        first = json.loads(r.stdout.splitlines()[0])
        counts[first["y"]] += 1
    impossible = [int(y) for y in np.nonzero(counts)[0] if probs[y] < 1e-12]
    expected = probs * shots
    # pool the bins expected below 5 into one
    big = expected >= 5
    obs = list(counts[big]) + [counts[~big].sum()]
    exp = list(expected[big]) + [expected[~big].sum()]
    pairs = [(o, e) for o, e in zip(obs, exp) if e > 0]
    chi2 = sum((o - e) ** 2 / e for o, e in pairs)
    dof = len(pairs) - 1
    limit = dof + 5 * math.sqrt(2 * dof)
    check(f"N={modulus} a={a}: {shots} runs, no y of probability zero (period {period})", not impossible, str(impossible[:5]))
    check(f"N={modulus} a={a}: chi-square {chi2:.1f} on {dof} degrees of freedom, below {limit:.1f}", chi2 < limit, f"{chi2:.1f}")


# 4: it decrypts
cases = [(15, 3, 7, 3, 5), (21, 5, 2, 3, 7), (35, 5, 2, 5, 7), (55, 3, 2, 5, 11), (77, 7, 2, 7, 11)]
if LONG:
    cases.append((247, 5, 2, 13, 19))
for modulus, e, a, p, q in cases:
    message = [int(v) for v in rng.integers(0, modulus, size=6)]
    cipher = [pow(m, e, modulus) for m in message]
    r = run("--modulus", modulus, "--a", a, "--seed", 11, "--runs", 16, "--exponent", e, "--cipher", ",".join(map(str, cipher)))
    lines = r.stdout.splitlines()
    final = json.loads(lines[-1]) if lines else {}
    quantum = any("bits" in json.loads(l) for l in lines[:-1])
    ok = r.returncode == 0 and final.get("factors") == [p, q] and final.get("plaintext") == message and quantum
    check(f"N={modulus}: factored as {p} x {q} by period finding ({final.get('runs')} runs, {final.get('qubits')} qubits, "
          f"{final.get('gates')} gates), d = {final.get('private')}, plaintext as encrypted", ok, r.stdout[-400:] + r.stderr)

# the message as letters, for the README
word = "HARVEST"
cipher = [pow(ord(c) - 65, 7, 77) for c in word]
r = run("--modulus", 77, "--a", 2, "--seed", 11, "--runs", 16, "--exponent", 7, "--cipher", ",".join(map(str, cipher)))
plain = json.loads(r.stdout.splitlines()[-1]).get("plaintext", [])
check(f"N=77: {cipher} decrypts to {''.join(chr(65 + v) for v in plain)!r}", plain == [ord(c) - 65 for c in word], r.stdout)

# 5: refusals
for args in (["--modulus", 16], ["--modulus", 25], ["--modulus", 125], ["--modulus", 13], ["--modulus", 257],
             ["--modulus", 15, "--a", 1], ["--modulus", 15, "--exponent", 3, "--cipher", "15"], ["--modulus", 15, "--exponent", 3],
             ["--modulus", 15, "--ops", 8], ["--modulus", 15, "--seed", 0], ["--modulus", 15, "--bogus", 1], ["--modulus"], ["--modulus", "x5"]):
    r = run(*args)
    check(f"refused: shor {' '.join(map(str, args))}", r.returncode == 2 and r.stderr.startswith("shor: "), f"status {r.returncode} {r.stderr!r}")

print(f"{bad} failed" if bad else "all passed")
sys.exit(1 if bad else 0)
