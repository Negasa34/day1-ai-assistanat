"""Application configuration for OdaaCoding."""

import os
import tempfile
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

# Public deployments must opt in explicitly, for example through Streamlit
# Community Cloud secrets. The app entry point also supports this setting as
# an environment variable for local testing.
PUBLIC_DEPLOYMENT = os.getenv(
    "ODAACODING_PUBLIC_DEPLOYMENT",
    "",
).strip().lower() in {"1", "true", "yes", "on"}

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
if PUBLIC_DEPLOYMENT:
    DATA_DIR = Path(tempfile.gettempdir()) / "odaacoding"
else:
    DATA_DIR = BASE_DIR / "data"

DATABASE_PATH = DATA_DIR / "odaacoding.db"

# Workspace directory for coding projects
WORKSPACE_DIR = BASE_DIR / "workspace"

# Upload directory
UPLOAD_DIR = DATA_DIR / "uploads"

if not PUBLIC_DEPLOYMENT:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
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
