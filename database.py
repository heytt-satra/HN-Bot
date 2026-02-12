import sqlite3
import time
import os
from contextlib import contextmanager
from typing import Generator, Optional, Dict, List
from datetime import datetime, timedelta
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from config import config
from logger import logger

class Database:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._ensure_db_dir()
        self._init_db()

    def _ensure_db_dir(self):
        """Ensure the directory for the database exists."""
        db_dir = os.path.dirname(self.db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)

    @contextmanager
    def _get_connection(self) -> Generator[sqlite3.Connection, None, None]:
        """Yields a database connection with WAL mode enabled."""
        conn = sqlite3.connect(
            self.db_path, 
            timeout=30, 
            check_same_thread=False
        )
        try:
            # Enable WAL mode for better concurrency
            conn.execute("PRAGMA journal_mode=WAL;")
            # conn.execute("PRAGMA synchronous=NORMAL;") # Optional: faster, slightly less safe on power loss
            yield conn
        finally:
            conn.close()

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.1, min=0.1, max=0.5),
        retry=retry_if_exception_type(sqlite3.OperationalError),
        reraise=True
    )
    def _execute(self, query: str, params: tuple = ()) -> sqlite3.Cursor:
        """Execute a query with retry logic for locked databases."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            conn.commit()
            return cursor

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.1, min=0.1, max=0.5),
        retry=retry_if_exception_type(sqlite3.OperationalError),
        reraise=True
    )
    def _fetchone(self, query: str, params: tuple = ()) -> Optional[tuple]:
        """Execute a query and fetch one result."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return cursor.fetchone()
            
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.1, min=0.1, max=0.5),
        retry=retry_if_exception_type(sqlite3.OperationalError),
        reraise=True
    )
    def _fetchall(self, query: str, params: tuple = ()) -> List[tuple]:
        """Execute a query and fetch all results."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return cursor.fetchall()
            
    def _init_db(self):
        """Initialize database tables."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Seen stories table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS seen_stories (
                        story_id INTEGER PRIMARY KEY,
                        first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        rank INTEGER,
                        url TEXT,
                        title TEXT
                    );
                """)
                
                # Failed deliveries table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS failed_deliveries (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        story_id INTEGER,
                        recipient TEXT,
                        error TEXT,
                        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        retry_count INTEGER DEFAULT 0
                    );
                """)
                
                # Metrics table
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS metrics (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        metric_type TEXT,
                        value INTEGER,
                        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                
                # Create indexes
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_seen_stories_timestamp ON seen_stories(first_seen);")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_failed_deliveries_timestamp ON failed_deliveries(timestamp);")
                
                conn.commit()
                logger.info("Database initialized successfully at %s", self.db_path)
        except Exception as e:
            logger.critical("Failed to initialize database: %s", e)
            sys.exit(1)

    def is_story_seen(self, story_id: int) -> bool:
        """Check if a story has already been processed."""
        result = self._fetchone("SELECT 1 FROM seen_stories WHERE story_id = ?", (story_id,))
        return result is not None

    def mark_story_seen(self, story_id: int, rank: int, url: str, title: str):
        """Mark a story as processed."""
        try:
            self._execute(
                "INSERT OR IGNORE INTO seen_stories (story_id, rank, url, title, first_seen) VALUES (?, ?, ?, ?, ?)",
                (story_id, rank, url, title, datetime.now())
            )
            self._log_metric("story_processed", 1)
        except Exception as e:
            logger.error(f"Failed to mark story {story_id} as seen: {e}")

    def log_failure(self, story_id: int, recipient: str, error: str):
        """Log a failed delivery."""
        try:
            self._execute(
                "INSERT INTO failed_deliveries (story_id, recipient, error, timestamp, retry_count) VALUES (?, ?, ?, ?, ?)",
                (story_id, recipient, error, datetime.now(), 0)
            )
            self._log_metric("delivery_failure", 1)
        except Exception as e:
            logger.error(f"Failed to log failure for story {story_id}: {e}")

    def _log_metric(self, metric_type: str, value: int):
        """Log a metric."""
        try:
            self._execute(
                "INSERT INTO metrics (metric_type, value, timestamp) VALUES (?, ?, ?)",
                (metric_type, value, datetime.now())
            )
        except Exception as e:
            logger.error(f"Failed to log metric {metric_type}: {e}")

    def get_todays_stories_count(self) -> int:
        """Get the number of stories processed today."""
        today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        result = self._fetchone(
            "SELECT COUNT(*) FROM seen_stories WHERE first_seen >= ?",
            (today_start,)
        )
        return result[0] if result else 0

    def get_last_processed_time(self) -> Optional[str]:
        """Get the timestamp of the last processed story."""
        result = self._fetchone("SELECT MAX(first_seen) FROM seen_stories")
        return result[0] if result and result[0] else None

# Global database instance
db = Database(config.DB_PATH)
