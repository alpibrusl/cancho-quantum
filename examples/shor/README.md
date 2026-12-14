# Shor's algorithm in cancho: a toy RSA key broken, gate by gate

`shor` factors an RSA modulus of up to 8 bits by Shor's algorithm on `qsim`'s state vector, rebuilds the private key
from the factors, and decrypts. The quantum part is given only `N` and a base. Its modular multiplication is
Beauregard's circuit, built from gates for any `N` (no "compiled" circuit that already knows the period). The design,
the checks and what they found are in [`docs/shor.md`](../../docs/shor.md).

```
C=cancho
$C build src/complex.cho src/gates.cho src/state.cho src/measure.cho src/dump.cho src/profile.cho \
    examples/shor/circuit.cho examples/shor/shor.cho --std -o shor
./shor --modulus 247 --a 2 --seed 11 --exponent 5 --cipher 11,0,101,203,36,18,171,52,105,224
{"run":1,"a":2,"bits":"0011100011100000","y":1820,"t":16,"period":36,"factor":19,"gates":60491}
{"modulus":247,"factors":[13,19],"runs":1,"qubits":19,"gates":60491,"exponent":5,"private":173,"plaintext":[7,0,17,21,4,18,19,13,14,22]}
```

The plaintext is `HARVESTNOW` (A = 0). The run took 23 s on 19 qubits. Checked by `scripts/check_shor.py`:
- the circuit, against Qiskit alone;
- `qsim`'s amplitudes, against Qiskit's;
- the measured bits, against the exact distribution;
- the decryption, for six moduli;
- thirteen refusals.

It does not show that RSA-2048 falls. The same construction needs 4,099 error-corrected qubits and on the order of
10^10 gates for that ([`docs/shor.md`](../../docs/shor.md), section 6).

## On a GPU

[`gpu/`](gpu/) runs the same circuit on an Apple GPU, in single precision, for moduli up to 12 bits. With the same
options it prints the same lines as `shor` (compared up to 10 bits). One run each on an M4 Max:
899 = 29 x 31 in 16 s (23 qubits), 3599 = 59 x 61 in 739 s (27 qubits). Measurements and limits:
[`docs/shor-gpu.md`](../../docs/shor-gpu.md).
