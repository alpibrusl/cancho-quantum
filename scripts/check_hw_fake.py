#!/usr/bin/env python3
"""Offline test of `hw_spike.py run`: the whole path to a device, with no account and no device.

    python3 scripts/check_hw_fake.py

It runs `hw_spike.py run --fake FakePerth` (docs/hardware.md): the seven circuits of tests/qasm are transpiled for the fake
device and run on Aer with that device's noise, standing in for the hardware, and on Aer with the same noise again as the
model. The file it writes goes to a temporary directory, not docs/data/hardware. What is checked:

* the file says it is not hardware (`stand_in`, the note), names the fake device and holds the seven circuits;
* every circuit's counts add up to the shots asked for;
* the stand-in and the model are two samples of one noisy distribution, so they are close (total-variation distance under
  0.15; 2026-12-07, 2000 shots: at most 0.074, random5's 32 outcomes);
* the noise is there and grows with the circuit: GHZ states of 2, 3, 5 and 7 qubits are each further from the ideal one
  than the one before, and the 7-qubit one by more than 0.1 (2026-12-07: 0.055, 0.093, 0.160, 0.233; a noiseless
  sample of 2000 shots is about 0.02).

It does not say anything about a real device: that is `hw_spike.py run` with an account, and its results are in docs/hardware.md.
"""
import glob
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hw_spike as hw  # noqa: E402

SHOTS = 2000


def main():
    with tempfile.TemporaryDirectory() as out:
        hw.OUT = out
        sys.argv = ["hw_spike.py", "run", "--fake", "FakePerth", "--shots", str(SHOTS)]
        hw.main()
        files = glob.glob(os.path.join(out, "*.json"))
        assert len(files) == 1, files
        doc = json.load(open(files[0]))

    assert doc["stand_in"] is True and doc["note"].startswith("NOT hardware"), (doc["stand_in"], doc["note"])
    assert doc["device"] == "fake_perth" and doc["shots"] == SHOTS, (doc["device"], doc["shots"])
    by_name = {r["circuit"]: r for r in doc["circuits"]}
    assert sorted(by_name) == sorted(hw.CIRCUITS), sorted(by_name)
    print(f"ok   the file says it is not hardware, names {doc['device']} and holds the {len(by_name)} circuits")

    for name, r in by_name.items():
        assert sum(r["device"].values()) == SHOTS and sum(r["aer_noise"].values()) == SHOTS, name
    print(f"ok   every circuit's counts add up to {SHOTS}")

    worst = max((hw.tvd(hw.normal(r["device"]), hw.normal(r["aer_noise"])), name) for name, r in by_name.items())
    assert worst[0] < 0.15, worst
    print(f"ok   the stand-in and the model agree: largest distance {worst[0]:.4f} ({worst[1]})")

    ghz = [hw.tvd(by_name[n]["ideal"], hw.normal(by_name[n]["device"])) for n in ("bell", "ghz3", "ghz5", "ghz7")]
    assert all(a < b for a, b in zip(ghz, ghz[1:])) and ghz[-1] > 0.1, ghz
    print("ok   the noise grows with the GHZ state: " + ", ".join(f"{d:.3f}" for d in ghz))
    return 0


if __name__ == "__main__":
    sys.exit(main())
