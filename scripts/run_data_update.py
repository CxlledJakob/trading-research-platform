"""Run an initial or incremental market-data update."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

from app.application.data_update import FAILED, SKIPPED, UPDATED, DataUpdater
from app.infrastructure.config import load_env_file
from app.infrastructure.logging import configure_logging
from app.infrastructure.providers import default_registry
from app.infrastructure.storage import open_storage


def main() -> int:
    """Update stored series under the repository ``data`` directory."""
    root = Path(__file__).resolve().parents[1]
    load_env_file(root / ".env")
    configure_logging()
    storage = open_storage(root / "data")
    try:
        results = DataUpdater(
            storage,
            default_registry(pace=True),
            clock=lambda: datetime.now(timezone.utc),
        ).update_all()
    finally:
        storage.close()
    updated = sum(item.status == UPDATED for item in results)
    skipped = sum(item.status == SKIPPED for item in results)
    failed = [item for item in results if item.status == FAILED]
    print(f"updated {updated} skipped {skipped} failed {len(failed)}")
    for item in failed:
        print(f"{item.asset_id.value} {item.timeframe.value} {item.error}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
