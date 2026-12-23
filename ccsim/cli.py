from __future__ import annotations

import argparse
import csv
from pathlib import Path

from .plotting import plot_benchmark
from .simulator import SimulationConfig, run_simulation


def _config(args: argparse.Namespace, algorithm: str, scenario: str) -> SimulationConfig:
    return SimulationConfig(
        algorithm=algorithm,
        scenario=scenario,
        packet_count=args.packets,
        mss_bytes=args.mss,
        initial_ssthresh=args.ssthresh,
        rto_ms=args.rto,
        one_way_delay_ms=args.delay,
        jitter_ms=args.jitter,
        data_loss_probability=args.loss,
        ack_loss_probability=args.ack_loss,
        seed=args.seed,
    )


def _run_one(config: SimulationConfig, output: Path) -> dict[str, object]:
    result = run_simulation(config)
    result.write_csv(output)
    summary = {
        "algorithm": config.algorithm,
        "scenario": config.scenario,
        "seed": config.seed,
        "packets": result.delivered_packets,
        "completion_time_ms": result.completion_time_ms,
        "goodput_mbps": round(result.goodput_mbps, 4),
        "retransmissions": result.retransmissions,
        "timeouts": result.timeouts,
        "csv": str(output),
    }
    print(" | ".join(f"{key}={value}" for key, value in summary.items()))
    return summary


def _write_summary(rows: list[dict[str, object]], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Simulate TCP Tahoe and Reno congestion control.")
    commands = parser.add_subparsers(dest="command", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--packets", type=int, default=100)
    common.add_argument("--mss", type=int, default=1000)
    common.add_argument("--ssthresh", type=float, default=16)
    common.add_argument("--rto", type=int, default=500)
    common.add_argument("--delay", type=int, default=50, help="one-way delay in simulated ms")
    common.add_argument("--jitter", type=int, default=0, help="maximum extra one-way delay in ms")
    common.add_argument("--loss", type=float, default=0.08, help="data loss probability for random scenario")
    common.add_argument("--ack-loss", type=float, default=0.0)
    common.add_argument("--seed", type=int, default=7)

    run = commands.add_parser("run", parents=[common], help="run one algorithm and scenario")
    run.add_argument("--algorithm", choices=("tahoe", "reno"), required=True)
    run.add_argument("--scenario", choices=("clean", "single-loss", "burst-loss", "random"), default="single-loss")
    run.add_argument("--out", type=Path, default=Path("results/run.csv"))

    benchmark = commands.add_parser("benchmark", parents=[common], help="run Tahoe and Reno on shared scenarios")
    benchmark.add_argument("--out-dir", type=Path, default=Path("results"))
    benchmark.add_argument("--scenarios", nargs="+", choices=("clean", "single-loss", "burst-loss", "random"),
                           default=["clean", "single-loss", "burst-loss"])
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.command == "run":
        _run_one(_config(args, args.algorithm, args.scenario), args.out)
        return

    summaries: list[dict[str, object]] = []
    for scenario in args.scenarios:
        for algorithm in ("tahoe", "reno"):
            output = args.out_dir / f"{algorithm}_{scenario}.csv"
            summaries.append(_run_one(_config(args, algorithm, scenario), output))
    _write_summary(summaries, args.out_dir / "summary.csv")
    plot_benchmark(args.out_dir, args.out_dir / "plots", args.scenarios)
    print(f"Summary: {args.out_dir / 'summary.csv'}")
    print(f"Charts:  {args.out_dir / 'plots'}")