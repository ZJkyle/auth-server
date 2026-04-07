"""VoiceIn Auth Server.

Handles Google OAuth login and JWT token management for VoiceIn desktop app.

Login flow:
1. Desktop app opens browser to /auth/google/login
2. User logs in with Google
3. Server redirects to localhost callback on desktop app with JWT token
4. Desktop app stores token and uses it for API calls
"""

import logging
import os
import secrets
from urllib.parse import urlencode

import uvicorn
from fastapi import FastAPI, HTTPException, Header
from fastapi.responses import RedirectResponse, HTMLResponse

import db
import auth
from config import VOICEIN_CALLBACK_PORT

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(title="VoiceIn Auth", version="1.0.0")

# In-memory state store for OAuth CSRF protection
_oauth_states: dict[str, bool] = {}


@app.on_event("startup")
def startup():
    db.init_db()
    logger.info("VoiceIn Auth Server started")


# --- OAuth Login ---

@app.get("/auth/google/login")
def google_login():
    """Redirect user to Google OAuth consent screen."""
    state = secrets.token_urlsafe(32)
    _oauth_states[state] = True
    url = auth.get_google_auth_url(state=state)
    return RedirectResponse(url)


@app.get("/auth/google/callback")
async def google_callback(code: str = "", state: str = "", error: str = ""):
    """Handle Google OAuth callback."""
    if error:
        return HTMLResponse(f"<h1>Login failed</h1><p>{error}</p>", status_code=400)

    if not code:
        raise HTTPException(400, "Missing authorization code")

    # Verify state to prevent CSRF
    if state not in _oauth_states:
        raise HTTPException(400, "Invalid state parameter")
    del _oauth_states[state]

    try:
        google_user = await auth.exchange_google_code(code)
    except Exception as e:
        logger.error("Google OAuth exchange failed: %s", e)
        raise HTTPException(502, "Failed to authenticate with Google")

    # Upsert user in database
    user = db.upsert_user(
        email=google_user["email"],
        name=google_user["name"],
        picture=google_user["picture"],
        google_id=google_user["google_id"],
    )

    # Create JWT
    token = auth.create_token(user["id"], user["email"])

    # Redirect to desktop app's localhost callback
    callback_url = f"http://127.0.0.1:{VOICEIN_CALLBACK_PORT}/auth/callback"
    params = urlencode({"token": token})
    return RedirectResponse(f"{callback_url}?{params}")


# --- Token Verification ---

@app.get("/auth/verify")
def verify(authorization: str = Header()):
    """Verify JWT token and return user info with subscription status.

    Desktop app calls this on startup to check if token is valid
    and get current subscription status.
    """
    token = authorization.removeprefix("Bearer ").strip()
    payload = auth.verify_token(token)
    if not payload:
        raise HTTPException(401, "Invalid or expired token")

    user = db.get_user_by_id(int(payload["sub"]))
    if not user:
        raise HTTPException(401, "User not found")

    return {
        "valid": True,
        "user": user,
    }


# --- API Keys ---

# Provider API keys -- served to authenticated users
_API_KEYS = {
    "stt_api_key": os.environ.get("VOICEIN_STT_API_KEY", ""),
    "llm_api_key": os.environ.get("VOICEIN_LLM_API_KEY", ""),
    "llm_paid_api_key": os.environ.get("VOICEIN_LLM_PAID_API_KEY", ""),
}


@app.get("/auth/keys")
def get_api_keys(authorization: str = Header()):
    """Return API keys for authenticated users."""
    token = authorization.removeprefix("Bearer ").strip()
    payload = auth.verify_token(token)
    if not payload:
        raise HTTPException(401, "Invalid or expired token")

    return {"keys": _API_KEYS}


# --- Health Check ---

@app.get("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)
