"""Application configuration for OdaaCoding."""

import os
from pathlib import Path

from dotenv import load_dotenv

# Project root
BASE_DIR = Path(__file__).resolve().parent

# Load environment variables from .env
load_dotenv(BASE_DIR / ".env")

# Application identity
APP_NAME = "OdaaCoding"
APP_DESCRIPTION = "Your Local AI Coding Agent"
APP_TAGLINE = "Code. Learn. Build. Innovate."

# Ollama configuration
OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://localhost:11434",
).rstrip("/")

DEFAULT_MODEL = os.getenv(
    "OLLAMA_MODEL",
    "qwen2.5-coder:7b",
)

REQUEST_TIMEOUT_SECONDS = int(
    os.getenv(
        "OLLAMA_TIMEOUT",
        os.getenv("OLLAMA_TIMEOUT_SECONDS", "180"),
    )
)

# AI configuration
MAX_CONTEXT_MESSAGES = int(
    os.getenv("MAX_CONTEXT_MESSAGES", "20")
)

MAX_RESPONSE_TOKENS = int(
    os.getenv("MAX_RESPONSE_TOKENS", "2048")
)

TEMPERATURE = float(
    os.getenv("AI_TEMPERATURE", "0.3")
)

# Local database
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DATABASE_PATH = DATA_DIR / "odaacoding.db"

# Workspace directory for coding projects
WORKSPACE_DIR = BASE_DIR / "workspace"
WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)

# Upload directory
UPLOAD_DIR = DATA_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Supported languages
SUPPORTED_LANGUAGES = [
    "English",
    "Afaan Oromoo",
]

# Supported AI modes
AI_MODES = [
    "General Assistant",
    "Coding Agent",
    "Learning Tutor",
    "Document Assistant",
]
