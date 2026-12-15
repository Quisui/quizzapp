from datetime import datetime

import pytest
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import select

from app.models import Attempt, Quiz, User, db


@pytest.fixture
def history_user(app: Flask) -> int:
    result = app.test_cli_runner().invoke(args=["seed"])
    assert result.exit_code == 0, result.output
    with app.app_context():
        user = User(name="Ada", email="ada@example.com")
        other = User(name="Grace", email="grace@example.com")
        db.session.add_all([user, other])
        db.session.flush()
        quizzes = db.session.scalars(select(Quiz).order_by(Quiz.id)).all()
        db.session.add_all(
            [
                Attempt(
                    user_id=user.id,
                    quiz_id=quizzes[0].id,
                    status="completed",
                    correct_count=5,
                    total_questions=5,
                    score=1.0,
                    started_at=datetime(2026, 1, 3),
                    completed_at=datetime(2026, 1, 4),
                ),
                Attempt(
                    user_id=user.id,
                    quiz_id=quizzes[1].id,
                    status="completed",
                    correct_count=2,
                    total_questions=5,
                    score=0.4,
                    started_at=datetime(2026, 1, 2),
                    completed_at=datetime(2026, 1, 3),
                ),
                Attempt(
                    user_id=user.id,
                    quiz_id=quizzes[0].id,
                    started_at=datetime(2026, 1, 1),
                ),
                Attempt(
                    user_id=other.id,
                    quiz_id=quizzes[0].id,
                    status="completed",
                    correct_count=0,
                    total_questions=5,
                    score=0.0,
                ),
            ]
        )
        db.session.commit()
        return user.id


def test_history_newest_first(
    app: Flask, client: FlaskClient, history_user: int
) -> None:
    with app.app_context():
        quizzes = db.session.scalars(select(Quiz).order_by(Quiz.id)).all()
        quiz_id, title = quizzes[0].id, quizzes[0].title
        second_id, second_title = quizzes[1].id, quizzes[1].title
    response = client.get(f"/users/{history_user}/attempts")
    assert response.status_code == 200
    assert response.get_json() == [
        {
            "id": 3,
            "quiz_id": quiz_id,
            "quiz_title": title,
            "status": "in_progress",
            "started_at": "2026-01-01T00:00:00",
            "completed_at": None,
            "score": None,
            "percentage": None,
        },
        {
            "id": 2,
            "quiz_id": second_id,
            "quiz_title": second_title,
            "status": "completed",
            "started_at": "2026-01-02T00:00:00",
            "completed_at": "2026-01-03T00:00:00",
            "score": 0.4,
            "percentage": 40.0,
        },
        {
            "id": 1,
            "quiz_id": quiz_id,
            "quiz_title": title,
            "status": "completed",
            "started_at": "2026-01-03T00:00:00",
            "completed_at": "2026-01-04T00:00:00",
            "score": 1.0,
            "percentage": 100.0,
        },
    ]


def test_stats_completed_only(client: FlaskClient, history_user: int) -> None:
    response = client.get(f"/users/{history_user}/stats")
    assert response.status_code == 200
    assert response.get_json() == {"total_attempts": 2, "average_score": 70.0}


@pytest.mark.parametrize("in_progress", [False, True])
def test_empty_stats(
    app: Flask, client: FlaskClient, history_user: int, in_progress: bool
) -> None:
    with app.app_context():
        for attempt in db.session.scalars(
            select(Attempt).where(Attempt.user_id == history_user)
        ):
            if in_progress:
                attempt.status = "in_progress"
                attempt.score = None
                attempt.correct_count = None
                attempt.total_questions = None
                attempt.completed_at = None
            else:
                db.session.delete(attempt)
        db.session.commit()
    response = client.get(f"/users/{history_user}/stats")
    assert response.status_code == 200
    assert response.get_json() == {"total_attempts": 0, "average_score": None}
    if not in_progress:
        history = client.get(f"/users/{history_user}/attempts")
        assert history.status_code == 200
        assert history.get_json() == []


def test_stats_mean_of_percentages_rounded(
    app: Flask, client: FlaskClient, history_user: int
) -> None:
    with app.app_context():
        attempt = db.session.get(Attempt, 2)
        assert attempt is not None
        attempt.correct_count = 1
        attempt.total_questions = 3
        attempt.score = 1 / 3
        db.session.commit()
    response = client.get(f"/users/{history_user}/stats")
    assert response.status_code == 200
    assert response.get_json() == {"total_attempts": 2, "average_score": 66.66}


@pytest.mark.parametrize("endpoint", ["attempts", "stats"])
def test_unknown_user(client: FlaskClient, endpoint: str) -> None:
    response = client.get(f"/users/99999/{endpoint}")
    assert response.status_code == 404
    body = response.get_json()
    assert isinstance(body, dict)
    assert "error" in body
