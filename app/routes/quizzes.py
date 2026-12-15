from flask import Blueprint, Response, jsonify, request

from app.schemas import QuizCreate
from app.services import quizzes as service

quizzes = Blueprint("quizzes", __name__, url_prefix="/quizzes")


@quizzes.get("")
def list_quizzes() -> Response:
    return jsonify(service.list_quizzes())


@quizzes.get("/<int:quiz_id>")
def get_quiz(quiz_id: int) -> Response:
    return jsonify(service.get_quiz(quiz_id))


@quizzes.post("")
def create_quiz() -> tuple[Response, int]:
    data = QuizCreate.model_validate(request.get_json(silent=True))
    return jsonify(service.create_quiz(data)), 201
