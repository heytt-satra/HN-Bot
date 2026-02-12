# HN News Breaker WhatsApp Bot

A production-ready Python bot that monitors Hacker News, summarizes top stories using Google Gemini AI, and broadcasts them via WhatsApp.

## Features
- **Real-time Monitoring**: Checks HN top stories every 60 seconds.
- **AI Summarization**: Uses Gemini 1.5 Flash for concise, fact-based summaries.
- **Smart Scraping**: Newspaper3k + BeautifulSoup fallback for paywalls.
- **Reliable Messaging**: Twilio WhatsApp integration with rate limiting.
- **Resilitence**: SQLite WAL mode, automatic retries, and health monitoring.

## Setup Instructions

### 1. Prerequisites
- Python 3.11+
- A Google Gemini API Key
- A Twilio Account (SID, Token, WhatsApp sender)
- A DigitalOcean Droplet (or any Linux server)

### 2. Installation
```bash
# Clone the repository
git clone <repo_url> /opt/hnbot
cd /opt/hnbot

# specific directory setup
mkdir -p logs data

# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Configuration
Copy `.env.example` to `.env` and fill in your details:
```bash
cp .env.example .env
nano .env
```

### 4. Running Locally
```bash
# Check syntax and dry run
python main.py
```

## Deployment (Systemd)

1. **Copy Service File**:
   ```bash
   sudo cp systemd/hnbot.service /etc/systemd/system/
   ```

2. **Reload & Start**:
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable hnbot
   sudo systemctl start hnbot
   ```

3. **Monitor**:
   ```bash
   # Check status
   sudo systemctl status hnbot
   # View logs
   sudo journalctl -u hnbot -f
   ```

## Monitoring
- **Health Check Endpoint**: `http://YOUR_SERVER_IP:8080/health`
- Returns JSON status with uptime and processed count.

## Project Structure
- `main.py`: Entry point and orchestration.
- `config.py`: Configuration management.
- `database.py`: SQLite wrapper.
- `hn_client.py`: Hacker News API client.
- `scraper.py`: Article extractor.
- `ai_summarizer.py`: Gemini summarizer.
- `whatsapp_sender.py`: Twilio integration.
