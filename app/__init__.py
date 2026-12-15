import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import click
from flask import Flask, Response, jsonify
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException

from app.email import MockEmailService
from app.models import db
from app.routes.attempts import attempts
from app.routes.quizzes import quizzes
from app.routes.users import users
from app.seed import seed_quizzes
from app.services.notifications import requeue_pending


def create_app(test_config: dict[str, object] | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SQLALCHEMY_DATABASE_URI=os.environ.get("SQLALCHEMY_DATABASE_URI")
        or f"sqlite:///{Path(app.instance_path) / 'quizapp.db'}",
    )
    if test_config is not None:
        app.config.update(test_config)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    app.extensions["email_service"] = (
        app.config.get("EMAIL_SERVICE") or MockEmailService()
    )
    app.extensions["executor"] = ThreadPoolExecutor(max_workers=4)
    db.init_app(app)
    with app.app_context():
        db.create_all()
        requeue_pending(app)

    app.register_blueprint(quizzes)
    app.register_blueprint(users)
    app.register_blueprint(attempts)

    @app.errorhandler(Exception)
    def handle_error(error: Exception) -> tuple[Response, int]:
        if isinstance(error, IntegrityError):
            return jsonify(error="Resource already exists"), 409
        if isinstance(error, HTTPException):
            return jsonify(error=error.description), error.code or 500
        if isinstance(error, ValidationError):
            return jsonify(
                error="Invalid input",
                details=error.errors(include_url=False, include_context=False),
            ), 400
        app.logger.exception("Unhandled exception")
        return jsonify(error="Internal server error"), 500

    @app.cli.command("seed")
    def seed_command() -> None:
        seed_quizzes()
        click.echo("Quizzes seeded.")

    return app
