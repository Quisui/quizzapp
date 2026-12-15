from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime
from typing import cast

from flask import Flask

from app.email import MockEmailService
from app.models import Attempt, Notification, Quiz, User, db

MAX_TRIES = 3


def dispatch(app: Flask, notification_id: int) -> Future[None]:
    executor = cast(ThreadPoolExecutor, app.extensions["executor"])
    return executor.submit(send_notification, app, notification_id)


def send_notification(app: Flask, notification_id: int) -> None:
    with app.app_context():
        notification = db.session.get(Notification, notification_id)
        if notification is None or notification.status != "pending":
            return
        attempt = db.session.get(Attempt, notification.attempt_id)
        assert attempt is not None
        user = db.session.get(User, attempt.user_id)
        quiz = db.session.get(Quiz, attempt.quiz_id)
        assert user is not None and quiz is not None
        assert attempt.completed_at is not None
        body = (
            f"{user.name} <{user.email}>\n{quiz.title}\n"
            f"{attempt.correct_count}/{attempt.total_questions}\n"
            f"{attempt.completed_at.isoformat()}"
        )
        email_service = cast(MockEmailService, app.extensions["email_service"])
        for _ in range(MAX_TRIES - notification.retries):
            try:
                email_service.send(user.email, f"Quiz results: {quiz.title}", body)
            except Exception as exc:
                notification.retries += 1
                notification.error = str(exc)
                if notification.retries >= MAX_TRIES:
                    notification.status = "failed"
            else:
                notification.status = "sent"
                notification.sent_at = datetime.now(UTC)
            db.session.commit()
            if notification.status != "pending":
                break


def requeue_pending(app: Flask) -> None:
    ids = db.session.scalars(
        db.select(Notification.id).where(Notification.status == "pending")
    ).all()
    for notification_id in ids:
        dispatch(app, notification_id)
