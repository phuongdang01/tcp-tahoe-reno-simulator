import unittest
import random

from ccsim.channel import SimulationChannel
from ccsim.congestion import CongestionController
from ccsim.protocol import CumulativeReceiver
from ccsim.simulator import SimulationConfig, run_simulation


class SimulatorTests(unittest.TestCase):
    def test_receiver_generates_cumulative_ack_after_gap_is_filled(self):
        receiver = CumulativeReceiver()
        self.assertEqual(receiver.receive(1), 0)
        self.assertEqual(receiver.receive(0), 2)
        self.assertEqual(receiver.receive(0), 2)

    def test_simulation_channel_drops_only_first_targeted_transmission(self):
        channel = SimulationChannel("single-loss", 0.0, 0.0, 50, 0, random.Random(7))
        self.assertTrue(channel.drops_data(8, 1))
        self.assertFalse(channel.drops_data(8, 2))
        self.assertFalse(channel.drops_data(7, 1))

    def test_tahoe_fast_retransmit_resets_window_and_timeout_restarts_slow_start(self):
        controller = CongestionController("tahoe", initial_cwnd=8, initial_ssthresh=16)
        self.assertFalse(controller.on_duplicate_ack())
        self.assertFalse(controller.on_duplicate_ack())
        self.assertTrue(controller.on_duplicate_ack())
        self.assertEqual(controller.ssthresh, 4)
        self.assertEqual(controller.cwnd, 1)

        controller.on_timeout()
        self.assertEqual(controller.ssthresh, 2)
        self.assertEqual(controller.cwnd, 1)
        self.assertFalse(controller.in_fast_recovery)

    def test_seed_reproduces_random_run(self):
        config = SimulationConfig(algorithm="reno", scenario="random", packet_count=40,
                                  data_loss_probability=0.05, seed=19)
        first = run_simulation(config)
        second = run_simulation(config)
        self.assertEqual(first.rows, second.rows)
        self.assertEqual(first.completion_time_ms, second.completion_time_ms)

    def test_single_loss_distinguishes_tahoe_and_reno(self):
        tahoe = run_simulation(SimulationConfig(algorithm="tahoe", scenario="single-loss"))
        reno = run_simulation(SimulationConfig(algorithm="reno", scenario="single-loss"))
        tahoe_recovery = next(row for row in tahoe.rows if row["event"] == "fast_retransmit")
        reno_recovery = next(row for row in reno.rows if row["event"] == "fast_retransmit")
        self.assertEqual(tahoe_recovery["cwnd"], 1.0)
        self.assertGreater(reno_recovery["cwnd"], reno_recovery["ssthresh"])
        self.assertEqual(tahoe.timeouts, 0)
        self.assertEqual(reno.timeouts, 0)

    def test_burst_loss_causes_timeout_and_completes(self):
        for algorithm in ("tahoe", "reno"):
            result = run_simulation(SimulationConfig(algorithm=algorithm, scenario="burst-loss"))
            self.assertGreater(result.timeouts, 0)
            self.assertEqual(result.delivered_packets, 100)

    def test_clean_run_has_no_retransmissions(self):
        result = run_simulation(SimulationConfig(scenario="clean", packet_count=25))
        self.assertEqual(result.retransmissions, 0)
        self.assertEqual(result.timeouts, 0)

    def test_seed_seven_benchmark_reference_metrics(self):
        expected = {
            "clean": (900, 0.8889, 0, 0),
            "single-loss": (1500, 0.5333, 1, 0),
            "burst-loss": (2800, 0.2857, 3, 2),
        }
        for scenario, metrics in expected.items():
            for algorithm in ("tahoe", "reno"):
                with self.subTest(scenario=scenario, algorithm=algorithm):
                    result = run_simulation(SimulationConfig(
                        algorithm=algorithm,
                        scenario=scenario,
                        packet_count=100,
                        seed=7,
                    ))
                    self.assertEqual(result.completion_time_ms, metrics[0])
                    self.assertEqual(round(result.goodput_mbps, 4), metrics[1])
                    self.assertEqual(result.retransmissions, metrics[2])
                    self.assertEqual(result.timeouts, metrics[3])

    def test_fractional_window_does_not_round_up_in_flight_segments(self):
        result = run_simulation(SimulationConfig(scenario="clean", packet_count=10,
                                                 initial_cwnd=1.5, initial_ssthresh=20))
        initial_sends = []
        for row in result.rows:
            if row["event"] == "ack":
                break
            if row["event"] == "send":
                initial_sends.append(row)
        self.assertEqual(len(initial_sends), 1)


if __name__ == "__main__":
    unittest.main()