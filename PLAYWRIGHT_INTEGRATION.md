# Playwright Integration for IMDb Scraping

## Overview
The `web_scraper.py` has been enhanced with Playwright-based IMDb scraping for more reliable character quote extraction.

## Changes Made

### 1. Added Playwright Dependencies
- Added `playwright>=1.40.0` to `requirements.txt`
- Added async imports: `asyncio` and `playwright.async_api`

### 2. New Async Methods
- `_setup_playwright_browser()`: Sets up a Playwright browser with anti-detection measures
- `_get_cast_from_fullcredits()`: Extracts cast members with character links from full credits page
- `_get_character_quotes()`: Extracts quotes for specific characters from their character pages
- `_scrape_imdb_async()`: Main async method for Playwright-based IMDb scraping

### 3. Enhanced IMDb Scraping
- `scrape_imdb()` now uses Playwright by default (calls `_scrape_imdb_async()`)
- Falls back to requests-based method if Playwright fails
- Extracts character quotes directly from IMDb character pages
- Better handling of dynamic content and JavaScript-rendered pages

### 4. Data Structure
The scraped data now includes:
- Character quotes from IMDb character pages
- Actor information with actor IDs
- Character URLs for reference
- All data is properly aggregated in the final output

## Installation

Before running the scraper, install Playwright and its browsers:

```bash
# Install Playwright Python package
pip install playwright

# Install Playwright browsers (required)
playwright install chromium
```

## Usage

The scraper works the same way as before:

```python
from web_scraper import MovieCharacterScraper

scraper = MovieCharacterScraper(
    movie_title="3 Idiots",
    movie_year=2009,
    scrape_imdb=True
)

data = scraper.aggregate_data()
scraper.save_data("character_web_data.json")
```

## Features

1. **Anti-Detection**: Browser automation with realistic headers and viewport
2. **Robust Quote Extraction**: Uses both Playwright selectors and regex fallback
3. **Error Handling**: Graceful fallback to requests-based method if Playwright fails
4. **Rate Limiting**: Built-in delays between requests to avoid blocking
5. **Comprehensive Data**: Extracts cast, quotes, reviews, and character information

## Output Structure

```json
{
  "characters": {
    "Character Name": {
      "actor": "Actor Name",
      "imdb_quotes": ["quote1", "quote2", ...],
      "imdb_reviews": [...],
      "quotes": [...],
      ...
    }
  }
}
```

## Notes

- Playwright requires browser binaries to be installed separately
- The scraper automatically falls back to requests if Playwright is not available
- Character quotes are extracted from IMDb character pages (e.g., `/title/tt1187043/characters/nm0451148/`)
- The scraper handles up to all characters found in the cast list
