"""Flask entry point for the local savings calculator."""

import os
import secrets
from pathlib import Path

from flask import Flask

from . import db
from .calculations import STATUS_LABELS, format_units
from .views import dashboard


def create_app(config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        DATABASE=os.environ.get("SAVINGS_DATABASE") or str(Path(app.instance_path) / "savings.sqlite3"),
        SECRET_KEY=os.environ.get("SAVINGS_SECRET_KEY") or secrets.token_hex(32),
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=64 * 1024,
        AUTO_SEED=True,
    )
    if config:
        app.config.update(config)

    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    app.teardown_appcontext(db.close)
    app.cli.add_command(db.seed_command)
    app.register_blueprint(dashboard)
    app.jinja_env.filters["amount"] = format_units
    app.jinja_env.globals["status_labels"] = STATUS_LABELS
    with app.app_context():
        db.initialize()
    return app
