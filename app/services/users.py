from sqlalchemy import select
from werkzeug.exceptions import Conflict

from app.models import User, db
from app.schemas import UserCreate


def create_user(data: UserCreate) -> dict[str, object]:
    if db.session.scalar(select(User).where(User.email == data.email)) is not None:
        raise Conflict("Email already exists")
    user = User(**data.model_dump())
    db.session.add(user)
    db.session.commit()
    return {"id": user.id, "name": user.name, "email": user.email}
