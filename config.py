"""Auth server configuration."""

import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.environ["DATABASE_URL"]

JWT_SECRET = os.environ["JWT_SECRET"]
JWT_ALGORITHM = os.environ.get("JWT_ALGORITHM", "HS256")
JWT_EXPIRE_HOURS = int(os.environ.get("JWT_EXPIRE_HOURS", "720"))

GOOGLE_CLIENT_ID = os.environ["GOOGLE_CLIENT_ID"]
GOOGLE_CLIENT_SECRET = os.environ["GOOGLE_CLIENT_SECRET"]

AUTH_SERVER_URL = os.environ.get("AUTH_SERVER_URL", "http://localhost:8000")
VOICEIN_CALLBACK_PORT = int(os.environ.get("VOICEIN_CALLBACK_PORT", "23412"))
