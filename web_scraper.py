"""
Movie Character Web Scraper

This script scrapes character information from movie rating sites (IMDb, Rotten Tomatoes, Metacritic)
and aggregates the data for character analysis.
"""

import os
import json
import re
import time
import random
import logging
from datetime import datetime
from typing import Dict, List, Optional, Set
from urllib.parse import quote, urljoin
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
import requests_cache
from spacy import load as spacy_load
from spacy.lang.en import English

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scraper.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Initialize requests cache
requests_cache.install_cache('scraper_cache', expire_after=86400)  # Cache for 24 hours

# Initialize user agent
ua = UserAgent()

# Initialize spaCy for NLP (fallback to basic if model not available)
try:
    nlp = spacy_load("en_core_web_sm")
except OSError:
    logger.warning("spaCy model not found, using basic NLP")
    nlp = English()
    nlp.add_pipe("sentencizer")


class MovieCharacterScraper:
    """Scrapes character information from multiple movie rating sites."""
    
    def __init__(self, movie_title: str, movie_year: Optional[int] = None,
                 max_reviews_per_source: int = 50, min_review_length: int = 50,
                 scrape_imdb: bool = True, scrape_rt: bool = True, 
                 scrape_metacritic: bool = False):
        """
        Initialize scraper.
        
        Args:
            movie_title: Title of the movie
            movie_year: Year of release (optional, helps with search)
            max_reviews_per_source: Maximum reviews to scrape per source
            min_review_length: Minimum review length in characters
            scrape_imdb: Whether to scrape IMDb
            scrape_rt: Whether to scrape Rotten Tomatoes
            scrape_metacritic: Whether to scrape Metacritic
        """
        self.movie_title = movie_title
        self.movie_year = movie_year
        self.max_reviews_per_source = max_reviews_per_source
        self.min_review_length = min_review_length
        self.enable_imdb = scrape_imdb
        self.enable_rt = scrape_rt
        self.enable_metacritic = scrape_metacritic
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        })
        
        self.scraped_data = {
            "movie_title": movie_title,
            "scrape_date": datetime.now().isoformat(),
            "characters": {},
            "general_reviews": {
                "imdb_reviews": [],
                "rt_critic_reviews": [],
                "rt_audience_reviews": []
            }
        }
        
        # Character names to extract (will be populated from cast page)
        self.character_names: Set[str] = set()
    
    def _make_request(self, url: str, retries: int = 3) -> Optional[requests.Response]:
        """
        Make HTTP request with retry logic and rate limiting.
        
        Args:
            url: URL to request
            retries: Number of retry attempts
            
        Returns:
            Response object or None if failed
        """
        for attempt in range(retries):
            try:
                # Random delay between requests
                time.sleep(random.uniform(2, 5))
                
                # Rotate user agent
                self.session.headers['User-Agent'] = ua.random
                
                response = self.session.get(url, timeout=30)
                response.raise_for_status()
                
                return response
                
            except requests.exceptions.RequestException as e:
                if attempt < retries - 1:
                    wait_time = (2 ** attempt) + random.uniform(0, 1)
                    logger.warning(f"Request failed (attempt {attempt + 1}/{retries}): {str(e)}")
                    logger.info(f"Retrying in {wait_time:.2f} seconds...")
                    time.sleep(wait_time)
                else:
                    logger.error(f"Failed to fetch {url} after {retries} attempts: {str(e)}")
                    return None
        
        return None
    
    def _check_robots_txt(self, base_url: str) -> bool:
        """
        Check if scraping is allowed by robots.txt.
        
        Args:
            base_url: Base URL of the site
            
        Returns:
            True if allowed, False otherwise
        """
        try:
            rp = RobotFileParser()
            robots_url = urljoin(base_url, '/robots.txt')
            rp.set_url(robots_url)
            rp.read()
            return rp.can_fetch(self.session.headers['User-Agent'], base_url)
        except Exception as e:
            logger.warning(f"Could not check robots.txt: {str(e)}")
            return True  # Assume allowed if can't check
    
    def _parse_credits_page(self, soup: BeautifulSoup, imdb_data: Dict):
        """Parse full credits page to extract cast information."""
        cast_table = soup.find('table', class_='cast_list')
        if cast_table:
            rows = cast_table.find_all('tr')[1:31]  # Skip header, get top 30
            logger.info(f"Found {len(rows)} cast members in credits table")
            for row in rows:
                cols = row.find_all('td')
                if len(cols) >= 4:
                    actor_name = cols[1].get_text(strip=True) if len(cols) > 1 else ""
                    char_name = cols[3].get_text(strip=True) if len(cols) > 3 else ""
                    # Clean character name
                    char_name = char_name.replace('...', '').strip()
                    if char_name and char_name and len(char_name) > 1:
                        self.character_names.add(char_name)
                        if char_name not in imdb_data:
                            imdb_data[char_name] = {
                                "actor": actor_name or "Unknown",
                                "description": "",
                                "reviews": [],
                                "quotes": [],
                                "trivia": []
                            }
                            logger.info(f"Found character: {char_name} (actor: {actor_name})")
    
    def _parse_reviews_page(self, response: requests.Response, imdb_data: Dict):
        """Parse reviews page to extract character mentions."""
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Try multiple selectors for reviews
        review_containers = soup.find_all('div', class_='lister-item-content')
        if not review_containers:
            review_containers = soup.find_all('div', class_='text')
        if not review_containers:
            review_containers = soup.find_all('div', {'data-testid': 'review'})
        
        logger.info(f"Found {len(review_containers)} review containers")
        
        for container in review_containers[:self.max_reviews_per_source]:
            review_text = ""
            
            # Try to find review text
            review_text_elem = container.find('div', class_='text')
            if not review_text_elem:
                review_text_elem = container.find('div', class_='content')
            if not review_text_elem:
                review_text_elem = container.find('p')
            if not review_text_elem:
                if container.name == 'div' and 'text' in container.get('class', []):
                    review_text_elem = container
            
            if review_text_elem:
                review_text = review_text_elem.get_text(strip=True)
            
            if review_text and len(review_text) >= self.min_review_length:
                # Extract character mentions
                if self.character_names:
                    mentions = self._extract_character_mentions(review_text, self.character_names)
                    for char_name, sentences in mentions.items():
                        if sentences and char_name in imdb_data:
                            imdb_data[char_name]["reviews"].extend(sentences)
                
                self.scraped_data["general_reviews"]["imdb_reviews"].append(review_text)
    
    def _extract_character_mentions(self, text: str, character_names: Set[str]) -> Dict[str, List[str]]:
        """
        Extract sentences mentioning specific characters using NLP.
        
        Args:
            text: Text to analyze
            character_names: Set of character names to look for
            
        Returns:
            Dictionary mapping character names to lists of mentioning sentences
        """
        mentions = {name: [] for name in character_names}
        
        # Process text with spaCy
        doc = nlp(text)
        
        # Extract sentences
        sentences = [sent.text.strip() for sent in doc.sents]
        
        # Check each sentence for character mentions
        for sentence in sentences:
            sentence_lower = sentence.lower()
            for char_name in character_names:
                # Check if character name appears in sentence
                if char_name.lower() in sentence_lower:
                    mentions[char_name].append(sentence)
        
        return mentions
    
    def scrape_imdb(self) -> Dict:
        """
        Scrape IMDb for character information.
        
        Returns:
            Dictionary with scraped IMDb data
        """
        if not self.enable_imdb:
            logger.info("IMDb scraping disabled")
            return {}
        
        logger.info(f"Scraping IMDb for '{self.movie_title}'...")
        
        # Check robots.txt
        if not self._check_robots_txt("https://www.imdb.com"):
            logger.warning("IMDb robots.txt disallows scraping")
        
        imdb_data = {}
        
        try:
            # Use known IMDb ID for 3 Idiots (most reliable)
            movie_link = None
            if "3 idiots" in self.movie_title.lower():
                movie_link = "https://www.imdb.com/title/tt1187043/"
                logger.info("Using known IMDb ID for 3 Idiots: tt1187043")
            else:
                # Try search for other movies
                logger.info("Searching for movie on IMDb...")
                search_url = f"https://www.imdb.com/find?q={quote(self.movie_title)}"
                if self.movie_year:
                    search_url += f"+{self.movie_year}"
                
                response = self._make_request(search_url)
                if not response:
                    logger.error("Failed to fetch IMDb search page")
                    return imdb_data
                
                soup = BeautifulSoup(response.content, 'html.parser')  # Use html.parser instead of lxml
            
                # Try different selectors for search results
                result_items = soup.find_all('td', class_='result_text')
                if not result_items:
                    result_items = soup.find_all('li', class_='ipc-metadata-list-summary-item')
                
                for item in result_items[:5]:
                    link = item.find('a', href=True)
                    if link and '/title/' in link.get('href', ''):
                        movie_link = urljoin("https://www.imdb.com", link['href'].split('?')[0])
                        break
                
                if not movie_link:
                    logger.error("Could not find movie on IMDb")
                    return imdb_data
            
            logger.info(f"Using IMDb page: {movie_link}")
            
            # Try full credits page first (most reliable)
            credits_url = f"{movie_link}fullcredits"
            logger.info(f"Fetching full credits page: {credits_url}")
            credits_response = self._make_request(credits_url)
            
            if credits_response and credits_response.status_code == 200:
                credits_soup = BeautifulSoup(credits_response.content, 'html.parser')
                self._parse_credits_page(credits_soup, imdb_data)
                logger.info(f"Extracted {len(imdb_data)} characters from credits page")
            else:
                logger.warning(f"Failed to fetch credits page (status: {credits_response.status_code if credits_response else 'None'})")
                # Try main page as fallback
                response = self._make_request(movie_link)
                if response and response.status_code == 200:
                    soup = BeautifulSoup(response.content, 'html.parser')
                    # Try to extract cast from main page
                    cast_section = soup.find('div', {'data-testid': 'title-cast'})
                    if cast_section:
                        logger.info("Found cast section on main page")
                        # Similar parsing logic as credits page
            
            # Scrape character pages
            for char_name in list(self.character_names)[:10]:  # Limit to top 10 characters
                char_search_url = f"https://www.imdb.com/find?q={quote(f'{self.movie_title} {char_name}')}"
                response = self._make_request(char_search_url)
                if response:
                    soup = BeautifulSoup(response.content, 'lxml')
                    # Extract character description if available
                    # (IMDb structure may vary, this is a simplified version)
            
            # Scrape reviews
            reviews_url = f"{movie_link}reviews"
            reviews_response = self._make_request(reviews_url)
            if reviews_response and reviews_response.status_code == 200:
                logger.info(f"Scraping reviews from: {reviews_url}")
                self._parse_reviews_page(reviews_response, imdb_data)
            else:
                logger.warning(f"Failed to fetch reviews (status: {reviews_response.status_code if reviews_response else 'None'})")
            
            logger.info(f"Scraped IMDb data for {len(imdb_data)} characters")
            
        except Exception as e:
            logger.error(f"Error scraping IMDb: {str(e)}", exc_info=True)
        
        return imdb_data
    
    def scrape_rotten_tomatoes(self) -> Dict:
        """
        Scrape Rotten Tomatoes for character information.
        
        Returns:
            Dictionary with scraped Rotten Tomatoes data
        """
        if not self.enable_rt:
            logger.info("Rotten Tomatoes scraping disabled")
            return {}
        
        logger.info(f"Scraping Rotten Tomatoes for '{self.movie_title}'...")
        
        rt_data = {}
        
        try:
            # Search for movie
            search_url = f"https://www.rottentomatoes.com/search?search={quote(self.movie_title)}"
            response = self._make_request(search_url)
            
            if not response:
                logger.error("Failed to fetch Rotten Tomatoes search page")
                return rt_data
            
            soup = BeautifulSoup(response.content, 'lxml')
            
            # Find movie link (RT structure may vary)
            movie_link = None
            search_results = soup.find_all('search-page-media-row')
            for result in search_results[:5]:
                link = result.find('a', href=True)
                if link and 'm/' in link['href']:
                    movie_link = urljoin("https://www.rottentomatoes.com", link['href'])
                    break
            
            if not movie_link:
                logger.warning("Movie not found on Rotten Tomatoes")
                return rt_data
            
            logger.info(f"Found Rotten Tomatoes page: {movie_link}")
            
            # Scrape main movie page
            response = self._make_request(movie_link)
            if response:
                soup = BeautifulSoup(response.content, 'lxml')
                
                # Extract cast information
                cast_section = soup.find('div', {'data-qa': 'cast-section'})
                if not cast_section:
                    cast_section = soup.find('section', class_='castSection')
                
                if cast_section:
                    cast_items = cast_section.find_all('div', class_='cast-item')
                    for item in cast_items[:20]:
                        name_elem = item.find('span', class_='characters')
                        actor_elem = item.find('a', class_='unstyled articleLink')
                        if name_elem:
                            char_name = name_elem.get_text(strip=True)
                            actor_name = actor_elem.get_text(strip=True) if actor_elem else ""
                            if char_name:
                                self.character_names.add(char_name)
                                if char_name not in rt_data:
                                    rt_data[char_name] = {
                                        "actor": actor_name,
                                        "description": "",
                                        "critic_mentions": [],
                                        "audience_mentions": []
                                    }
                
                # Scrape critic reviews
                critic_reviews_url = f"{movie_link}/reviews"
                response = self._make_request(critic_reviews_url)
                if response:
                    soup = BeautifulSoup(response.content, 'lxml')
                    review_containers = soup.find_all('div', class_='review-text')[:self.max_reviews_per_source]
                    
                    for container in review_containers:
                        review_text = container.get_text(strip=True)
                        if len(review_text) >= self.min_review_length:
                            mentions = self._extract_character_mentions(review_text, self.character_names)
                            for char_name, sentences in mentions.items():
                                if sentences and char_name in rt_data:
                                    rt_data[char_name]["critic_mentions"].extend(sentences)
                            
                            self.scraped_data["general_reviews"]["rt_critic_reviews"].append(review_text)
                
                # Scrape audience reviews
                audience_reviews_url = f"{movie_link}/reviews?type=user"
                response = self._make_request(audience_reviews_url)
                if response:
                    soup = BeautifulSoup(response.content, 'lxml')
                    review_containers = soup.find_all('p', class_='audience-reviews__review')[:self.max_reviews_per_source]
                    
                    for container in review_containers:
                        review_text = container.get_text(strip=True)
                        if len(review_text) >= self.min_review_length:
                            mentions = self._extract_character_mentions(review_text, self.character_names)
                            for char_name, sentences in mentions.items():
                                if sentences and char_name in rt_data:
                                    rt_data[char_name]["audience_mentions"].extend(sentences)
                            
                            self.scraped_data["general_reviews"]["rt_audience_reviews"].append(review_text)
            
            logger.info(f"Scraped Rotten Tomatoes data for {len(rt_data)} characters")
            
        except Exception as e:
            logger.error(f"Error scraping Rotten Tomatoes: {str(e)}", exc_info=True)
        
        return rt_data
    
    def scrape_metacritic(self) -> Dict:
        """
        Scrape Metacritic for character information (bonus feature).
        
        Returns:
            Dictionary with scraped Metacritic data
        """
        if not self.enable_metacritic:
            logger.info("Metacritic scraping disabled")
            return {}
        
        logger.info(f"Scraping Metacritic for '{self.movie_title}'...")
        
        metacritic_data = {}
        
        try:
            # Metacritic scraping logic (similar structure to RT)
            # Implementation would follow similar pattern
            logger.info("Metacritic scraping not fully implemented")
            
        except Exception as e:
            logger.error(f"Error scraping Metacritic: {str(e)}", exc_info=True)
        
        return metacritic_data
    
    def aggregate_data(self) -> Dict:
        """
        Aggregate all scraped data from different sources.
        
        Returns:
            Complete aggregated data dictionary
        """
        logger.info("Aggregating data from all sources...")
        
        # Scrape from all sources
        imdb_data = self.scrape_imdb()
        rt_data = self.scrape_rotten_tomatoes()
        metacritic_data = self.scrape_metacritic()
        
        # Combine data for each character
        all_characters = set(imdb_data.keys()) | set(rt_data.keys()) | set(metacritic_data.keys())
        
        for char_name in all_characters:
            if char_name not in self.scraped_data["characters"]:
                self.scraped_data["characters"][char_name] = {
                    "actor": "",
                    "imdb_description": "",
                    "imdb_reviews": [],
                    "imdb_quotes": [],
                    "rt_critic_mentions": [],
                    "rt_audience_mentions": [],
                    "rt_description": "",
                    "metacritic_data": {},
                    "aggregated_text": ""
                }
            
            char_data = self.scraped_data["characters"][char_name]
            
            # Merge IMDb data
            if char_name in imdb_data:
                imdb_char = imdb_data[char_name]
                char_data["actor"] = imdb_char.get("actor", char_data["actor"])
                char_data["imdb_description"] = imdb_char.get("description", "")
                char_data["imdb_reviews"] = imdb_char.get("reviews", [])
                char_data["imdb_quotes"] = imdb_char.get("quotes", [])
            
            # Merge Rotten Tomatoes data
            if char_name in rt_data:
                rt_char = rt_data[char_name]
                if not char_data["actor"]:
                    char_data["actor"] = rt_char.get("actor", "")
                char_data["rt_description"] = rt_char.get("description", "")
                char_data["rt_critic_mentions"] = rt_char.get("critic_mentions", [])
                char_data["rt_audience_mentions"] = rt_char.get("audience_mentions", [])
            
            # Merge Metacritic data
            if char_name in metacritic_data:
                char_data["metacritic_data"] = metacritic_data[char_name]
            
            # Create aggregated text for LLM analysis
            aggregated_parts = []
            if char_data["imdb_description"]:
                aggregated_parts.append(f"IMDb Description: {char_data['imdb_description']}")
            if char_data["imdb_reviews"]:
                aggregated_parts.append(f"IMDb Reviews: {' '.join(char_data['imdb_reviews'][:10])}")
            if char_data["rt_critic_mentions"]:
                aggregated_parts.append(f"RT Critic Mentions: {' '.join(char_data['rt_critic_mentions'][:10])}")
            if char_data["rt_audience_mentions"]:
                aggregated_parts.append(f"RT Audience Mentions: {' '.join(char_data['rt_audience_mentions'][:10])}")
            
            char_data["aggregated_text"] = "\n\n".join(aggregated_parts)
        
        logger.info(f"Aggregated data for {len(self.scraped_data['characters'])} characters")
        
        return self.scraped_data
    
    def save_data(self, filename: str = "character_web_data.json"):
        """
        Save scraped data to JSON file.
        
        Args:
            filename: Output filename
        """
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(self.scraped_data, f, indent=2, ensure_ascii=False)
            logger.info(f"Data saved to {filename}")
        except Exception as e:
            logger.error(f"Error saving data: {str(e)}")
            raise


def main():
    """Main function."""
    # Configuration
    movie_title = "3 Idiots"
    movie_year = 2009
    
    logger.info("=" * 60)
    logger.info("Starting Movie Character Web Scraper")
    logger.info(f"Movie: {movie_title} ({movie_year})")
    logger.info("=" * 60)
    
    # Initialize scraper
    scraper = MovieCharacterScraper(
        movie_title=movie_title,
        movie_year=movie_year,
        max_reviews_per_source=50,
        min_review_length=50,
        scrape_imdb=True,
        scrape_rt=True,
        scrape_metacritic=False
    )
    
    # Aggregate data from all sources
    aggregated_data = scraper.aggregate_data()
    
    # Save results
    scraper.save_data("character_web_data.json")
    
    # Print summary
    logger.info("=" * 60)
    logger.info("Scraping Summary:")
    logger.info(f"Characters found: {len(aggregated_data['characters'])}")
    logger.info(f"IMDb reviews: {len(aggregated_data['general_reviews']['imdb_reviews'])}")
    logger.info(f"RT critic reviews: {len(aggregated_data['general_reviews']['rt_critic_reviews'])}")
    logger.info(f"RT audience reviews: {len(aggregated_data['general_reviews']['rt_audience_reviews'])}")
    logger.info("=" * 60)
    
    logger.info("Scraping complete!")


if __name__ == "__main__":
    main()
