#!/usr/bin/env python3
"""Pobiera prognozę i zapisuje weather.json oraz grid.json."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from weather_common.products import build_cities, build_grid  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "out")
    args = parser.parse_args()

    fetched_at = datetime.now(UTC).isoformat()
    # Zapis dopiero po komplecie: częściowa prognoza nie może trafić do serwisów.
    files = {"weather.json": build_cities(fetched_at), "grid.json": build_grid(fetched_at)}

    args.output.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        path = args.output / name
        text = json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n"
        path.write_text(text, encoding="utf-8")
        print(f"{path}: {path.stat().st_size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
