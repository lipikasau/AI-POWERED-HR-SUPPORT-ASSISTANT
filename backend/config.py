import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent

# Load root .env first, then backend/.env if present
load_dotenv(ROOT_DIR / ".env")
load_dotenv(BASE_DIR / ".env", override=False)


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    ENV = os.getenv("FLASK_ENV", "development")
    DEBUG = _parse_bool(os.getenv("FLASK_DEBUG"), default=False)
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-secret-key-in-production")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", SECRET_KEY)
    JWT_EXPIRATION_HOURS = int(os.getenv("JWT_EXPIRATION_HOURS", "24"))

    # Database
    INSTANCE_DIR = BASE_DIR / "instance"
    INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
    raw_db_url = os.getenv("DATABASE_URL", "")
    if raw_db_url.startswith("sqlite:///") and not raw_db_url.startswith("sqlite:////"):
        # Relative SQLite path resolved inside backend/instance
        db_filename = raw_db_url.replace("sqlite:///", "", 1)
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{(INSTANCE_DIR / db_filename).as_posix()}"
    elif raw_db_url:
        SQLALCHEMY_DATABASE_URI = raw_db_url
    else:
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{(INSTANCE_DIR / 'hr_assistant.db').as_posix()}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # CORS
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    ]

    # File uploads
    UPLOAD_FOLDER = str(BASE_DIR / os.getenv("UPLOAD_FOLDER", "uploads"))
    SAMPLE_DOCS_DIR = str(BASE_DIR / "sample_docs")
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_UPLOAD_SIZE_MB", "10")) * 1024 * 1024
    ALLOWED_EXTENSIONS = {"pdf", "txt"}

    # Demo seeding
    SEED_DEMO_DATA = _parse_bool(os.getenv("SEED_DEMO_DATA"), default=True)

    # AI Provider selection
    AI_PROVIDER = os.getenv("AI_PROVIDER", "mock").strip().lower()
    AI_FALLBACK_TO_MOCK = _parse_bool(os.getenv("AI_FALLBACK_TO_MOCK"), default=True)

    # IBM watsonx Assistant v2
    WATSONX_ASSISTANT_API_KEY = os.getenv("WATSONX_ASSISTANT_API_KEY", "").strip()
    WATSONX_ASSISTANT_URL = os.getenv("WATSONX_ASSISTANT_URL", "").strip().rstrip("/")
    WATSONX_ASSISTANT_ID = os.getenv("WATSONX_ASSISTANT_ID", "").strip()
    WATSONX_ASSISTANT_VERSION = os.getenv("WATSONX_ASSISTANT_VERSION", "2024-08-25").strip()

    # IBM watsonx.ai (Granite foundation models)
    WATSONX_AI_API_KEY = os.getenv("WATSONX_AI_API_KEY", "").strip()
    WATSONX_AI_URL = os.getenv(
        "WATSONX_AI_URL", "https://us-south.ml.cloud.ibm.com"
    ).strip().rstrip("/")
    WATSONX_AI_PROJECT_ID = os.getenv("WATSONX_AI_PROJECT_ID", "").strip()
    WATSONX_AI_VERSION = os.getenv("WATSONX_AI_VERSION", "2025-02-11").strip()
    WATSONX_AI_MODEL_ID = os.getenv(
        "WATSONX_AI_MODEL_ID", "ibm/granite-3-3-8b-instruct"
    ).strip()
    WATSONX_AI_MAX_NEW_TOKENS = int(os.getenv("WATSONX_AI_MAX_NEW_TOKENS", "450"))
    WATSONX_AI_MIN_NEW_TOKENS = int(os.getenv("WATSONX_AI_MIN_NEW_TOKENS", "10"))
    WATSONX_AI_TEMPERATURE = float(os.getenv("WATSONX_AI_TEMPERATURE", "0.2"))
    WATSONX_AI_TOP_P = float(os.getenv("WATSONX_AI_TOP_P", "0.9"))
    WATSONX_AI_REPETITION_PENALTY = float(
        os.getenv("WATSONX_AI_REPETITION_PENALTY", "1.05")
    )

    # Semantic Embeddings & Vector Search
    EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "local_hybrid").strip().lower()
    WATSONX_EMBEDDING_MODEL_ID = os.getenv(
        "WATSONX_EMBEDDING_MODEL_ID", "ibm/slate-125m-english-rtrvr"
    ).strip()

    # IBM watsonx Orchestrate (Workflow Automation)
    ORCHESTRATE_PROVIDER = os.getenv("ORCHESTRATE_PROVIDER", "mock").strip().lower()
    ORCHESTRATE_FALLBACK_TO_MOCK = _parse_bool(
        os.getenv("ORCHESTRATE_FALLBACK_TO_MOCK"), default=True
    )
    ORCHESTRATE_DEPLOYMENT_TYPE = (
        os.getenv("ORCHESTRATE_DEPLOYMENT_TYPE", "ibm_cloud").strip().lower()
    )
    ORCHESTRATE_API_KEY = os.getenv("ORCHESTRATE_API_KEY", "").strip()
    ORCHESTRATE_URL = os.getenv("ORCHESTRATE_URL", "").strip().rstrip("/")
    ORCHESTRATE_INSTANCE_ID = os.getenv("ORCHESTRATE_INSTANCE_ID", "").strip()
    ORCHESTRATE_FLOW_ID = os.getenv("ORCHESTRATE_FLOW_ID", "").strip()

    # HR Notification Service
    NOTIFICATION_CHANNEL = os.getenv("NOTIFICATION_CHANNEL", "database").strip().lower()
    NOTIFICATION_WEBHOOK_URL = os.getenv("NOTIFICATION_WEBHOOK_URL", "").strip()


class TestConfig(Config):
    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SEED_DEMO_DATA = False
    AI_PROVIDER = "mock"
    AI_FALLBACK_TO_MOCK = True
    EMBEDDING_PROVIDER = "local_hybrid"
    ORCHESTRATE_PROVIDER = "mock"
    ORCHESTRATE_FALLBACK_TO_MOCK = True
    NOTIFICATION_CHANNEL = "database"
    JWT_SECRET_KEY = "test-jwt-secret-key"
    SECRET_KEY = "test-secret-key"
