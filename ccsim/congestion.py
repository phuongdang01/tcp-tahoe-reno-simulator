from __future__ import annotations

from typing import Literal

Algorithm = Literal["tahoe", "reno"]


class CongestionController:
    """TCP Tahoe/Reno congestion-window state and loss response."""

    def __init__(self, algorithm: Algorithm, initial_cwnd: float, initial_ssthresh: float):
        self.algorithm = algorithm
        self.cwnd = initial_cwnd
        self.ssthresh = initial_ssthresh
        self.duplicate_acks = 0
        self.in_fast_recovery = False

    def on_ack(self, newly_acked: int) -> None:
        self.duplicate_acks = 0
        if self.in_fast_recovery:
            self.cwnd = self.ssthresh
            self.in_fast_recovery = False
            return

        for _ in range(newly_acked):
            if self.cwnd < self.ssthresh:
                self.cwnd += 1
            else:
                self.cwnd += 1 / self.cwnd

    def on_duplicate_ack(self) -> bool:
        self.duplicate_acks += 1
        if self.duplicate_acks == 3:
            self.ssthresh = max(self.cwnd / 2, 2)
            if self.algorithm == "tahoe":
                self.cwnd = 1.0
                self.in_fast_recovery = False
            else:
                self.cwnd = self.ssthresh + 3
                self.in_fast_recovery = True
            return True

        if self.in_fast_recovery and self.algorithm == "reno":
            self.cwnd += 1
        return False

    def on_timeout(self) -> None:
        self.ssthresh = max(self.cwnd / 2, 2)
        self.cwnd = 1.0
        self.duplicate_acks = 0
        self.in_fast_recovery = False
