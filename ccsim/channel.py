from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Literal

Scenario = Literal["clean", "single-loss", "burst-loss", "random"]


@dataclass(frozen=True)
class SimulationChannel:
    scenario: Scenario
    data_loss_probability: float
    ack_loss_probability: float
    one_way_delay_ms: int
    jitter_ms: int
    rng: random.Random

    def delay_ms(self) -> int:
        return self.one_way_delay_ms + self.rng.randint(0, self.jitter_ms)

    def drops_data(self, sequence: int, attempt: int) -> bool:
        if self.scenario == "single-loss" and sequence == 8 and attempt == 1:
            return True
        if self.scenario == "burst-loss" and sequence in (8, 9, 10) and attempt == 1:
            return True
        if self.scenario == "random":
            return self.rng.random() < self.data_loss_probability
        return False

    def drops_ack(self) -> bool:
        return self.rng.random() < self.ack_loss_probability
