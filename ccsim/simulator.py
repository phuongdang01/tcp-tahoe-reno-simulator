from __future__ import annotations

import csv
import heapq
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .channel import SimulationChannel
from .congestion import CongestionController
from .protocol import CumulativeReceiver

Algorithm = Literal["tahoe", "reno"]
Scenario = Literal["clean", "single-loss", "burst-loss", "random"]
LOG_FIELDS = ["time_ms", "proto", "event", "seq", "ack", "cwnd", "ssthresh", "in_flight"]


@dataclass(frozen=True)
class SimulationConfig:
    algorithm: Algorithm = "tahoe"
    scenario: Scenario = "single-loss"
    packet_count: int = 100
    mss_bytes: int = 1000
    initial_cwnd: float = 1.0
    initial_ssthresh: float = 16.0
    rto_ms: int = 500
    one_way_delay_ms: int = 50
    jitter_ms: int = 0
    data_loss_probability: float = 0.0
    ack_loss_probability: float = 0.0
    seed: int = 7

    def validate(self) -> None:
        if self.algorithm not in ("tahoe", "reno"):
            raise ValueError("algorithm must be 'tahoe' or 'reno'")
        if self.scenario not in ("clean", "single-loss", "burst-loss", "random"):
            raise ValueError("unknown scenario")
        if self.packet_count < 1 or self.mss_bytes < 1:
            raise ValueError("packet_count and mss_bytes must be positive")
        if self.initial_cwnd < 1 or self.initial_ssthresh < 2:
            raise ValueError("initial_cwnd must be >= 1 and initial_ssthresh >= 2")
        if self.rto_ms <= 0 or self.one_way_delay_ms < 0 or self.jitter_ms < 0:
            raise ValueError("timer and delay values are out of range")
        if not 0 <= self.data_loss_probability <= 1:
            raise ValueError("data_loss_probability must be between 0 and 1")
        if not 0 <= self.ack_loss_probability <= 1:
            raise ValueError("ack_loss_probability must be between 0 and 1")


@dataclass
class SimulationResult:
    config: SimulationConfig
    rows: list[dict[str, object]]
    completion_time_ms: int
    retransmissions: int
    timeouts: int
    delivered_packets: int

    @property
    def goodput_mbps(self) -> float:
        if self.completion_time_ms <= 0:
            return 0.0
        return self.delivered_packets * self.config.mss_bytes * 8 / self.completion_time_ms / 1000

    def write_csv(self, path: str | Path) -> None:
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("w", newline="", encoding="utf-8") as output:
            writer = csv.DictWriter(output, fieldnames=LOG_FIELDS)
            writer.writeheader()
            writer.writerows(self.rows)


class CongestionSimulator:
    """A deterministic, packet-level model; delays are simulated, not wall-clock."""

    def __init__(self, config: SimulationConfig):
        config.validate()
        self.config = config
        rng = random.Random(config.seed)
        self.channel = SimulationChannel(
            scenario=config.scenario,
            data_loss_probability=config.data_loss_probability,
            ack_loss_probability=config.ack_loss_probability,
            one_way_delay_ms=config.one_way_delay_ms,
            jitter_ms=config.jitter_ms,
            rng=rng,
        )
        self.congestion = CongestionController(
            config.algorithm, config.initial_cwnd, config.initial_ssthresh
        )
        self.now = 0
        self.events: list[tuple[int, int, str, int, int]] = []
        self.event_order = 0
        self.rows: list[dict[str, object]] = []
        self.base = 0
        self.next_seq = 0
        self.receiver = CumulativeReceiver()
        self.attempts: dict[int, int] = {}
        self.retransmissions = 0
        self.timeouts = 0

    def run(self) -> SimulationResult:
        self._send_available()
        processed = 0
        max_events = max(100_000, self.config.packet_count * 10_000)
        while self.events and self.base < self.config.packet_count:
            self.now, _, kind, first, second = heapq.heappop(self.events)
            processed += 1
            if processed > max_events:
                raise RuntimeError("simulation exceeded event limit; check loss and timer settings")
            if kind == "data_arrival":
                self._on_data_arrival(first)
            elif kind == "ack_arrival":
                self._on_ack(second)
            elif kind == "timeout":
                self._on_timeout(first, second)

        if self.base != self.config.packet_count:
            raise RuntimeError("transfer did not complete; check the configured loss rates")
        self._log("complete", seq=self.config.packet_count, ack=self.base)
        return SimulationResult(
            config=self.config,
            rows=self.rows,
            completion_time_ms=self.now,
            retransmissions=self.retransmissions,
            timeouts=self.timeouts,
            delivered_packets=self.config.packet_count,
        )

    def _schedule(self, delay_ms: int, kind: str, first: int, second: int = 0) -> None:
        self.event_order += 1
        heapq.heappush(self.events, (self.now + delay_ms, self.event_order, kind, first, second))

    def _log(self, event: str, seq: int | None = None, ack: int | None = None) -> None:
        self.rows.append({
            "time_ms": self.now,
            "proto": self.config.algorithm,
            "event": event,
            "seq": "" if seq is None else seq,
            "ack": "" if ack is None else ack,
            "cwnd": round(self.congestion.cwnd, 4),
            "ssthresh": round(self.congestion.ssthresh, 4),
            "in_flight": len(self.attempts),
        })

    def _send_available(self) -> None:
        while (self.next_seq < self.config.packet_count
               and self.next_seq < self.base + int(self.congestion.cwnd)):
            seq = self.next_seq
            self.next_seq += 1
            self._transmit(seq, retransmission=False)

    def _transmit(self, seq: int, retransmission: bool) -> None:
        attempt = self.attempts.get(seq, 0) + 1
        self.attempts[seq] = attempt
        if retransmission:
            self.retransmissions += 1
        self._log("retransmit" if retransmission else "send", seq=seq)
        if seq == self.base:
            self._schedule(self.config.rto_ms, "timeout", seq, attempt)

        if self.channel.drops_data(seq, attempt):
            self._log("data_loss", seq=seq)
            return
        self._schedule(self.channel.delay_ms(), "data_arrival", seq)

    def _on_data_arrival(self, seq: int) -> None:
        ack = self.receiver.receive(seq)
        self._log("data_received", seq=seq, ack=ack)
        if self.channel.drops_ack():
            self._log("ack_loss", ack=ack)
            return
        self._schedule(self.channel.delay_ms(), "ack_arrival", 0, ack)

    def _on_ack(self, ack: int) -> None:
        if ack > self.base:
            old_base = self.base
            for seq in range(old_base, min(ack, self.config.packet_count)):
                self.attempts.pop(seq, None)
            self.base = min(ack, self.config.packet_count)
            newly_acked = self.base - old_base
            self.congestion.on_ack(newly_acked)
            self._log("ack", ack=self.base)
            if self.base < self.next_seq:
                self._schedule(self.config.rto_ms, "timeout", self.base, self.attempts[self.base])
        elif ack == self.base and self.base < self.next_seq:
            fast_retransmit = self.congestion.on_duplicate_ack()
            if fast_retransmit:
                self._log("fast_retransmit", seq=self.base, ack=ack)
                self._transmit(self.base, retransmission=True)
            else:
                self._log("dup_ack", ack=ack)
        self._send_available()

    def _on_timeout(self, seq: int, attempt: int) -> None:
        if seq != self.base or self.attempts.get(seq) != attempt:
            return
        self.timeouts += 1
        self.congestion.on_timeout()
        self._log("timeout", seq=seq)
        self._transmit(seq, retransmission=True)
        self._send_available()


def run_simulation(config: SimulationConfig) -> SimulationResult:
    return CongestionSimulator(config).run()