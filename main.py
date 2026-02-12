import sys
import time
import signal
import threading
from typing import List

from config import config
from logger import logger
from database import db
from hn_client import hn_client
from scraper import scraper
from ai_summarizer import ai_summarizer
from filters import is_story_relevant
from whatsapp_sender import whatsapp_sender
from health_server import start_health_server

# Global control flag
SHUTDOWN_FLAG = False

def signal_handler(signum, frame):
    """Handle graceful shutdown signals."""
    global SHUTDOWN_FLAG
    logger.info(f"Received signal {signum}. Initiating graceful shutdown...")
    SHUTDOWN_FLAG = True

def process_story(story_id: int, rank: int):
    """Process a single story through the pipeline."""
    if db.is_story_seen(story_id):
        logger.debug(f"Story {story_id} already seen. Skipping.")
        return

    logger.info(f"Processing new story: {story_id} (Rank #{rank})")
    
    # 1. Fetch details
    details = hn_client.get_story_details(story_id)
    if not details:
        return

    url = details.get('url')
    title = details.get('title', 'Unknown Title')
    score = details.get('score', 0)
    descendants = details.get('descendants', 0)  # comment count

    # --- Keyword Relevance Filter ---
    is_relevant, relevance_score, reason = is_story_relevant(details)
    if not is_relevant:
        logger.info(f"Story {story_id} FILTERED OUT (score: {relevance_score}, reason: {reason}): {title}")
        db.mark_story_seen(story_id, rank, url or "FILTERED", title)
        return
    else:
        logger.info(f"Story {story_id} PASSED filter (score: {relevance_score}, reason: {reason}): {title}")

    if not url:
        logger.info(f"Story {story_id} has no URL (likely Ask HN). Marking as seen and skipping.")
        db.mark_story_seen(story_id, rank, "NO_URL", title)
        return

    # 2. Get Context (HN Text + Comments)
    logger.info(f"Fetching HN context for: {title}")
    text = hn_client.get_story_context(story_id, details.get('kids'))
    is_success = bool(text)
    
    # 3. Summarize
    if is_success:
        summary = ai_summarizer.summarize(text, title)
    else:
        summary = "No discussion context available."

    # 4. Broadcast
    logger.info(f"Broadcasting story {story_id}")
    success_count, errors = whatsapp_sender.broadcast_story(
        story_id=story_id,
        rank=rank,
        title=title,
        url=url,
        score=score,
        comments=descendants,
        summary=summary,
        is_scrape_success=is_success
    )

    if errors:
        logger.warning(f"Broadcast completed with errors: {errors}")
    else:
        logger.info(f"Broadcast successful to {success_count} recipients")

    # 5. Mark done
    db.mark_story_seen(story_id, rank, url, title)

def main_loop():
    """Main polling loop."""
    logger.info("Starting main bot loop")
    
    while not SHUTDOWN_FLAG:
        try:
            start_cycle = time.time()
            
            # Fetch top stories
            top_ids = hn_client.get_top_stories(limit=config.TOP_N_STORIES)
            
            # Process in reverse (10 down to 1) so newer ranks don't overshadow top ranks?
            # Actually, standard is usually 1 to 10. 
            # Requirement says: "Reverse list (process #10 to #1)"
            # This allows the #1 story to be the LAST one sent, appearing at the bottom of the chat? 
            # Or maybe they want to see #10 first. 
            # Regardless, I will follow the instruction: "Reverse list"
            
            # Enumerate to get ranks. top_ids[0] is rank 1.
            ranked_stories = list(enumerate(top_ids, start=1))
            reversed_stories = list(reversed(ranked_stories))
            
            for rank, story_id in reversed_stories:
                if SHUTDOWN_FLAG:
                    break
                    
                process_story(story_id, rank)
                
            # Sleep remainder of interval
            elapsed = time.time() - start_cycle
            sleep_time = max(1, config.POLL_INTERVAL_SECONDS - elapsed)
            
            if not SHUTDOWN_FLAG:
                logger.debug(f"Cycle complete. Sleeping for {sleep_time:.2f}s")
                time.sleep(sleep_time)
                
        except Exception as e:
            logger.critical(f"Unexpected error in main loop: {e}", exc_info=True)
            time.sleep(10) # Prevent rapid error loops

    logger.info("Main loop exited. Goodbye.")
    sys.exit(0)

if __name__ == "__main__":
    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    logger.info("HN News Breaker Bot Initializing...")
    
    # Start health server
    start_health_server()
    
    # Enter main loop
    main_loop()
