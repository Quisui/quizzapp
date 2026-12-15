from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

import pytest
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import select

from app import create_app
from app.email import MockEmailService
from app.models import Attempt, Notification, Quiz, db


class RecordingEmail(MockEmailService):
    def __init__(self, *, always_raise: bool = False) -> None:
        self.calls: list[tuple[str, str, str]] = []
        self.always_raise = always_raise

    def send(self, to: str, subject: str, body: str) -> None:
        self.calls.append((to, subject, body))
        if self.always_raise:
            raise RuntimeError("RecordingEmail delivery failed")


def wait_for_background_work(app: Flask) -> None:
    executor = cast(ThreadPoolExecutor, app.extensions["executor"])
    executor.shutdown(wait=True)


@pytest.fixture(autouse=True)
def clear_email_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("EMAIL_FAIL", raising=False)


@pytest.fixture
def email_service() -> RecordingEmail:
    return RecordingEmail()


@pytest.fixture
def app(tmp_path: Path, email_service: RecordingEmail) -> Iterator[Flask]:
    application = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path}/notifications.db",
            "EMAIL_SERVICE": email_service,
        }
    )
    try:
        yield application
    finally:
        wait_for_background_work(application)


@dataclass(frozen=True)
class StartedAttempt:
    id: int
    quiz_title: str
    answers: list[dict[str, int]]


def start_seeded_attempt(app: Flask) -> StartedAttempt:
    result = app.test_cli_runner().invoke(args=["seed"])
    assert result.exit_code == 0, result.output
    client = app.test_client()
    response = client.post(
        "/users", json={"name": "Ada Lovelace", "email": "ada@example.com"}
    )
    assert response.status_code == 201
    user = cast(dict[str, object], response.get_json())
    with app.app_context():
        quiz = db.session.scalar(select(Quiz).order_by(Quiz.id))
        assert quiz is not None
        quiz_id = quiz.id
        title = quiz.title
        answers = [
            {
                "question_id": question.id,
                "option_id": next(
                    option.id for option in question.options if option.is_correct
                ),
            }
            for question in quiz.questions
        ]
        assert len(answers) == 5
    response = client.post(
        "/attempts", json={"user_id": user["id"], "quiz_id": quiz_id}
    )
    assert response.status_code == 201
    body = cast(dict[str, object], response.get_json())
    attempt_id = body["id"]
    assert isinstance(attempt_id, int)
    return StartedAttempt(attempt_id, title, answers)


def submit(client: FlaskClient, attempt: StartedAttempt) -> dict[str, object]:
    response = client.post(
        f"/attempts/{attempt.id}/submit", json={"answers": attempt.answers}
    )
    assert response.status_code == 200
    return cast(dict[str, object], response.get_json())


def notification_for(attempt_id: int) -> Notification:
    notifications = db.session.scalars(
        select(Notification).where(Notification.attempt_id == attempt_id)
    ).all()
    assert len(notifications) == 1
    return notifications[0]


def test_success(app: Flask, email_service: RecordingEmail) -> None:
    attempt = start_seeded_attempt(app)
    body = submit(app.test_client(), attempt)
    wait_for_background_work(app)

    with app.app_context():
        notification = notification_for(attempt.id)
        assert notification.status == "sent"
        assert notification.retries == 0
        assert notification.error is None
    assert len(email_service.calls) == 1
    to, _, message = email_service.calls[0]
    assert to == "ada@example.com"
    completed_at = body["completed_at"]
    assert isinstance(completed_at, str)
    assert completed_at
    for expected in (
        "Ada Lovelace",
        "ada@example.com",
        attempt.quiz_title,
        "5/5",
        completed_at,
    ):
        assert expected in message


def test_failure(app: Flask, email_service: RecordingEmail) -> None:
    email_service.always_raise = True
    attempt = start_seeded_attempt(app)
    submit(app.test_client(), attempt)
    wait_for_background_work(app)

    with app.app_context():
        notification = notification_for(attempt.id)
        assert notification.status == "failed"
        assert notification.retries == 3
        assert notification.error is not None
        assert "RecordingEmail delivery failed" in notification.error
    assert len(email_service.calls) == 3


def test_email_fail_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    application = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path}/environment.db",
            "EMAIL_SERVICE": MockEmailService(),
        }
    )
    try:
        attempt = start_seeded_attempt(application)
        monkeypatch.setenv("EMAIL_FAIL", "1")
        submit(application.test_client(), attempt)
        wait_for_background_work(application)
        with application.app_context():
            notification = notification_for(attempt.id)
            assert notification.status == "failed"
            assert notification.retries == 3
    finally:
        wait_for_background_work(application)


def test_submit_creates_exactly_one_notification(app: Flask) -> None:
    attempt = start_seeded_attempt(app)
    submit(app.test_client(), attempt)

    with app.app_context():
        notification_for(attempt.id)


def test_startup_requeues_pending_notification(app: Flask) -> None:
    attempt = start_seeded_attempt(app)
    with app.app_context():
        record = db.session.get(Attempt, attempt.id)
        assert record is not None
        record.status = "completed"
        record.correct_count = 5
        record.total_questions = 5
        record.score = 1.0
        record.completed_at = datetime.now(UTC)
        db.session.add(Notification(attempt_id=attempt.id, status="pending", retries=0))
        db.session.commit()
    wait_for_background_work(app)

    email = RecordingEmail()
    second_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": app.config["SQLALCHEMY_DATABASE_URI"],
            "EMAIL_SERVICE": email,
        }
    )
    try:
        wait_for_background_work(second_app)
        with second_app.app_context():
            notification = notification_for(attempt.id)
            assert notification.status == "sent"
        assert len(email.calls) == 1
    finally:
        wait_for_background_work(second_app)


def test_attempt_detail_before_and_after_submit(app: Flask) -> None:
    attempt = start_seeded_attempt(app)
    client = app.test_client()
    response = client.get(f"/attempts/{attempt.id}")
    assert response.status_code == 200
    body = cast(dict[str, object], response.get_json())
    assert body["status"] == "in_progress"
    assert "results" not in body
    assert body["notification"] is None

    submit(client, attempt)
    wait_for_background_work(app)

    response = client.get(f"/attempts/{attempt.id}")
    assert response.status_code == 200
    body = cast(dict[str, object], response.get_json())
    assert body["status"] == "completed"
    results = body["results"]
    assert isinstance(results, list)
    assert len(results) == 5
    assert body["correct"] == 5
    assert body["total"] == 5
    assert body["notification"] == {"status": "sent", "retries": 0, "error": None}
