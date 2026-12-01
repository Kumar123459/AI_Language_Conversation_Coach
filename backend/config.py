import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR / ".env")

LANGUAGES = {
    "English": ("en_us", "en-US"),
    "French": ("fr", "fr-FR"),
    "Spanish": ("es", "es-ES"),
    "Hindi": ("hi", "hi-IN"),
    "Japanese": ("ja", "ja-JP"),
    "German": ("de", "de-DE"),
    "Telugu": ("te", "te-IN"),
    "Tamil": ("ta", "ta-IN"),
}

SCENARIOS = [
    "Ordering Food at a Restaurant",
    "Asking for Directions",
    "Job Interview",
    "Shopping at a Market",
    "Hotel Check-in",
    "Visiting a Doctor",
]

SESSION_EXCHANGE_LIMIT = 10
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

