import os

from dotenv import load_dotenv
from flask import Flask

from app_scheduler import maybe_start_scheduler
from app_state import initialize_cache
from auth import ensure_secret_key
from dashboard_routes import dashboard_bp
from oauth_fb import oauth_bp


load_dotenv()
def create_app() -> Flask:
    app = Flask(__name__)
    app.secret_key = ensure_secret_key()
    initialize_cache()
    app.register_blueprint(oauth_bp)
    app.register_blueprint(dashboard_bp)
    maybe_start_scheduler()
    return app


app = create_app()


if __name__ == "__main__":
    app.run(
        host=os.getenv("FLASK_HOST", "0.0.0.0"),
        port=int(os.getenv("FLASK_PORT", "8082")),
        debug=False,
    )