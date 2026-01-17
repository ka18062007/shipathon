# Web Scraper Setup

## Installation

1. Install Python dependencies:
```bash
pip install -r requirements.txt
```

2. Download spaCy English model:
```bash
python -m spacy download en_core_web_sm
```

If the model download fails, the scraper will fall back to basic NLP functionality.

## Usage

```python
from web_scraper import MovieCharacterScraper

# Initialize scraper
scraper = MovieCharacterScraper(
    movie_title="3 Idiots",
    movie_year=2009,
    max_reviews_per_source=50,
    scrape_imdb=True,
    scrape_rt=True
)

# Aggregate data from all sources
data = scraper.aggregate_data()

# Save results
scraper.save_data("character_web_data.json")
```

Or run directly:
```bash
python web_scraper.py
```

## Configuration Options

- `max_reviews_per_source`: Maximum reviews to scrape (default: 50)
- `min_review_length`: Minimum review length in characters (default: 50)
- `scrape_imdb`: Enable/disable IMDb scraping (default: True)
- `scrape_rt`: Enable/disable Rotten Tomatoes scraping (default: True)
- `scrape_metacritic`: Enable/disable Metacritic scraping (default: False)

## Important Notes

1. **Rate Limiting**: The scraper includes random delays (2-5 seconds) between requests to avoid overwhelming servers.

2. **Caching**: Responses are cached for 24 hours to avoid redundant requests.

3. **User Agent Rotation**: Uses fake-useragent to rotate user agents.

4. **Robots.txt**: Checks robots.txt before scraping (though many sites allow scraping).

5. **HTML Structure Changes**: Website HTML structures change frequently. You may need to update CSS selectors if scraping fails.

6. **Terms of Service**: Please review and comply with each website's terms of service before scraping.

## Output

The scraper generates `character_web_data.json` with:
- Character names and actors
- Character descriptions from each source
- Reviews mentioning each character
- Aggregated text for LLM analysis
- General reviews from all sources
