from typing import cast

from flask.testing import FlaskClient


def test_create_user(client: FlaskClient) -> None:
    response = client.post("/users", json={"name": "Ada", "email": "ada@example.com"})

    assert response.status_code == 201
    body = cast(dict[str, object], response.get_json())
    assert isinstance(body["id"], int)
    assert body == {"id": body["id"], "name": "Ada", "email": "ada@example.com"}


def test_invalid_email(client: FlaskClient) -> None:
    response = client.post("/users", json={"name": "Ada", "email": "invalid"})

    assert response.status_code == 400
    body = cast(dict[str, object], response.get_json())
    assert "error" in body


def test_duplicate_email(client: FlaskClient) -> None:
    payload = {"name": "Ada", "email": "ada@example.com"}
    first = client.post("/users", json=payload)
    assert first.status_code == 201

    response = client.post("/users", json=payload)

    assert response.status_code == 409


def test_duplicate_email_ignores_case(client: FlaskClient) -> None:
    first = client.post("/users", json={"name": "Ada", "email": "Ada@Example.com"})
    assert first.status_code == 201

    response = client.post("/users", json={"name": "Ada", "email": "ada@example.com"})

    assert response.status_code == 409
