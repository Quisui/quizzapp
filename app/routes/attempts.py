from flask import Blueprint, Response, jsonify, request

from app.schemas import AttemptCreate, SubmitAnswers
from app.services import attempts as service

attempts = Blueprint("attempts", __name__, url_prefix="/attempts")


@attempts.post("")
def start_attempt() -> tuple[Response, int]:
    data = AttemptCreate.model_validate(request.get_json(silent=True))
    return jsonify(service.start_attempt(data)), 201


@attempts.post("/<int:attempt_id>/submit")
def submit_attempt(attempt_id: int) -> Response:
    data = SubmitAnswers.model_validate(request.get_json(silent=True))
    return jsonify(service.submit_attempt(attempt_id, data))


@attempts.get("/<int:attempt_id>")
def get_attempt(attempt_id: int) -> Response:
    return jsonify(service.get_attempt(attempt_id))
