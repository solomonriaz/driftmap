# driftmap

[![tests](https://github.com/solomonriaz/driftmap/actions/workflows/tests.yml/badge.svg)](https://github.com/solomonriaz/driftmap/actions/workflows/tests.yml)

A shared map for teams that keep losing radio contact. Everyone holds a full
copy and can write at any time. Messages can get lost, arrive twice or in the
wrong order, and the map still ends up the same on every device. On a good link
it sends 5 times less data than passing the whole map around, and it takes no
longer.

```python
from driftmap import Device

north, south = Device("north"), Device("south")
north.set("bridge", "washed out")
south.set("camp", [40.7, -73.9])

south.receive(north.message("south"))  # bytes, over any link you have
north.receive(south.message("north"))
north.view() == south.view()  # True
```

## Inspired by Anduril

Anduril's [Lattice Mesh](https://www.anduril.com/lattice/lattice-mesh) is a
decentralized network that shares data between many devices when connections
are poor. The problem behind it interests me: how do devices agree when there is
no server and no reliable link? This is a small answer to it, and the example
I had in mind is a search and rescue team in the mountains.

This is an independent project. It is not affiliated with Anduril and uses
nothing of theirs.

## How it works

It is a last-writer-wins map kept in sync with deltas
([Almeida, Shoker and Baquero, 2018](https://arxiv.org/abs/1603.01529)).

- Every write gets a number from its author and a logical clock, so all
  devices pick the same winner when two people change the same key.
- Every message says how far the sender has followed each author. A neighbour
  can then send only what is missing.
- A message also says what it assumes the receiver already has. If an earlier
  message got lost, the receiver keeps the new entries but does not claim to
  be up to date, so the gap is filled later.

With `message(to, limit=10)` a long backlog goes out in small pieces.

## Results

From `results.json`, written by `python benchmark.py`. Ten teams, 300 markers,
1,200 writes. Each team talks to two random others per round, and the network
is cut in half for 50 of the 120 rounds. Then writing stops, and we count the
rounds until all ten maps are equal. Averages of 20 runs.

| Messages lost | Method | Runs that agreed | Rounds to agree | Data sent |
|---:|---|---:|---:|---:|
| 0% | send each write once | 0 of 20 | | 1.1 MB |
| 0% | whole map | 20 of 20 | 2.4 | 27.2 MB |
| 0% | **driftmap** | 20 of 20 | 2.4 | **5.3 MB** |
| 30% | whole map | 20 of 20 | 4.2 | 27.7 MB |
| 30% | **driftmap** | 20 of 20 | 4.2 | **7.1 MB** |
| 60% | whole map | 20 of 20 | 8.6 | 29.0 MB |
| 60% | **driftmap** | 20 of 20 | 8.6 | **10.8 MB** |
| 90% | whole map | 20 of 20 | 35.6 | 36.5 MB |
| 90% | **driftmap** | 20 of 20 | 35.6 | **24.1 MB** |

Sending each write once is by far the cheapest, and it never worked: nobody
repeats what was missed during the split.

The saving shrinks as the radio gets worse. A device resends everything the
other side has not confirmed, and at 90% loss confirmations rarely arrive.

The tests also run 180 random histories with loss, repeats, reordering and a
split. They check that all devices agree, and that the newest write anyone had
is the one that survived.

## Run it

```bash
pip install -e ".[dev]"   # no dependencies besides the test tools
python benchmark.py       # 20 seconds
pytest -q
```

## Limitations

- When two people change the same key, one change wins and the other is gone.
- Deleted keys leave a small marker behind forever.
- Messages are plain JSON. They are not signed or encrypted, so anyone on the
  link could write to the map.
- A device that restarts must keep its state. If it forgets its own counter,
  it will reuse numbers.

## License

MIT, for the code in this repository.
