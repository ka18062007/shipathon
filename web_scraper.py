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
import asyncio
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
from playwright.async_api import async_playwright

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
        
        # Movie ID (extracted from title or provided)
        self.movie_id = None
        if "3 idiots" in self.movie_title.lower():
            self.movie_id = "tt1187043"
    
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
    async def _setup_playwright_browser(self):
        """Setup Playwright browser with anti-detection measures."""
        p = await async_playwright().start()
        
        browser = await p.chromium.launch(
            headless=True,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--disable-dev-shm-usage',
                '--no-sandbox',
            ]
        )
        
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080},
            locale="en-US",
            timezone_id="America/New_York",
            extra_http_headers={
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
                "Accept-Encoding": "gzip, deflate, br",
                "Connection": "keep-alive",
                "Upgrade-Insecure-Requests": "1",
                "Sec-Fetch-Dest": "document",
                "Sec-Fetch-Mode": "navigate",
                "Sec-Fetch-Site": "none",
                "Sec-Fetch-User": "?1",
                "Cache-Control": "max-age=0",
            }
        )
        
        page = await context.new_page()
        await page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
        """)
        
        return p, browser, context, page
    
    async def _get_cast_from_fullcredits(self, page, movie_id: str) -> List[Dict]:
        """Extract cast members with their character links from the full credits page."""
        url = f"https://www.imdb.com/title/{movie_id}/fullcredits/"
        
        for attempt in range(3):
            response = await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            if response and response.status == 200:
                break
            logger.warning(f"  Attempt {attempt + 1} failed, retrying...")
            await asyncio.sleep(2)
        
        await asyncio.sleep(3)
        
        content = await page.content()
        cast_list = []
        
        # Pattern to find actor entries with their characters
        # Character links look like: /title/tt1187043/characters/nm0451148/
        char_pattern = r'href="/title/[^/]+/characters/(nm\d+)/[^"]*"[^>]*>([^<]+)</a>'
        char_matches = re.findall(char_pattern, content)
        
        # Also get actor info
        actor_pattern = r'href="/name/(nm\d+)/[^"]*"[^>]*>([^<]+)</a>'
        actor_matches = re.findall(actor_pattern, content)
        
        # Build a map of nm_id -> actor name
        actor_map = {}
        for nm_id, name in actor_matches:
            name = name.strip()
            if name and len(name) > 1 and nm_id not in actor_map:
                actor_map[nm_id] = name
        
        # Process character matches
        seen = set()
        for nm_id, char_name in char_matches:
            char_name = char_name.strip()
            if nm_id not in seen and char_name:
                seen.add(nm_id)
                actor_name = actor_map.get(nm_id, "Unknown Actor")
                cast_list.append({
                    "actor_name": actor_name,
                    "actor_id": nm_id,
                    "character_name": char_name,
                    "character_url": f"https://www.imdb.com/title/{movie_id}/characters/{nm_id}/",
                })
        
        return cast_list
    
    async def _get_character_quotes(self, page, movie_id: str, nm_id: str, character_name: str) -> List[str]:
        """Extract quotes for a specific character from their character page."""
        url = f"https://www.imdb.com/title/{movie_id}/characters/{nm_id}/"
        
        try:
            response = await page.goto(url, wait_until="domcontentloaded", timeout=20000)
            if not response or response.status != 200:
                return []
            
            await asyncio.sleep(3)
            
            quotes = []
            
            # Use Playwright to find quote elements
            quote_cards = await page.query_selector_all('[class*="ipc-list-card"]')
            
            for card in quote_cards:
                try:
                    card_text = await card.inner_text()
                    
                    if card_text and ':' in card_text and len(card_text) > 20:
                        lines = card_text.split('\n')
                        quote_lines = []
                        for line in lines:
                            line = line.strip()
                            if line and not line.startswith('Helpful') and not line.isdigit():
                                quote_lines.append(line)
                        
                        if quote_lines:
                            quote_text = '\n'.join(quote_lines)
                            if ':' in quote_text:
                                quotes.append(quote_text)
                except Exception:
                    continue
            
            # Fallback: try regex on page content if no quotes found
            if not quotes:
                content = await page.content()
                
                quote_block_pattern = r'<div[^>]*class="[^"]*ipc-html-content-inner-div[^"]*"[^>]*>(.*?)</div>'
                blocks = re.findall(quote_block_pattern, content, re.DOTALL)
                
                for block in blocks:
                    text = re.sub(r'<[^>]+>', ' ', block)
                    text = ' '.join(text.split()).strip()
                    if text and ':' in text and len(text) > 30:
                        quotes.append(text)
            
            # Deduplicate while preserving order
            seen = set()
            unique_quotes = []
            for q in quotes:
                q_normalized = q.strip()
                if q_normalized and q_normalized not in seen:
                    seen.add(q_normalized)
                    unique_quotes.append(q_normalized)
            
            return unique_quotes
            
        except Exception as e:
            logger.error(f"  Error getting quotes for {character_name}: {e}")
            return []
    
    def _parse_credits_page(self, soup: BeautifulSoup, imdb_data: Dict):
        """Parse full credits page to extract cast information (fallback method)."""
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
    
    async def _scrape_imdb_async(self) -> Dict:
        """
        Scrape IMDb for character information using Playwright (async).
        
        Returns:
            Dictionary with scraped IMDb data
        """
        if not self.enable_imdb:
            logger.info("IMDb scraping disabled")
            return {}
        
        logger.info(f"Scraping IMDb for '{self.movie_title}' using Playwright...")
        
        imdb_data = {}
        
        # Get movie ID
        movie_id = self.movie_id
        if not movie_id:
            # Try to extract from title or use search
            if "3 idiots" in self.movie_title.lower():
                movie_id = "tt1187043"
            else:
                logger.error("Movie ID not found. Please provide movie_id or use '3 Idiots'")
                return imdb_data
        
        p, browser, context, page = None, None, None, None
        
        try:
            # Setup browser
            p, browser, context, page = await self._setup_playwright_browser()
            
            # Step 1: Get cast list with character links
            logger.info("\n📋 Fetching cast list from fullcredits page...")
            cast = await self._get_cast_from_fullcredits(page, movie_id)
            logger.info(f"   Found {len(cast)} characters")
            
            if not cast:
                logger.warning("❌ No cast found. Falling back to requests method...")
                return {}
            
            # Show first few cast members
            logger.info("\n   First 5 characters found:")
            for i, c in enumerate(cast[:5]):
                logger.info(f"   {i+1}. {c['actor_name']} as {c['character_name']}")
            
            # Step 2: Get quotes for each character
            logger.info(f"\n🎭 Fetching quotes for each character...")
            
            for i, member in enumerate(cast):
                char_name = member['character_name']
                actor_name = member['actor_name']
                nm_id = member['actor_id']
                
                print(f"   [{i+1}/{len(cast)}] {char_name} ({actor_name})...", end=" ", flush=True)
                
                quotes = await self._get_character_quotes(page, movie_id, nm_id, char_name)
                
                # Add to character names set
                self.character_names.add(char_name)
                
                # Store data
                if char_name not in imdb_data:
                    imdb_data[char_name] = {
                        "actor": actor_name,
                        "description": "",
                        "reviews": [],
                        "quotes": quotes,
                        "trivia": []
                    }
                else:
                    imdb_data[char_name]["quotes"].extend(quotes)
                    imdb_data[char_name]["quotes"] = list(set(imdb_data[char_name]["quotes"]))  # Deduplicate
                
                if quotes:
                    print(f"✓ {len(quotes)} quotes")
                    logger.info(f"   [{i+1}/{len(cast)}] {char_name}: {len(quotes)} quotes")
                else:
                    print(f"- no quotes")
                    logger.info(f"   [{i+1}/{len(cast)}] {char_name}: no quotes")
                
                # Small delay to avoid rate limiting
                await asyncio.sleep(0.5)
            
            # Step 3: Scrape reviews (using requests method for now)
            movie_link = f"https://www.imdb.com/title/{movie_id}/"
            reviews_url = f"{movie_link}reviews"
            reviews_response = self._make_request(reviews_url)
            if reviews_response and reviews_response.status_code == 200:
                logger.info(f"\n📝 Scraping reviews from: {reviews_url}")
                self._parse_reviews_page(reviews_response, imdb_data)
            
            # Summary
            total_quotes = sum(len(c.get("quotes", [])) for c in imdb_data.values())
            chars_with_quotes = sum(1 for c in imdb_data.values() if c.get("quotes"))
            
            logger.info(f"\n✅ Scraped IMDb data:")
            logger.info(f"   Total characters: {len(imdb_data)}")
            logger.info(f"   Characters with quotes: {chars_with_quotes}")
            logger.info(f"   Total quotes: {total_quotes}")
            
        except Exception as e:
            logger.error(f"Error scraping IMDb with Playwright: {str(e)}", exc_info=True)
        finally:
            if browser:
                await browser.close()
            if p:
                await p.stop()
        
        return imdb_data
    
    def scrape_imdb(self) -> Dict:
        """
        Scrape IMDb for character information (wrapper for async method).
        
        Returns:
            Dictionary with scraped IMDb data
        """
        if not self.enable_imdb:
            logger.info("IMDb scraping disabled")
            return {}
        
        # Use Playwright async method
        try:
            return asyncio.run(self._scrape_imdb_async())
        except Exception as e:
            logger.error(f"Error in async IMDb scraping: {str(e)}")
            logger.info("Falling back to requests-based method...")
            
            # Fallback to original requests method
            return self._scrape_imdb_requests()
    
    def _scrape_imdb_requests(self) -> Dict:
        """
        Fallback IMDb scraping using requests (original method).
        
        Returns:
            Dictionary with scraped IMDb data
        """
        logger.info(f"Scraping IMDb for '{self.movie_title}' using requests...")
        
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
                
                soup = BeautifulSoup(response.content, 'html.parser')
            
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
            
            # Scrape reviews
            reviews_url = f"{movie_link}reviews"
            reviews_response = self._make_request(reviews_url)
            if reviews_response and reviews_response.status_code == 200:
                logger.info(f"Scraping reviews from: {reviews_url}")
                self._parse_reviews_page(reviews_response, imdb_data)
            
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
            if char_data["imdb_quotes"]:
                aggregated_parts.append(f"IMDb Quotes: {' '.join(char_data['imdb_quotes'][:20])}")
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
