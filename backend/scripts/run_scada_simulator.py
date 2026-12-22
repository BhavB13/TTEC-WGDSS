"""Run the stand-in SCADA API on this computer.

Example:
    python scripts/run_scada_simulator.py --port 8100
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import uvicorn

from app.simulator.scada_api import ScadaSimulator, create_app
from app.telemetry.history import read_hourly_csv


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8100)
    parser.add_argument("--history", type=Path, help="Hourly CSV with ts and demand columns")
    args = parser.parse_args()
    token = os.environ.get("SCADA_SIMULATOR_TOKEN", "simulator-only")
    history = read_hourly_csv(args.history)["demand"] if args.history else None
    # Loopback only: the simulator is a development tool.
    uvicorn.run(create_app(ScadaSimulator(history=history), token), host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
