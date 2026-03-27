import os
import secrets
from functools import wraps
from hmac import compare_digest

from flask import Response, request

from config_utils import write_env_value


def ensure_secret_key() -> str:
    secret_key = (os.getenv("FLASK_SECRET_KEY") or "").strip()
    if secret_key:
        return secret_key

    generated = secrets.token_urlsafe(32)
    write_env_value("FLASK_SECRET_KEY", generated)
    return generated


def auth_required() -> bool:
    return (os.getenv("REQUIRE_DASHBOARD_AUTH") or "1").strip() == "1"


def dashboard_credentials() -> tuple[str, str]:
    return (os.getenv("DASHBOARD_USER") or "").strip(), (os.getenv("DASHBOARD_PASS") or "").strip()


def auth_configured() -> bool:
    user, password = dashboard_credentials()
    return bool(user and password)


def requires_auth(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not auth_required():
            return func(*args, **kwargs)

        user, password = dashboard_credentials()
        if not user or not password:
            return Response("Dashboard credentials missing", 503)

        auth = request.authorization
        if not auth:
            return Response("Authentication required", 401, {"WWW-Authenticate": 'Basic realm="Dashboard"'})

        username_ok = compare_digest(auth.username or "", user)
        password_ok = compare_digest(auth.password or "", password)
        if not (username_ok and password_ok):
            return Response("Authentication required", 401, {"WWW-Authenticate": 'Basic realm="Dashboard"'})

        return func(*args, **kwargs)

    return wrapper