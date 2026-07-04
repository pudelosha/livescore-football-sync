from __future__ import annotations

from livescore_scraper.cli import main


def schedule_main() -> int:
    return main(default_mode="schedule", expose_mode=False, default_interval_seconds=3600)


def live_main() -> int:
    return main(default_mode="live", expose_mode=False, default_interval_seconds=60)


def finalize_main() -> int:
    return main(default_mode="finalize", expose_mode=False, default_interval_seconds=60)


def results_main() -> int:
    return main(default_mode="results", expose_mode=False, default_interval_seconds=86400)
