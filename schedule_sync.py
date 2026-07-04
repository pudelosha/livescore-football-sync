from livescore_scraper.cli import main


if __name__ == "__main__":
    raise SystemExit(
        main(
            default_mode="schedule",
            expose_mode=False,
            default_interval_seconds=3600,
        )
    )
