import os
import sys
from dataclasses import dataclass
from typing import List
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

@dataclass
class Config:
    """Application configuration based on environment variables."""
    GEMINI_API_KEY: str
    TWILIO_ACCOUNT_SID: str
    TWILIO_AUTH_TOKEN: str
    TWILIO_FROM_NUMBER: str
    RECIPIENTS: List[str]
    POLL_INTERVAL_SECONDS: int
    TOP_N_STORIES: int
    DB_PATH: str
    LOG_PATH: str
    HEALTH_CHECK_PORT: int

    @classmethod
    def load(cls) -> 'Config':
        """Load configuration from environment variables and validate."""
        required_vars = [
            "GEMINI_API_KEY",
            "TWILIO_ACCOUNT_SID",
            "TWILIO_AUTH_TOKEN",
            "TWILIO_FROM_NUMBER",
            "RECIPIENTS"
        ]

        missing = [var for var in required_vars if not os.getenv(var)]
        if missing:
            print(f"CRITICAL: Missing required environment variables: {', '.join(missing)}", file=sys.stderr)
            sys.exit(1)

        # Parse recipients
        recipients_str = os.getenv("RECIPIENTS", "")
        recipients = [r.strip() for r in recipients_str.split(",") if r.strip()]
        if not recipients:
            print("CRITICAL: No recipients defined in RECIPIENTS environment variable.", file=sys.stderr)
            sys.exit(1)

        return cls(
            GEMINI_API_KEY=os.getenv("GEMINI_API_KEY"),
            TWILIO_ACCOUNT_SID=os.getenv("TWILIO_ACCOUNT_SID"),
            TWILIO_AUTH_TOKEN=os.getenv("TWILIO_AUTH_TOKEN"),
            TWILIO_FROM_NUMBER=os.getenv("TWILIO_FROM_NUMBER"),
            RECIPIENTS=recipients,
            POLL_INTERVAL_SECONDS=int(os.getenv("POLL_INTERVAL_SECONDS", "60")),
            TOP_N_STORIES=int(os.getenv("TOP_N_STORIES", "10")),
            DB_PATH=os.getenv("DB_PATH", "./data/hnbot.db"),
            LOG_PATH=os.getenv("LOG_PATH", "./logs/hnbot.log"),
            HEALTH_CHECK_PORT=int(os.getenv("HEALTH_CHECK_PORT", "8080"))
        )

# Global config instance
try:
    config = Config.load()
except Exception as e:
    print(f"Failed to load config: {e}", file=sys.stderr)
    sys.exit(1)
