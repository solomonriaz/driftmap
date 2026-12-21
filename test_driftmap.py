import random

import pytest

from driftmap import Device


def sync(devices, rounds=1, limit=None):
    for _ in range(rounds):
        for a in devices:
            for b in devices:
                if a is not b:
                    b.receive(a.message(b.name, limit))


def agree(devices):
    return all(d.view() == devices[0].view() for d in devices)


def test_a_write_reaches_everyone():
    a, b, c = devices = [Device(n) for n in "abc"]
    a.set("camp", [1, 2])
    b.set("bridge", "out")
    sync(devices, 2)
    assert a.view() == b.view() == c.view() == {"camp": [1, 2], "bridge": "out"}


def test_the_later_write_wins_and_deletes_stick():
    a, b = devices = [Device("a"), Device("b")]
    a.set("x", 1)
    sync(devices)
    b.set("x", 2)
    old = a.message("b")
    b.delete("x")
    b.receive(old)
    sync(devices, 2)
    assert a.view() == b.view() == {}


def test_nothing_is_sent_twice_once_confirmed():
    devices = [Device("a"), Device("b")]
    a = devices[0]
    a.set("x", 1)
    sync(devices, 2)
    assert b'"entries":[]' in a.message("b")


@pytest.mark.parametrize("limit", [None, 1, 3])
@pytest.mark.parametrize("seed", range(60))
def test_devices_agree_after_loss_repeats_reordering_and_a_split(seed, limit):
    rng = random.Random(seed)
    devices = [Device(f"d{i}") for i in range(5)]
    half = {"d0", "d1"}
    air = []  # messages under way, in no particular order
    last = {}
    for step in range(300):
        writer = rng.choice(devices)
        if rng.random() < 0.4:
            key = f"k{rng.randrange(12)}"
            if rng.random() < 0.25:
                writer.delete(key)
            else:
                writer.set(key, step)
        a, b = rng.sample(devices, 2)
        cut = 100 < step < 200 and (a.name in half) != (b.name in half)
        if not cut and rng.random() > 0.5:
            air += [(b, a.message(b.name, limit))] * rng.choice([1, 1, 2])
        if air and rng.random() < 0.7:
            target, data = air.pop(rng.randrange(len(air)))
            target.receive(data)
    for device in devices:
        for entry in device.entries.values():
            last[entry.key] = max(last.get(entry.key, entry), entry, key=lambda e: e[:3])
    for target, data in air:
        target.receive(data)
    sync(devices, 80 if limit else 6, limit)
    assert agree(devices)
    # Agreeing is not enough: the newest write anyone had must have survived.
    assert devices[0].view() == {k: e.value for k, e in sorted(last.items()) if e.value is not None}


def test_none_is_refused():
    with pytest.raises(ValueError):
        Device("a").set("x", None)
