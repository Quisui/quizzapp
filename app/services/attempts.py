from datetime import UTC, datetime

from flask import current_app
from sqlalchemy import update
from sqlalchemy.engine import CursorResult
from werkzeug.exceptions import BadRequest, Conflict, NotFound

from app import scoring
from app.models import Answer, Attempt, Notification, Option, Quiz, User, db
from app.schemas import AttemptCreate, SubmitAnswers
from app.services import notifications


def start_attempt(data: AttemptCreate) -> dict[str, object]:
    if db.session.get(User, data.user_id) is None:
        raise NotFound("User not found")
    if db.session.get(Quiz, data.quiz_id) is None:
        raise NotFound("Quiz not found")
    attempt = Attempt(**data.model_dump())
    db.session.add(attempt)
    db.session.commit()
    return {
        "id": attempt.id,
        "user_id": attempt.user_id,
        "quiz_id": attempt.quiz_id,
        "status": attempt.status,
    }


def submit_attempt(attempt_id: int, data: SubmitAnswers) -> dict[str, object]:
    attempt = db.session.get(Attempt, attempt_id)
    if attempt is None:
        raise NotFound("Attempt not found")
    if attempt.status != "in_progress":
        raise Conflict("Attempt already submitted")
    claimed = db.session.execute(
        update(Attempt)
        .where(Attempt.id == attempt_id, Attempt.status == "in_progress")
        .values(status="completed")
    )
    assert isinstance(claimed, CursorResult)
    if claimed.rowcount == 0:
        raise Conflict("Attempt already submitted")
    quiz = db.session.get(Quiz, attempt.quiz_id)
    if quiz is None:
        raise NotFound("Quiz not found")
    questions = {question.id: question for question in quiz.questions}
    selected: dict[int, Option] = {}
    for answer in data.answers:
        if answer.question_id not in questions:
            raise BadRequest("Question is not in the quiz")
        if answer.question_id in selected:
            raise BadRequest("Question repeats")
        option = next(
            (
                option
                for option in questions[answer.question_id].options
                if option.id == answer.option_id
            ),
            None,
        )
        if option is None:
            raise BadRequest("Option is not in its question")
        selected[answer.question_id] = option

    correct = sum(option.is_correct for option in selected.values())
    attempt.answers = [
        Answer(question_id=question_id, option_id=option.id)
        for question_id, option in selected.items()
    ]
    total = len(quiz.questions)
    attempt.correct_count = correct
    attempt.total_questions = total
    attempt.score = scoring.score(correct, total)
    # SQLite reloads datetimes without tzinfo; persist UTC without an offset everywhere.
    attempt.completed_at = datetime.now(UTC).replace(tzinfo=None)
    notification = Notification(status="pending")
    attempt.notification = notification
    db.session.commit()
    payload = get_attempt(attempt.id)
    notifications.dispatch(
        current_app._get_current_object(),  # type: ignore[attr-defined]
        notification.id,
    )
    return payload


def _results_payload(attempt: Attempt) -> dict[str, object]:
    quiz = db.session.get(Quiz, attempt.quiz_id)
    assert quiz is not None
    selected = {answer.question_id: answer.option_id for answer in attempt.answers}
    results: list[dict[str, object]] = []
    for question in quiz.questions:
        correct_option = next(
            option for option in question.options if option.is_correct
        )
        selected_option = (
            db.session.get(Option, selected[question.id])
            if question.id in selected
            else None
        )
        results.append(
            {
                "question_id": question.id,
                "selected_option_id": selected_option.id if selected_option else None,
                "correct_option_id": correct_option.id,
                "is_correct": selected_option is not None
                and selected_option.is_correct,
                "explanation": (selected_option or correct_option).explanation,
            }
        )
    assert attempt.correct_count is not None and attempt.total_questions is not None
    percentage = scoring.percentage(attempt.correct_count, attempt.total_questions)
    return {
        "correct": attempt.correct_count,
        "total": attempt.total_questions,
        "score": attempt.score,
        "percentage": percentage,
        "message": scoring.feedback_message(percentage),
        "results": results,
    }


def get_attempt(attempt_id: int) -> dict[str, object]:
    attempt = db.session.get(Attempt, attempt_id)
    if attempt is None:
        raise NotFound("Attempt not found")
    notification = attempt.notification
    payload: dict[str, object] = {
        "id": attempt.id,
        "user_id": attempt.user_id,
        "quiz_id": attempt.quiz_id,
        "status": attempt.status,
        "started_at": attempt.started_at.isoformat(),
        "completed_at": attempt.completed_at.isoformat()
        if attempt.completed_at
        else None,
        "notification": {
            "status": notification.status,
            "retries": notification.retries,
            "error": notification.error,
        }
        if notification
        else None,
    }
    if attempt.status == "completed":
        payload.update(_results_payload(attempt))
    return payload
