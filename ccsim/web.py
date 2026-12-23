from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .simulator import SimulationConfig, run_simulation

AlgorithmChoice = Literal["tahoe", "reno", "compare"]
Scenario = Literal["clean", "single-loss", "burst-loss", "random"]


class SimulationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    algorithm: AlgorithmChoice = "compare"
    scenario: Scenario = "single-loss"
    packet_count: int = Field(default=100, ge=1, le=500)
    mss_bytes: int = Field(default=1000, ge=1, le=1_000_000)
    initial_cwnd: float = Field(default=1, ge=1, le=100)
    initial_ssthresh: float = Field(default=16, ge=2, le=1000)
    rto_ms: int = Field(default=500, ge=1, le=10_000)
    one_way_delay_ms: int = Field(default=50, ge=0, le=5000)
    jitter_ms: int = Field(default=0, ge=0, le=1000)
    data_loss_probability: float = Field(default=0.08, ge=0, le=0.5)
    ack_loss_probability: float = Field(default=0, ge=0, le=0.5)
    seed: int = Field(default=7, ge=0, le=2_147_483_647)


app = FastAPI(
    title="TCP Tahoe/Reno Simulator",
    description="Web API for the application-level TCP congestion-control simulator.",
    version="1.0.0",
)

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.get("/health", tags=["service"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/simulate", tags=["simulation"])
def simulate(request: SimulationRequest) -> dict[str, object]:
    algorithms: tuple[Literal["tahoe", "reno"], ...]
    algorithms = ("tahoe", "reno") if request.algorithm == "compare" else (request.algorithm,)
    results: list[dict[str, object]] = []

    for algorithm in algorithms:
        config = SimulationConfig(
            algorithm=algorithm,
            scenario=request.scenario,
            packet_count=request.packet_count,
            mss_bytes=request.mss_bytes,
            initial_cwnd=request.initial_cwnd,
            initial_ssthresh=request.initial_ssthresh,
            rto_ms=request.rto_ms,
            one_way_delay_ms=request.one_way_delay_ms,
            jitter_ms=request.jitter_ms,
            data_loss_probability=request.data_loss_probability,
            ack_loss_probability=request.ack_loss_probability,
            seed=request.seed,
        )
        try:
            result = run_simulation(config)
        except RuntimeError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        results.append({
            "algorithm": algorithm,
            "scenario": request.scenario,
            "delivered_packets": result.delivered_packets,
            "completion_time_ms": result.completion_time_ms,
            "goodput_mbps": round(result.goodput_mbps, 4),
            "retransmissions": result.retransmissions,
            "timeouts": result.timeouts,
            "rows": result.rows,
        })

    return {"results": results}
