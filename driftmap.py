"""A shared map for people who keep losing radio contact.

Every device holds a full copy and can write at any time. Devices swap messages that may be lost,
repeated or arrive in any order, and end up with the same map once enough of them get through.

This is a last-writer-wins map kept in sync with deltas (Almeida, Shoker and Baquero, "Delta State
Replicated Data Types", 2018). Each write gets a number from its device. A device remembers how far
it has followed every other one, so a neighbour can send it only what it is missing.
"""

from __future__ import annotations

import json
from typing import Any, NamedTuple


class Entry(NamedTuple):
    clock: int  # Lamport time: later than everything its author had seen
    author: str
    number: int  # the author's own count of writes
    key: str
    value: Any  # None marks a deleted key


class Device:
    def __init__(self, name: str) -> None:
        self.name = name
        self.clock = 0
        self.entries: dict[str, Entry] = {}
        self.seen: dict[str, int] = {}  # author -> every write up to this number is covered
        self.peer_seen: dict[str, dict[str, int]] = {}  # what each neighbour last said it had

    def set(self, key: str, value: Any) -> None:
        if value is None:
            raise ValueError("None marks a deleted key, use delete()")
        self._write(key, value)

    def delete(self, key: str) -> None:
        self._write(key, None)

    def view(self) -> dict[str, Any]:
        return {k: e.value for k, e in sorted(self.entries.items()) if e.value is not None}

    def message(self, to: str, limit: int | None = None) -> bytes:
        """What `to` is missing, as far as this device knows. With a limit, the oldest entries go
        first and the rest follow once `to` has confirmed them."""
        base = self.peer_seen.get(to, {})
        missing = sorted(
            (e for e in self.entries.values() if e.number > base.get(e.author, 0)),
            key=lambda e: (e.author, e.number),
        )
        covers = dict(self.seen)
        if limit is not None and len(missing) > limit:
            for left_out in reversed(missing[limit:]):
                covers[left_out.author] = left_out.number - 1
            missing = missing[:limit]
        # `covers` holds for the receiver only if it already has `base`.
        body = {"from": self.name, "base": base, "covers": covers, "seen": self.seen}
        return json.dumps(body | {"entries": missing}, separators=(",", ":")).encode()

    def receive(self, data: bytes) -> None:
        body = json.loads(data)
        for entry in (Entry(*raw) for raw in body["entries"]):
            self._merge(entry)
        if all(self.seen.get(a, 0) >= n for a, n in body["base"].items()):
            _join(self.seen, body["covers"])
        # Messages can arrive out of order, and what a neighbour has only ever grows.
        _join(self.peer_seen.setdefault(body["from"], {}), body["seen"])

    def _write(self, key: str, value: Any) -> None:
        self.clock += 1
        number = self.seen.get(self.name, 0) + 1
        self.seen[self.name] = number
        self._merge(Entry(self.clock, self.name, number, key, value))

    def _merge(self, entry: Entry) -> None:
        self.clock = max(self.clock, entry.clock)
        current = self.entries.get(entry.key)
        # Clock first, then name: every device picks the same winner.
        if current is None or entry[:3] > current[:3]:
            self.entries[entry.key] = entry


def _join(into: dict[str, int], other: dict[str, int]) -> None:
    for author, number in other.items():
        into[author] = max(into.get(author, 0), number)
