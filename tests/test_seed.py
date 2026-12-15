from flask import Flask
from sqlalchemy import select

from app.models import Question, Quiz, db


def test_seed_creates_two_complete_quizzes(app: Flask) -> None:
    result = app.test_cli_runner().invoke(args=["seed"])

    assert result.exit_code == 0, result.output
    with app.app_context():
        quizzes = db.session.scalars(select(Quiz)).all()
        assert len(quizzes) == 2
        for quiz in quizzes:
            assert len(quiz.questions) == 5
            for question in quiz.questions:
                assert len(question.options) >= 2
                correct_options = [
                    option for option in question.options if option.is_correct
                ]
                assert len(correct_options) == 1
                assert correct_options[0].explanation
                assert correct_options[0].explanation.strip()


def test_seed_is_idempotent(app: Flask) -> None:
    runner = app.test_cli_runner()

    for _ in range(2):
        result = runner.invoke(args=["seed"])
        assert result.exit_code == 0, result.output

    with app.app_context():
        quizzes = db.session.scalars(select(Quiz)).all()
        assert len(quizzes) == 2


def test_seed_varies_correct_option_index(app: Flask) -> None:
    result = app.test_cli_runner().invoke(args=["seed"])
    assert result.exit_code == 0, result.output

    with app.app_context():
        questions = db.session.scalars(select(Question)).all()
        correct_indices = {
            index
            for question in questions
            for index, option in enumerate(
                sorted(question.options, key=lambda option: option.id)
            )
            if option.is_correct
        }
        assert len(correct_indices) > 1
