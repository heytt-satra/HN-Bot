import time
import requests
from typing import List, Optional, Dict, Any
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_exception_type
from logger import logger
from config import config

class HNClient:
    BASE_URL = "https://hacker-news.firebaseio.com/v0"
    
    def __init__(self):
        self._top_stories_cache = []
        self._last_fetch_time = 0
        self._cache_ttl = 60  # seconds

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_fixed(2),
        retry=retry_if_exception_type(requests.RequestException),
        reraise=False
    )
    def get_top_stories(self, limit: int = 10) -> List[int]:
        """Fetch top N stories from HN with caching."""
        now = time.time()
        if self._top_stories_cache and (now - self._last_fetch_time < self._cache_ttl):
            logger.debug("Returning cached top stories")
            return self._top_stories_cache[:limit]

        try:
            response = requests.get(f"{self.BASE_URL}/topstories.json", timeout=10)
            response.raise_for_status()
            story_ids = response.json()
            
            self._top_stories_cache = story_ids
            self._last_fetch_time = now
            
            logger.info(f"Fetched {len(story_ids)} top stories")
            return story_ids[:limit]
        except Exception as e:
            logger.error(f"Failed to fetch top stories: {e}")
            return []

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_fixed(2),
        retry=retry_if_exception_type(requests.RequestException),
        reraise=False
    )
    def get_story_details(self, story_id: int) -> Optional[Dict[str, Any]]:
        """Fetch details for a specific story."""
        try:
            response = requests.get(f"{self.BASE_URL}/item/{story_id}.json", timeout=10)
            response.raise_for_status()
            story = response.json()
            
            if not story:
                logger.warning(f"Story {story_id} returned None")
                return None
                
            return story
        except Exception as e:
            logger.error(f"Failed to fetch details for story {story_id}: {e}")
            return None

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_fixed(2),
        retry=retry_if_exception_type(requests.RequestException),
        reraise=False
    )
    def get_story_context(self, story_id: int, kids_ids: List[int] = None) -> str:
        """Fetch story text (Ask HN) and top comments context."""
        context_parts = []
        
        # 1. Get story text (if Ask HN)
        story = self.get_story_details(story_id)
        if story and story.get('text'):
            context_parts.append(f"Story Text: {story['text']}")
            
        # 2. Get top comments (limit 5)
        if not kids_ids:
            return "\n\n".join(context_parts)
            
        top_kids = kids_ids[:5]
        comments_text = []
        
        for kid_id in top_kids:
            try:
                kid = self.get_story_details(kid_id)
                if kid and kid.get('text') and not kid.get('deleted'):
                    comments_text.append(f"- {kid['text']}")
            except Exception:
                continue
                
        if comments_text:
            context_parts.append("Top Comments:\n" + "\n".join(comments_text))
            
        return "\n\n".join(context_parts)

# Global instance
hn_client = HNClient()
