from datetime import UTC, datetime

from sqlalchemy import update
from sqlalchemy.engine import CursorResult
from werkzeug.exceptions import BadRequest, Conflict, NotFound

from app import scoring
from app.models import Answer, Attempt, Option, Quiz, User, db
from app.schemas import AttemptCreate, SubmitAnswers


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

    results: list[dict[str, object]] = []
    correct = 0
    for question in quiz.questions:
        correct_option = next(
            option for option in question.options if option.is_correct
        )
        selected_option = selected.get(question.id)
        is_correct = selected_option is not None and selected_option.is_correct
        correct += int(is_correct)
        results.append(
            {
                "question_id": question.id,
                "selected_option_id": selected_option.id if selected_option else None,
                "correct_option_id": correct_option.id,
                "is_correct": is_correct,
                "explanation": (selected_option or correct_option).explanation,
            }
        )
    attempt.answers = [
        Answer(question_id=question_id, option_id=option.id)
        for question_id, option in selected.items()
    ]
    total = len(quiz.questions)
    attempt.correct_count = correct
    attempt.total_questions = total
    attempt.score = scoring.score(correct, total)
    percentage = scoring.percentage(correct, total)
    completed_at = datetime.now(UTC)
    attempt.completed_at = completed_at
    db.session.commit()
    return {
        "id": attempt.id,
        "status": attempt.status,
        "correct": correct,
        "total": total,
        "score": attempt.score,
        "percentage": percentage,
        "message": scoring.feedback_message(percentage),
        "completed_at": completed_at.isoformat(),
        "results": results,
    }
