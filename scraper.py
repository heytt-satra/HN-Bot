import requests
from typing import Tuple, Optional
from newspaper import Article, Config as NewspaperConfig
from bs4 import BeautifulSoup
import lxml.html.clean
from logger import logger

class Scraper:
    USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'

    def scrape(self, url: str) -> Tuple[Optional[str], bool]:
        """
        Scrape article content from URL.
        Returns: (text_content, success_boolean)
        """
        if not url:
            return None, False

        # 1. Try newspaper3k
        try:
            logger.info(f"Scraping with newspaper3k: {url}")
            config = NewspaperConfig()
            config.browser_user_agent = self.USER_AGENT
            config.request_timeout = 15
            
            article = Article(url, config=config)
            article.download()
            article.parse()
            
            text = article.text.strip()
            
            if len(text) > 500:
                logger.info("Newspaper3k scrape successful")
                return self._clean_and_truncate(text), True
            else:
                logger.warning("Newspaper3k returned short text, trying fallback")
        except Exception as e:
            logger.warning(f"Newspaper3k failed: {e}")

        # 2. Fallback: BeautifulSoup
        try:
            logger.info(f"Scraping with BeautifulSoup fallback: {url}")
            response = requests.get(url, headers={'User-Agent': self.USER_AGENT}, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Remove scripts and styles
            for script in soup(["script", "style", "nav", "footer", "header", "aside"]):
                script.decompose()
                
            text = soup.get_text(separator=' ', strip=True)
            
            if len(text) > 200:
                logger.info("BeautifulSoup scrape successful")
                return self._clean_and_truncate(text), True
            else:
                logger.warning("BeautifulSoup returned short text")
        except Exception as e:
            logger.error(f"BeautifulSoup fallback failed: {e}")

        return None, False

    def _clean_and_truncate(self, text: str, max_chars: int = 15000) -> str:
        """Clean whitespace and truncate text to fit Gemini context limit."""
        if not text:
            return ""
            
        # Normalize whitespace
        cleaned = " ".join(text.split())
        
        # Truncate
        if len(cleaned) > max_chars:
            return cleaned[:max_chars] + "..."
        return cleaned

# Global instance
scraper = Scraper()
