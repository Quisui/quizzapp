from flask import Blueprint, Response, jsonify, request

from app.schemas import UserCreate
from app.services import users as service

users = Blueprint("users", __name__, url_prefix="/users")


@users.post("")
def create_user() -> tuple[Response, int]:
    data = UserCreate.model_validate(request.get_json(silent=True))
    return jsonify(service.create_user(data)), 201


@users.get("/<int:user_id>/attempts")
def user_history(user_id: int) -> Response:
    return jsonify(service.user_history(user_id))


@users.get("/<int:user_id>/stats")
def user_stats(user_id: int) -> Response:
    return jsonify(service.user_stats(user_id))
