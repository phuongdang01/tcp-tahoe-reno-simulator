from __future__ import annotations


class CumulativeReceiver:
    """Track in-order delivery and produce cumulative ACK numbers."""

    def __init__(self) -> None:
        self.next_expected = 0
        self.buffered: set[int] = set()

    def receive(self, sequence: int) -> int:
        if sequence >= self.next_expected:
            self.buffered.add(sequence)
            while self.next_expected in self.buffered:
                self.buffered.remove(self.next_expected)
                self.next_expected += 1
        return self.next_expected
