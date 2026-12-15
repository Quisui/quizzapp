import statistics
from typing import cast

from sqlalchemy import select
from werkzeug.exceptions import Conflict, NotFound

from app.models import Attempt, Quiz, User, db
from app.schemas import UserCreate
from app.scoring import percentage


def create_user(data: UserCreate) -> dict[str, object]:
    if db.session.scalar(select(User).where(User.email == data.email)) is not None:
        raise Conflict("Email already exists")
    user = User(**data.model_dump())
    db.session.add(user)
    db.session.commit()
    return {"id": user.id, "name": user.name, "email": user.email}


def user_history(user_id: int) -> list[dict[str, object]]:
    if db.session.get(User, user_id) is None:
        raise NotFound("User not found")
    rows = db.session.execute(
        select(Attempt, Quiz.title)
        .join(Quiz, Attempt.quiz_id == Quiz.id)
        .where(Attempt.user_id == user_id)
        .order_by(Attempt.id.desc())
    )
    history: list[dict[str, object]] = []
    for attempt, title in rows:
        completed = attempt.status == "completed"
        attempt_percentage = None
        if completed:
            assert attempt.correct_count is not None
            assert attempt.total_questions is not None
            attempt_percentage = percentage(
                attempt.correct_count, attempt.total_questions
            )
        history.append(
            {
                "id": attempt.id,
                "quiz_id": attempt.quiz_id,
                "quiz_title": title,
                "status": attempt.status,
                "started_at": attempt.started_at.isoformat(),
                "completed_at": attempt.completed_at.isoformat()
                if attempt.completed_at
                else None,
                "score": attempt.score,
                "percentage": attempt_percentage,
            }
        )
    return history


def user_stats(user_id: int) -> dict[str, object]:
    p = cast(
        list[float],
        [a["percentage"] for a in user_history(user_id) if a["status"] == "completed"],
    )
    return {
        "total_attempts": len(p),
        "average_score": round(statistics.mean(p), 2) if p else None,
    }
