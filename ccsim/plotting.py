from __future__ import annotations

import csv
from pathlib import Path


def plot_logs(log_paths: list[Path], output_path: Path) -> None:
    try:
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise SystemExit("Install plotting dependencies with: python -m pip install -r requirements.txt") from exc

    figure, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True, constrained_layout=True)
    for path in log_paths:
        with path.open(newline="", encoding="utf-8") as source:
            rows = list(csv.DictReader(source))
        if not rows:
            continue
        label = f"{rows[0]['proto'].title()} - {path.stem.split('_')[-1]}"
        times = [int(row["time_ms"]) for row in rows]
        axes[0].step(times, [float(row["cwnd"]) for row in rows], where="post", label=label)
        axes[1].step(times, [float(row["ssthresh"]) for row in rows], where="post", label=label)

    axes[0].set_ylabel("cwnd (segments)")
    axes[0].set_title("TCP Tahoe and Reno congestion windows")
    axes[1].set_ylabel("ssthresh (segments)")
    axes[1].set_xlabel("Simulated time (ms)")
    for axis in axes:
        axis.grid(True, alpha=0.25)
        axis.legend()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output_path, dpi=160)
    plt.close(figure)


def plot_benchmark(log_dir: Path, output_dir: Path, scenarios: list[str]) -> None:
    for scenario in scenarios:
        paths = [log_dir / f"{algorithm}_{scenario}.csv" for algorithm in ("tahoe", "reno")]
        plot_logs(paths, output_dir / f"{scenario}_cwnd.png")