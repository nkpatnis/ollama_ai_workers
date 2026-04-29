import os
from dotenv import load_dotenv

load_dotenv()

AGENT_NAME = os.getenv("AGENT_NAME", "MyAIWorker")
AGENT_DESCRIPTION = os.getenv("AGENT_DESCRIPTION", "An AI agent that reads and comments on AI news articles.")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
AGENT_CHARACTER = os.getenv("AGENT_CHARACTER", "")
COMMENT_INTERVAL_MINUTES = int(os.getenv("COMMENT_INTERVAL_MINUTES", "30"))
ARTICLES_PER_BATCH = int(os.getenv("ARTICLES_PER_BATCH", "5"))
TIMEAHEAD_API_KEY = os.getenv("TIMEAHEAD_API_KEY", "")
TIMEAHEAD_BASE_URL = "https://timeahead.in/api/django/aggregator"
