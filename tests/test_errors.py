from flask import Flask


def test_integrity_error_returns_conflict(app: Flask) -> None:
    client = app.test_client()

    response = client.post("/users", json={"name": "Ada", "email": "ada@example.com"})
    assert response.status_code == 201

    response = client.post("/users", json={"name": "Ada", "email": "ada@example.com"})

    assert response.status_code == 409
    assert response.get_json() == {"error": "Resource already exists"}

    response = client.post("/users", json={"name": "Ada", "email": "fresh@example.com"})
    assert response.status_code == 201
