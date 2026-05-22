import os
import sys
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel

if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys.executable).parent
else:
    BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / '.env')


class Settings(BaseModel):
    one_dg_api_url: str = os.getenv('ONE_DG_API_URL', 'https://1dg.me/api/v2')
    one_dg_api_key: str = os.getenv('ONE_DG_API_KEY', '')
    app_host: str = os.getenv('APP_HOST', '127.0.0.1')
    app_port: int = int(os.getenv('APP_PORT', '8015'))

    # Login qua web API chính (không đăng ký local)
    auth_api_url: str = os.getenv('AUTH_API_URL', 'http://127.0.0.1:8001/auth/login')
    auth_api_url_candidates: str = os.getenv('AUTH_API_URL_CANDIDATES', '')
    auth_api_verify_ssl: bool = os.getenv('AUTH_API_VERIFY_SSL', 'true').lower() == 'true'
    session_secret: str = os.getenv('SESSION_SECRET', 'change-me-ytviews-session-secret')


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
