"""Load historical hourly values for training and replay.

    python scripts/import_telemetry_history.py --csv path/to/hourly.csv
    python scripts/import_telemetry_history.py --from-scada-imports
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.telemetry.history import import_hourly_csv, import_scada_snapshots
from app.telemetry.store import TelemetryStore


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--csv", type=Path)
    group.add_argument("--from-scada-imports", action="store_true")
    args = parser.parse_args()
    store = TelemetryStore()
    written = import_hourly_csv(args.csv, store) if args.csv else import_scada_snapshots(store)
    for name, count in written.items():
        print(f"{name}: {count} hours")


if __name__ == "__main__":
    main()
