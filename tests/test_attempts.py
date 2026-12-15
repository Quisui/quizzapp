from dataclasses import dataclass
from typing import cast

import pytest
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import select

from app.models import Answer, Attempt, Quiz, db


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


def test_start_attempt(
    client: FlaskClient, user_id: int, quizzes: list[QuizData]
) -> None:
    response = client.post(
        "/attempts", json={"user_id": user_id, "quiz_id": quizzes[0].id}
    )

    assert response.status_code == 201
    body = cast(dict[str, object], response.get_json())
    assert isinstance(body["id"], int)
    assert body == {
        "id": body["id"],
        "user_id": user_id,
        "quiz_id": quizzes[0].id,
        "status": "in_progress",
    }


@pytest.mark.parametrize("missing", ["user", "quiz"])
def test_start_attempt_unknown_reference(
    client: FlaskClient, user_id: int, quizzes: list[QuizData], missing: str
) -> None:
    response = client.post(
        "/attempts",
        json={
            "user_id": user_id + 10000 if missing == "user" else user_id,
            "quiz_id": max(quiz.id for quiz in quizzes) + 1
            if missing == "quiz"
            else quizzes[0].id,
        },
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    ("correct_count", "include_wrong", "percentage", "message"),
    [
        (5, False, 100, "Excellent work!"),
        (
            2,
            True,
            40,
            "Keep practicing, review the explanations and try again.",
        ),
        (3, False, 60, "Good effort, review the explanations."),
    ],
)
def test_submit_feedback(
    client: FlaskClient,
    attempt_id: int,
    quizzes: list[QuizData],
    correct_count: int,
    include_wrong: bool,
    percentage: int,
    message: str,
) -> None:
    questions = quizzes[0].questions
    selected = {
        question.id: question.correct_id for question in questions[:correct_count]
    }
    if include_wrong:
        selected[questions[correct_count].id] = questions[correct_count].wrong_id
    answers = [
        {"question_id": question_id, "option_id": option_id}
        for question_id, option_id in selected.items()
    ]

    response = client.post(f"/attempts/{attempt_id}/submit", json={"answers": answers})

    assert response.status_code == 200
    body = cast(dict[str, object], response.get_json())
    assert body["status"] == "completed"
    assert body["correct"] == correct_count
    assert body["total"] == 5
    assert body["score"] == correct_count / 5
    assert body["percentage"] == percentage
    assert body["message"] == message
    results = body["results"]
    assert isinstance(results, list)
    assert len(results) == 5
    by_question: dict[int, dict[str, object]] = {}
    for result in results:
        assert isinstance(result, dict)
        item = cast(dict[str, object], result)
        question_id = item["question_id"]
        assert isinstance(question_id, int)
        assert question_id not in by_question
        by_question[question_id] = item
    assert set(by_question) == {question.id for question in questions}
    for question in questions:
        item = by_question[question.id]
        selected_id = selected.get(question.id)
        assert item["selected_option_id"] == selected_id
        assert item["correct_option_id"] == question.correct_id
        assert item["is_correct"] is (selected_id == question.correct_id)
        explanation = item["explanation"]
        assert isinstance(explanation, str)
        assert explanation.strip()
        assert explanation == (
            question.wrong_explanation
            if selected_id == question.wrong_id
            else question.correct_explanation
        )


@pytest.mark.parametrize("invalid", ["foreign_option", "foreign_question", "duplicate"])
def test_submit_invalid_answers(
    client: FlaskClient, attempt_id: int, quizzes: list[QuizData], invalid: str
) -> None:
    question = quizzes[0].questions[0]
    answers = [{"question_id": question.id, "option_id": question.correct_id}]
    if invalid == "foreign_option":
        answers[0]["option_id"] = quizzes[0].questions[1].correct_id
    elif invalid == "foreign_question":
        foreign = quizzes[1].questions[0]
        answers = [{"question_id": foreign.id, "option_id": foreign.correct_id}]
    else:
        answers.append({"question_id": question.id, "option_id": question.wrong_id})

    response = client.post(f"/attempts/{attempt_id}/submit", json={"answers": answers})

    assert response.status_code == 400


def test_submit_unknown_attempt(client: FlaskClient) -> None:
    response = client.post("/attempts/99999/submit", json={"answers": []})

    assert response.status_code == 404


def test_second_submit_conflict(
    app: Flask,
    client: FlaskClient,
    attempt_id: int,
    quizzes: list[QuizData],
) -> None:
    questions = quizzes[0].questions
    correct_answers = [
        {"question_id": question.id, "option_id": question.correct_id}
        for question in questions
    ]
    wrong_answers = [
        {"question_id": question.id, "option_id": question.wrong_id}
        for question in questions
    ]
    first_response = client.post(
        f"/attempts/{attempt_id}/submit", json={"answers": correct_answers}
    )
    assert first_response.status_code == 200

    second_response = client.post(
        f"/attempts/{attempt_id}/submit", json={"answers": wrong_answers}
    )
    assert second_response.status_code == 409
    body = second_response.get_json()
    assert isinstance(body, dict)
    assert "error" in body

    with app.app_context():
        attempt = db.session.get(Attempt, attempt_id)
        assert attempt is not None
        assert attempt.correct_count == 5
        answers = db.session.scalars(
            select(Answer).where(Answer.attempt_id == attempt_id)
        ).all()
        assert len(answers) == 5


def test_submit_after_rejected_submit(
    app: Flask,
    client: FlaskClient,
    attempt_id: int,
    quizzes: list[QuizData],
) -> None:
    questions = quizzes[0].questions
    correct_answers = [
        {"question_id": question.id, "option_id": question.correct_id}
        for question in questions
    ]
    rejected_answers = [dict(answer) for answer in correct_answers]
    rejected_answers[0]["option_id"] = questions[1].correct_id

    rejected_response = client.post(
        f"/attempts/{attempt_id}/submit", json={"answers": rejected_answers}
    )
    assert rejected_response.status_code == 400

    with app.app_context():
        attempt = db.session.get(Attempt, attempt_id)
        assert attempt is not None
        assert attempt.status == "in_progress"
        answers = db.session.scalars(
            db.select(Answer).where(Answer.attempt_id == attempt_id)
        ).all()
        assert len(answers) == 0

    accepted_response = client.post(
        f"/attempts/{attempt_id}/submit", json={"answers": correct_answers}
    )
    assert accepted_response.status_code == 200
    body = cast(dict[str, object], accepted_response.get_json())
    assert body["correct"] == 5

    repeat_response = client.post(
        f"/attempts/{attempt_id}/submit", json={"answers": correct_answers}
    )
    assert repeat_response.status_code == 409
