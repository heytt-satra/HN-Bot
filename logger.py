import os
import logging
from logging.handlers import RotatingFileHandler
from config import config

def setup_logger(name: str = "hnbot") -> logging.Logger:
    """Configure and return a logger with rotating file handler and console handler."""
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)

    # Prevent adding duplicate handlers if setup detection is called multiple times
    if logger.handlers:
        return logger

    # Ensure log directory exists
    log_dir = os.path.dirname(config.LOG_PATH)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)

    # Formatter
    formatter = logging.Formatter(
        '%(asctime)s | %(levelname)-8s | %(module)s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # Rotating File Handler (10MB, 5 backups)
    try:
        file_handler = RotatingFileHandler(
            config.LOG_PATH,
            maxBytes=10 * 1024 * 1024,
            backupCount=5,
            encoding='utf-8'
        )
        file_handler.setFormatter(formatter)
        file_handler.setLevel(logging.INFO)
        logger.addHandler(file_handler)
    except Exception as e:
        print(f"Failed to set up file logging: {e}")

    # Console Handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(logging.INFO)
    logger.addHandler(console_handler)

    return logger

# Create a global logger instance for easy import
logger = setup_logger()
