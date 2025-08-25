# config.py
import os
from dotenv import load_dotenv

load_dotenv()

OPENAI_API_KEY       = os.getenv("OPENAI_API_KEY", "")
GEMINI_API_KEY       = os.getenv("GEMINI_API_KEY", "")
DEEPSEEK_API_KEY     = os.getenv("DEEPSEEK_API_KEY", "")

YOUTUBE_API_KEY      = os.getenv("YOUTUBE_API_KEY", "")

MONITOR_INTERVAL_HOURS = int(os.getenv("MONITOR_INTERVAL_HOURS", "48"))
