import time
from typing import List, Tuple
from twilio.rest import Client
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from config import config
from logger import logger
from database import db

class WhatsAppSender:
    def __init__(self):
        try:
            self.client = Client(config.TWILIO_ACCOUNT_SID, config.TWILIO_AUTH_TOKEN)
            logger.info("Twilio client initialized")
        except Exception as e:
            logger.critical(f"Failed to initialize Twilio client: {e}")
            self.client = None

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    def _send_single_message(self, to_number: str, body: str):
        """Send a single message with retries."""
        if not self.client:
            raise Exception("Twilio client not initialized")
            
        message = self.client.messages.create(
            from_=config.TWILIO_FROM_NUMBER,
            body=body,
            to=to_number
        )
        logger.info(f"Message sent to {to_number}: {message.sid}")
        return message.sid

    def broadcast_story(self, story_id: int, rank: int, title: str, url: str, score: int, comments: int, summary: str, is_scrape_success: bool = True) -> Tuple[int, List[str]]:
        """
        Broadcast a story to all recipients.
        Returns: (success_count, list_of_errors)
        """
        if not self.client:
            logger.error("Cannot broadcast: Twilio client missing")
            return 0, ["Twilio client missing"]

        # Format message
        if is_scrape_success:
            message_body = f"🚨 *HN #{rank}*\n\n{summary}\n\n📊 {score} pts | 💬 {comments} comments\n🔗 {url}"
        else:
            message_body = f"🚨 *HN #{rank}*\n\n⚠️ {summary}\n\n*{title}*\n\n📊 {score} pts | 💬 {comments} comments\n🔗 {url}"

        # Truncate to safe limit (1500 chars)
        if len(message_body) > 1500:
            message_body = message_body[:1497] + "..."

        success_count = 0
        errors = []

        for recipient in config.RECIPIENTS:
            try:
                # Rate limiting (1.1s delay between messages)
                time.sleep(1.1)
                
                self._send_single_message(recipient, message_body)
                success_count += 1
                
            except Exception as e:
                error_msg = str(e)
                logger.error(f"Failed to send to {recipient}: {error_msg}")
                db.log_failure(story_id, recipient, error_msg)
                errors.append(f"{recipient}: {error_msg}")

        return success_count, errors

# Global instance
whatsapp_sender = WhatsAppSender()
