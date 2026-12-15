from typing import cast

from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import select

from app.models import Answer, db
from tests.conftest import QuizData


def test_retake_preserves_previous_attempt(
    app: Flask,
    client: FlaskClient,
    attempt_id: int,
    user_id: int,
    quizzes: list[QuizData],
) -> None:
    quiz = quizzes[0]
    assert quiz.id == 1
    correct_answers = [
        {"question_id": question.id, "option_id": question.correct_id}
        for question in quiz.questions
    ]
    first_submit = client.post(
        f"/attempts/{attempt_id}/submit", json={"answers": correct_answers}
    )
    assert first_submit.status_code == 200
    first_body = cast(dict[str, object], first_submit.get_json())
    assert first_body["correct"] == 5
    original_results = first_body["results"]
    assert isinstance(original_results, list)
    assert len(original_results) == 5

    retake = client.post("/attempts", json={"user_id": user_id, "quiz_id": quiz.id})
    assert retake.status_code == 201
    retake_body = cast(dict[str, object], retake.get_json())
    retake_id = retake_body["id"]
    assert isinstance(retake_id, int)
    assert retake_id != attempt_id
    assert retake_body["status"] == "in_progress"

    wrong_answers = [
        {"question_id": question.id, "option_id": question.wrong_id}
        for question in quiz.questions
    ]
    second_submit = client.post(
        f"/attempts/{retake_id}/submit", json={"answers": wrong_answers}
    )
    assert second_submit.status_code == 200

    first_detail = client.get(f"/attempts/{attempt_id}")
    assert first_detail.status_code == 200
    first_body = cast(dict[str, object], first_detail.get_json())
    assert first_body["status"] == "completed"
    assert first_body["correct"] == 5
    assert first_body["results"] == original_results

    second_detail = client.get(f"/attempts/{retake_id}")
    assert second_detail.status_code == 200
    second_body = cast(dict[str, object], second_detail.get_json())
    assert second_body["status"] == "completed"
    assert second_body["correct"] == 0

    with app.app_context():
        for identifier, expected_answers in (
            (attempt_id, correct_answers),
            (retake_id, wrong_answers),
        ):
            answers = db.session.scalars(
                select(Answer).where(Answer.attempt_id == identifier)
            ).all()
            assert len(answers) == 5
            assert {(answer.question_id, answer.option_id) for answer in answers} == {
                (answer["question_id"], answer["option_id"])
                for answer in expected_answers
            }
