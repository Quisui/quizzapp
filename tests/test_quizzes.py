from typing import cast

import pytest
from flask import Flask
from flask.testing import FlaskClient

type JSON = dict[str, JSON] | list[JSON] | str | int | float | bool | None


def assert_no_answer_keys(value: object) -> None:
    if isinstance(value, dict):
        assert "is_correct" not in value
        assert "explanation" not in value
        for child in value.values():
            assert_no_answer_keys(child)
    elif isinstance(value, list):
        for child in value:
            assert_no_answer_keys(child)


def quiz_payload() -> dict[str, JSON]:
    return {
        "title": "Testing AI systems",
        "description": "Evaluation basics",
        "questions": [
            {
                "text": "Which evaluation uses unseen examples?",
                "options": [
                    {
                        "text": "Held-out evaluation",
                        "is_correct": True,
                        "explanation": "Held-out examples are not training examples.",
                    },
                    {
                        "text": "Training evaluation",
                        "is_correct": False,
                        "explanation": "Training examples have already been seen.",
                    },
                ],
            }
        ],
    }


@pytest.fixture(autouse=True)
def seed_quizzes(app: Flask) -> None:
    result = app.test_cli_runner().invoke(args=["seed"])
    assert result.exit_code == 0, result.output


def test_list_quizzes(client: FlaskClient) -> None:
    response = client.get("/quizzes")

    assert response.status_code == 200
    quizzes = cast(JSON, response.get_json())
    assert isinstance(quizzes, list)
    assert len(quizzes) == 2
    for quiz in quizzes:
        assert isinstance(quiz, dict)
        assert {"id", "title", "description", "question_count"} <= quiz.keys()
        assert isinstance(quiz["id"], int)
        assert isinstance(quiz["title"], str)
        assert isinstance(quiz["description"], str)
        assert quiz["question_count"] == 5
    assert_no_answer_keys(quizzes)


def test_get_quiz_hides_answers(client: FlaskClient) -> None:
    listing = client.get("/quizzes")
    assert listing.status_code == 200
    quizzes = cast(list[dict[str, JSON]], listing.get_json())
    quiz_id = quizzes[0]["id"]

    response = client.get(f"/quizzes/{quiz_id}")

    assert response.status_code == 200
    quiz = cast(JSON, response.get_json())
    assert isinstance(quiz, dict)
    assert quiz["id"] == quiz_id
    questions = quiz["questions"]
    assert isinstance(questions, list)
    assert len(questions) == 5
    for question in questions:
        assert isinstance(question, dict)
        assert isinstance(question["text"], str)
        options = question["options"]
        assert isinstance(options, list)
        assert len(options) >= 2
        for option in options:
            assert isinstance(option, dict)
            assert isinstance(option["id"], int)
            assert isinstance(option["text"], str)
    assert_no_answer_keys(quiz)


def test_get_missing_quiz(client: FlaskClient) -> None:
    response = client.get("/quizzes/9999")

    assert response.status_code == 404
    body = cast(JSON, response.get_json())
    assert isinstance(body, dict)
    assert "error" in body


def test_create_quiz(client: FlaskClient) -> None:
    payload = quiz_payload()
    response = client.post("/quizzes", json=payload)

    assert response.status_code == 201
    quiz = cast(JSON, response.get_json())
    assert isinstance(quiz, dict)
    assert isinstance(quiz["id"], int)
    assert quiz["title"] == payload["title"]
    assert quiz["description"] == payload["description"]
    assert_no_answer_keys(quiz)

    listing = client.get("/quizzes")
    assert listing.status_code == 200
    quizzes = cast(list[dict[str, JSON]], listing.get_json())
    assert len(quizzes) == 3
    assert any(
        item["id"] == quiz["id"] and item["title"] == payload["title"]
        for item in quizzes
    )
    assert_no_answer_keys(quizzes)


@pytest.mark.parametrize("invalid_case", ["zero_correct_options", "missing_title"])
def test_create_invalid_quiz(client: FlaskClient, invalid_case: str) -> None:
    payload = quiz_payload()
    if invalid_case == "missing_title":
        del payload["title"]
    else:
        questions = cast(list[dict[str, JSON]], payload["questions"])
        options = cast(list[dict[str, JSON]], questions[0]["options"])
        for option in options:
            option["is_correct"] = False

    response = client.post("/quizzes", json=payload)

    assert response.status_code == 400
    body = cast(JSON, response.get_json())
    assert isinstance(body, dict)
    assert "error" in body


def test_create_duplicate_quiz_title(client: FlaskClient) -> None:
    payload = quiz_payload()
    first = client.post("/quizzes", json=payload)
    assert first.status_code == 201

    response = client.post("/quizzes", json=payload)

    assert response.status_code == 409
    body = cast(JSON, response.get_json())
    assert isinstance(body, dict)
    assert "error" in body
