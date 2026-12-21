"""Ten search teams share a map. Compares ways of syncing it as the radio gets worse.

Each round every device talks to two random others. The network is split in two for part of the
run. Then writing stops, the split heals, and we count rounds until all ten maps agree.
"""

import json
import random
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from statistics import mean

from driftmap import Device

TEAMS, MARKERS, WRITING, SPLIT, SEEDS = 10, 300, 120, (40, 90), 20


def run(method, loss, seed):
    rng = random.Random(seed)
    radio = random.Random(seed + 1000)
    devices = [Device(f"team{i}") for i in range(TEAMS)]
    sent = 0

    def deliver(a, b, data):
        nonlocal sent
        sent += len(data)
        if radio.random() >= loss:
            b.receive(data)

    for round_ in range(WRITING + 400):
        writing = round_ < WRITING
        split = SPLIT[0] <= round_ < SPLIT[1]
        if writing:
            for device in devices:
                x, y = round(rng.uniform(0, 9), 4), round(rng.uniform(0, 9), 4)
                key = f"marker{rng.randrange(MARKERS)}"
                device.set(key, {"x": x, "y": y, "note": rng.choice(["clear", "check", "hazard"])})
                if method == "send once":
                    entry = device.entries[key]
                    body = {"from": device.name, "base": {}, "covers": {}, "seen": {}}
                    data = json.dumps(body | {"entries": [entry]}, separators=(",", ":")).encode()
                    for other in devices:
                        if other is not device and not (split and _cut(device, other)):
                            deliver(device, other, data)
        if method != "send once":
            for device in devices:
                for other in rng.sample([d for d in devices if d is not device], 2):
                    if split and _cut(device, other):
                        continue
                    if method == "whole map":
                        device.peer_seen.pop(other.name, None)
                    deliver(device, other, device.message(other.name))
        if not writing and all(d.view() == devices[0].view() for d in devices):
            return {"agreed": True, "rounds": round_ - WRITING + 1, "megabytes": sent / 1e6}
        if method == "send once" and not writing:
            break
    return {"agreed": False, "rounds": None, "megabytes": sent / 1e6}


def _cut(a, b):
    return (int(a.name[4:]) < TEAMS // 2) != (int(b.name[4:]) < TEAMS // 2)


def average(case):
    loss, method = case
    runs = [run(method, loss, seed) for seed in range(SEEDS)]
    ok = [r["rounds"] for r in runs if r["agreed"]]
    return {
        "loss": loss,
        "method": method,
        "agreed": len(ok),
        "runs": SEEDS,
        "rounds": round(mean(ok), 1) if ok else None,
        "megabytes": round(mean(r["megabytes"] for r in runs), 2),
    }


if __name__ == "__main__":
    cases = product((0, 0.3, 0.6, 0.9), ("send once", "whole map", "driftmap"))
    with ProcessPoolExecutor() as pool:
        table = list(pool.map(average, cases))
    print(*table, sep="\n")
    with open("results.json", "w") as file:
        json.dump(table, file, indent=2)
