# Shor's algorithm breaks a toy RSA key

Sections 1 to 6 were written before the code (design before code, claims measured); section 7 is what was measured. Asked on 2026-12-07: a test in which a quantum
computer decrypts. Here that is Shor's algorithm, run gate by gate on `qsim`'s state vector. It factors a small RSA
modulus, the private key is rebuilt from the factors, and a ciphertext made with the public key alone is decrypted.
Claims are **[measured]** (run, with what was run), **[read]** (from a source named beside it) or **[choice]**.

## 1. What must not be cheated

Every small "Shor" demonstration so far has a known trap: a circuit built knowing the answer. One example is a
modular exponentiation compiled down to the few states the period visits. That only factors a number that was
already factored (Smolin, Smith and Vargo, "Pretending to factor large numbers on a quantum computer", 2013; **not
read here**, cited for the term "compiled Shor"). So:

- **The quantum part is given only what an attacker has:** `N`, a base `a`, and what is computed from them in
  polynomial time (`a^(2^k) mod N` by squaring, `a^-1 mod N` by Euclid). Never `p`, `q`, the period or `phi(N)`.
- **The modular multiplication is built from gates**, from the textbook construction for any `N`: Beauregard's
  circuit (2003, `quant-ph/0205095`), which follows Draper's adder in Fourier space. It is not a permutation applied
  by the simulator. The same code builds the circuit for 15, 21, 35 or 247.
- **The period comes out of measurements**: the classical part sees only bits drawn from the state, then continued
  fractions, then `gcd`, as in Shor's paper.

## 2. The circuit

**[choice]** Beauregard's `2n + 3` qubits for an `n`-bit `N`:

| qubits | what |
|---|---|
| `0 .. n-1` | `x`, the register `a^k mod N` lives in, starting at 1 |
| `n .. 2n` | `b`, `n + 1` qubits, an accumulator kept in Fourier space |
| `2n + 1` | one ancilla, the modular adder's sign bit |
| `2n + 2` | the one control qubit of the phase estimation |

The `2n` bits of the phase are read with **one** control qubit, reused `2n` times: the semiclassical inverse QFT of
Griffiths and Niu. At step `k` the control is reset, put in `|+>`, and controls `U^(2^(2n-1-k))`. A phase undoes the
bits already read. Then it is measured: `y_k`. Its distribution is the full register's (`2n` counting qubits), which
is what makes `N = 21` (13 qubits) fit where the full-register version would need 22.

The pieces, each its own function of `examples/shor/circuit.cho`:

- **`qft` / `iqft`** on `b`, without swaps: qubit `j` ends with phase `exp(2πi·B/2^(j+1))`.
- **`phi_add(c)`**: adding a constant `c` in Fourier space is one phase gate per qubit, `P(2π·c/2^(j+1))`. It can have
  zero, one or two controls (`p`, `cp`, and a doubly controlled phase `ccp`).
- **`mod_add(a, N)`**, controlled by two qubits: Beauregard's figure 5. Add `a`, subtract `N`, copy the sign to the
  ancilla, add `N` back if negative, then uncompute the ancilla. Thirteen steps.
- **`c_mult(a, N)`**: `|c, x, b> -> |c, x, b + c·a·x mod N>`, as `n` modular additions of `2^i·a mod N` controlled by
  `c` and `x_i`.
- **`c_u(a)`**: `c_mult(a)`, then a controlled swap of `x` and `b`, then the inverse of `c_mult(a^-1)`. So
  `|x> -> |a·x mod N>` with `b` back at 0.

The circuit is made as a list of operations, which are numbers. The inverse is the list reversed with every phase
negated. The list is applied with `qc.gates` (`h`, `x`, `cx`, `p`, `cp`, `cswap`), plus `ccp`, which is written here.
Angles are `π·2m/2^d` with integers `m` and `d`, so another program can compute the same doubles.

## 3. The classical part

- **Before the quantum part**: refuse an even `N` and a perfect power, as Shor's algorithm does by classical means.
  Draw `a` from the seed. If `gcd(a, N) > 1`, that is a factor found without the quantum part, and it is reported as
  such.
- **After**: `y / 2^(2n)` by continued fractions; each denominator `k < N`, and `2k`, `3k`, `4k`, is kept only if
  `a^r = 1 mod N`. `y = 0` is a run that failed: it says nothing about the period. Trying every multiple of its one
  denominator, 1, would be the classical search for the period that the quantum part is there to avoid. The first
  version did exactly that, and "factored" 21 and 35 from `y = 0`; it was caught by reading its output. An odd `r`, or `a^(r/2) = -1 mod N`, means another run. Otherwise the factors are
  `gcd(a^(r/2) ± 1, N)`.
- **The key**: `phi = (p-1)(q-1)`, `d = e^-1 mod phi`, and each ciphertext block `c^d mod N`. The ciphertext is made
  by the check script with Python's `pow(m, e, N)`, from the public key only.

## 4. The program

`shor --modulus N [--exponent E --cipher C1,C2,...] [--a A] [--seed S] [--runs R]` prints one JSON line a run (the
base, the bits, the period found or why not) and one at the end (the factors, `d`, the plaintext blocks). `--ops K`
prints the operations of `c_u(a^(2^K))`, applies them to a test state (`H` on the control and on every `x` qubit),
and prints that state's amplitudes, for the check. `N` is 15 to 255: at most 19 qubits, 8 MB of state.

## 5. How it is judged (written before the code)

- **The circuit is modular multiplication, by Qiskit, without `qsim`.** `scripts/check_shor.py` reads the operations
  `--ops` prints into a Qiskit circuit. With Qiskit's `Statevector` it checks that, for every `x < N` with the control
  set, the circuit sends `|x>` to `|a·x mod N>` with `b` and the ancilla back at 0, and leaves `x` alone with the
  control clear. This is for `N = 15, 21, 35` and every `K`.
- **`qsim` applies them as Qiskit does**: the amplitudes `--ops` prints match Qiskit's for the same operations on the
  same state, to 1e-10.
- **The bits come from the right distribution.** For `N = 15` and `21`, the exact distribution of `y` is computed with
  numpy from the period-finding state written down directly, with no circuit. The frequency of each `y` over many
  runs must be within its sampling error, and no `y` of probability zero may appear.
- **It decrypts.** Moduli of two primes (15, 21, 35, 77, ...): the factors found are `p` and `q`, and the plaintext is
  what was encrypted.
- **Refusals**: an even `N`, a perfect power, `N` outside 15 to 255, a ciphertext block not below `N`. Each is
  refused with a message and status 2, and none traps.

## 6. What it does not show

- **That RSA-2048 is broken.** The same construction for a 2,048-bit `N` needs `2n + 3 = 4,099` logical qubits and
  about `n^3`, some 10^10, gates. Logical qubits are error-corrected; each is many physical ones. Published estimates
  of the physical machine (Gidney and Ekerå 2019; Gidney 2025) are **not read here** and not quoted.
- **Elliptic curves.** X25519 and Ed25519, what cancho-ssh signs and exchanges with, fall to Shor's discrete-log
  variant, not to factoring; this does not build it. ML-KEM, the other half of cancho-ssh's hybrid, is not known to
  fall to either.
- **Noise.** The run is exact. `qsim`'s noise models could be put on it; a circuit of 10^4 gates under today's error
  rates would give noise.

## 7. Measured

On Linux x86-64 (4 cores), with cancho at `d826520` (default backend), Qiskit 2.6.3 and numpy as the oracles.
`CANCHO=... python3 scripts/check_shor.py` passes all 29 of its checks in 1 min 43 s:

- **The circuit is modular multiplication, by Qiskit alone.** For N = 15, 21 and 35, every `c_u(a^(2^K))` (8, 10 and 12
  circuits) sends every `|x>`, x < N, to `|a^(2^K)·x mod N>` with the control set and leaves it alone without, with
  `b` and the ancilla back at 0: a superposition of every valid input with distinct amplitudes, evolved by Qiskit's
  `Statevector`.
- **`qsim` applies the operations as Qiskit does**: worst amplitude difference 6.5e-16.
- **The bits are drawn from phase estimation's distribution**: N = 15 (a = 7, 1,500 runs) chi-square 1.3 on 3 degrees
  of freedom; N = 21 (a = 2, 600 runs) 12.4 on 10. No y of probability zero appeared.
- **It decrypts**:

| N | p · q | qubits | runs | gates | d |
|---|---|---|---|---|---|
| 15 | 3 · 5 | 11 | 3 | 17,898 | 3 |
| 21 | 3 · 7 | 13 | 1 | 12,230 | 5 |
| 35 | 5 · 7 | 15 | 1 | 22,654 | 5 |
| 55 | 5 · 11 | 15 | 2 | 45,352 | 27 |
| 77 | 7 · 11 | 17 | 1 | 38,197 | 43 |
| 247 | 13 · 19 | 19 | 1 | 60,491 | 173 |

  `HARVEST`, encrypted under (77, 7) as `28,0,52,21,60,39,68`, decrypts to `HARVEST`. `HARVESTNOW` under (247, 5) as
  `11,0,101,203,36,18,171,52,105,224` decrypts to it in 23 s on 19 qubits (one run; `--long` runs it).
- **Refusals**: thirteen bad command lines, each status 2 with a message.

What the checks are worth:

- **A cheat in the first version, caught by reading its output.** The continued-fraction step tried every multiple of a
  denominator. From `y = 0` (denominator 1) that is trying every r: a classical search for the period. N = 21 and 35
  "factored" from runs that had measured nothing. Now `y = 0` is a failed run, and only 2k, 3k and 4k are tried.
- **One mutant, by hand**: the semiclassical phase correction removed. The N = 21 distribution check fails (chi-square
  2,174 against a limit of 32.4). The N = 15 check cannot: its period is 4, so every phase is exact and nothing needs
  correcting. **Every decryption still succeeded**, in more runs (N = 77 took 3 instead of 1). Factoring is
  forgiving, since a run that fails is drawn again. So "it decrypts" alone would not have shown the circuit right; the
  distribution check is what does.
- **Not measured**: the `--backend llvm` time, which `docs/benchmark.md` finds 3 to 6 times faster for large circuits.
