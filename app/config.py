import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
_data_dir = os.getenv("DATA_DIR", "data")
STORAGE_TYPE = os.getenv("STORAGE_TYPE", "sqlite").strip().lower()

MYSQL_CONFIG={
    "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
    "port": int(os.getenv("MYSQL_PORT", 3306)),
    "user": os.getenv("MYSQL_USER", ""),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": os.getenv("MYSQL_DATABASE", ""),
}

BASE_DIR = Path(__file__).resolve().parent
USERS_FILE = BASE_DIR / _data_dir / "users.db"
USERS_FILE.parent.mkdir(parents=True, exist_ok=True)

MYSQL_TEST_DATABASE = os.getenv("MYSQL_TEST_DATABASE", "user_system_test")

def get_database_url():
    if STORAGE_TYPE == "sqlite":
        return f"sqlite:///{USERS_FILE}"
    elif STORAGE_TYPE == "mysql":
        return f"mysql+pymysql://{MYSQL_CONFIG['user']}:{MYSQL_CONFIG['password']}@{MYSQL_CONFIG['host']}:{MYSQL_CONFIG['port']}/{MYSQL_CONFIG['database']}?charset=utf8mb4"

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "deepseek").lower()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-flash")