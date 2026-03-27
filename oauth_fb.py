import os

import requests
from dotenv import load_dotenv
from flask import Blueprint, redirect, request

from config_utils import write_env_value


load_dotenv()
oauth_bp = Blueprint("oauth", __name__)

APP_ID = (os.getenv("FB_APP_ID") or "").strip()
APP_SECRET = (os.getenv("FB_APP_SECRET") or "").strip()
REDIRECT_URI = (os.getenv("FB_REDIRECT_URI") or "").strip()
PAGE_ID = (os.getenv("FB_PAGE_ID") or "").strip()


@oauth_bp.route("/connect")
def connect():
    scopes = "pages_manage_posts,pages_read_engagement,pages_show_list,public_profile"
    auth_url = (
        "https://www.facebook.com/v21.0/dialog/oauth?"
        f"client_id={APP_ID}&redirect_uri={REDIRECT_URI}&scope={scopes}"
    )
    return redirect(auth_url)


@oauth_bp.route("/callback")
def callback():
    code = request.args.get("code")
    if not code:
        return "Nessun code ricevuto.", 400

    token_url = "https://graph.facebook.com/v21.0/oauth/access_token"
    response = requests.get(
        token_url,
        params={
            "client_id": APP_ID,
            "redirect_uri": REDIRECT_URI,
            "client_secret": APP_SECRET,
            "code": code,
        },
        timeout=60,
    )
    if response.status_code != 200:
        return f"Scambio code fallito: {response.text}", 400
    short_token = response.json().get("access_token")

    exchange = requests.get(
        token_url,
        params={
            "grant_type": "fb_exchange_token",
            "client_id": APP_ID,
            "client_secret": APP_SECRET,
            "fb_exchange_token": short_token,
        },
        timeout=60,
    )
    if exchange.status_code != 200:
        return f"Exchange fallito: {exchange.text}", 400
    long_user_token = exchange.json().get("access_token")

    pages = requests.get(
        "https://graph.facebook.com/me/accounts",
        params={"access_token": long_user_token},
        timeout=60,
    ).json()

    page_token = None
    for page in pages.get("data", []):
        if page.get("id") == PAGE_ID:
            page_token = page.get("access_token")
            break

    if not page_token:
        return "Impossibile trovare la pagina: controlla FB_PAGE_ID.", 400

    write_env_value("FB_PAGE_ACCESS_TOKEN", page_token)
    return "Collegamento completato. Puoi chiudere questa pagina."


def ensure_page_token() -> None:
    token = (os.getenv("FB_PAGE_ACCESS_TOKEN") or os.getenv("FB_PAGE_TOKEN") or "").strip()
    if not token:
        raise RuntimeError("Token pagina mancante. Apri /connect per collegare Facebook.")