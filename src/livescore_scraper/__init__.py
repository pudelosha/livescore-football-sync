"""LiveScore football fixture scraper."""

from livescore_scraper.client import DEFAULT_PAGE_URL, LiveScoreScraper
from livescore_scraper.models import Fixture

__all__ = ["DEFAULT_PAGE_URL", "Fixture", "LiveScoreScraper"]
