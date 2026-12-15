from flask import Blueprint, Response, jsonify, request

from app.schemas import UserCreate
from app.services import users as service

users = Blueprint("users", __name__, url_prefix="/users")


@users.post("")
def create_user() -> tuple[Response, int]:
    data = UserCreate.model_validate(request.get_json(silent=True))
    return jsonify(service.create_user(data)), 201
