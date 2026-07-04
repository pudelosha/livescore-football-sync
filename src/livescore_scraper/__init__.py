"""LiveScore football fixture scraper."""

from livescore_scraper.client import DEFAULT_COMPETITION_URL, DEFAULT_PAGE_URL, LiveScoreScraper
from livescore_scraper.models import Fixture

__all__ = ["DEFAULT_COMPETITION_URL", "DEFAULT_PAGE_URL", "Fixture", "LiveScoreScraper"]
