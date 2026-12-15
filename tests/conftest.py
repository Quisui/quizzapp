from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import pytest
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import select

from app import create_app
from app.models import Quiz, db


@pytest.fixture
def app(tmp_path: Path) -> Iterator[Flask]:
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path}/test.db",
        }
    )
    try:
        yield app
    finally:
        app.extensions["executor"].shutdown(wait=True)


@pytest.fixture
def client(app: Flask) -> FlaskClient:
    return app.test_client()


@dataclass(frozen=True)
class QuestionData:
    id: int
    correct_id: int
    wrong_id: int
    correct_explanation: str
    wrong_explanation: str


@dataclass(frozen=True)
class QuizData:
    id: int
    questions: list[QuestionData]


@pytest.fixture
def quizzes(app: Flask) -> list[QuizData]:
    result = app.test_cli_runner().invoke(args=["seed"])
    assert result.exit_code == 0, result.output
    with app.app_context():
        records = db.session.scalars(select(Quiz).order_by(Quiz.id)).all()
        snapshots: list[QuizData] = []
        for quiz in records:
            questions: list[QuestionData] = []
            for question in quiz.questions:
                correct = next(
                    option for option in question.options if option.is_correct
                )
                wrong = next(
                    option for option in question.options if not option.is_correct
                )
                questions.append(
                    QuestionData(
                        question.id,
                        correct.id,
                        wrong.id,
                        correct.explanation,
                        wrong.explanation,
                    )
                )
            assert len(questions) == 5
            snapshots.append(QuizData(quiz.id, questions))
        assert len(snapshots) == 2
        return snapshots


@pytest.fixture
def user_id(client: FlaskClient) -> int:
    response = client.post("/users", json={"name": "Ada", "email": "ada@example.com"})
    assert response.status_code == 201
    body = cast(dict[str, object], response.get_json())
    identifier = body["id"]
    assert isinstance(identifier, int)
    return identifier


@pytest.fixture
def attempt_id(client: FlaskClient, user_id: int, quizzes: list[QuizData]) -> int:
    response = client.post(
        "/attempts", json={"user_id": user_id, "quiz_id": quizzes[0].id}
    )
    assert response.status_code == 201
    body = cast(dict[str, object], response.get_json())
    identifier = body["id"]
    assert isinstance(identifier, int)
    return identifier
