from flask import Flask, jsonify
import threading
import time
from datetime import datetime
from config import config
from database import db
from logger import logger

app = Flask(__name__)
START_TIME = time.time()

@app.route('/health')
def health_check():
    try:
        uptime = int(time.time() - START_TIME)
        stories_processed = db.get_todays_stories_count()
        last_processed = db.get_last_processed_time()
        
        return jsonify({
            "status": "ok",
            "uptime_seconds": uptime,
            "timestamp": datetime.now().isoformat(),
            "metrics": {
                "stories_processed_today": stories_processed,
                "last_story_time": last_processed
            }
        })
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

def run_server():
    """Run the Flask server in a blocking way (intended for thread)."""
    try:
        app.run(host='0.0.0.0', port=config.HEALTH_CHECK_PORT, debug=False, use_reloader=False)
    except Exception as e:
        logger.critical(f"Health server crashed: {e}")

def start_health_server():
    """Start the health server in a daemon thread."""
    thread = threading.Thread(target=run_server, daemon=True)
    thread.start()
    logger.info(f"Health server started on port {config.HEALTH_CHECK_PORT}")
